from __future__ import annotations

import json
import csv
import os
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.writeback.adapters.base import BaseWritebackAdapter
from app.writeback.types import DeliveryResult


# JSON Schema sent to Parallel Task API so it returns structured enrichment data.
_OUTPUT_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "likely_company_name": {"type": "string", "description": "Official company name"},
        "likely_domain": {"type": "string", "description": "Company website domain"},
        "industry": {"type": "string", "description": "Industry classification"},
        "company_description": {"type": "string", "description": "Brief company description"},
        "recent_initiatives": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Recent company initiatives or activities",
        },
        "hiring_or_growth_signals": {"type": "string", "description": "Growth or hiring indicators"},
        "confidence_notes": {"type": "string", "description": "Confidence notes on the research quality"},
        "contact_full_name": {"type": "string", "description": "Primary contact full name"},
        "contact_title": {"type": "string", "description": "Primary contact job title"},
        "contact_email": {"type": "string", "description": "Primary contact work email"},
        "contact_linkedin_url": {"type": "string", "description": "Primary contact LinkedIn profile URL"},
    },
    "required": ["likely_company_name"],
}


class ParallelWritebackAdapter(BaseWritebackAdapter):
    target_type = "parallel"

    def deliver(
        self,
        payload: dict[str, Any],
        endpoint_url: str | None,
        timeout_seconds: int = 15,
        **kwargs: Any,
    ) -> DeliveryResult:
        auth_headers = kwargs.get("auth_headers")
        simulate_local = bool(kwargs.get("simulate_local", False))
        if simulate_local:
            return self._deliver_simulated_local(
                payload=payload,
                writeback_run_id=str(kwargs.get("writeback_run_id", "unknown-run")),
            )

        if not endpoint_url:
            return DeliveryResult(
                status="success",
                response_json={
                    "delivery_mode": "stub",
                    "target_type": self.target_type,
                    "message": "No Parallel endpoint configured; recorded deterministic stub success",
                },
            )
        return self._deliver_api(
            payload=payload,
            endpoint_url=endpoint_url,
            timeout_seconds=timeout_seconds,
            auth_headers=auth_headers if isinstance(auth_headers, dict) else None,
        )

    # ── Real API delivery ─────────────────────────────────────────────

    def _deliver_api(
        self,
        payload: dict[str, Any],
        endpoint_url: str,
        timeout_seconds: int,
        auth_headers: dict[str, str] | None,
    ) -> DeliveryResult:
        research_prompt = self._build_research_prompt(payload)
        processor = os.getenv("PARALLEL_PROCESSOR_TIER", "core")

        task_body = json.dumps({
            "input": research_prompt,
            "task_spec": {
                "output_schema": {
                    "type": "json",
                    "json_schema": _OUTPUT_JSON_SCHEMA,
                },
            },
            "processor": processor,
        }).encode("utf-8")

        request_headers: dict[str, str] = {"Content-Type": "application/json"}
        if auth_headers:
            request_headers.update(auth_headers)

        req = urllib.request.Request(
            url=endpoint_url,
            data=task_body,
            method="POST",
            headers=request_headers,
        )

        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                status_code = int(resp.getcode())
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode("utf-8", errors="replace")
            return DeliveryResult(
                status="failed",
                response_json={"status_code": int(exc.code), "body": error_body},
                error_message=f"Parallel API HTTPError {exc.code}",
            )
        except urllib.error.URLError as exc:
            return DeliveryResult(
                status="failed",
                response_json={"error": str(exc.reason)},
                error_message=f"Parallel API URLError: {exc.reason}",
            )
        except Exception as exc:
            return DeliveryResult(
                status="failed",
                response_json={"error": str(exc)},
                error_message=f"Parallel API exception: {exc}",
            )

        try:
            resp_json = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            resp_json = {"raw_body": raw}

        if not (200 <= status_code < 300):
            return DeliveryResult(
                status="failed",
                response_json={"status_code": status_code, "body": resp_json},
                error_message=f"Parallel API HTTP {status_code}",
            )

        # If the task API returns a run_id for async polling, poll until done.
        run_id = resp_json.get("id") or resp_json.get("run_id")
        if run_id and resp_json.get("status") in ("pending", "running", "queued"):
            resp_json = self._poll_task(
                run_id=run_id,
                endpoint_url=endpoint_url,
                auth_headers=request_headers,
                timeout_seconds=max(timeout_seconds, 120),
            )
            if resp_json.get("status") == "failed":
                return DeliveryResult(
                    status="failed",
                    response_json=resp_json,
                    error_message="Parallel task failed",
                )

        return DeliveryResult(
            status="success",
            response_json={"status_code": status_code, "body": resp_json},
            external_key=str(run_id) if run_id else None,
        )

    def _poll_task(
        self,
        run_id: str,
        endpoint_url: str,
        auth_headers: dict[str, str],
        timeout_seconds: int,
    ) -> dict[str, Any]:
        base = endpoint_url.rstrip("/")
        poll_url = f"{base}/{run_id}"
        deadline = time.monotonic() + timeout_seconds
        interval = 2.0

        while time.monotonic() < deadline:
            time.sleep(interval)
            interval = min(interval * 1.5, 15.0)
            req = urllib.request.Request(url=poll_url, method="GET", headers=auth_headers)
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if data.get("status") in ("completed", "succeeded", "success", "failed"):
                    return data
            except Exception:
                continue

        return {"status": "timeout", "run_id": run_id}

    def _build_research_prompt(self, payload: dict[str, Any]) -> str:
        company = payload.get("candidate_company_name_raw") or payload.get("company_name") or "Unknown"
        normalized = payload.get("candidate_company_name_normalized") or ""
        actors = payload.get("unresolved_actor_names") or []
        signals = payload.get("supporting_signal_summary") or {}

        parts = [
            f"Research the company '{company}'.",
        ]
        if normalized and normalized != company.lower():
            parts.append(f"Normalized name: '{normalized}'.")
        if actors:
            parts.append(f"Known people associated: {', '.join(actors[:5])}.")
        if signals:
            sig_str = ", ".join(f"{k}: {v}" for k, v in signals.items())
            parts.append(f"Engagement signals: {sig_str}.")
        parts.append(
            "Find: official company name, website domain, industry, brief description, "
            "recent initiatives, hiring/growth signals, and key contact (full name, title, "
            "work email, LinkedIn URL)."
        )
        return " ".join(parts)

    # ── Simulated local delivery ──────────────────────────────────────

    def _deliver_simulated_local(self, payload: dict[str, Any], writeback_run_id: str) -> DeliveryResult:
        root = Path(__file__).resolve().parents[3]
        outbound_dir = root / "data" / "outbound" / "parallel_requests"
        inbound_dir = root / "data" / "inbound" / "parallel_results"
        outbound_dir.mkdir(parents=True, exist_ok=True)
        inbound_dir.mkdir(parents=True, exist_ok=True)

        candidate_id = payload.get("candidate_id") or payload.get("account_id") or "unknown"
        ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        slug = f"run_{writeback_run_id}_candidate_{candidate_id}_{ts}"

        outbound_file = outbound_dir / f"{slug}.json"
        outbound_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        normalized_result = self._build_simulated_research_result(
            payload=payload,
            writeback_run_id=writeback_run_id,
            root=root,
        )
        inbound_file = inbound_dir / f"{slug}_result.json"
        inbound_file.write_text(json.dumps({"results": [normalized_result]}, indent=2), encoding="utf-8")

        return DeliveryResult(
            status="success",
            response_json={
                "delivery_mode": "simulated_local",
                "target_type": self.target_type,
                "outbound_file": str(outbound_file),
                "generated_inbound_result_file": str(inbound_file),
                "result_count": 1,
            },
            external_key=f"simulated-parallel-{writeback_run_id}-{candidate_id}",
        )

    def _build_simulated_research_result(self, payload: dict[str, Any], writeback_run_id: str, root: Path) -> dict[str, Any]:
        csv_matches = self._lookup_simulated_csv_rows(payload=payload, root=root)
        csv_match = csv_matches[0] if csv_matches else None
        is_unresolved = payload.get("entity_type") == "unresolved_account_candidate"

        if is_unresolved:
            candidate_id = int(payload.get("candidate_id") or 0)
            normalized_name = str(payload.get("candidate_company_name_normalized") or "")
            raw_name = str(payload.get("candidate_company_name_raw") or "")
            likely_company_name = str(csv_match.get("likely_company_name") or raw_name.title()) if csv_match else raw_name.title()
            likely_domain = (
                str(csv_match.get("likely_domain"))
                if csv_match and csv_match.get("likely_domain")
                else normalized_name.replace(" ", "") + ".com"
            )
            if not normalized_name:
                likely_domain = "unknown-domain.com"

            possible_match_hints: dict[str, Any] = {
                "normalized_candidate_name": normalized_name,
                "source_signal_context": payload.get("supporting_signal_summary", {}),
            }
            if csv_match:
                possible_match_hints["csv_unresolved_actor_name"] = csv_match.get("unresolved_actor_name")
                possible_match_hints["csv_possible_match_hints"] = csv_match.get("possible_match_hints")

            recent_initiatives = (
                [part.strip() for part in str(csv_match.get("recent_initiatives", "")).split("|") if part.strip()]
                if csv_match
                else []
            )
            if not recent_initiatives:
                recent_initiatives = [
                    "Hiring in growth and revops roles",
                    "Publishing attribution-related thought leadership",
                ]

            additional_contacts = []
            for extra in csv_matches[1:]:
                additional_contacts.append(
                    {
                        "contact_full_name": str(extra.get("contact_full_name") or "").strip(),
                        "contact_title": str(extra.get("contact_title") or "").strip(),
                        "contact_email": str(extra.get("contact_email") or "").strip().lower(),
                        "contact_linkedin_url": str(extra.get("contact_linkedin_url") or "").strip(),
                    }
                )

            return {
                "target_type": "parallel",
                "entity_type": "unresolved_account_candidate",
                "entity_id": candidate_id,
                "enrichment_type": "account_resolution_research",
                "normalized_data_json": {
                    "likely_company_name": likely_company_name,
                    "likely_domain": likely_domain,
                    "industry": str(csv_match.get("industry") or "B2B Technology") if csv_match else "B2B Technology",
                    "company_description": (
                        str(csv_match.get("company_description") or "Parallel research profile for unresolved candidate review.")
                        if csv_match
                        else "Parallel research profile for unresolved candidate review."
                    ),
                    "recent_initiatives": recent_initiatives,
                    "hiring_or_growth_signals": (
                        str(csv_match.get("hiring_or_growth_signals") or "Moderate expansion indicators")
                        if csv_match
                        else "Moderate expansion indicators"
                    ),
                    "confidence_notes": (
                        str(csv_match.get("confidence_notes") or "Output based on unresolved candidate signal summary.")
                        if csv_match
                        else "Output based on unresolved candidate signal summary."
                    ),
                    "possible_match_hints": possible_match_hints,
                    "crm_enrichment": {
                        "company_name": likely_company_name,
                        "domain": likely_domain,
                        "contact_full_name": str(csv_match.get("contact_full_name") or "") if csv_match else "",
                        "contact_title": str(csv_match.get("contact_title") or "") if csv_match else "",
                        "contact_email": str(csv_match.get("contact_email") or "") if csv_match else "",
                        "contact_linkedin_url": str(csv_match.get("contact_linkedin_url") or "") if csv_match else "",
                        "additional_contacts": additional_contacts,
                    },
                    "data_source": {
                        "mode": "csv" if csv_match else "default_fixture",
                        "csv_path": self._enrichment_csv_path(root),
                    },
                },
                "source_run_id": writeback_run_id,
                "notes": "Generated by Parallel adapter for unresolved candidate flow",
            }

        account_id = int(payload.get("account_id") or 0)
        company_name = str(payload.get("company_name") or "Unknown Company")
        domain = str(payload.get("domain") or f"{company_name.lower().replace(' ', '')}.com")
        return {
            "target_type": "parallel",
            "entity_type": "account",
            "entity_id": account_id,
            "enrichment_type": "company_research",
            "normalized_data_json": {
                "likely_company_name": company_name,
                "likely_domain": domain,
                "industry": "Technology",
                "company_description": "Parallel research profile for known account.",
                "recent_initiatives": ["Expansion into enterprise segment"],
                "hiring_or_growth_signals": "Steady growth",
                "confidence_notes": "Output based on account context.",
                "possible_match_hints": {"account_id": account_id},
            },
            "source_run_id": writeback_run_id,
            "notes": "Generated by Parallel adapter",
        }

    def _enrichment_csv_path(self, root: Path) -> str:
        raw = os.getenv(
            "PARALLEL_ENRICHMENT_CSV_PATH",
            os.getenv("EXA_ENRICHMENT_CSV_PATH", "data/exa_unresolved_enrichment.csv"),
        )
        path = Path(raw)
        if not path.is_absolute():
            path = root / path
        return str(path)

    def _lookup_simulated_csv_rows(self, payload: dict[str, Any], root: Path) -> list[dict[str, str]]:
        csv_path = Path(self._enrichment_csv_path(root))
        if not csv_path.exists():
            return []

        candidate_norm = str(payload.get("candidate_company_name_normalized") or "").strip().lower()
        actor_names = [str(x).strip().lower() for x in (payload.get("unresolved_actor_names") or []) if str(x).strip()]

        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = list(csv.DictReader(f))

        actor_hits: list[dict[str, str]] = []
        company_hits: list[dict[str, str]] = []
        for row in reader:
            row_actor = str(row.get("unresolved_actor_name") or "").strip().lower()
            row_norm = str(row.get("candidate_company_name_normalized") or "").strip().lower()
            if row_actor and row_actor in actor_names:
                actor_hits.append(row)
            elif row_norm and row_norm == candidate_norm:
                company_hits.append(row)

        return actor_hits + company_hits
