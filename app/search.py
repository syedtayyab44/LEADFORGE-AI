import httpx
from .config import get_settings

class SearchConfigurationError(RuntimeError):
    pass

async def search_web(query: str, limit: int = 20) -> list[dict]:
    s = get_settings()
    timeout = httpx.Timeout(s.search_timeout_seconds)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        if s.search_provider.lower() == "tavily":
            if not s.tavily_api_key:
                raise SearchConfigurationError("Set TAVILY_API_KEY in .env or choose another search provider.")
            r = await client.post("https://api.tavily.com/search", json={
                "api_key": s.tavily_api_key, "query": query, "search_depth": "advanced",
                "max_results": min(limit, 20), "include_answer": False
            })
            r.raise_for_status()
            return [{"title": x.get("title",""), "url": x.get("url",""), "content": x.get("content","")}
                    for x in r.json().get("results", [])]
        if s.search_provider.lower() == "serpapi":
            if not s.serpapi_api_key:
                raise SearchConfigurationError("Set SERPAPI_API_KEY in .env or choose another search provider.")
            r = await client.get("https://serpapi.com/search.json", params={
                "engine": "google", "q": query, "api_key": s.serpapi_api_key, "num": min(limit, 100)
            })
            r.raise_for_status()
            return [{"title": x.get("title",""), "url": x.get("link",""), "content": x.get("snippet","")}
                    for x in r.json().get("organic_results", [])]
    raise SearchConfigurationError("SEARCH_PROVIDER must be tavily or serpapi.")
