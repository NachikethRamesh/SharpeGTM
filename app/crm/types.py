"""Re-export CRM row types from the canonical location."""

from app.crm_sync.types import CRMAccountRow, CRMContactRow

__all__ = ["CRMAccountRow", "CRMContactRow"]
