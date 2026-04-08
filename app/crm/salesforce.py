"""Salesforce CRM provider — OAuth 2.0 client_credentials, SOQL queries, REST CRUD."""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime
from typing import Any
from urllib.parse import quote

import requests

from app.config import load_environment
from app.crm.auth import SalesforceAuth
from app.crm.base import BaseCRMProvider
from app.crm.field_mapping import (
    SALESFORCE_ACCOUNT_READ,
    SALESFORCE_ACCOUNT_WRITE,
    SALESFORCE_CONTACT_READ,
    SALESFORCE_CONTACT_WRITE,
    map_fields_for_write,
    map_record_for_read,
)
from app.crm_sync.types import CRMAccountRow, CRMContactRow

logger = logging.getLogger(__name__)

# Maximum records per SOQL query result page
_SOQL_BATCH_SIZE = 2000
_MAX_RETRIES = 3
_BACKOFF_BASE = 2  # seconds


class SalesforceProvider(BaseCRMProvider):
    provider_name = "salesforce"

    def __init__(self) -> None:
        load_environment()
        client_id = os.getenv("SALESFORCE_CLIENT_ID", "")
        client_secret = os.getenv("SALESFORCE_CLIENT_SECRET", "")
        domain = os.getenv("SALESFORCE_DOMAIN", "login.salesforce.com")
        self._api_version = os.getenv("SALESFORCE_API_VERSION", "v66.0")
        self._auth = SalesforceAuth(client_id, client_secret, domain)
        self._session = requests.Session()

    # ── helpers ──────────────────────────────────────────────────────────

    @property
    def _base_url(self) -> str:
        return f"{self._auth.get_instance_url()}/services/data/{self._api_version}"

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> requests.Response:
        """Issue an authenticated request with retry + exponential backoff on 429."""
        url = f"{self._base_url}{path}" if path.startswith("/") else path
        headers = self._auth.get_headers()

        for attempt in range(1, _MAX_RETRIES + 1):
            resp = self._session.request(
                method,
                url,
                headers=headers,
                params=params,
                json=json_body,
                timeout=30,
            )
            if resp.status_code == 429:
                wait = _BACKOFF_BASE ** attempt
                logger.warning("Salesforce rate-limited (429); retrying in %ds (attempt %d/%d)", wait, attempt, _MAX_RETRIES)
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp

        resp.raise_for_status()  # will raise on last 429
        return resp  # unreachable, but keeps mypy happy

    def _soql_query(self, soql: str) -> list[dict[str, Any]]:
        """Execute a SOQL query and return all records, handling pagination."""
        records: list[dict[str, Any]] = []
        resp = self._request("GET", "/query", params={"q": soql})
        body = resp.json()
        records.extend(body.get("records", []))

        while not body.get("done", True) and body.get("nextRecordsUrl"):
            resp = self._request("GET", body["nextRecordsUrl"])
            body = resp.json()
            records.extend(body.get("records", []))

        return records

    # ── BaseCRMProvider implementation ───────────────────────────────────

    def test_connection(self) -> bool:
        try:
            resp = self._request("GET", "/limits")
            return resp.status_code == 200
        except Exception:
            logger.exception("Salesforce connection test failed")
            return False

    def fetch_accounts(self, modified_since: datetime | None = None) -> list[CRMAccountRow]:
        sf_fields = ", ".join(SALESFORCE_ACCOUNT_READ.keys())
        soql = f"SELECT {sf_fields} FROM Account"
        if modified_since:
            ts = modified_since.strftime("%Y-%m-%dT%H:%M:%SZ")
            soql += f" WHERE LastModifiedDate > {ts}"
        soql += " ORDER BY LastModifiedDate DESC"

        records = self._soql_query(soql)
        logger.info("Salesforce: fetched %d account records", len(records))

        rows: list[CRMAccountRow] = []
        for rec in records:
            mapped = map_record_for_read(rec, SALESFORCE_ACCOUNT_READ)
            crm_id = mapped.get("crm_account_id")
            name = mapped.get("company_name")
            if not crm_id or not name:
                continue
            # Normalize employee count to band string
            emp = mapped.get("employee_band")
            if emp and emp.isdigit():
                emp = _employee_count_to_band(int(emp))
            rows.append(
                CRMAccountRow(
                    crm_account_id=crm_id,
                    company_name=name,
                    domain=_extract_domain(mapped.get("domain")),
                    industry=mapped.get("industry"),
                    employee_band=emp,
                    owner_name=mapped.get("owner_name"),
                    lifecycle_stage=mapped.get("lifecycle_stage"),
                    target_tier=mapped.get("target_tier"),
                    status=mapped.get("status"),
                    last_activity_date=mapped.get("last_activity_date"),
                )
            )
        return rows

    def fetch_contacts(self, modified_since: datetime | None = None) -> list[CRMContactRow]:
        sf_fields = ", ".join(SALESFORCE_CONTACT_READ.keys())
        soql = f"SELECT {sf_fields} FROM Contact"
        if modified_since:
            ts = modified_since.strftime("%Y-%m-%dT%H:%M:%SZ")
            soql += f" WHERE LastModifiedDate > {ts}"
        soql += " ORDER BY LastModifiedDate DESC"

        records = self._soql_query(soql)
        logger.info("Salesforce: fetched %d contact records", len(records))

        rows: list[CRMContactRow] = []
        for rec in records:
            mapped = map_record_for_read(rec, SALESFORCE_CONTACT_READ)
            crm_contact_id = mapped.get("crm_contact_id")
            crm_account_id = mapped.get("crm_account_id")
            full_name = mapped.get("full_name")
            if not crm_contact_id or not crm_account_id or not full_name:
                continue
            rows.append(
                CRMContactRow(
                    crm_contact_id=crm_contact_id,
                    crm_account_id=crm_account_id,
                    full_name=full_name,
                    title=mapped.get("title"),
                    email=mapped.get("email"),
                    linkedin_url=mapped.get("linkedin_url"),
                    phone=mapped.get("phone"),
                    status=mapped.get("status"),
                )
            )
        return rows

    def push_account_fields(self, crm_account_id: str, fields: dict[str, Any]) -> bool:
        crm_fields = map_fields_for_write(fields, SALESFORCE_ACCOUNT_WRITE)
        if not crm_fields:
            logger.warning("No mappable fields to push for account %s", crm_account_id)
            return False
        try:
            self._request("PATCH", f"/sobjects/Account/{crm_account_id}", json_body=crm_fields)
            logger.info("Salesforce: updated account %s with %d fields", crm_account_id, len(crm_fields))
            return True
        except Exception:
            logger.exception("Failed to push fields to Salesforce account %s", crm_account_id)
            return False

    def push_contact_fields(self, crm_contact_id: str, fields: dict[str, Any]) -> bool:
        crm_fields = map_fields_for_write(fields, SALESFORCE_CONTACT_WRITE)
        if not crm_fields:
            logger.warning("No mappable fields to push for contact %s", crm_contact_id)
            return False
        try:
            self._request("PATCH", f"/sobjects/Contact/{crm_contact_id}", json_body=crm_fields)
            logger.info("Salesforce: updated contact %s with %d fields", crm_contact_id, len(crm_fields))
            return True
        except Exception:
            logger.exception("Failed to push fields to Salesforce contact %s", crm_contact_id)
            return False


# ── utilities ────────────────────────────────────────────────────────────

def _extract_domain(website: str | None) -> str | None:
    """Strip protocol and trailing paths from a website URL to get the domain."""
    if not website:
        return None
    d = website.lower().strip()
    for prefix in ("https://", "http://", "www."):
        if d.startswith(prefix):
            d = d[len(prefix):]
    return d.split("/")[0] or None


def _employee_count_to_band(count: int) -> str:
    if count <= 50:
        return "1-50"
    if count <= 200:
        return "51-200"
    if count <= 1000:
        return "201-1000"
    if count <= 5000:
        return "1001-5000"
    return "5001+"
