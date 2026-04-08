from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from app.crm_sync.types import CRMAccountRow, CRMContactRow


class BaseCRMProvider(ABC):
    """Abstract base class for CRM providers (Salesforce, HubSpot, CSV)."""

    provider_name: str = "base"

    @abstractmethod
    def test_connection(self) -> bool:
        """Return True if the CRM is reachable and credentials are valid."""

    @abstractmethod
    def fetch_accounts(self, modified_since: datetime | None = None) -> list[CRMAccountRow]:
        """Pull accounts from the CRM, optionally filtered by last-modified date."""

    @abstractmethod
    def fetch_contacts(self, modified_since: datetime | None = None) -> list[CRMContactRow]:
        """Pull contacts from the CRM, optionally filtered by last-modified date."""

    @abstractmethod
    def push_account_fields(self, crm_account_id: str, fields: dict[str, Any]) -> bool:
        """Update custom fields on a CRM account record. Return True on success."""

    @abstractmethod
    def push_contact_fields(self, crm_contact_id: str, fields: dict[str, Any]) -> bool:
        """Update custom fields on a CRM contact record. Return True on success."""
