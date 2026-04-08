# Step 2 - Identity Resolution

## Overview

Identity Resolution takes the social engagement events ingested in Stage 1 and matches each LinkedIn engager to CRM accounts and contacts. It uses a hierarchical matching algorithm with multiple strategies (LinkedIn URL, company name, domain, token overlap) and assigns confidence scores to each match. Engagers that cannot be matched are flagged as "unresolved candidates" for Account Enrichment in Stage 3.

Like all stages, results are persisted to both PostgreSQL (runtime) and SQLite (local persistent archive).

---

## Step-by-Step Flow

### 1. API Call

Frontend sends `POST /jobs/identity-resolution` with an optional payload.

**Request Payload (`StageRequest`):**
- `rebuild` (bool, default false) - If true, clears all existing matches and rebuilds from scratch
- `crm_sync_enabled` (bool, default true) - Whether to sync CRM data before matching
- `crm_provider` (string, optional) - CRM provider name (salesforce, hubspot, etc.)
- `crm_accounts_file` (string, optional) - Path to CSV fallback for accounts
- `crm_contacts_file` (string, optional) - Path to CSV fallback for contacts

**Files:** `app/orchestration/api.py`, `app/orchestration/job_runner.py`

---

### 2. CRM Data Sync

(`app/crm_sync/load_crm_csv.py`)

Before matching begins, CRM reference data is loaded into PostgreSQL:

**Sources (in priority order):**
1. CRM Provider API (Salesforce/HubSpot) via `CRMSyncService().run_from_provider()`
2. CSV Fallback (`data/crm_accounts_sample.csv`, `data/crm_contacts_sample.csv`)

**Data loaded:**
- **Accounts**: crm_account_id, company_name, domain, industry, target_tier, status
- **Contacts**: crm_contact_id, full_name, email, linkedin_url, title, phone, account_id

**PostgreSQL tables written:** `accounts`, `contacts`, `crm_sync_state`

---

### 3. Load Unmatched Social Events

(`app/identity_resolution/matcher.py` - `_load_target_events()`)

Queries PostgreSQL for all social events that don't yet have a match:

```sql
SELECT se.id, se.actor_name, se.actor_linkedin_url, se.actor_company_raw, se.metadata_json
FROM social_events se
LEFT JOIN social_event_matches sem ON sem.social_event_id = se.id
WHERE sem.social_event_id IS NULL
ORDER BY se.id
```

If `rebuild=true`, all existing matches are truncated first, so every event is reprocessed.

---

### 4. Load CRM Reference Data and Build Indexes

(`app/identity_resolution/matcher.py` - `_load_reference_data()`)

Loads all contacts joined with their accounts and builds **5 in-memory lookup indexes**:

| Index | Key | Purpose |
|-------|-----|---------|
| `contacts_by_linkedin` | Normalized LinkedIn URL | Direct LinkedIn URL matching |
| `contacts_by_name_and_account` | (normalized_name, account_id) | Name + account matching |
| `accounts_by_exact_lower` | Lowercased company name | Exact company name matching |
| `accounts_by_normalized` | Normalized company name | Fuzzy company name matching |
| `accounts_by_domain` | Normalized domain | Domain-based matching |

---

### 5. Normalization

(`app/identity_resolution/normalization.py`)

Before matching, all inputs are normalized for consistent comparison:

| Function | Logic | Example |
|----------|-------|---------|
| `normalize_person_name()` | Lowercase, strip non-alphanumeric, normalize whitespace | "John Q. Smith" -> "john q smith" |
| `normalize_company_name()` | Lowercase, replace & with "and", remove suffixes (inc, llc, ltd, corp, etc.) | "Apple Inc." -> "apple" |
| `normalize_linkedin_url()` | Ensure https://, normalize domain (m.linkedin.com -> www.linkedin.com), clean path | "linkedin.com/in/john" -> "https://www.linkedin.com/in/john" |
| `normalize_domain()` | Strip protocol, remove www., extract domain | "https://www.google.com/path" -> "google.com" |

---

### 6. Matching Algorithm - Hierarchical Decision Tree

(`app/identity_resolution/matcher.py` - `_resolve_event()`)

Each social event is run through a cascading match strategy. The first successful match wins:

```
START with social_event
|
+-- Step A: Is this an aggregated import?
|   +-- YES -> Skip or account-only match -> "skipped_aggregate_import"
|
+-- Step B: Try LinkedIn URL exact match
|   +-- 1 match found -> "exact_contact_linkedin_url" (confidence: 0.95)
|   +-- >1 matches -> "unresolved" (ambiguous)
|
+-- Step C: Try account company matching (4 sub-strategies below)
|   +-- Match found -> proceed to Step D
|   +-- No match -> "unresolved"
|
+-- Step D: Try contact name + account match
|   +-- 1 match found -> "exact_contact_name_and_account" (confidence: 0.85)
|   +-- >1 matches -> "unresolved" (ambiguous)
|   +-- 0 matches -> "unresolved" (account matched, no contact)
```

#### Account Matching Sub-Strategies (Step C)

Tried in order, first match wins:

| # | Strategy | Index Used | Confidence | Example |
|---|----------|------------|------------|---------|
| 1 | Exact company name | `accounts_by_exact_lower` | 0.80 | "Apple Inc" matches "apple inc" |
| 2 | Normalized company name | `accounts_by_normalized` | 0.75 | "Apple Inc." -> "apple" matches "apple" |
| 3 | Domain matching | `accounts_by_domain` | 0.60 | "apple.com" matches account with domain "apple.com" |
| 4 | Token overlap | All normalized accounts | 0.60 | "Micro soft" -> "microsoft" substring match |

If any strategy finds multiple accounts, the match is marked ambiguous and falls through to "unresolved".

---

### 7. Confidence Scoring

Each match type has a fixed confidence score:

| Match Type | Confidence | Description |
|------------|------------|-------------|
| `exact_contact_linkedin_url` | **0.95** | LinkedIn URL directly matched a CRM contact |
| `exact_contact_name_and_account` | **0.85** | Name matched within a matched account |
| `exact_account_name` | **0.80** | Company name exact match (account only) |
| `normalized_account_name` | **0.75** | Normalized company name match (account only) |
| `inferred_from_actor_company` | **0.60** | Token overlap match |
| `inferred_from_website_domain` | **0.60** | Domain-based match |
| `unresolved` | **0.00** | No deterministic match found |
| `skipped_aggregate_import` | **0.00** | Aggregated import, skipped |

---

### 8. What "Unresolved" Means

An event is marked "unresolved" when no single deterministic match can be made. This happens in 5 scenarios:

| Scenario | What Happened |
|----------|---------------|
| Ambiguous LinkedIn URL | Multiple CRM contacts share the same LinkedIn URL |
| Ambiguous account | Multiple CRM accounts match the company name after normalization |
| Account found, no contact | Account matched but actor name doesn't match any contact in that account |
| No match at all | None of the 4 account strategies found any match |
| Ambiguous contact names | Multiple contacts in the matched account share the same normalized name |

Unresolved candidates are flagged with their `candidate_account_ids` and `candidate_contact_ids` in the `matched_on_fields_json` column, making them available for Account Enrichment in Stage 3.

---

### 9. Write to PostgreSQL (Runtime DB)

(`app/identity_resolution/matcher.py` - `_upsert_results()`)

Writes one row per social event to `social_event_matches`:

```sql
INSERT INTO social_event_matches (
    social_event_id, matched_contact_id, matched_account_id,
    match_type, match_confidence, match_reason, matched_on_fields_json
) VALUES (...)
ON CONFLICT (social_event_id) DO UPDATE SET ...
```

**Tables read:** `social_events`, `contacts`, `accounts`
**Tables written:** `social_event_matches`

---

### 10. Save to SQLite (Local Persistent DB)

(`app/local_db.py` - `save_identity_records()`)

After PostgreSQL writes complete, the frontend calls `POST /local/save-stage` to persist matched rows to SQLite:

| Table | Key | Data Saved |
|-------|-----|------------|
| `stg_identity` | `(run_id, social_event_id)` UNIQUE | account_name, contact_name, engagement_type, match_type, match_confidence, event_timestamp |

**Re-run behavior:** When the same URL is processed again:
- Existing matched events update via `ON CONFLICT(run_id, social_event_id) DO UPDATE`
- New engagement events (new people engaging) are inserted as new rows
- Previously matched events that now resolve differently get updated
- No records are deleted

---

### 11. Return Results

Returns summary metrics to the frontend:

```json
{
  "events_processed": 1247,
  "contact_matches": 892,
  "account_only_matches": 245,
  "unresolved": 110,
  "skipped_aggregate_imports": 0,
  "crm_sync": {
    "provider": "salesforce",
    "accounts_created": 5,
    "accounts_updated": 12,
    "contacts_created": 18,
    "contacts_updated": 45
  }
}
```

---

## Example End-to-End

**Scenario:** LinkedIn comment from "John Smith @ Apple Inc."

```
1. Load event: actor_name="John Smith", actor_company_raw="Apple Inc", actor_linkedin_url=null

2. Step A: Aggregated? No

3. Step B: LinkedIn URL match? No (URL is null)

4. Step C: Account matching
   - Exact: "apple inc" found in accounts_by_exact_lower -> account_id=42
   - Match type: "exact_account_name", confidence: 0.80

5. Step D: Contact name matching within account 42
   - Normalized: "john smith"
   - Lookup: ("john smith", 42) in contacts_by_name_and_account
   - Found: contact_id=789 (unique match)
   - Match type upgraded to: "exact_contact_name_and_account", confidence: 0.85

6. Result: matched_account_id=42, matched_contact_id=789, confidence=0.85
```

---

## Downstream Consumption

Stage 4 (Intent Scoring) reads from `social_event_matches` to build account-level intent scores. It filters to only resolved matches:

```sql
SELECT matched_account_id, match_confidence, event_type, event_timestamp
FROM social_event_matches sem
JOIN social_events se ON se.id = sem.social_event_id
WHERE matched_account_id IS NOT NULL
  AND match_type NOT IN ('unresolved', 'skipped_aggregate_import')
```

Only resolved matches contribute to intent scores. Unresolved candidates are routed to Stage 3 (Account Enrichment) for enrichment instead.

---

## File Structure

```
app/identity_resolution/
  matcher.py              # Core matching algorithm and service
  normalization.py        # Text normalization (names, companies, URLs, domains)
  types.py                # Data classes (SocialEventRecord, MatchResult)
  run_matching.py         # CLI entry point

app/crm_sync/
  load_crm_csv.py         # CRM data loading and sync to PostgreSQL
  types.py                # CRM data classes (CRMAccountRow, CRMContactRow)

app/crm/
  (provider implementations) # Salesforce, HubSpot, CSV providers

app/
  local_db.py             # SQLite persistence (save_identity_records)
  db.py                   # PostgreSQL connection pool
```
