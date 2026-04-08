# Step 3 - Account Enrichment

## Overview

Account Enrichment takes the unresolved candidates from Stage 2 (Identity Resolution) — people who engaged with your content but couldn't be matched to any CRM account — and enriches them with company details, work emails, contact titles, and LinkedIn profiles. The system supports **two enrichment providers**: Exa and Parallel.ai. Both produce the same normalized result schema, so all downstream processing (CRM writeback, identity re-resolution, intent scoring) works identically regardless of which provider is used.

The enriched data is written back into the CRM source-of-truth tables (accounts and contacts), increasing overall match rates when Identity Resolution is re-run.

Like all stages, results are persisted to both PostgreSQL (runtime) and SQLite (local persistent archive).

---

## Step-by-Step Flow

### 1. Identify Unresolved Candidates

After Identity Resolution runs, the pipeline queries for engagement candidates that couldn't be matched to any existing CRM account. These are surfaced via `GET /ui/unresolved-candidates`.

Each unresolved candidate includes:
- **Candidate ID** — stable deterministic ID (SHA256 of normalized company name)
- **Raw company name** — the company name as it appeared on LinkedIn
- **Strongest signal type** — the highest-quality engagement signal (e.g., comment, reaction)
- **Recent signal count** — number of recent engagement signals
- **Contributing event count** — total events from this candidate
- **Selection reason** — why this candidate was flagged for enrichment

Selection filters (configurable via query params):
- Minimum contributing events (default: 3)
- Minimum strong signals (default: 1)
- Minimum recent signals within rolling window (default: 1 in 30 days)
- Weak-match confidence threshold (default: 0.7)

**Files:** `app/orchestration/api.py` (endpoint), `app/writeback/selector.py` (`_select_unresolved_account_candidates()`), `app/identity_resolution/matcher.py` (unresolved flagging)

---

### 2. Build Research Payloads

(`app/writeback/payloads.py` — `_build_exa_payload()`, shared by both providers)

For each unresolved candidate, the writeback system constructs a payload containing:

| Field | Source |
|-------|--------|
| `payload_version` | `"v1"` |
| `entity_type` | `"unresolved_account_candidate"` |
| `candidate_id` | Deterministic candidate ID |
| `candidate_company_name_raw` | Raw company name from LinkedIn |
| `candidate_company_name_normalized` | Normalized company name |
| `unresolved_actor_names` | Top 30 actor names by frequency |
| `supporting_signal_summary` | Aggregated signal context (e.g., `{"post_comment": 5}`) |
| `strongest_signal_type` | Highest-quality signal type |
| `recent_signal_count` | Count of recent signals |
| `contributing_event_count` | Total contributing events |
| `weak_match_reason` | Why deterministic matching failed |
| `source_social_event_ids` | IDs of contributing social events |
| `research_goal` | Human-readable research objective |
| `source_system` | `"social-attribution-engine"` |
| `selection_bucket` | Selection category |
| `selection_reason` | Why this candidate was selected |

This payload is identical for both Exa and Parallel — the `build_payload()` function routes both `target_type="exa"` and `target_type="parallel"` to the same builder.

---

### 3. Select Provider and Dispatch

(`app/writeback/run_writeback.py` — `WritebackService`)

The orchestrator dispatches the payload to the appropriate enrichment provider adapter based on the `target_type` parameter:

| Provider | `target_type` | Adapter | Auth Header |
|----------|---------------|---------|-------------|
| Exa | `"exa"` | `ExaWritebackAdapter` | `Authorization: Bearer {EXA_API_KEY}` |
| Parallel | `"parallel"` | `ParallelWritebackAdapter` | `x-api-key: {PARALLEL_API_KEY}` |

Both adapters follow the same `BaseWritebackAdapter` interface and support three delivery modes:

#### Mode 1: Simulated Local (for demos and development)
- Writes outbound request JSON to `data/outbound/{provider}_requests/`
- Generates a simulated enrichment result using CSV lookup data
- Writes result JSON to `data/inbound/{provider}_results/`
- CSV source: configurable via `EXA_ENRICHMENT_CSV_PATH` or `PARALLEL_ENRICHMENT_CSV_PATH` (Parallel defaults to the same CSV as Exa)

#### Mode 2: Production API
- **Exa**: POSTs the payload as JSON to `WRITEBACK_EXA_URL` with Bearer token auth
- **Parallel**: POSTs a structured task to `WRITEBACK_PARALLEL_URL` (default: `https://api.parallel.ai/v1/tasks/runs`) with a JSON Schema `output_schema` that tells Parallel exactly what fields to return. Supports async polling for long-running tasks (5s–30min). Processor tier configurable via `PARALLEL_PROCESSOR_TIER` (default: `"core"`)

#### Mode 3: Stub (no endpoint configured)
- Records a deterministic stub success without making external calls

File naming convention: `run_{writeback_run_id}_candidate_{candidate_id}_{timestamp}.json`

**Files:** `app/writeback/adapters/exa.py`, `app/writeback/adapters/parallel.py`, `app/writeback/adapters/base.py`

---

### 4. Provider Research and Enrichment

The selected provider performs company research on the unresolved candidate and returns a **normalized result** in a schema shared by both providers:

| Field | Description |
|-------|-------------|
| `target_type` | `"exa"` or `"parallel"` — identifies which provider produced the result |
| `entity_type` | `"unresolved_account_candidate"` |
| `entity_id` | Candidate ID |
| `enrichment_type` | `"account_resolution_research"` |
| `likely_company_name` | Best-guess official company name |
| `likely_domain` | Company website domain |
| `industry` | Industry classification (e.g., "B2B Technology") |
| `company_description` | Brief description of the company |
| `recent_initiatives` | List of recent company activities (e.g., "Hiring in growth and revops roles") |
| `hiring_or_growth_signals` | Growth indicators |
| `confidence_notes` | Notes on match quality and confidence |
| `crm_enrichment.company_name` | Confirmed company name for CRM |
| `crm_enrichment.domain` | Confirmed domain for CRM |
| `crm_enrichment.contact_full_name` | Primary contact full name |
| `crm_enrichment.contact_title` | Primary contact job title |
| `crm_enrichment.contact_email` | Primary contact work email |
| `crm_enrichment.contact_linkedin_url` | Primary contact LinkedIn profile |
| `crm_enrichment.additional_contacts` | Array of additional contacts (same fields) |

For Parallel's real API mode, the adapter constructs a natural language research prompt from the payload and sends it with a JSON Schema `output_schema`, then maps the structured response back into this normalized format.

---

### 5. Ingest Results

(`app/writeback/ingest_enrichment.py` — `EnrichmentIngestionService`)

Enrichment results (JSON) are loaded into the `enrichment_results` table in PostgreSQL. Deduplication is performed via SHA256 hash of canonical fields (target_type, entity_type, entity_id, enrichment_type, source_run_id).

Each result row contains:

| Column | Description |
|--------|-------------|
| `target_type` | `"exa"` or `"parallel"` |
| `entity_type` | `"unresolved_account_candidate"` |
| `entity_id` | Links back to the unresolved candidate |
| `enrichment_type` | `"account_resolution_research"` |
| `normalized_data_json` | Full enrichment payload (JSON) |
| `source_run_id` | Writeback run that produced this result |
| `received_at` | Timestamp of ingestion |

Results from both providers coexist in the same table. The `GET /ui/enrichment-results` endpoint (aliased as `GET /ui/exa-unresolved-results` for backward compatibility) queries results from both providers by default, or can be filtered to a specific provider via the `target_type` query parameter.

---

### 6. CRM Enrichment Writeback

(`app/writeback/exa_crm_enrichment.py` — `ExaCRMEnrichmentService.apply()`)

The normalized enrichment results are applied to CRM source-of-truth tables. The service accepts results from both `target_type="exa"` and `target_type="parallel"`.

#### Account Resolution

1. Look up existing account by company name (case-insensitive)
2. **If found**: Update domain if the enriched domain differs
3. **If not found**: Create a new account with:
   - `company_name` from enrichment
   - `domain` from enrichment
   - `target_tier` = `"tier_3"` (new, unverified)
   - `crm_account_id` = `"{provider}:{slug}:{hash}"` (synthetic ID, e.g., `exa:acme-solutions:a1b2c3` or `parallel:acme-solutions:a1b2c3`)

#### Contact Deduplication and Upsert

For each contact (primary + additional contacts):

1. **Match by LinkedIn URL** (case-insensitive) — if found, update existing
2. **Match by email** (case-insensitive) — if found, update existing
3. **Match by name + account** — if found, update existing
4. **No match** — insert new contact with:
   - `crm_contact_id` = `"{provider}:{slug}:{hash}"` (synthetic ID)
   - All enriched fields (name, email, LinkedIn, title)

Updates use `COALESCE` to preserve existing non-null values while filling in blanks.

---

### 7. Re-run Identity Resolution

After CRM enrichment creates new accounts and contacts, Identity Resolution is automatically re-run with `rebuild=true`. This allows previously unresolved candidates to match against the newly enriched CRM records.

**Files:** `app/orchestration/api.py` (post-action block in `/writeback/run` endpoint)

---

### 8. Save to SQLite (Local Persistent DB)

(`app/local_db.py`)

After enrichment completes, the frontend calls `POST /local/save-stage` with stage `"exa"` or `"parallel"` to persist enrichment results to SQLite:

| Table | Key | Data Saved |
|-------|-----|------------|
| `stg_exa` | `(run_id, candidate_id)` UNIQUE | candidate_id, company_name, domain, industry, contact_name, contact_title, contact_email |

**Re-run behavior:** When the same URL is processed again:
- Existing enrichment records update via `ON CONFLICT DO UPDATE`
- New candidates get new rows inserted
- No records are deleted

---

### 9. Return Results

The writeback run returns summary metrics including post-action results:

```json
{
  "writeback_run_id": "88ae3430-4eac-4848-8289-9050bdfb42bd",
  "target_type": "parallel",
  "status": "success",
  "result_metrics_json": {
    "selected_count": 10,
    "sent_count": 10,
    "success_count": 10,
    "failed_count": 0,
    "skipped_count": 0
  },
  "post_actions": {
    "enrichment_provider": "parallel",
    "inbound_files_detected": 10,
    "enrichment_ingest_summary": {
      "results_received": 10,
      "inserted": 10,
      "skipped_duplicates": 0
    },
    "crm_enrichment_apply_summary": {
      "accounts_created": 3,
      "accounts_updated": 1,
      "contacts_created": 7,
      "contacts_updated": 2
    },
    "identity_resolution_rerun_summary": { "..." }
  }
}
```

---

## Conditional Execution

Account Enrichment only runs when there are unresolved candidates from Stage 2. If all engagers were successfully matched to CRM accounts, this stage is **skipped** and the pipeline proceeds directly to Intent Scoring.

```
if unresolved_candidates.count > 0:
    run Account Enrichment (via selected provider)
else:
    skip to Stage 4
```

---

## Provider Comparison

| Feature | Exa | Parallel.ai |
|---------|-----|-------------|
| Auth method | Bearer token (`EXA_API_KEY`) | `x-api-key` header (`PARALLEL_API_KEY`) |
| API style | Direct HTTP POST | Task API with structured `output_schema` |
| Latency | Synchronous | 5s–30min (async with polling) |
| Processor tiers | N/A | base, core, advanced, ultra (configurable via `PARALLEL_PROCESSOR_TIER`) |
| Simulated mode | CSV lookup → JSON files | Same CSV lookup approach, separate output directories |
| Result schema | Normalized `normalized_data_json` | Identical schema |
| CRM ID prefix | `exa:{slug}:{hash}` | `parallel:{slug}:{hash}` |

---

## Configuration

| Variable | Purpose | Default |
|----------|---------|---------|
| `WRITEBACK_EXA_URL` | Exa API endpoint | _(none)_ |
| `EXA_API_KEY` | Exa Bearer token | _(none)_ |
| `EXA_ENRICHMENT_CSV_PATH` | CSV for Exa simulated mode | `data/exa_unresolved_enrichment.csv` |
| `WRITEBACK_PARALLEL_URL` | Parallel Task API endpoint | `https://api.parallel.ai/v1/tasks/runs` |
| `PARALLEL_API_KEY` | Parallel API key | _(none)_ |
| `PARALLEL_PROCESSOR_TIER` | Parallel processor tier | `core` |
| `PARALLEL_ENRICHMENT_CSV_PATH` | CSV for Parallel simulated mode | Falls back to `EXA_ENRICHMENT_CSV_PATH` |

---

## Example End-to-End

**Scenario:** LinkedIn commenter "Jane Doe @ Acme Solutions" couldn't be matched to any CRM account. Using Parallel as the enrichment provider.

```
1. Unresolved candidate flagged:
   - candidate_id=1013, raw_company="Acme Solutions"
   - strongest_signal=post_comment, recent_signals=3

2. Payload built (shared format for both providers):
   - entity_type="unresolved_account_candidate"
   - candidate_company_name_normalized="acme solutions"
   - unresolved_actor_names=["jane doe"]

3. Dispatched to Parallel adapter (simulated local mode):
   - Request written to data/outbound/parallel_requests/run_88ae..._candidate_1013_...json
   - Result written to data/inbound/parallel_results/run_88ae..._candidate_1013_..._result.json

4. Parallel returns enrichment (same schema as Exa):
   - target_type="parallel"
   - likely_company_name="Acme Solutions Inc."
   - likely_domain="acmesolutions.com"
   - industry="B2B Technology"
   - contact: Jane Doe, VP Marketing, jane@acmesolutions.com

5. Ingested into enrichment_results table (deduplicated by SHA256 hash)

6. CRM writeback:
   - New account created: "Acme Solutions Inc." (tier_3, crm_account_id="parallel:acme-solutions:a1b2c3")
   - New contact created: Jane Doe linked to account

7. Identity Resolution re-run (rebuild=true):
   - "Jane Doe @ Acme Solutions" now matches via normalized company name
   - Match type: "normalized_account_name", confidence: 0.75

8. Saved to SQLite for Attribution Records page
```

---

## Downstream Impact

After Account Enrichment creates new accounts and contacts:
- **Identity Resolution** is automatically re-run to match previously unresolved candidates against the newly enriched CRM records
- **Intent Scoring** (Stage 4) benefits from higher match rates, producing more comprehensive account-level intent scores. The scorer reads enrichment results from both providers (`target_type IN ('exa', 'parallel')`)
- **Opportunity Attribution** (Stage 5) can attribute engagement from previously unknown companies

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/ui/unresolved-candidates` | List unresolved candidates eligible for enrichment |
| `POST` | `/writeback/run` | Trigger enrichment (`target_type=exa` or `parallel`) |
| `GET` | `/ui/enrichment-results` | Fetch enrichment results (both providers) |
| `GET` | `/ui/exa-unresolved-results` | Backward-compatible alias for above |
| `POST` | `/writeback/enrichment-results` | Ingest normalized results from external source |
| `GET` | `/ui/connection-status` | Shows config status for both Exa and Parallel |

---

## File Structure

```
app/writeback/
  adapters/
    base.py                   # Base adapter with shared HTTP logic
    exa.py                    # Exa writeback adapter (production, simulated, stub modes)
    parallel.py               # Parallel writeback adapter (Task API, simulated, stub modes)
    crm.py                    # CRM writeback adapter
    clay.py                   # Clay writeback adapter
    webhook_generic.py        # Generic webhook adapter
  exa_crm_enrichment.py      # CRM enrichment service (account/contact upsert, both providers)
  ingest_enrichment.py        # Enrichment result ingestion and deduplication
  run_writeback.py            # Writeback orchestrator (adapter registry and dispatch)
  selector.py                 # Candidate selection logic
  payloads.py                 # Target-specific payload builders (shared for exa/parallel)
  types.py                    # TargetType, DeliveryResult, WritebackRunRecord, etc.

app/orchestration/
  api.py                      # API endpoints (writeback/run, enrichment-results, connection-status)

app/integrations_config.py    # Provider endpoint URLs, auth headers, env var config

data/
  inbound/exa_results/        # Exa enrichment result JSON files
  inbound/parallel_results/   # Parallel enrichment result JSON files
  outbound/exa_requests/      # Exa outbound request JSON files
  outbound/parallel_requests/ # Parallel outbound request JSON files

app/
  local_db.py                 # SQLite persistence (save enrichment stage)
  db.py                       # PostgreSQL connection pool
```
