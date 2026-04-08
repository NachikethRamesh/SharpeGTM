"""Configurable field mappings between internal names and CRM-specific field names.

Salesforce custom fields use the ``__c`` suffix.
HubSpot custom properties use ``catalyst_`` prefix with snake_case.
"""

from __future__ import annotations

from typing import Any

# ── Internal → Salesforce ──────────────────────────────────────────────

SALESFORCE_ACCOUNT_READ: dict[str, str] = {
    "Id": "crm_account_id",
    "Name": "company_name",
    "Website": "domain",
    "Industry": "industry",
    "NumberOfEmployees": "employee_band",
    "OwnerId": "owner_name",
    "StageName": "lifecycle_stage",
    "Catalyst_Target_Tier__c": "target_tier",
    "Status__c": "status",
    "LastActivityDate": "last_activity_date",
}

SALESFORCE_CONTACT_READ: dict[str, str] = {
    "Id": "crm_contact_id",
    "AccountId": "crm_account_id",
    "Name": "full_name",
    "Title": "title",
    "Email": "email",
    "Catalyst_LinkedIn_URL__c": "linkedin_url",
    "Phone": "phone",
    "Status__c": "status",
}

SALESFORCE_ACCOUNT_WRITE: dict[str, str] = {
    "intent_score": "Catalyst_Intent_Score__c",
    "intent_confidence": "Catalyst_Intent_Confidence__c",
    "influence_band": "Catalyst_Influence_Band__c",
    "influence_score": "Catalyst_Influence_Score__c",
    "recommended_action": "Catalyst_Recommended_Action__c",
    "score_window": "Catalyst_Score_Window__c",
    "last_scored_at": "Catalyst_Last_Scored_At__c",
}

SALESFORCE_CONTACT_WRITE: dict[str, str] = {
    "intent_score": "Catalyst_Intent_Score__c",
    "influence_band": "Catalyst_Influence_Band__c",
    "recommended_action": "Catalyst_Recommended_Action__c",
}

# ── Internal → HubSpot ─────────────────────────────────────────────────

HUBSPOT_COMPANY_READ: dict[str, str] = {
    "hs_object_id": "crm_account_id",
    "name": "company_name",
    "domain": "domain",
    "industry": "industry",
    "numberofemployees": "employee_band",
    "hubspot_owner_id": "owner_name",
    "lifecyclestage": "lifecycle_stage",
    "catalyst_target_tier": "target_tier",
    "catalyst_status": "status",
    "notes_last_updated": "last_activity_date",
}

HUBSPOT_CONTACT_READ: dict[str, str] = {
    "hs_object_id": "crm_contact_id",
    # crm_account_id comes from association, not a direct property
    "firstname": "_first_name",
    "lastname": "_last_name",
    "jobtitle": "title",
    "email": "email",
    "catalyst_linkedin_url": "linkedin_url",
    "phone": "phone",
    "catalyst_status": "status",
}

HUBSPOT_COMPANY_WRITE: dict[str, str] = {
    "intent_score": "catalyst_intent_score",
    "intent_confidence": "catalyst_intent_confidence",
    "influence_band": "catalyst_influence_band",
    "influence_score": "catalyst_influence_score",
    "recommended_action": "catalyst_recommended_action",
    "score_window": "catalyst_score_window",
    "last_scored_at": "catalyst_last_scored_at",
}

HUBSPOT_CONTACT_WRITE: dict[str, str] = {
    "intent_score": "catalyst_intent_score",
    "influence_band": "catalyst_influence_band",
    "recommended_action": "catalyst_recommended_action",
}


def map_fields_for_write(
    internal_fields: dict[str, Any],
    mapping: dict[str, str],
) -> dict[str, Any]:
    """Convert internal field names to CRM-specific names using the given mapping."""
    result: dict[str, Any] = {}
    for internal_key, value in internal_fields.items():
        crm_key = mapping.get(internal_key)
        if crm_key is not None:
            result[crm_key] = value
    return result


def map_record_for_read(
    crm_record: dict[str, Any],
    mapping: dict[str, str],
) -> dict[str, str | None]:
    """Convert a CRM record to internal field names using the given mapping."""
    result: dict[str, str | None] = {}
    for crm_key, internal_key in mapping.items():
        raw = crm_record.get(crm_key)
        result[internal_key] = str(raw).strip() if raw is not None else None
    return result
