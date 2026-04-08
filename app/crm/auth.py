from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

import requests

logger = logging.getLogger(__name__)


@dataclass
class OAuthToken:
    access_token: str
    expires_at: float  # epoch seconds
    instance_url: str | None = None  # Salesforce-specific


class SalesforceAuth:
    """Manages Salesforce OAuth 2.0 Client Credentials flow with auto-refresh."""

    TOKEN_BUFFER_SECONDS = 120  # refresh 2 min before expiry

    def __init__(self, client_id: str, client_secret: str, domain: str = "login.salesforce.com") -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._domain = domain
        self._token: OAuthToken | None = None

    @property
    def token_url(self) -> str:
        return f"https://{self._domain}/services/oauth2/token"

    def get_token(self) -> OAuthToken:
        if self._token and time.time() < (self._token.expires_at - self.TOKEN_BUFFER_SECONDS):
            return self._token
        return self._refresh()

    def _refresh(self) -> OAuthToken:
        logger.info("Refreshing Salesforce access token via client_credentials grant")
        resp = requests.post(
            self.token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
            timeout=30,
        )
        resp.raise_for_status()
        body = resp.json()

        self._token = OAuthToken(
            access_token=body["access_token"],
            instance_url=body.get("instance_url"),
            expires_at=time.time() + int(body.get("expires_in", 7200)),
        )
        logger.info("Salesforce token refreshed; instance_url=%s", self._token.instance_url)
        return self._token

    def get_headers(self) -> dict[str, str]:
        token = self.get_token()
        return {"Authorization": f"Bearer {token.access_token}"}

    def get_instance_url(self) -> str:
        token = self.get_token()
        if not token.instance_url:
            raise RuntimeError("Salesforce instance_url not available; authenticate first")
        return token.instance_url


class HubSpotAuth:
    """Manages HubSpot OAuth 2.0 token refresh, or uses a static Private App token."""

    TOKEN_BUFFER_SECONDS = 120

    def __init__(
        self,
        access_token: str | None = None,
        refresh_token: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
    ) -> None:
        self._static_token = access_token
        self._refresh_token = refresh_token
        self._client_id = client_id
        self._client_secret = client_secret
        self._token: OAuthToken | None = None

        if self._static_token and not self._refresh_token:
            # Private App token - never expires
            self._token = OAuthToken(
                access_token=self._static_token,
                expires_at=float("inf"),
            )

    def get_token(self) -> OAuthToken:
        if self._token and time.time() < (self._token.expires_at - self.TOKEN_BUFFER_SECONDS):
            return self._token
        if self._refresh_token and self._client_id and self._client_secret:
            return self._refresh()
        if self._static_token:
            self._token = OAuthToken(access_token=self._static_token, expires_at=float("inf"))
            return self._token
        raise RuntimeError("No valid HubSpot credentials configured")

    def _refresh(self) -> OAuthToken:
        logger.info("Refreshing HubSpot access token via refresh_token grant")
        resp = requests.post(
            "https://api.hubapi.com/oauth/v1/token",
            data={
                "grant_type": "refresh_token",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "refresh_token": self._refresh_token,
            },
            timeout=30,
        )
        resp.raise_for_status()
        body = resp.json()

        self._token = OAuthToken(
            access_token=body["access_token"],
            expires_at=time.time() + int(body.get("expires_in", 21600)),
        )
        # HubSpot issues a new refresh token on each refresh
        if "refresh_token" in body:
            self._refresh_token = body["refresh_token"]

        logger.info("HubSpot token refreshed")
        return self._token

    def get_headers(self) -> dict[str, str]:
        token = self.get_token()
        return {"Authorization": f"Bearer {token.access_token}"}
