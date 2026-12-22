from app.verify import extract_email, verification_status

def test_extract_email_only_from_evidence():
    assert extract_email("Contact team@example.com for details") == "team@example.com"
    assert extract_email("No contact listed") is None

def test_status_requires_all_checks():
    assert verification_status(True, True, True, True) == "verified_contact"
    assert verification_status(False, True, True, True) == "unverified"
    assert verification_status(True, True, True, False) == "unverified"

from app.search import parse_search_results


def test_parse_duckduckgo_redirect_and_deduplicate_domain():
    html = """
    <div class="result">
      <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fabout&rut=x">Example Business</a>
      <a class="result__snippet">A local business in Lahore.</a>
    </div>
    <div class="result">
      <a class="result__a" href="https://www.example.com/contact">Duplicate domain</a>
      <a class="result__snippet">Duplicate.</a>
    </div>
    <div class="result">
      <a class="result__a" href="https://another.example.org/">Another Business</a>
    </div>
    """
    rows = parse_search_results(html, limit=10)
    assert len(rows) == 2
    assert rows[0]["url"] == "https://example.com/about"
    assert rows[0]["title"] == "Example Business"
    assert rows[0]["content"] == "A local business in Lahore."


def test_parse_search_results_rejects_non_http_links():
    html = '<div class="result"><a class="result__a" href="javascript:alert(1)">Bad</a></div>'
    assert parse_search_results(html, limit=5) == []


from app.search import parse_bing_rss_results


def test_parse_bing_rss_results_and_deduplicate():
    xml = """
    <rss><channel>
      <item><title>Local shop</title><link>https://shop.example.pk/</link><description>Independent shop in Lahore.</description></item>
      <item><title>Duplicate</title><link>https://www.shop.example.pk/contact</link><description>Duplicate host.</description></item>
      <item><title>Another shop</title><link>https://another.example.pk/</link><description>Another business.</description></item>
    </channel></rss>
    """
    rows = parse_bing_rss_results(xml, limit=10)
    assert len(rows) == 2
    assert rows[0]["title"] == "Local shop"
    assert rows[0]["content"] == "Independent shop in Lahore."
    assert rows[1]["url"] == "https://another.example.pk/"
