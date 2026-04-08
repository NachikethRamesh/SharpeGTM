from __future__ import annotations

from app.crm.base import BaseCRMProvider

__all__ = ["BaseCRMProvider", "get_crm_provider"]


def get_crm_provider(provider_name: str | None = None) -> BaseCRMProvider:
    """Factory that returns the configured CRM provider instance."""
    import os

    from app.config import load_environment

    load_environment()

    name = (provider_name or os.getenv("CRM_PROVIDER", "csv")).strip().lower()

    if name == "salesforce":
        from app.crm.salesforce import SalesforceProvider

        return SalesforceProvider()
    if name == "hubspot":
        from app.crm.hubspot import HubSpotProvider

        return HubSpotProvider()
    if name == "csv":
        from app.crm.csv_provider import CSVProvider

        return CSVProvider()

    raise ValueError(f"Unknown CRM provider: {name!r}. Must be one of: salesforce, hubspot, csv")
