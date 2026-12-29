import assert from "node:assert/strict";
import { evidenceScore, verifiedContact } from "./scoring.mjs";

const full = {
  websiteReachable: true, officialEmail: true, emailSyntaxValid: true,
  mxPresent: true, officialPhone: true, sourceRetained: true, contactPageChecked: true,
};
assert.equal(evidenceScore(full), 100);
assert.equal(verifiedContact(full), true);
assert.equal(verifiedContact({ ...full, officialEmail: false }), false);
assert.equal(evidenceScore({}), 0);
console.log("JavaScript scoring tests passed");
