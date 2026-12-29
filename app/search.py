from urllib.parse import parse_qs, unquote, urljoin, urlparse
from xml.etree import ElementTree

import httpx
from bs4 import BeautifulSoup

DDG_HTML_URL = "https://html.duckduckgo.com/html/"
BING_RSS_URL = "https://www.bing.com/search"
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


def _unique_append(results: list[dict], seen: set[str], title: str, href: str, snippet: str, base_url: str, limit: int) -> None:
    url = _clean_result_url(href, base_url)
    if not url:
        return
    parsed = urlparse(url)
    host = parsed.netloc.lower().removeprefix("www.")
    # Preserve distinct business listings on shared directories (e.g. /biz/name).
    # Ignore query strings so tracking variants do not create duplicate records.
    path = parsed.path.rstrip("/") or "/"
    key = host + path
    if key in seen:
        return
    seen.add(key)
    results.append({"title": title.strip(), "url": url, "content": snippet.strip()})


def parse_search_results(html: str, limit: int = 20) -> list[dict]:
    """Convert DuckDuckGo HTML result markup into clean, deduplicated links."""
    soup = BeautifulSoup(html or "", "html.parser")
    results: list[dict] = []
    seen: set[str] = set()
    cap = max(1, min(int(limit), 100))
    for item in soup.select(".result"):
        link = item.select_one(".result__a")
        if not link:
            continue
        snippet_node = item.select_one(".result__snippet")
        _unique_append(results, seen, link.get_text(" ", strip=True), link.get("href", ""),
                       snippet_node.get_text(" ", strip=True) if snippet_node else "",
                       DDG_HTML_URL, cap)
        if len(results) >= cap:
            break
    return results


def parse_bing_rss_results(xml: str, limit: int = 20) -> list[dict]:
    """Parse Bing's public RSS search response with Python's standard library."""
    try:
        root = ElementTree.fromstring(xml or "<rss/>")
    except ElementTree.ParseError:
        return []
    results: list[dict] = []
    seen: set[str] = set()
    cap = max(1, min(int(limit), 100))
    for item in root.findall(".//item"):
        title = item.findtext("title", default="")
        href = item.findtext("link", default="")
        snippet = item.findtext("description", default="")
        _unique_append(results, seen, title, href, snippet, BING_RSS_URL, cap)
        if len(results) >= cap:
            break
    return results


async def search_web(query: str, limit: int = 20, country: str = "Pakistan") -> list[dict]:
    """Collect multiple public-search pages and merge providers up to the requested cap.

    Public HTML/RSS endpoints can throttle or return fewer results than requested;
    callers must treat the cap as a maximum, never a guaranteed result count.
    """
    cap = max(1, min(int(limit), 100))
    timeout = httpx.Timeout(20.0, connect=8.0)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/rss+xml,application/xml",
        "Accept-Language": "en-US,en;q=0.9",
    }
    locale_by_country = {
        "Pakistan": "pk-en", "United Kingdom": "uk-en", "United States": "us-en",
        "India": "in-en", "United Arab Emirates": "ae-en", "Canada": "ca-en",
        "Australia": "au-en", "Saudi Arabia": "sa-en", "Germany": "de-de",
        "France": "fr-fr", "Singapore": "sg-en", "Worldwide": "wt-wt",
    }
    locale = locale_by_country.get(country, "wt-wt")
    errors: list[str] = []
    results: list[dict] = []
    seen: set[str] = set()

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
        # DuckDuckGo HTML uses the "s" offset for subsequent result pages.
        for offset in range(0, cap, 30):
            try:
                response = await client.get(
                    DDG_HTML_URL, params={"q": query, "kl": locale, "s": offset}
                )
                response.raise_for_status()
                page = parse_search_results(response.text, cap)
                before = len(results)
                for item in page:
                    _unique_append(
                        results, seen, item["title"], item["url"], item["content"],
                        DDG_HTML_URL, cap
                    )
                    if len(results) >= cap:
                        break
                if len(results) >= cap:
                    break
                if not page or len(results) == before:
                    break
            except httpx.HTTPError as exc:
                errors.append(f"DuckDuckGo page {offset // 30 + 1}: {type(exc).__name__}")
                break

        # Supplement DDG with Bing even when DDG returns a partial page.
        if len(results) < cap:
            try:
                response = await client.get(
                    BING_RSS_URL, params={"format": "rss", "q": query}
                )
                response.raise_for_status()
                bing = parse_bing_rss_results(response.text, cap)
                for item in bing:
                    _unique_append(
                        results, seen, item["title"], item["url"], item["content"],
                        BING_RSS_URL, cap
                    )
                    if len(results) >= cap:
                        break
            except httpx.HTTPError as exc:
                errors.append(f"Bing RSS: {type(exc).__name__}")

    if results:
        return results[:cap]
    detail = "; ".join(errors) if errors else "providers returned no parseable results"
    raise RuntimeError("Public search temporarily unavailable (" + detail + "). Retry shortly.")
