from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import requests

from app.integrations_config import get_linkedin_credentials
from app.linkedin_ingestion.validator import clean_text, parse_datetime


def _linkedin_host() -> str:
    import os
    from app.config import load_environment
    load_environment()
    return os.getenv("LINKEDIN_API_BASE_URL", "https://api.linkedin.com").rstrip("/")


@dataclass(slots=True)
class OrgPostFetchBundle:
    post_payload: dict[str, Any]
    metrics_payload: dict[str, Any]
    comments_payload: list[dict[str, Any]]
    reactions_payload: list[dict[str, Any]]
    adapter_mode: str


class OrganizationPostAPIAdapter:
    """
    Real LinkedIn Organization/Community Management API adapter.

    Requires valid OAuth credentials (access_token, organization_id).
    Fetches post metadata, social metrics, comments, and reactions
    via the LinkedIn REST API.
    """

    API_VERSION = "202405"
    MAX_RETRIES = 3

    def __init__(
        self,
        *,
        access_token: str | None = None,
        organization_id: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
    ) -> None:
        creds = get_linkedin_credentials()
        self.access_token = access_token or creds.access_token
        self.organization_id = organization_id or creds.organization_id
        self.client_id = client_id or creds.client_id
        self.client_secret = client_secret or creds.client_secret
        self._assert_configured()

        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {self.access_token}",
            "X-Restli-Protocol-Version": "2.0.0",
            "LinkedIn-Version": self.API_VERSION,
        })

    def fetch_post_metadata(self, resolved_identifier: str) -> dict[str, Any]:
        """Fetch post metadata by post URN or identifier."""
        post_urn = self._to_post_urn(resolved_identifier)
        url = _linkedin_host() + "/rest/posts/" + requests.utils.quote(post_urn, safe="")
        data = self._api_get(url)
        if data is None:
            return {}

        author_urn = data.get("author", "")
        created_at = data.get("createdAt")
        if isinstance(created_at, (int, float)):
            created_at = datetime.fromtimestamp(created_at / 1000, tz=UTC).isoformat()

        return {
            "author_name": clean_text(data.get("author")) or "Unknown Organization",
            "organization_name": clean_text(author_urn.split(":")[-1]) if "organization" in author_urn else None,
            "organization_id": self.organization_id,
            "text": clean_text(data.get("commentary", "")),
            "topic": clean_text(data.get("commentary", ""))[:120] if data.get("commentary") else "LinkedIn organization post",
            "cta_url": clean_text(data.get("content", {}).get("article", {}).get("source")) if isinstance(data.get("content"), dict) else None,
            "created_at": created_at,
            "post_urn": post_urn,
            "raw_api_response": data,
        }

    def fetch_social_metadata(self, resolved_identifier: str) -> dict[str, Any]:
        """Fetch share statistics (impressions, clicks, reactions, etc.)."""
        post_urn = self._to_post_urn(resolved_identifier)
        org_urn = f"urn:li:organization:{self.organization_id}"
        url = _linkedin_host() + "/v2/organizationalEntityShareStatistics"
        params = {
            "q": "organizationalEntity",
            "organizationalEntity": org_urn,
            "shares[]": post_urn,
        }
        data = self._api_get(url, params=params)
        if data is None:
            return {}

        elements = data.get("elements", [])
        if not elements:
            return {}

        stats = elements[0].get("totalShareStatistics", {})
        return {
            "impressions": stats.get("impressionCount", 0),
            "clicks": stats.get("clickCount", 0),
            "reactions": stats.get("likeCount", 0),
            "comments": stats.get("commentCount", 0),
            "shares": stats.get("shareCount", 0),
            "reach": stats.get("uniqueImpressionsCount", 0),
        }

    def fetch_comments(self, resolved_identifier: str) -> list[dict[str, Any]]:
        """Fetch comments on a post with pagination."""
        post_urn = self._to_post_urn(resolved_identifier)
        url = f"{_linkedin_host()}/v2/socialActions/{requests.utils.quote(post_urn, safe='')}/comments"
        all_comments: list[dict[str, Any]] = []
        start = 0
        count = 50

        while True:
            params = {"start": str(start), "count": str(count)}
            data = self._api_get(url, params=params)
            if data is None:
                break

            elements = data.get("elements", [])
            for comment in elements:
                all_comments.append(self._normalize_comment(comment))

            paging = data.get("paging", {})
            total = paging.get("total", len(elements))
            start += count
            if start >= total or not elements:
                break

        return all_comments

    def fetch_reactions(self, resolved_identifier: str) -> list[dict[str, Any]]:
        """Fetch reactions (likes) on a post with pagination."""
        post_urn = self._to_post_urn(resolved_identifier)
        url = f"{_linkedin_host()}/v2/socialActions/{requests.utils.quote(post_urn, safe='')}/likes"
        all_reactions: list[dict[str, Any]] = []
        start = 0
        count = 50

        while True:
            params = {"start": str(start), "count": str(count)}
            data = self._api_get(url, params=params)
            if data is None:
                break

            elements = data.get("elements", [])
            for reaction in elements:
                all_reactions.append(self._normalize_reaction(reaction))

            paging = data.get("paging", {})
            total = paging.get("total", len(elements))
            start += count
            if start >= total or not elements:
                break

        return all_reactions

    def fetch_bundle(self, resolved_identifier: str) -> OrgPostFetchBundle:
        """Fetch all data for a post: metadata, metrics, comments, reactions."""
        post_payload = self.fetch_post_metadata(resolved_identifier)
        metrics_payload = self.fetch_social_metadata(resolved_identifier)
        comments_payload = self.fetch_comments(resolved_identifier)
        reactions_payload = self.fetch_reactions(resolved_identifier)
        return OrgPostFetchBundle(
            post_payload=post_payload,
            metrics_payload=metrics_payload,
            comments_payload=comments_payload,
            reactions_payload=reactions_payload,
            adapter_mode="real",
        )

    def normalize_post_fields(
        self,
        *,
        bundle: OrgPostFetchBundle,
        normalized_url: str,
    ) -> tuple[str, str, str | None, datetime]:
        author_name = clean_text(bundle.post_payload.get("author_name")) or clean_text(
            bundle.post_payload.get("organization_name")
        )
        topic = clean_text(bundle.post_payload.get("topic")) or clean_text(bundle.post_payload.get("text"))
        cta_url = clean_text(bundle.post_payload.get("cta_url"))
        created_at = parse_datetime(bundle.post_payload.get("created_at"), fallback=datetime.now(UTC))

        return (
            author_name or "Unknown Organization",
            topic or "LinkedIn organization post",
            cta_url,
            created_at or datetime.now(UTC),
        )

    def _api_get(self, url: str, params: dict[str, str] | None = None) -> dict[str, Any] | None:
        """Make a GET request with retry and rate-limit handling."""
        import time

        for attempt in range(self.MAX_RETRIES):
            try:
                resp = self._session.get(url, params=params, timeout=30)
            except requests.RequestException:
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(2 ** attempt)
                    continue
                return None

            if resp.status_code == 200:
                return resp.json()

            if resp.status_code == 429:
                retry_after = int(resp.headers.get("Retry-After", 60))
                time.sleep(min(retry_after, 120))
                continue

            if resp.status_code in (401, 403):
                raise PermissionError(
                    f"LinkedIn API auth error ({resp.status_code}). "
                    "Check access token and permissions."
                )

            if attempt < self.MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
                continue

            return None

        return None

    def _to_post_urn(self, identifier: str) -> str:
        """Convert a resolved identifier to a post URN if needed."""
        if identifier.startswith("urn:li:"):
            return identifier
        if identifier.startswith("posts:"):
            return identifier
        return f"urn:li:share:{identifier}"

    def _normalize_comment(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Normalize a raw LinkedIn comment API response."""
        actor = raw.get("actor", "")
        created = raw.get("created", {})
        created_at = created.get("time")
        if isinstance(created_at, (int, float)):
            created_at = datetime.fromtimestamp(created_at / 1000, tz=UTC).isoformat()

        return {
            "comment_id": raw.get("$URN") or raw.get("id"),
            "actor_urn": actor,
            "actor_name": clean_text(raw.get("actorName")),
            "actor_linkedin_url": f"https://www.linkedin.com/in/{actor.split(':')[-1]}" if "person" in actor else None,
            "actor_company_raw": clean_text(raw.get("actorOrganization")),
            "comment_text": clean_text(raw.get("message", {}).get("text", "")),
            "created_at": created_at,
            "parent_comment_id": clean_text(raw.get("parentComment")),
        }

    def _normalize_reaction(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Normalize a raw LinkedIn reaction API response."""
        actor = raw.get("actor", "")
        created = raw.get("created", {})
        created_at = created.get("time")
        if isinstance(created_at, (int, float)):
            created_at = datetime.fromtimestamp(created_at / 1000, tz=UTC).isoformat()

        return {
            "reaction_id": raw.get("$URN") or raw.get("id"),
            "actor_urn": actor,
            "actor_name": clean_text(raw.get("actorName")),
            "actor_linkedin_url": f"https://www.linkedin.com/in/{actor.split(':')[-1]}" if "person" in actor else None,
            "actor_company_raw": clean_text(raw.get("actorOrganization")),
            "reaction_type": raw.get("reactionType", "LIKE"),
            "created_at": created_at,
        }

    def _assert_configured(self) -> None:
        missing: list[str] = []
        if not self.organization_id:
            missing.append("LINKEDIN_ORGANIZATION_ID")
        if not self.access_token:
            missing.append("LINKEDIN_ACCESS_TOKEN")
        if missing:
            raise ValueError(
                "LinkedIn org API requires valid credentials. Missing: "
                + ", ".join(missing)
            )
