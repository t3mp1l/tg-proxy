"""Async client for the external Marzban API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

from aiohttp import ClientSession, ClientTimeout

from bot.config import settings


class MarzbanError(RuntimeError):
    """Raised when Marzban API returns an unexpected response."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(slots=True)
class MarzbanUserInfo:
    username: str
    subscription_url: str
    raw: dict[str, Any]


class MarzbanClient:
    def __init__(self) -> None:
        self._base_url = settings.marzban_base_url.rstrip("/")
        self._username = settings.marzban_username
        self._password = settings.marzban_password
        self._timeout = ClientTimeout(total=settings.marzban_timeout_seconds)
        self._subscription_base = settings.marzban_subscription_base_url.rstrip("/")
        self._username_prefix = settings.marzban_username_prefix
        self._inbound_tag = settings.marzban_inbound_tag.strip()
        self._token: str | None = None
        self._token_expires_at: datetime | None = None

    def is_configured(self) -> bool:
        return bool(self._base_url and self._username and self._password)

    def build_username(self, telegram_id: int) -> str:
        return f"{self._username_prefix}{telegram_id}"

    async def create_user(
        self,
        telegram_id: int,
        expires_at: datetime,
    ) -> MarzbanUserInfo:
        username = self.build_username(telegram_id)
        payload = self._build_user_payload(username, expires_at, status="active")
        try:
            raw = await self._request("POST", "/api/user", json=payload)
        except MarzbanError as exc:
            if exc.status_code != 409:
                raise
            raw = await self.update_user_expiry(telegram_id, expires_at)
        return MarzbanUserInfo(
            username=username,
            subscription_url=await self.get_subscription_url(telegram_id),
            raw=raw,
        )

    async def update_user_expiry(
        self,
        telegram_id: int,
        expires_at: datetime,
    ) -> dict[str, Any]:
        username = self.build_username(telegram_id)
        payload = self._build_user_payload(username, expires_at, status="active")
        return await self._request("PUT", f"/api/user/{quote(username)}", json=payload)

    async def disable_user(self, telegram_id: int) -> dict[str, Any]:
        username = self.build_username(telegram_id)
        return await self._request(
            "PUT",
            f"/api/user/{quote(username)}",
            json={"status": "disabled"},
        )

    async def get_subscription_url(self, telegram_id: int) -> str:
        username = self.build_username(telegram_id)
        raw = await self._request("GET", f"/api/user/{quote(username)}")
        return self._extract_subscription_url(raw, username)

    async def get_user(self, telegram_id: int) -> dict[str, Any]:
        username = self.build_username(telegram_id)
        return await self._request("GET", f"/api/user/{quote(username)}")

    def _build_user_payload(
        self,
        username: str,
        expires_at: datetime,
        *,
        status: str,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "username": username,
            "status": status,
            "expire": self._to_unix_timestamp(expires_at),
            "data_limit": 0,
            "data_limit_reset_strategy": "no_reset",
            "note": f"Telegram user {username}",
            "proxies": {"vless": {}},
        }
        if self._inbound_tag:
            payload["inbounds"] = {"vless": [self._inbound_tag]}
        return payload

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        if not self.is_configured():
            raise MarzbanError("Marzban is not configured")

        token = await self._get_token()
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {token}"
        url = f"{self._base_url}{path}"

        async with ClientSession(timeout=self._timeout) as session:
            async with session.request(method, url, headers=headers, **kwargs) as response:
                if response.status >= 400:
                    body = await response.text()
                    raise MarzbanError(
                        f"Marzban API {method} {path} failed with {response.status}: {body}",
                        status_code=response.status,
                    )
                data = await response.json()

        if not isinstance(data, dict):
            raise MarzbanError(
                f"Marzban API {method} {path} returned non-object JSON: {data!r}"
            )
        return data

    async def _get_token(self) -> str:
        now = datetime.now(UTC)
        if self._token and self._token_expires_at and now < self._token_expires_at:
            return self._token

        url = f"{self._base_url}/api/admin/token"
        form_data = {
            "grant_type": "password",
            "username": self._username,
            "password": self._password,
        }
        async with ClientSession(timeout=self._timeout) as session:
            async with session.post(url, data=form_data) as response:
                if response.status >= 400:
                    body = await response.text()
                    raise MarzbanError(
                        f"Marzban auth failed with {response.status}: {body}",
                        status_code=response.status,
                    )
                data = await response.json()

        access_token = data.get("access_token")
        if not access_token:
            raise MarzbanError("Marzban auth response does not contain access_token")

        self._token = access_token
        self._token_expires_at = now + timedelta(
            seconds=settings.marzban_access_token_ttl_seconds
        )
        return access_token

    def _extract_subscription_url(self, raw: dict[str, Any], username: str) -> str:
        links = raw.get("links") if isinstance(raw.get("links"), dict) else {}
        candidates = (
            raw.get("subscription_url"),
            raw.get("subscription-link"),
            raw.get("subscription"),
            links.get("subscription"),
        )
        for candidate in candidates:
            if isinstance(candidate, str) and candidate.strip():
                return candidate

        token = raw.get("subscription_token") or raw.get("token")
        if self._subscription_base and isinstance(token, str) and token.strip():
            return f"{self._subscription_base}/{token}"
        if self._subscription_base:
            return f"{self._subscription_base}/{quote(username)}"

        raise MarzbanError(
            "Marzban response does not contain subscription URL and "
            "MARZBAN_SUBSCRIPTION_BASE_URL is not configured"
        )

    @staticmethod
    def _to_unix_timestamp(value: datetime) -> int:
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return int(value.timestamp())


marzban_client = MarzbanClient()
