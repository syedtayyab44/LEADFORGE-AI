#[derive(Clone, Copy, Debug, Default)]
pub struct Evidence {
    pub website_reachable: bool,
    pub official_email: bool,
    pub email_syntax_valid: bool,
    pub mx_present: bool,
    pub official_phone: bool,
    pub source_retained: bool,
    pub contact_page_checked: bool,
}

pub fn evidence_score(e: Evidence) -> u8 {
    let score = 35 * e.website_reachable as u8
        + 30 * (e.official_email && e.email_syntax_valid && e.mx_present) as u8
        + 15 * e.official_phone as u8
        + 10 * e.source_retained as u8
        + 10 * e.contact_page_checked as u8;
    score.min(100)
}

pub fn verified_contact(e: Evidence) -> bool {
    e.website_reachable && e.official_email && e.email_syntax_valid && e.mx_present
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn complete_evidence_scores_one_hundred() {
        assert_eq!(evidence_score(Evidence {
            website_reachable: true, official_email: true, email_syntax_valid: true,
            mx_present: true, official_phone: true, source_retained: true,
            contact_page_checked: true,
        }), 100);
    }
    #[test]
    fn mx_does_not_verify_an_email_without_official_site_evidence() {
        let e = Evidence { website_reachable: true, email_syntax_valid: true, mx_present: true, ..Default::default() };
        assert!(!verified_contact(e));
    }
}
