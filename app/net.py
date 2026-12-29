"""Outbound URL safety helpers."""
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpx

REDIRECT_STATUSES = {301, 302, 303, 307, 308}


def is_public_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.username or parsed.password:
            return False
        host = parsed.hostname.rstrip(".").lower()
        if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
            return False
        try:
            addresses = {ipaddress.ip_address(host)}
        except ValueError:
            addresses = {
                ipaddress.ip_address(info[4][0])
                for info in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
            }
        return bool(addresses) and all(address.is_global for address in addresses)
    except (ValueError, OSError, UnicodeError):
        return False


async def safe_get(client: httpx.AsyncClient, url: str, max_redirects: int = 5) -> httpx.Response:
    """GET a public URL, validating every redirect destination."""
    current = url
    for hop in range(max_redirects + 1):
        if not is_public_http_url(current):
            raise ValueError("Blocked non-public or invalid URL")
        response = await client.get(current, follow_redirects=False)
        if response.status_code not in REDIRECT_STATUSES:
            return response
        location = response.headers.get("location")
        if not location or hop >= max_redirects:
            return response
        current = urljoin(str(response.url), location)
    raise ValueError("Too many redirects")
