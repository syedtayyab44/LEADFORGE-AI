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
