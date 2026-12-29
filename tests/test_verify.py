from types import SimpleNamespace

from app.net import is_public_http_url\nfrom app.main import csv_safe, evidence_score, opportunity_score
from app.schemas import LeadRunRequest
from app.search import parse_bing_rss_results, parse_search_results
from app.verify import email_check_status, extract_email, verification_status
from app.locations import cities_for_country


def test_extract_email_only_from_evidence():
    assert extract_email("Contact team@example.com for details") == "team@example.com"
    assert extract_email("No contact listed") is None


def test_status_requires_all_checks():
    assert verification_status(True, True, True, True) == "verified_contact"
    assert verification_status(False, True, True, True) == "unverified"
    assert verification_status(True, True, True, False) == "unverified"


def test_email_status_never_claims_mailbox_verification():
    assert email_check_status("info@example.com", True, True) == "mx_ok_mailbox_not_checked"
    assert email_check_status("info@example.com", True, False) == "mx_missing"
    assert email_check_status(None, False, False) == "no_public_email"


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


def test_opportunity_and_evidence_scores_are_bounded_and_distinct():
    weak = SimpleNamespace(
        website=None, website_ok=False, email=None, phone=None, confidence=0.0,
        email_from_official_site=False, email_syntax_ok=False, mx_ok=False,
        phone_status="not_found", source_url="", contact_pages=None,
    )
    strong = SimpleNamespace(
        website="https://example.com", website_ok=True, email="info@example.com",
        phone="+1 555 0100", confidence=1.0, email_from_official_site=True,
        email_syntax_ok=True, mx_ok=True,
        phone_status="published_on_official_website_unverified",
        source_url="https://example.com", contact_pages="https://example.com/contact",
    )
    assert opportunity_score(weak) > opportunity_score(strong)
    assert 0 <= opportunity_score(weak) <= 100
    assert 0 <= opportunity_score(strong) <= 100
    score, reasons = evidence_score(strong)
    assert score == 100
    assert "MX checks" in reasons


def test_icp_request_fields_and_blank_location_are_supported():
    request = LeadRunRequest(
        category="Solar installers",
        market_type="B2B",
        country="United Kingdom",
        city="",
        employee_range="11-50",
        revenue_range="$1M-$10M",
        company_type="Private",
        buyer_role="Operations Director",
        use_case="AI automation",
    )
    assert request.full_location == "United Kingdom"
    assert request.employee_range == "11-50"
    assert request.market_type == "B2B"


def test_csv_formula_injection_is_neutralized():
    assert csv_safe("=HYPERLINK('x')").startswith("'=")
    assert csv_safe("normal company") == "normal company"


def test_country_city_directory_is_country_scoped():
    assert "Lahore" in cities_for_country("Pakistan")
    assert "London" in cities_for_country("United Kingdom")
    assert "Dubai" in cities_for_country("United Arab Emirates")
    assert "Lahore" not in cities_for_country("United Kingdom")
    assert cities_for_country("Unknown Country") == []
    assert "Singapore" in cities_for_country("Worldwide")

\n\ndef test_private_and_local_network_targets_are_rejected():
    assert not is_public_http_url("http://127.0.0.1/admin")
    assert not is_public_http_url("http://10.0.0.8/")
    assert not is_public_http_url("http://192.168.1.1/")
    assert not is_public_http_url("http://localhost/")
    assert not is_public_http_url("file:///etc/passwd")
    assert not is_public_http_url("http://user:pass@example.com/")
