from app.search import parse_search_results


def test_parser_keeps_distinct_business_listings_on_same_directory_host():
    html = """
    <div class="result">
      <a class="result__a" href="https://www.yelp.com/biz/alpha-plumbing">Alpha Plumbing</a>
      <a class="result__snippet">Plumbing services</a>
    </div>
    <div class="result">
      <a class="result__a" href="https://www.yelp.com/biz/bravo-electric">Bravo Electric</a>
      <a class="result__snippet">Electrical services</a>
    </div>
    """
    results = parse_search_results(html, limit=10)
    assert len(results) == 2
    assert {item["title"] for item in results} == {"Alpha Plumbing", "Bravo Electric"}


def test_parser_deduplicates_tracking_variants_of_same_listing():
    html = """
    <div class="result">
      <a class="result__a" href="https://www.yelp.com/biz/alpha-plumbing?utm_source=search">Alpha Plumbing</a>
    </div>
    <div class="result">
      <a class="result__a" href="https://www.yelp.com/biz/alpha-plumbing?campaign=other">Alpha Plumbing duplicate</a>
    </div>
    """
    results = parse_search_results(html, limit=10)
    assert len(results) == 1


import asyncio

import app.search as search_module
from app.search import generate_search_queries, multi_query_search, normalize_business_domain


def test_query_builder_generates_location_and_market_variations():
    queries = generate_search_queries(
        category="Plumbing contractors",
        city="New York",
        country="United States",
        market_type="B2B",
        keywords="commercial projects",
    )
    assert 5 <= len(queries) <= 8
    assert any("New York United States" in query for query in queries)
    assert any("commercial projects" in query for query in queries)
    assert any("directory" in query for query in queries)
    assert any("list of" in query for query in queries)


def test_normalize_business_domain_removes_www():
    assert normalize_business_domain("https://www.example.co.uk/contact") == "example.co.uk"
    assert normalize_business_domain("javascript:alert(1)") is None


def test_multi_query_search_deduplicates_domains_and_skips_directories(monkeypatch):
    calls = []

    async def fake_search_web(query, limit, country):
        calls.append(query)
        if len(calls) == 1:
            return [
                {"title": "Alpha", "url": "https://www.alpha.example/", "content": "A"},
                {"title": "Directory", "url": "https://yelp.com/biz/alpha", "content": "B"},
            ]
        return [
            {"title": "Alpha duplicate", "url": "https://alpha.example/contact", "content": "C"},
            {"title": "Bravo", "url": "https://bravo.example/", "content": "D"},
        ]

    async def no_delay(_seconds):
        return None

    monkeypatch.setattr(search_module, "search_web", fake_search_web)
    monkeypatch.setattr(search_module.asyncio, "sleep", no_delay)
    results = asyncio.run(search_module.multi_query_search(
        category="Plumbing contractors",
        city="New York",
        country="United States",
        market_type="B2B",
        keywords="",
        limit=10,
    ))
    assert len(calls) >= 2
    assert [row["title"] for row in results] == ["Alpha", "Bravo"]
