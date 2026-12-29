export function evidenceScore(e) {
  const score =
    (e.websiteReachable ? 35 : 0) +
    (e.officialEmail && e.emailSyntaxValid && e.mxPresent ? 30 : 0) +
    (e.officialPhone ? 15 : 0) +
    (e.sourceRetained ? 10 : 0) +
    (e.contactPageChecked ? 10 : 0);
  return Math.max(0, Math.min(100, score));
}

export function verifiedContact(e) {
  return Boolean(e.websiteReachable && e.officialEmail && e.emailSyntaxValid && e.mxPresent);
}
