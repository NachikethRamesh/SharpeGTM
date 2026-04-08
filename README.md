# Social Attribution Engine

A platform for tracking social media engagement, matching social actors to CRM records, scoring purchase intent, and attributing sales opportunities to social activity. Built with a modular pipeline architecture, a FastAPI backend, React TypeScript frontend, and PostgreSQL.

---

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Project Structure](#project-structure)
- [Pipeline Stages](#pipeline-stages)
- [CRM Integration](#crm-integration)
- [API Reference](#api-reference)
- [Database Schema](#database-schema)
- [Configuration](#configuration)

---

## Architecture Overview

```
LinkedIn Posts & Engagement
         |
         v
  [1. LinkedIn Ingestion]  ──>  social_posts, social_events, social_engagement_actors
         |
         v
  [2. CRM Sync]            ──>  accounts, contacts  (from Salesforce / HubSpot / CSV)
         |
         v
  [3. Identity Resolution]  ──>  social_event_matches  (actor → CRM contact/account)
         |                    
         ├── Unmatched actors ──> [Account Enrichment] ──> Re-run Identity Resolution
         |
         v
  [4. Intent Scoring]       ──>  account_intent_scores  (0–100 purchase intent)
         |
         v
  [5. Opportunity Attribution] ──>  opportunity_influence  (social → revenue link)
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python, FastAPI 0.115.6, Uvicorn |
| Frontend | React 18, TypeScript, Vite |
| Database | PostgreSQL 16 |
| DB Driver | psycopg2-binary |
| External APIs | LinkedIn API, Salesforce REST, HubSpot CRM v3, Google Gemini AI |
| Enrichment | Exa.ai, Clay |
| Infrastructure | Docker Compose |

---

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose

### 1. Start PostgreSQL

```bash
docker-compose up -d
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your credentials (LinkedIn, Gemini, CRM keys)
```

### 4. Initialize the database

```bash
python scripts/init_db.py
```

### 5. Start the API server

```bash
uvicorn app.orchestration.api:app --reload --host 0.0.0.0 --port 8000
```

### 6. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

The dashboard is available at `http://localhost:5173` and the API at `http://localhost:8000`.

---

## Project Structure

```
Rebuild/
├── app/
│   ├── config.py                      # Environment loader
│   ├── db.py                          # PostgreSQL connection manager
│   ├── integrations_config.py         # External service config (LinkedIn, Gemini, CRM)
│   │
│   ├── crm/                           # CRM Provider Abstraction
│   │   ├── base.py                    # BaseCRMProvider ABC
│   │   ├── auth.py                    # OAuth 2.0 token managers
│   │   ├── salesforce.py              # Salesforce provider (SOQL, REST)
│   │   ├── hubspot.py                 # HubSpot provider (CRM v3 API)
│   │   ├── csv_provider.py            # CSV fallback provider
│   │   └── field_mapping.py           # Internal ↔ CRM field name mapping
│   │
│   ├── crm_sync/                      # CRM data synchronization
│   │   ├── load_crm_csv.py            # CRMSyncService (CSV + provider-based)
│   │   └── types.py                   # CRMAccountRow, CRMContactRow
│   │
│   ├── linkedin_ingestion/            # LinkedIn data ingestion
│   │   ├── base.py                    # LinkedInIngestionService
│   │   ├── csv_adapter.py             # CSV source (Shield, Sprout, Generic)
│   │   ├── official_api_adapter.py    # LinkedIn Official API
│   │   ├── org_api_adapter.py         # LinkedIn Organization API
│   │   ├── url_ingestion.py           # Single post URL ingestion
│   │   ├── comment_ai.py              # Gemini AI comment analysis
│   │   ├── normalizer.py              # Data normalization
│   │   └── validator.py               # Text/URL validation
│   │
│   ├── identity_resolution/           # Match social actors to CRM records
│   │   ├── matcher.py                 # Multi-strategy matching engine
│   │   └── normalization.py           # Name/company/domain normalization
│   │
│   ├── intent_scoring/                # Purchase intent scoring
│   │   ├── scorer.py                  # Scoring algorithm (weights, recency, bonuses)
│   │   └── config.py                  # Scoring parameters
│   │
│   ├── opportunity_attribution/       # Social → revenue attribution
│   │   ├── attributor.py              # Influence scoring engine
│   │   └── config.py                  # Attribution windows & bands
│   │
│   ├── orchestration/                 # API & job orchestration
│   │   ├── api.py                     # FastAPI application
│   │   ├── job_runner.py              # Pipeline stage executor
│   │   └── status_store.py            # Run history persistence
│   │
│   └── writeback/                     # Data export to external systems
│       ├── selector.py                # Entity selection logic
│       ├── run_writeback.py           # Writeback orchestrator
│       ├── payloads.py                # Target-specific payload builders
│       ├── exa_crm_enrichment.py      # Account enrichment → CRM records
│       └── adapters/                  # Target adapters (CRM, Clay, Exa, Webhook)
│
├── frontend/                          # React TypeScript dashboard
│   └── src/
│       ├── App.tsx                    # Main dashboard component
│       ├── api.ts                     # API client
│       └── types.ts                   # TypeScript interfaces
│
├── db/
│   └── schema.sql                     # Full PostgreSQL schema
│
├── scripts/                           # Utility scripts
│   ├── init_db.py                     # Initialize schema
│   ├── reset_db.py                    # Drop & recreate schema
│   ├── check_db_connection.py         # Test DB connectivity
│   ├── inspect_tables.py              # Validate table row counts
│   └── seed_data.py                   # Generate sample data
│
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

---

## Pipeline Stages

### 1. LinkedIn Ingestion

Ingests posts, comments, and engagement events from multiple sources:

- **CSV files** — Shield Analytics, Sprout Social, or generic CSV exports
- **LinkedIn Official API** — OAuth 2.0 authenticated access to organization posts and engagement
- **Single post URL** — Manual ingestion of individual post URLs

Engagement data is normalized, deduplicated (via content hashing), and stored with raw payloads for audit. Comments are optionally analyzed by Gemini AI for sentiment and intent classification.

### 2. CRM Sync

Synchronizes accounts and contacts from the configured CRM provider into the local database. Supports three providers:

| Provider | Auth | Capabilities |
|----------|------|-------------|
| **Salesforce** | OAuth 2.0 Client Credentials | Read accounts/contacts via SOQL, write custom fields via REST |
| **HubSpot** | OAuth 2.0 or Private App Token | Read companies/contacts via CRM v3, write custom properties |
| **CSV** | N/A | Read from local CSV files (fallback/demo mode) |

Records are upserted using a matching cascade: `crm_account_id` → company name → domain.

### 3. Identity Resolution

Matches social media actors to CRM records using a multi-strategy cascade:

| Strategy | Match Target | Confidence |
|----------|-------------|-----------|
| Exact LinkedIn URL | Contact | 0.95 |
| Name + Account | Contact | 0.85 |
| Exact account name | Account | 0.80 |
| Normalized account name | Account | 0.75 |
| Company field inference | Account | 0.60 |
| Domain inference | Account | 0.60 |

**Account Enrichment for unmatched actors:** Actors that cannot be matched to any CRM account are sent to Exa for research. Exa returns enriched company and contact data (official domain, company details, recent initiatives), which is ingested back into the accounts/contacts tables. Identity Resolution is then re-run to pick up the newly enriched records, increasing overall match rates.

### 4. Intent Scoring

Computes purchase intent scores (0–100) per account using:

- **Event weights** — impression (0.0), like (1.0), comment (5.0), repost (7.0)
- **Recency multipliers** — 7d (1.0x), 14d (0.75x), 30d (0.50x)
- **Bonuses** — stakeholder diversity, account tier, CRM match confirmation
- **Rolling windows** — 7-day, 14-day, and 30-day scoring periods

### 5. Opportunity Attribution

Links sales opportunities to social engagement and computes influence scores:

- Configurable lookback windows (default 30 days)
- Influence bands: none, weak, medium, strong
- Funnel path and commercial progression tracking
- Gemini AI–generated influence summaries

---

## CRM Integration

The engine uses a provider abstraction (`BaseCRMProvider`) to support multiple CRMs interchangeably. Set `CRM_PROVIDER` in your `.env` file:

### Salesforce Setup

```env
CRM_PROVIDER=salesforce
SALESFORCE_CLIENT_ID=your_client_id
SALESFORCE_CLIENT_SECRET=your_client_secret
SALESFORCE_DOMAIN=login.salesforce.com
SALESFORCE_API_VERSION=v66.0
```

Custom fields pushed to Salesforce use the `__c` suffix (e.g., `Catalyst_Intent_Score__c`).

### HubSpot Setup

```env
CRM_PROVIDER=hubspot
HUBSPOT_ACCESS_TOKEN=your_private_app_token
```

Or with OAuth 2.0:

```env
CRM_PROVIDER=hubspot
HUBSPOT_CLIENT_ID=your_client_id
HUBSPOT_CLIENT_SECRET=your_client_secret
HUBSPOT_REFRESH_TOKEN=your_refresh_token
```

Custom properties use the `catalyst_` prefix (e.g., `catalyst_intent_score`).

### CSV Fallback

```env
CRM_PROVIDER=csv
CRM_ACCOUNTS_CSV=data/crm_accounts_sample.csv
CRM_CONTACTS_CSV=data/crm_contacts_sample.csv
```

### Test Connectivity

```bash
curl http://localhost:8000/crm/test-connection
```

---

## API Reference

### Health & Info

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Service info |
| `GET` | `/health` | DB connectivity check |

### Pipeline Jobs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/jobs/linkedin-ingestion/csv` | Ingest CSV file |
| `POST` | `/jobs/linkedin-ingestion/org-url` | Ingest single post URL |
| `POST` | `/jobs/identity-resolution` | Run identity matching |
| `POST` | `/jobs/intent-scoring` | Compute intent scores |
| `POST` | `/jobs/opportunity-attribution` | Attribute opportunities |
| `POST` | `/jobs/full-pipeline` | Run all stages sequentially |
| `GET` | `/jobs` | List recent runs |
| `GET` | `/jobs/{run_id}` | Get run details |

### CRM

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/crm/test-connection` | Validate CRM provider config |
| `GET` | `/crm/sync-status` | Check last sync timestamps |

### Dashboard Data

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/ui/ingestion-latest` | Latest ingestion summary |
| `GET` | `/ui/identity-summary` | Identity resolution stats |
| `GET` | `/ui/intent-summary` | Top accounts by intent |
| `GET` | `/ui/opportunity-summary` | Opportunity influence data |
| `GET` | `/ui/unresolved-candidates` | Unmatched accounts |
| `POST` | `/ui/reset-data` | Clear pipeline data |

### Writeback

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/writeback/run` | Execute writeback to target |
| `GET` | `/writeback/runs` | List writeback executions |
| `GET` | `/writeback/runs/{id}` | Get writeback run details |
| `POST` | `/writeback/enrichment-results` | Ingest enrichment data |

---

## Database Schema

20 tables organized across four domains:

**Social Data:** `social_posts`, `social_comments`, `social_engagement_events`, `social_engagement_actors`, `social_post_metrics_snapshots`, `social_comment_metrics_snapshots`, `posts`, `social_events`

**CRM & Identity:** `accounts`, `contacts`, `social_event_matches`, `crm_sync_state`

**Scoring & Attribution:** `account_intent_scores`, `opportunity_influence`, `opportunities`, `website_events`

**Pipeline Operations:** `pipeline_runs`, `writeback_runs`, `writeback_records`, `enrichment_results`, `imports_log`

**Views:** `crm_entities`, `v_social_event_match_status`, `v_latest_account_intent_status`, `v_opportunity_influence_status`

---

## Configuration

All configuration is via environment variables. Copy `.env.example` to `.env` and fill in the required values:

| Category | Key Variables |
|----------|--------------|
| **Database** | `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` |
| **LinkedIn** | `LINKEDIN_ORGANIZATION_ID`, `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET` |
| **Gemini AI** | `GEMINI_API_KEY`, `GEMINI_COMMENT_MODEL` |
| **CRM** | `CRM_PROVIDER`, plus provider-specific keys (see [CRM Integration](#crm-integration)) |
| **Writeback** | `WRITEBACK_CRM_URL`, `WRITEBACK_CLAY_URL`, `WRITEBACK_EXA_URL`, `EXA_API_KEY` |
| **Frontend** | `VITE_API_BASE_URL` |

### Utility Scripts

```bash
python scripts/check_db_connection.py   # Test database connectivity
python scripts/init_db.py               # Create schema
python scripts/reset_db.py              # Drop and recreate schema
python scripts/seed_data.py             # Generate sample data
python scripts/inspect_tables.py        # Validate table row counts
```
