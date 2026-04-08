from __future__ import annotations

import logging
from typing import Any

from app.writeback.adapters.base import BaseWritebackAdapter
from app.writeback.types import DeliveryResult

logger = logging.getLogger(__name__)


class CRMWritebackAdapter(BaseWritebackAdapter):
    target_type = "crm"

    def deliver(
        self,
        payload: dict[str, Any],
        endpoint_url: str | None,
        timeout_seconds: int = 15,
        **kwargs: Any,
    ) -> DeliveryResult:
        auth_headers = kwargs.get("auth_headers")

        # If a CRM provider is available, push fields directly via the provider API
        try:
            from app.crm import get_crm_provider

            provider = get_crm_provider()
            # Only use the provider for Salesforce/HubSpot (not CSV)
            if provider.provider_name in ("salesforce", "hubspot"):
                return self._deliver_via_provider(provider, payload)
        except Exception:
            logger.debug("CRM provider not available; falling back to HTTP delivery")

        # Fall back to HTTP POST if endpoint_url is configured
        if not endpoint_url:
            return DeliveryResult(
                status="skipped",
                response_json={
                    "target_type": self.target_type,
                    "message": "No CRM provider or endpoint configured",
                },
            )

        return self._post_json_with_headers(
            endpoint_url=endpoint_url,
            payload=payload,
            timeout_seconds=timeout_seconds,
            headers=auth_headers if isinstance(auth_headers, dict) else None,
        )

    def _deliver_via_provider(
        self,
        provider: Any,
        payload: dict[str, Any],
    ) -> DeliveryResult:
        """Push intent/influence fields to the CRM via the provider's API."""
        entity_type = payload.get("entity_type", "account")
        fields = self._extract_writeback_fields(payload)

        if entity_type == "account":
            crm_account_id = self._resolve_crm_account_id(payload)
            if not crm_account_id:
                return DeliveryResult(
                    status="skipped",
                    response_json={"reason": "No crm_account_id found in payload"},
                )
            success = provider.push_account_fields(crm_account_id, fields)
        else:
            crm_contact_id = payload.get("crm_contact_id")
            if not crm_contact_id:
                return DeliveryResult(
                    status="skipped",
                    response_json={"reason": "No crm_contact_id found in payload"},
                )
            success = provider.push_contact_fields(crm_contact_id, fields)

        if success:
            return DeliveryResult(
                status="success",
                response_json={
                    "delivery_mode": "crm_provider",
                    "provider": provider.provider_name,
                    "entity_type": entity_type,
                    "fields_pushed": list(fields.keys()),
                },
            )

        return DeliveryResult(
            status="failed",
            response_json={
                "delivery_mode": "crm_provider",
                "provider": provider.provider_name,
                "entity_type": entity_type,
            },
            error_message=f"Provider {provider.provider_name} push failed",
        )

    def _resolve_crm_account_id(self, payload: dict[str, Any]) -> str | None:
        """Try to find the CRM account ID from the payload or the database."""
        crm_id = payload.get("crm_account_id")
        if crm_id:
            return str(crm_id)

        account_id = payload.get("account_id")
        if account_id:
            try:
                from app.db import get_connection

                with get_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT crm_account_id FROM accounts WHERE id = %s",
                            (account_id,),
                        )
                        row = cur.fetchone()
                        if row and row[0]:
                            return str(row[0])
            except Exception:
                logger.debug("Could not resolve crm_account_id from account_id=%s", account_id)

        return None

    def _extract_writeback_fields(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Extract the fields we want to push to the CRM from the writeback payload."""
        field_keys = [
            "intent_score",
            "intent_confidence",
            "influence_band",
            "influence_score",
            "recommended_action",
            "score_window",
        ]
        fields: dict[str, Any] = {}
        for key in field_keys:
            # Check both direct keys and latest_* prefixed keys
            value = payload.get(key) or payload.get(f"latest_{key}")
            if value is not None:
                fields[key] = value
        return fields
