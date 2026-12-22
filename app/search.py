import httpx
from bs4 import BeautifulSoup
from .config import get_settings

class SearchConfigurationError(RuntimeError):
    pass

async def search_web(query: str, limit: int = 20) -> list[dict]:
    """Best-effort public web search without requiring a paid API key."""
    settings = get_settings()
    timeout = httpx.Timeout(settings.search_timeout_seconds)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; LeadForgeAI/1.0)"}
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
        response = await client.get("https://html.duckduckgo.com/html/", params={"q": query})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        results = []
        for item in soup.select(".result"):
            link = item.select_one(".result__a")
            if not link:
                continue
            url = link.get("href", "")
            if not url.startswith(("http://", "https://")):
                continue
            snippet_node = item.select_one(".result__snippet")
            results.append({
                "title": link.get_text(" ", strip=True),
                "url": url,
                "content": snippet_node.get_text(" ", strip=True) if snippet_node else ""
            })
            if len(results) >= min(limit, 100):
                break
        return results
