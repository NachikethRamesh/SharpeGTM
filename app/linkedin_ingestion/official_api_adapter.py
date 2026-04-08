from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

import requests

from app.integrations_config import get_linkedin_credentials
from app.linkedin_ingestion.base import LinkedInAdapter
from app.linkedin_ingestion.types import (
    AdapterBatch,
    ImportWarning,
    NormalizedPost,
    NormalizedSocialEvent,
)
from app.linkedin_ingestion.validator import clean_text, normalize_linkedin_post_url, parse_datetime, resolve_actor_origin

logger = logging.getLogger(__name__)

_DEFAULT_LINKEDIN_HOST = "https://api.linkedin.com"


def _linkedin_host() -> str:
    import os
    from app.config import load_environment
    load_environment()
    return os.getenv("LINKEDIN_API_BASE_URL", _DEFAULT_LINKEDIN_HOST).rstrip("/")

RATE_LIMIT_RETRY_AFTER_DEFAULT = 60
MAX_RETRIES = 3


@dataclass(slots=True)
class LinkedInAPIConfig:
    organization_id: str
    access_token: str
    api_version: str = "202401"


class OfficialLinkedInAPIAdapter(LinkedInAdapter):
    """
    Real LinkedIn API adapter using Organization/Community Management APIs.

    Requires:
    - A LinkedIn app with 'Community Management API' product approved
    - OAuth 2.0 access token with scopes: r_organization_social, rw_organization_admin
    - Organization ID (numeric)

    Endpoints used:
    - GET /organizationAcls — verify admin access
    - GET /posts?author=urn:li:organization:{id} — list org posts
    - GET /socialActions/{postUrn}/likes — post reactions
    - GET /socialActions/{postUrn}/comments — post comments
    - GET /organizationalEntityShareStatistics — post metrics
    """

    def __init__(
        self,
        organization_id: str | None = None,
        access_token: str | None = None,
        max_posts: int = 50,
    ) -> None:
        creds = get_linkedin_credentials()
        self.config = LinkedInAPIConfig(
            organization_id=organization_id or creds.organization_id or "",
            access_token=access_token or creds.access_token or "",
        )
        self.max_posts = max_posts
        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {self.config.access_token}",
            "X-Restli-Protocol-Version": "2.0.0",
            "LinkedIn-Version": self.config.api_version,
        })

        if not self.config.organization_id:
            raise ValueError("LINKEDIN_ORGANIZATION_ID is required for the LinkedIn API adapter.")
        if not self.config.access_token:
            raise ValueError("LINKEDIN_ACCESS_TOKEN is required for the LinkedIn API adapter.")

    def collect(self) -> AdapterBatch:
        """Fetch organization posts with engagement data from the LinkedIn API."""
        org_urn = f"urn:li:organization:{self.config.organization_id}"
        raw_posts = self._fetch_organization_posts(org_urn)

        posts: list[NormalizedPost] = []
        events: list[NormalizedSocialEvent] = []
        warnings: list[ImportWarning] = []
        row_count = 0

        for raw_post in raw_posts:
            post_urn = raw_post.get("id") or raw_post.get("urn")
            if not post_urn:
                warnings.append(ImportWarning(row_id="unknown", message="Post missing URN/ID"))
                continue

            post, post_events, post_warnings = self._normalize_post_with_engagement(
                raw_post, org_urn, post_urn
            )
            if post is not None:
                posts.append(post)
            events.extend(post_events)
            warnings.extend(post_warnings)
            row_count += 1 + len(post_events)

        return AdapterBatch(
            posts=posts,
            events=events,
            row_count=row_count,
            skipped_rows=0,
            warnings=warnings,
        )

    def _fetch_organization_posts(self, org_urn: str) -> list[dict[str, Any]]:
        """Fetch posts authored by the organization."""
        all_posts: list[dict[str, Any]] = []
        start = 0
        count = 25

        while len(all_posts) < self.max_posts:
            params = {
                "author": org_urn,
                "q": "author",
                "count": count,
                "start": start,
            }
            response = self._api_get(f"{_linkedin_host()}/rest/posts", params=params)
            if response is None:
                break

            elements = response.get("elements", [])
            if not elements:
                break

            all_posts.extend(elements)
            start += count

            if len(elements) < count:
                break

        return all_posts[:self.max_posts]

    def _normalize_post_with_engagement(
        self,
        raw_post: dict[str, Any],
        org_urn: str,
        post_urn: str,
    ) -> tuple[NormalizedPost | None, list[NormalizedSocialEvent], list[ImportWarning]]:
        events: list[NormalizedSocialEvent] = []
        warnings: list[ImportWarning] = []

        # Extract post URL from content or construct from URN
        post_url = self._extract_post_url(raw_post, post_urn)
        normalized_url = normalize_linkedin_post_url(post_url)
        if normalized_url is None:
            warnings.append(ImportWarning(row_id=post_urn, message="Could not normalize post URL"))
            normalized_url = post_url  # Use raw URL as fallback

        # Extract post metadata
        text_content = (
            clean_text(raw_post.get("commentary"))
            or clean_text(raw_post.get("specificContent", {}).get("com.linkedin.ugc.ShareContent", {}).get("shareCommentary", {}).get("text"))
            or ""
        )
        author_name = clean_text(raw_post.get("author", {}).get("name")) or "Organization"
        created_at = self._parse_epoch_ms(raw_post.get("createdAt")) or datetime.now(UTC)

        post = NormalizedPost(
            post_url=normalized_url,
            author_name=author_name,
            topic=text_content[:200] if text_content else "LinkedIn organization post",
            cta_url=self._extract_cta_url(raw_post),
            created_at=created_at,
            source_name="linkedin_api",
            platform_post_id=post_urn,
            platform_post_urn=post_urn,
            organization_id=self.config.organization_id,
            raw_payload_json={
                "source_name": "linkedin_api",
                "import_mode": "api",
                "post_urn": post_urn,
                "org_urn": org_urn,
                "text_content": text_content,
                "post_payload": raw_post,
            },
        )

        # Fetch engagement metrics
        metrics = self._fetch_post_metrics(post_urn)
        if metrics:
            metric_map = {
                "impressionCount": ("post_impression", "impressions"),
                "likeCount": ("post_like", "reactions"),
                "commentCount": ("post_comment", "comments"),
                "shareCount": ("post_repost", "shares"),
                "clickCount": ("post_link_click", "clicks"),
            }
            for metric_key, (event_type, column_name) in metric_map.items():
                count = metrics.get(metric_key, 0)
                if count and count > 0:
                    events.append(self._make_aggregate_event(
                        post_url=normalized_url,
                        event_type=event_type,
                        event_timestamp=created_at,
                        source_metric_count=count,
                        original_column=column_name,
                        post_urn=post_urn,
                        org_name=author_name,
                    ))

        # Fetch individual reactions
        reactions = self._fetch_reactions(post_urn)
        for idx, reaction in enumerate(reactions, start=1):
            actor_info = self._extract_actor_info(reaction)
            reaction_ts = self._parse_epoch_ms(reaction.get("created", {}).get("time")) or created_at
            events.append(NormalizedSocialEvent(
                post_url=normalized_url,
                actor_name=actor_info.get("name"),
                actor_linkedin_url=actor_info.get("profile_url"),
                actor_company_raw=actor_info.get("company"),
                event_type="post_like",
                event_timestamp=reaction_ts,
                metadata_json={
                    "source_name": "linkedin_api",
                    "import_mode": "api",
                    "actor_origin": resolve_actor_origin(
                        "linkedin_api", False, actor_info.get("name"), actor_info.get("profile_url")
                    ),
                },
                source_name="linkedin_api",
                import_mode="api",
                aggregated_import=False,
                platform_object_type="post",
                platform_object_id=post_urn,
                event_external_id=f"{post_urn}:reaction:{idx}",
                actor_external_id=actor_info.get("actor_id"),
                actor_urn=actor_info.get("actor_urn"),
                actor_headline=actor_info.get("headline"),
                actor_title=actor_info.get("title"),
                actor_company=actor_info.get("company"),
                availability_status="actor_resolved" if actor_info.get("name") else "not_exposed",
                raw_payload_json=reaction,
            ))

        # Fetch individual comments
        comments = self._fetch_comments(post_urn)
        for idx, comment in enumerate(comments, start=1):
            actor_info = self._extract_actor_info(comment)
            comment_ts = self._parse_epoch_ms(comment.get("created", {}).get("time")) or created_at
            comment_id = clean_text(comment.get("id")) or f"{post_urn}:comment:{idx}"
            comment_text = clean_text(comment.get("message", {}).get("text"))
            parent_comment = clean_text(comment.get("parentComment"))
            object_type = "reply" if parent_comment else "comment"

            event_metadata: dict[str, Any] = {
                "source_name": "linkedin_api",
                "import_mode": "api",
                "actor_origin": resolve_actor_origin(
                    "linkedin_api", False, actor_info.get("name"), actor_info.get("profile_url")
                ),
            }
            if comment_text:
                event_metadata["comment_text"] = comment_text

            events.append(NormalizedSocialEvent(
                post_url=normalized_url,
                actor_name=actor_info.get("name"),
                actor_linkedin_url=actor_info.get("profile_url"),
                actor_company_raw=actor_info.get("company"),
                event_type="post_comment",
                event_timestamp=comment_ts,
                metadata_json=event_metadata,
                source_name="linkedin_api",
                import_mode="api",
                aggregated_import=False,
                platform_object_type=object_type,
                platform_object_id=comment_id,
                parent_platform_object_id=parent_comment or post_urn,
                event_external_id=comment_id,
                actor_external_id=actor_info.get("actor_id"),
                actor_urn=actor_info.get("actor_urn"),
                actor_headline=actor_info.get("headline"),
                actor_title=actor_info.get("title"),
                actor_company=actor_info.get("company"),
                availability_status="actor_resolved" if actor_info.get("name") else "not_exposed",
                raw_payload_json=comment,
            ))

        return post, events, warnings

    def _fetch_post_metrics(self, post_urn: str) -> dict[str, Any]:
        """Fetch share statistics for a post."""
        params = {
            "q": "organizationalEntity",
            "organizationalEntity": f"urn:li:organization:{self.config.organization_id}",
            "shares[]": post_urn,
        }
        response = self._api_get(
            f"{_linkedin_host()}/v2/organizationalEntityShareStatistics",
            params=params,
        )
        if response is None:
            return {}

        elements = response.get("elements", [])
        if not elements:
            return {}

        stats = elements[0].get("totalShareStatistics", {})
        return {
            "impressionCount": stats.get("impressionCount", 0),
            "likeCount": stats.get("likeCount", 0),
            "commentCount": stats.get("commentCount", 0),
            "shareCount": stats.get("shareCount", 0),
            "clickCount": stats.get("clickCount", 0),
        }

    def _fetch_reactions(self, post_urn: str) -> list[dict[str, Any]]:
        """Fetch reactions/likes on a post."""
        all_reactions: list[dict[str, Any]] = []
        start = 0
        count = 100

        while True:
            params = {"start": start, "count": count}
            response = self._api_get(
                f"{_linkedin_host()}/v2/socialActions/{post_urn}/likes",
                params=params,
            )
            if response is None:
                break

            elements = response.get("elements", [])
            if not elements:
                break

            all_reactions.extend(elements)
            start += count

            if len(elements) < count:
                break

        return all_reactions

    def _fetch_comments(self, post_urn: str) -> list[dict[str, Any]]:
        """Fetch comments on a post."""
        all_comments: list[dict[str, Any]] = []
        start = 0
        count = 100

        while True:
            params = {"start": start, "count": count}
            response = self._api_get(
                f"{_linkedin_host()}/v2/socialActions/{post_urn}/comments",
                params=params,
            )
            if response is None:
                break

            elements = response.get("elements", [])
            if not elements:
                break

            all_comments.extend(elements)
            start += count

            if len(elements) < count:
                break

        return all_comments

    def _api_get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Make a GET request with retry and rate-limit handling."""
        for attempt in range(MAX_RETRIES):
            try:
                response = self._session.get(url, params=params, timeout=30)

                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", RATE_LIMIT_RETRY_AFTER_DEFAULT))
                    logger.warning(f"Rate limited. Retrying after {retry_after}s (attempt {attempt + 1})")
                    time.sleep(retry_after)
                    continue

                if response.status_code == 401:
                    raise ValueError(
                        "LinkedIn API returned 401 Unauthorized. "
                        "Check that LINKEDIN_ACCESS_TOKEN is valid and has required scopes."
                    )

                if response.status_code == 403:
                    logger.warning(f"LinkedIn API 403 Forbidden for {url}. Endpoint may require additional permissions.")
                    return None

                response.raise_for_status()
                return response.json()

            except requests.exceptions.Timeout:
                logger.warning(f"LinkedIn API timeout for {url} (attempt {attempt + 1})")
                if attempt == MAX_RETRIES - 1:
                    return None
            except requests.exceptions.RequestException as exc:
                logger.error(f"LinkedIn API request failed: {exc}")
                if attempt == MAX_RETRIES - 1:
                    return None

        return None

    def _extract_post_url(self, raw_post: dict[str, Any], post_urn: str) -> str:
        """Extract or construct a LinkedIn post URL."""
        # Try content URL first
        content_url = clean_text(raw_post.get("contentUrl"))
        if content_url and "linkedin.com" in content_url:
            return content_url

        # Construct from URN — extract activity ID
        urn_parts = post_urn.split(":")
        if len(urn_parts) >= 4:
            activity_id = urn_parts[-1]
            return f"https://www.linkedin.com/feed/update/urn:li:activity:{activity_id}"

        return f"https://www.linkedin.com/feed/update/{post_urn}"

    def _extract_cta_url(self, raw_post: dict[str, Any]) -> str | None:
        """Extract CTA/destination URL from post content."""
        content = raw_post.get("content", {})
        article = content.get("article", {})
        return clean_text(article.get("source")) or clean_text(article.get("url"))

    def _extract_actor_info(self, element: dict[str, Any]) -> dict[str, Any]:
        """Extract actor information from a reaction or comment element."""
        actor = element.get("actor", "")
        actor_str = str(actor) if actor else ""

        # LinkedIn returns actor as a URN string like "urn:li:person:abc123"
        actor_id = None
        actor_urn = None
        if "urn:li:" in actor_str:
            actor_urn = actor_str
            parts = actor_str.split(":")
            if len(parts) >= 4:
                actor_id = parts[-1]

        # Profile fields (may or may not be populated depending on permissions)
        name = clean_text(element.get("actorName"))
        profile_url = None
        if actor_id:
            profile_url = f"https://www.linkedin.com/in/{actor_id}"

        return {
            "actor_id": actor_id,
            "actor_urn": actor_urn,
            "name": name,
            "profile_url": profile_url,
            "headline": clean_text(element.get("actorHeadline")),
            "title": clean_text(element.get("actorTitle")),
            "company": clean_text(element.get("actorOrganization")),
        }

    def _make_aggregate_event(
        self,
        post_url: str,
        event_type: str,
        event_timestamp: datetime,
        source_metric_count: int,
        original_column: str,
        post_urn: str,
        org_name: str,
    ) -> NormalizedSocialEvent:
        return NormalizedSocialEvent(
            post_url=post_url,
            actor_name=None,
            actor_linkedin_url=None,
            actor_company_raw=org_name,
            event_type=event_type,
            event_timestamp=event_timestamp,
            metadata_json={
                "source_name": "linkedin_api",
                "import_mode": "api",
                "aggregated_import": True,
                "source_metric_count": source_metric_count,
                "original_columns": [original_column],
                "actor_origin": "aggregate_unknown",
            },
            source_name="linkedin_api",
            import_mode="api",
            aggregated_import=True,
            platform_object_type="post",
            platform_object_id=post_urn,
            event_external_id=f"{post_urn}:metric:{original_column}",
            availability_status="aggregate_only",
            raw_payload_json={"metric_name": original_column, "metric_count": source_metric_count},
        )

    def _parse_epoch_ms(self, value: Any) -> datetime | None:
        if value is None:
            return None
        try:
            ts = int(value)
            return datetime.fromtimestamp(ts / 1000, tz=UTC)
        except (TypeError, ValueError):
            return parse_datetime(value)


class SinglePostLinkedInAPIAdapter(OfficialLinkedInAPIAdapter):
    """Fetch engagement data for a single post by URN."""

    def __init__(
        self,
        post_urn: str,
        organization_id: str | None = None,
        access_token: str | None = None,
    ) -> None:
        super().__init__(organization_id=organization_id, access_token=access_token, max_posts=1)
        self.post_urn = post_urn

    def collect(self) -> AdapterBatch:
        org_urn = f"urn:li:organization:{self.config.organization_id}"
        # Fetch the single post by URN
        response = self._api_get(f"{_linkedin_host()}/rest/posts/{self.post_urn}")
        if response is None:
            return AdapterBatch(posts=[], events=[], row_count=0, skipped_rows=1,
                              warnings=[ImportWarning(row_id=self.post_urn, message="Failed to fetch post")])

        post, events, warnings = self._normalize_post_with_engagement(response, org_urn, self.post_urn)
        posts = [post] if post else []
        return AdapterBatch(
            posts=posts,
            events=events,
            row_count=1 + len(events),
            skipped_rows=0,
            warnings=warnings,
        )
