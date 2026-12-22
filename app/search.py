from urllib.parse import parse_qs, unquote, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

DDG_HTML_URL = "https://html.duckduckgo.com/html/"
USER_AGENT = "Mozilla/5.0 (compatible; LEADFORGE-AI/1.1; +https://github.com/syedtayyab44/LEADFORGE-AI)"


def _clean_result_url(href: str, base_url: str = DDG_HTML_URL) -> str | None:
    if not href:
        return None
    absolute = urljoin(base_url, href.strip())
    parsed = urlparse(absolute)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [None])[0]
        if target:
            absolute = unquote(target)
    parsed = urlparse(absolute)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    if parsed.username or parsed.password:
        return None
    return absolute.split("#", 1)[0]


def parse_search_results(html: str, limit: int = 20) -> list[dict]:
    """Convert DuckDuckGo HTML result markup into clean, deduplicated links."""
    soup = BeautifulSoup(html or "", "html.parser")
    results: list[dict] = []
    seen: set[str] = set()
    for item in soup.select(".result"):
        link = item.select_one(".result__a")
        if not link:
            continue
        url = _clean_result_url(link.get("href", ""))
        if not url:
            continue
        host = urlparse(url).netloc.lower().removeprefix("www.")
        if host in seen:
            continue
        seen.add(host)
        snippet_node = item.select_one(".result__snippet")
        results.append({
            "title": link.get_text(" ", strip=True),
            "url": url,
            "content": snippet_node.get_text(" ", strip=True) if snippet_node else "",
        })
        if len(results) >= max(1, min(int(limit), 100)):
            break
    return results


async def search_web(query: str, limit: int = 20) -> list[dict]:
    """Best-effort public web search. No paid API key or account is required.

    Public search engines can throttle automated requests; callers should treat
    an empty result set as a temporary search limitation, not proof no businesses exist.
    """
    timeout = httpx.Timeout(20.0, connect=8.0)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    }
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
        response = await client.get(DDG_HTML_URL, params={"q": query, "kl": "pk-en"})
        response.raise_for_status()
        results = parse_search_results(response.text, limit)
        if not results:
            raise RuntimeError("Public search returned no parseable results. Try again later or narrow the search.")
        return results
