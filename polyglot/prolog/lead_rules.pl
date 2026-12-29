% Evidence rules are deliberately separate from predicted sales outcomes.
evidence_points(website, 35).
evidence_points(official_email, 30).
evidence_points(official_phone, 15).
evidence_points(source_retained, 10).
evidence_points(contact_page, 10).

evidence_score(Flags, Score) :-
    findall(P, (member(F, Flags), evidence_points(F, P)), Points),
    sum_list(Points, Raw),
    Score is min(100, Raw).

verified_contact(Flags) :-
    member(website, Flags),
    member(official_email, Flags),
    member(email_syntax_valid, Flags),
    member(mx_present, Flags).

:- begin_tests(lead_rules).
test(full_score) :-
    evidence_score([website, official_email, official_phone, source_retained, contact_page], 100).
test(no_verified_contact_without_official_email, [fail]) :-
    verified_contact([website, email_syntax_valid, mx_present]).
:- end_tests(lead_rules).
