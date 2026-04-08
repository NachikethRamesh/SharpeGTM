"""HubSpot CRM provider — OAuth 2.0 / Private App tokens, REST v3 API."""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime
from typing import Any

import requests

from app.config import load_environment
from app.crm.auth import HubSpotAuth
from app.crm.base import BaseCRMProvider
from app.crm.field_mapping import (
    HUBSPOT_COMPANY_READ,
    HUBSPOT_COMPANY_WRITE,
    HUBSPOT_CONTACT_READ,
    HUBSPOT_CONTACT_WRITE,
    map_fields_for_write,
)
from app.crm_sync.types import CRMAccountRow, CRMContactRow

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.hubapi.com"
_PAGE_LIMIT = 100
_MAX_RETRIES = 3
_BACKOFF_BASE = 2


class HubSpotProvider(BaseCRMProvider):
    provider_name = "hubspot"

    def __init__(self) -> None:
        load_environment()
        self._auth = HubSpotAuth(
            access_token=os.getenv("HUBSPOT_ACCESS_TOKEN"),
            refresh_token=os.getenv("HUBSPOT_REFRESH_TOKEN"),
            client_id=os.getenv("HUBSPOT_CLIENT_ID"),
            client_secret=os.getenv("HUBSPOT_CLIENT_SECRET"),
        )
        self._session = requests.Session()

    # ── helpers ──────────────────────────────────────────────────────────

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> requests.Response:
        url = f"{_BASE_URL}{path}"
        headers = self._auth.get_headers()
        headers["Content-Type"] = "application/json"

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
                retry_after = int(resp.headers.get("Retry-After", _BACKOFF_BASE ** attempt))
                logger.warning("HubSpot rate-limited (429); retrying in %ds (attempt %d/%d)", retry_after, attempt, _MAX_RETRIES)
                time.sleep(retry_after)
                continue
            resp.raise_for_status()
            return resp

        resp.raise_for_status()
        return resp

    def _fetch_all_objects(
        self,
        object_type: str,
        properties: list[str],
        modified_since: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Paginate through a HubSpot CRM v3 objects endpoint."""
        records: list[dict[str, Any]] = []
        params: dict[str, Any] = {
            "limit": _PAGE_LIMIT,
            "properties": ",".join(properties),
        }

        after: str | None = None
        while True:
            if after:
                params["after"] = after

            resp = self._request("GET", f"/crm/v3/objects/{object_type}", params=params)
            body = resp.json()

            for result in body.get("results", []):
                props = result.get("properties", {})
                # Filter by modified_since if set
                if modified_since:
                    updated = props.get("hs_lastmodifieddate") or props.get("lastmodifieddate")
                    if updated:
                        try:
                            updated_dt = datetime.fromisoformat(updated.replace("Z", "+00:00"))
                            if updated_dt.replace(tzinfo=None) < modified_since:
                                continue
                        except (ValueError, AttributeError):
                            pass
                records.append(props)

            paging = body.get("paging", {})
            next_page = paging.get("next", {})
            after = next_page.get("after")
            if not after:
                break

        return records

    def _get_contact_company_associations(self, contact_ids: list[str]) -> dict[str, str]:
        """Batch-fetch contact → company associations."""
        if not contact_ids:
            return {}

        associations: dict[str, str] = {}
        # Process in batches of 100
        for i in range(0, len(contact_ids), 100):
            batch = contact_ids[i : i + 100]
            inputs = [{"id": cid} for cid in batch]
            try:
                resp = self._request(
                    "POST",
                    "/crm/v3/associations/contacts/companies/batch/read",
                    json_body={"inputs": inputs},
                )
                body = resp.json()
                for result in body.get("results", []):
                    from_id = result.get("from", {}).get("id")
                    to_list = result.get("to", [])
                    if from_id and to_list:
                        # Take the first (primary) company association
                        associations[str(from_id)] = str(to_list[0].get("id", ""))
            except Exception:
                logger.exception("Failed to fetch contact-company associations for batch starting at %d", i)

        return associations

    # ── BaseCRMProvider implementation ───────────────────────────────────

    def test_connection(self) -> bool:
        try:
            resp = self._request("GET", "/crm/v3/objects/companies", params={"limit": "1"})
            return resp.status_code == 200
        except Exception:
            logger.exception("HubSpot connection test failed")
            return False

    def fetch_accounts(self, modified_since: datetime | None = None) -> list[CRMAccountRow]:
        properties = [k for k in HUBSPOT_COMPANY_READ.keys()]
        records = self._fetch_all_objects("companies", properties, modified_since)
        logger.info("HubSpot: fetched %d company records", len(records))

        rows: list[CRMAccountRow] = []
        for props in records:
            crm_id = props.get("hs_object_id")
            name = props.get("name")
            if not crm_id or not name:
                continue

            emp_raw = props.get("numberofemployees")
            emp_band = None
            if emp_raw:
                try:
                    emp_band = _employee_count_to_band(int(emp_raw))
                except (ValueError, TypeError):
                    emp_band = str(emp_raw)

            rows.append(
                CRMAccountRow(
                    crm_account_id=str(crm_id),
                    company_name=str(name).strip(),
                    domain=_clean(props.get("domain")),
                    industry=_clean(props.get("industry")),
                    employee_band=emp_band,
                    owner_name=_clean(props.get("hubspot_owner_id")),
                    lifecycle_stage=_clean(props.get("lifecyclestage")),
                    target_tier=_clean(props.get("catalyst_target_tier")),
                    status=_clean(props.get("catalyst_status")),
                    last_activity_date=_clean(props.get("notes_last_updated")),
                )
            )
        return rows

    def fetch_contacts(self, modified_since: datetime | None = None) -> list[CRMContactRow]:
        properties = [k for k in HUBSPOT_CONTACT_READ.keys()]
        records = self._fetch_all_objects("contacts", properties, modified_since)
        logger.info("HubSpot: fetched %d contact records", len(records))

        # Batch-fetch company associations for all contacts
        contact_ids = [str(p.get("hs_object_id")) for p in records if p.get("hs_object_id")]
        associations = self._get_contact_company_associations(contact_ids)

        rows: list[CRMContactRow] = []
        for props in records:
            crm_contact_id = props.get("hs_object_id")
            if not crm_contact_id:
                continue
            crm_contact_id = str(crm_contact_id)

            crm_account_id = associations.get(crm_contact_id)
            if not crm_account_id:
                continue  # Skip contacts without a company association

            first = _clean(props.get("firstname")) or ""
            last = _clean(props.get("lastname")) or ""
            full_name = f"{first} {last}".strip()
            if not full_name:
                continue

            rows.append(
                CRMContactRow(
                    crm_contact_id=crm_contact_id,
                    crm_account_id=crm_account_id,
                    full_name=full_name,
                    title=_clean(props.get("jobtitle")),
                    email=_clean(props.get("email")),
                    linkedin_url=_clean(props.get("catalyst_linkedin_url")),
                    phone=_clean(props.get("phone")),
                    status=_clean(props.get("catalyst_status")),
                )
            )
        return rows

    def push_account_fields(self, crm_account_id: str, fields: dict[str, Any]) -> bool:
        crm_fields = map_fields_for_write(fields, HUBSPOT_COMPANY_WRITE)
        if not crm_fields:
            logger.warning("No mappable fields to push for company %s", crm_account_id)
            return False
        try:
            self._request(
                "PATCH",
                f"/crm/v3/objects/companies/{crm_account_id}",
                json_body={"properties": crm_fields},
            )
            logger.info("HubSpot: updated company %s with %d fields", crm_account_id, len(crm_fields))
            return True
        except Exception:
            logger.exception("Failed to push fields to HubSpot company %s", crm_account_id)
            return False

    def push_contact_fields(self, crm_contact_id: str, fields: dict[str, Any]) -> bool:
        crm_fields = map_fields_for_write(fields, HUBSPOT_CONTACT_WRITE)
        if not crm_fields:
            logger.warning("No mappable fields to push for contact %s", crm_contact_id)
            return False
        try:
            self._request(
                "PATCH",
                f"/crm/v3/objects/contacts/{crm_contact_id}",
                json_body={"properties": crm_fields},
            )
            logger.info("HubSpot: updated contact %s with %d fields", crm_contact_id, len(crm_fields))
            return True
        except Exception:
            logger.exception("Failed to push fields to HubSpot contact %s", crm_contact_id)
            return False


# ── utilities ────────────────────────────────────────────────────────────

def _clean(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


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
