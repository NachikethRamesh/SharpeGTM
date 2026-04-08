"""SQLite local database for persisting attribution records across pipeline runs."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "attribution_records.db"


@contextmanager
def get_local_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_local_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_local_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS runs (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                post_url        TEXT NOT NULL UNIQUE,
                author_name     TEXT,
                topic           TEXT,
                last_run_at     TEXT NOT NULL,
                status          TEXT DEFAULT 'running',
                created_at      TEXT NOT NULL,
                updated_at      TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS stg_ingestion (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id          INTEGER NOT NULL REFERENCES runs(id),
                post_url        TEXT NOT NULL,
                author_name     TEXT,
                topic           TEXT,
                cta_url         TEXT,
                post_created_at TEXT,
                impressions     INTEGER DEFAULT 0,
                likes           INTEGER DEFAULT 0,
                comments        INTEGER DEFAULT 0,
                reposts         INTEGER DEFAULT 0,
                link_clicks     INTEGER DEFAULT 0,
                source_name     TEXT,
                import_mode     TEXT,
                updated_at      TEXT NOT NULL,
                UNIQUE(run_id)
            );

            CREATE TABLE IF NOT EXISTS stg_identity (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id          INTEGER NOT NULL REFERENCES runs(id),
                social_event_id INTEGER NOT NULL,
                account_name    TEXT,
                contact_name    TEXT,
                engagement_type TEXT,
                match_type      TEXT,
                match_confidence REAL,
                event_timestamp TEXT,
                updated_at      TEXT NOT NULL,
                UNIQUE(run_id, social_event_id)
            );

            CREATE TABLE IF NOT EXISTS stg_exa (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id          INTEGER NOT NULL REFERENCES runs(id),
                candidate_id    INTEGER NOT NULL,
                company_name    TEXT,
                domain          TEXT,
                industry        TEXT,
                contact_name    TEXT,
                contact_title   TEXT,
                contact_email   TEXT,
                contact_linkedin TEXT,
                confidence_notes TEXT,
                updated_at      TEXT NOT NULL,
                UNIQUE(run_id, candidate_id)
            );

            CREATE TABLE IF NOT EXISTS stg_intent (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id          INTEGER NOT NULL REFERENCES runs(id),
                account_id      INTEGER NOT NULL,
                company_name    TEXT,
                score           REAL,
                confidence      REAL,
                stakeholder_count INTEGER,
                strong_signal_count INTEGER,
                event_count     INTEGER,
                score_date      TEXT,
                updated_at      TEXT NOT NULL,
                UNIQUE(run_id, account_id)
            );

            CREATE TABLE IF NOT EXISTS stg_attribution (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id          INTEGER NOT NULL REFERENCES runs(id),
                opportunity_id  INTEGER NOT NULL,
                opportunity_name TEXT,
                company_name    TEXT,
                influence_band  TEXT,
                influence_score REAL,
                confidence      REAL,
                funnel_path     TEXT,
                progression_flag TEXT,
                action_priority TEXT,
                next_action     TEXT,
                gemini_summary  TEXT,
                updated_at      TEXT NOT NULL,
                UNIQUE(run_id, opportunity_id)
            );
        """)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def upsert_run(post_url: str, author_name: str | None = None, topic: str | None = None, status: str = "running") -> int:
    now = _now()
    with get_local_connection() as conn:
        cur = conn.execute("SELECT id, created_at FROM runs WHERE post_url = ?", (post_url,))
        existing = cur.fetchone()
        if existing:
            conn.execute(
                "UPDATE runs SET author_name=?, topic=?, last_run_at=?, status=?, updated_at=? WHERE id=?",
                (author_name, topic, now, status, now, existing["id"]),
            )
            return existing["id"]
        else:
            cur = conn.execute(
                "INSERT INTO runs (post_url, author_name, topic, last_run_at, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                (post_url, author_name, topic, now, status, now, now),
            )
            return cur.lastrowid


def update_run_status(run_id: int, status: str) -> None:
    with get_local_connection() as conn:
        conn.execute("UPDATE runs SET status=?, updated_at=? WHERE id=?", (status, _now(), run_id))


def save_ingestion(run_id: int, data: dict[str, Any]) -> None:
    now = _now()
    post = data.get("post") or {}
    events = data.get("event_counts") or {}
    with get_local_connection() as conn:
        conn.execute("""
            INSERT INTO stg_ingestion (run_id, post_url, author_name, topic, cta_url, post_created_at,
                impressions, likes, comments, reposts, link_clicks, source_name, import_mode, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(run_id) DO UPDATE SET
                post_url=excluded.post_url, author_name=excluded.author_name, topic=excluded.topic,
                cta_url=excluded.cta_url, post_created_at=excluded.post_created_at,
                impressions=excluded.impressions, likes=excluded.likes, comments=excluded.comments,
                reposts=excluded.reposts, link_clicks=excluded.link_clicks,
                source_name=excluded.source_name, import_mode=excluded.import_mode, updated_at=excluded.updated_at
        """, (
            run_id, post.get("post_url"), post.get("author_name"), post.get("topic"),
            post.get("cta_url"), post.get("created_at"),
            events.get("post_impression", 0), events.get("post_like", 0),
            events.get("post_comment", 0), events.get("post_repost", 0),
            events.get("post_link_click", 0),
            data.get("source_name"), data.get("import_mode"), now,
        ))


def save_identity_records(run_id: int, rows: list[dict[str, Any]]) -> None:
    now = _now()
    with get_local_connection() as conn:
        for r in rows:
            conn.execute("""
                INSERT INTO stg_identity (run_id, social_event_id, account_name, contact_name,
                    engagement_type, match_type, match_confidence, event_timestamp, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?)
                ON CONFLICT(run_id, social_event_id) DO UPDATE SET
                    account_name=excluded.account_name, contact_name=excluded.contact_name,
                    engagement_type=excluded.engagement_type, match_type=excluded.match_type,
                    match_confidence=excluded.match_confidence, event_timestamp=excluded.event_timestamp,
                    updated_at=excluded.updated_at
            """, (
                run_id, r.get("social_event_id"), r.get("account_name"), r.get("contact_name"),
                r.get("engagement_type"), r.get("match_type"), r.get("match_confidence"),
                r.get("event_timestamp"), now,
            ))


def save_exa_records(run_id: int, rows: list[dict[str, Any]]) -> None:
    now = _now()
    with get_local_connection() as conn:
        for r in rows:
            ndata = r.get("normalized_data_json") or {}
            crm = ndata.get("crm_enrichment") or {}
            conn.execute("""
                INSERT INTO stg_exa (run_id, candidate_id, company_name, domain, industry,
                    contact_name, contact_title, contact_email, contact_linkedin, confidence_notes, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(run_id, candidate_id) DO UPDATE SET
                    company_name=excluded.company_name, domain=excluded.domain, industry=excluded.industry,
                    contact_name=excluded.contact_name, contact_title=excluded.contact_title,
                    contact_email=excluded.contact_email, contact_linkedin=excluded.contact_linkedin,
                    confidence_notes=excluded.confidence_notes, updated_at=excluded.updated_at
            """, (
                run_id, r.get("candidate_id"),
                r.get("likely_company_name"), r.get("likely_domain"), r.get("industry"),
                crm.get("contact_full_name"), crm.get("contact_title"),
                crm.get("contact_email"), crm.get("contact_linkedin_url"),
                r.get("confidence_notes"), now,
            ))


def save_intent_records(run_id: int, rows: list[dict[str, Any]]) -> None:
    now = _now()
    with get_local_connection() as conn:
        for r in rows:
            conn.execute("""
                INSERT INTO stg_intent (run_id, account_id, company_name, score, confidence,
                    stakeholder_count, strong_signal_count, event_count, score_date, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(run_id, account_id) DO UPDATE SET
                    company_name=excluded.company_name, score=excluded.score, confidence=excluded.confidence,
                    stakeholder_count=excluded.stakeholder_count, strong_signal_count=excluded.strong_signal_count,
                    event_count=excluded.event_count, score_date=excluded.score_date, updated_at=excluded.updated_at
            """, (
                run_id, r.get("account_id"), r.get("company_name"),
                r.get("score"), r.get("confidence"),
                r.get("unique_stakeholder_count"), r.get("strong_signal_count"),
                r.get("contributing_event_count"), r.get("score_date"), now,
            ))


def save_attribution_records(run_id: int, rows: list[dict[str, Any]]) -> None:
    now = _now()
    with get_local_connection() as conn:
        for r in rows:
            conn.execute("""
                INSERT INTO stg_attribution (run_id, opportunity_id, opportunity_name, company_name,
                    influence_band, influence_score, confidence, funnel_path, progression_flag,
                    action_priority, next_action, gemini_summary, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(run_id, opportunity_id) DO UPDATE SET
                    opportunity_name=excluded.opportunity_name, company_name=excluded.company_name,
                    influence_band=excluded.influence_band, influence_score=excluded.influence_score,
                    confidence=excluded.confidence, funnel_path=excluded.funnel_path,
                    progression_flag=excluded.progression_flag, action_priority=excluded.action_priority,
                    next_action=excluded.next_action, gemini_summary=excluded.gemini_summary,
                    updated_at=excluded.updated_at
            """, (
                run_id, r.get("opportunity_id"), r.get("opportunity_name"), r.get("company_name"),
                r.get("influence_band"), r.get("influence_score"), r.get("confidence"),
                r.get("funnel_path"), r.get("commercial_progression_flag"),
                r.get("action_priority"), r.get("recommended_next_action"),
                r.get("gemini_summary"), now,
            ))


def get_all_runs() -> list[dict[str, Any]]:
    with get_local_connection() as conn:
        rows = conn.execute("SELECT * FROM runs ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]


def get_run_detail(run_id: int) -> dict[str, Any] | None:
    with get_local_connection() as conn:
        run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            return None
        result: dict[str, Any] = {"run": dict(run)}
        ing = conn.execute("SELECT * FROM stg_ingestion WHERE run_id = ?", (run_id,)).fetchone()
        result["ingestion"] = dict(ing) if ing else None
        result["identity"] = [dict(r) for r in conn.execute("SELECT * FROM stg_identity WHERE run_id = ? ORDER BY social_event_id", (run_id,)).fetchall()]
        result["exa"] = [dict(r) for r in conn.execute("SELECT * FROM stg_exa WHERE run_id = ? ORDER BY candidate_id", (run_id,)).fetchall()]
        result["intent"] = [dict(r) for r in conn.execute("SELECT * FROM stg_intent WHERE run_id = ? ORDER BY score DESC", (run_id,)).fetchall()]
        result["attribution"] = [dict(r) for r in conn.execute("SELECT * FROM stg_attribution WHERE run_id = ? ORDER BY influence_score DESC", (run_id,)).fetchall()]
        return result
