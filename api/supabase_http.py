"""HTTP client factory for Supabase with optional fixed-address resolution."""

from __future__ import annotations

from urllib.parse import urlsplit

import httpcore
import httpx

from config import get_settings


class _FixedHostBackend(httpcore.AsyncNetworkBackend):
    def __init__(self, hostname: str, address: str) -> None:
        self._hostname = hostname.casefold()
        self._address = address
        self._inner = httpcore.AnyIOBackend()

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ):
        target = (
            self._address
            if host.casefold() == self._hostname
            else host
        )
        return await self._inner.connect_tcp(
            target,
            port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )


class _FixedHostTransport(httpx.AsyncHTTPTransport):
    def __init__(self, hostname: str, address: str) -> None:
        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=httpx.create_ssl_context(),
            network_backend=_FixedHostBackend(hostname, address),
        )


def create_supabase_client(
    *,
    timeout: float = 15.0,
) -> httpx.AsyncClient:
    settings = get_settings()
    address = (settings.supabase_connect_ip or "").strip()
    hostname = urlsplit(settings.supabase_url).hostname
    if not address or not hostname:
        return httpx.AsyncClient(timeout=timeout)
    return httpx.AsyncClient(
        timeout=timeout,
        transport=_FixedHostTransport(hostname, address),
    )
