from app.verify import extract_email, verification_status

def test_extract_email_only_from_evidence():
    assert extract_email("Contact team@example.com for details") == "team@example.com"
    assert extract_email("No contact listed") is None

def test_status_requires_all_checks():
    assert verification_status(True, True, True, True) == "verified_contact"
    assert verification_status(False, True, True, True) == "unverified"
    assert verification_status(True, True, True, False) == "unverified"
