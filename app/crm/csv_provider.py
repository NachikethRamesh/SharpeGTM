"""CSV-based CRM provider — wraps existing CSV loaders as a BaseCRMProvider."""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import load_environment
from app.crm.base import BaseCRMProvider
from app.crm_sync.load_crm_csv import load_accounts_csv, load_contacts_csv
from app.crm_sync.types import CRMAccountRow, CRMContactRow

logger = logging.getLogger(__name__)


class CSVProvider(BaseCRMProvider):
    """Reads accounts/contacts from CSV files. Write operations are not supported."""

    provider_name = "csv"

    def __init__(
        self,
        accounts_file: str | None = None,
        contacts_file: str | None = None,
    ) -> None:
        load_environment()
        self._accounts_file = accounts_file or os.getenv("CRM_ACCOUNTS_CSV", "")
        self._contacts_file = contacts_file or os.getenv("CRM_CONTACTS_CSV", "")

    def test_connection(self) -> bool:
        accounts_ok = not self._accounts_file or Path(self._accounts_file).is_file()
        contacts_ok = not self._contacts_file or Path(self._contacts_file).is_file()
        return accounts_ok and contacts_ok

    def fetch_accounts(self, modified_since: datetime | None = None) -> list[CRMAccountRow]:
        if not self._accounts_file:
            logger.warning("CSVProvider: no accounts CSV file configured")
            return []
        path = Path(self._accounts_file)
        if not path.is_file():
            logger.error("CSVProvider: accounts file not found: %s", path)
            return []
        rows = load_accounts_csv(path)
        logger.info("CSVProvider: loaded %d accounts from %s", len(rows), path)
        return rows

    def fetch_contacts(self, modified_since: datetime | None = None) -> list[CRMContactRow]:
        if not self._contacts_file:
            logger.warning("CSVProvider: no contacts CSV file configured")
            return []
        path = Path(self._contacts_file)
        if not path.is_file():
            logger.error("CSVProvider: contacts file not found: %s", path)
            return []
        rows = load_contacts_csv(path)
        logger.info("CSVProvider: loaded %d contacts from %s", len(rows), path)
        return rows

    def push_account_fields(self, crm_account_id: str, fields: dict[str, Any]) -> bool:
        logger.warning("CSVProvider does not support writing account fields (id=%s)", crm_account_id)
        return False

    def push_contact_fields(self, crm_contact_id: str, fields: dict[str, Any]) -> bool:
        logger.warning("CSVProvider does not support writing contact fields (id=%s)", crm_contact_id)
        return False
