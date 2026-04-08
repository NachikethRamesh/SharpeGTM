# Step 1 - Ingestion

## Overview

The ingestion stage takes a LinkedIn organization post URL, fetches all engagement data via the LinkedIn API, normalizes it into domain objects, and persists it across two databases:

- **PostgreSQL** (runtime DB) — The live operational database used by all pipeline stages during processing. Stores the full relational model of posts, events, actors, and comments.
- **SQLite** (local persistent DB) — A lightweight local archive that persists attribution records across sessions. Stores summary snapshots of each run's results for the Attribution Records page.

This creates the foundational social engagement dataset that all downstream pipeline stages (Identity Resolution, Account Enrichment, Intent Scoring, Attribution) build upon.

---

## Step-by-Step Flow

### 1. API Call

Frontend sends `POST /jobs/linkedin-ingestion/org-url` with the post URL. The `JobRunner` creates a tracking record in `pipeline_runs` and dispatches to the ingestion handler.

**Request Payload:**
- `post_url` (string) - LinkedIn post URL to ingest
- `resolved_id_override` (string, optional) - Manual override for post identifier
- `run_pipeline` (bool) - Whether to run downstream stages automatically
- `rebuild_downstream` (bool) - Whether to rebuild downstream results
- `window_days` (int, default 30) - Attribution window in days

**Files:** `app/orchestration/api.py`, `app/orchestration/job_runner.py`

---

### 2. Resolve Post Identifier

(`app/linkedin_ingestion/org_post_resolver.py`)

- Normalizes the LinkedIn URL
- Validates the path pattern (`/posts/...` or `/feed/update/...`)
- Extracts the post identifier (URN like `urn:li:activity:XXXXX` or slug)
- Returns a `ResolvedOrgPost` with original_url, normalized_url, resolved_identifier, and resolution_mode

---

### 3. Fetch Data from LinkedIn API

(`app/linkedin_ingestion/org_api_adapter.py`)

Makes **4 API calls** to LinkedIn:

| # | Endpoint | Data Returned |
|---|----------|---------------|
| 1 | `/rest/posts/{urn}` (Post metadata) | Author name, organization, text, CTA URL, created date |
| 2 | `/v2/organizationalEntityShareStatistics` (Social metrics) | Impressions, clicks, reactions, comments, shares, reach |
| 3 | `/v2/socialActions/{urn}/comments` (Comments, paginated) | Comment text, actor info, timestamps |
| 4 | `/v2/socialActions/{urn}/likes` (Reactions, paginated) | Reactor info, timestamps |

Returns an `OrgPostFetchBundle` containing post_payload, metrics_payload, comments_payload, reactions_payload, and adapter_mode.

---

### 4. Normalize into Domain Objects

(`app/linkedin_ingestion/url_ingestion.py` - `_normalize_bundle()`)

Converts raw LinkedIn API data into normalized domain objects:

- **1 NormalizedPost**: Author, topic, CTA URL, dates, raw payload stored as JSON
- **N NormalizedSocialEvent objects**:
  - **Aggregated metrics**: Impression/like/comment/repost/click counts (if detailed data unavailable, stored with `aggregated_import=true`)
  - **Individual comments**: One event per comment, each run through **Gemini LLM** for sentiment/intent analysis. Stores sentiment, intent, confidence, and summary.
  - **Individual reactions**: One event per reaction with actor details (LinkedIn URL, URN, company)
- Each event is tagged with an actor resolution status (`actor_resolved` vs `aggregate_only`)

Returns an `AdapterBatch` with posts, events, row_count, skipped_rows, and warnings.

---

### 5. Write to PostgreSQL (Runtime DB)

(`app/linkedin_ingestion/base.py` - `ingest_batch()`)

Writes to **8 database tables** across 4 phases:

| Phase | Table | Description |
|-------|-------|-------------|
| 1 | `posts` | Upsert the post record (deduplicated by normalized URL) |
| 2 | `social_events` | Insert engagement events (deduplicated by SHA256 composite hash) |
| 3a | `social_posts` | Platform-enriched post record with LinkedIn-specific metadata |
| 3b | `social_engagement_actors` | Unique commenters and reactors with profile details |
| 3c | `social_comments` | Comment threads with parent-child hierarchy and depth tracking |
| 3d | `social_post_metrics_snapshots` | Quantitative metrics snapshot at time of ingestion |
| 3e | `social_engagement_events` | Links actors to posts and comments with resolution status |
| 4 | `imports_log` | Audit trail of the ingestion session (source, counts, notes) |

Additionally, the `pipeline_runs` table is updated with final job status and duration.

---

### 6. Save to SQLite (Local Persistent DB)

(`app/local_db.py` - `save_ingestion()`)

After PostgreSQL writes complete, the frontend calls `POST /local/save-stage` to persist a summary snapshot to the local SQLite database:

| Table | Key | Data Saved |
|-------|-----|------------|
| `runs` | `post_url` (UNIQUE) | Post URL, author, topic, status, timestamps |
| `stg_ingestion` | `run_id` (UNIQUE) | Aggregate engagement counts (impressions, likes, comments, reposts, link clicks), source, import mode |

**Re-run behavior:** When the same URL is ingested again (e.g., the next day):
- The `runs` row is updated (`last_run_at`, `updated_at` change; `created_at` preserved)
- The `stg_ingestion` row is updated with the latest aggregate counts via `ON CONFLICT(run_id) DO UPDATE`
- Engagement counts naturally reflect growth (e.g., likes 10 → 15, impressions 500 → 800)

---

### 7. Return Results

Returns metrics to the frontend via the `JobRunner`:

```json
{
  "source_name": "linkedin_org_api",
  "import_mode": "url_ingestion",
  "original_url": "...",
  "normalized_url": "...",
  "resolved_org_post_identifier": "...",
  "resolution_mode": "real",
  "adapter_mode": "real",
  "rows_read": 42,
  "rows_successful": 40,
  "posts_created": 1,
  "posts_updated": 0,
  "events_inserted": 40,
  "rows_skipped": 2,
  "warnings": 0
}
```

---

## Dual Database Architecture

| | PostgreSQL (Runtime) | SQLite (Persistent) |
|---|---|---|
| **Purpose** | Live processing for all pipeline stages | Historical archive for Attribution Records page |
| **Lifetime** | Cleared by "Reset All Data" button | Persists across resets and server restarts |
| **Granularity** | Full relational model (individual events, actors, comments) | Summary snapshots (aggregate counts per stage) |
| **Used by** | All 5 pipeline stages read/write during execution | Frontend Attribution Records page (read-only) |
| **File** | `app/db.py` (connection pool) | `app/local_db.py` (file: `data/attribution_records.db`) |

### Re-run Behavior (Same URL on Day 2)

When the same LinkedIn post URL is run again on a subsequent day:

**In PostgreSQL:**
- Post record is upserted (updated, not duplicated)
- New engagement events (new likes, comments, reactions) are inserted
- Existing events are skipped via SHA256 dedupe hash (`ON CONFLICT DO NOTHING`)
- New actors are added, existing actors are skipped

**In SQLite:**
- Same `run_id` is reused (keyed by `post_url`)
- `stg_ingestion` aggregate counts update to latest values
- Downstream stage tables (`stg_identity`, `stg_exa`, `stg_intent`, `stg_attribution`) follow the same pattern: existing records update, new records insert, nothing is deleted
- This means the Attribution Records page always shows the cumulative latest state for each URL

---

## Key Design Details

### Deduplication Strategy
- **Posts**: Deduplicated by normalized URL using `ON CONFLICT (post_url) DO UPDATE`
- **Events**: Deduplicated by SHA256 hash of composite fields (post_id, event_type, timestamp, actor_name, actor_url, company, source, mode, raw_id, metric_count, aggregated, actor_origin) using `ON CONFLICT DO NOTHING`
- **Actors**: Deduplicated by SHA256 hash of (platform, actor_external_id, actor_urn, actor_linkedin_url, actor_name)
- **Re-ingesting** the same URL updates existing data without creating duplicates

### Comment AI Analysis
- Each individual comment is run through Gemini LLM (`app/linkedin_ingestion/comment_ai.py`)
- Extracts: sentiment, buying intent, confidence score, and summary
- Results are stored in the event's `metadata_json` field

### Error Handling
- API retries up to 3 times with exponential backoff
- Rate-limit handling for 429 status codes
- Auth error detection for 401/403 responses
- Graceful failures: missing data does not crash the ingestion

### Aggregated vs. Detailed Data
- If individual comment/reaction detail data is unavailable from the API, aggregated metric counts are stored with `aggregated_import=true`
- If detail data is available, individual actor records are stored with `aggregated_import=false`

---

## File Structure

```
app/orchestration/
  api.py                    # FastAPI endpoint handler
  job_runner.py             # Job dispatch and orchestration
  status_store.py           # Pipeline run persistence
  types.py                  # Type definitions

app/linkedin_ingestion/
  url_ingestion.py          # URL ingestion orchestrator
  org_api_adapter.py        # LinkedIn API client (4 endpoints)
  org_post_resolver.py      # URL validation and ID extraction
  base.py                   # Core ingestion service and DB writes
  types.py                  # Data models (NormalizedPost, NormalizedSocialEvent, etc.)
  validator.py              # Text cleaning and parsing
  comment_ai.py             # Gemini LLM comment analysis
  official_api_adapter.py   # Alternative API adapter
  csv_adapter.py            # CSV import adapter
  normalizer.py             # Data normalization

app/
  local_db.py               # SQLite persistent storage (save_ingestion, upsert_run)
  db.py                     # PostgreSQL connection pool
```
