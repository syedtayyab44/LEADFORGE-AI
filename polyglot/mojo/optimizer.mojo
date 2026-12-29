# Experimental numeric kernel. Not wired into production until compiler parity CI exists.
fn evidence_score(
    website: Bool,
    official_email: Bool,
    syntax_valid: Bool,
    mx_present: Bool,
    official_phone: Bool,
    source_retained: Bool,
    contact_page_checked: Bool,
) -> Int:
    var score = 0
    if website:
        score += 35
    if official_email and syntax_valid and mx_present:
        score += 30
    if official_phone:
        score += 15
    if source_retained:
        score += 10
    if contact_page_checked:
        score += 10
    return min(100, score)

fn main():
    print(evidence_score(True, True, True, True, True, True, True))
