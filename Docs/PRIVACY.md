# Privacy implementation and demonstration checks

This app is a synthetic demonstration. These controls demonstrate SDK mechanics; they do not establish BT production compliance or replace BT's own review of its data collection and retention choices.

| Surface | Replay behavior | Event behavior |
| --- | --- | --- |
| Static headings, CTA labels, guidance | Explicitly unmasked | Only developer-authored control IDs and semantic screen names |
| Editable identity/company/contact/payment fields | Explicitly blocked; conservative text masking also applies | Input text is never passed to tracking; custom-event allowlist removes unknown keys |
| Balance, account display, beneficiary and document contents | Sensitive labels explicitly blocked | Never collected; amount uses a categorical band |
| Video/liveness, PIN, SMS/email verification and authorization | Recording stopped before restricted content is rendered; resumes after removing it | Only step/action/outcome, never secrets or biometric data |
| Network request/response data | Web view capture off | Network autocapture off; no URLs, bodies or response payloads |
| Feedback | Only fixed synthetic choices | Controlled synthetic comments; no arbitrary user text input |

Analytics tracking options disable IP-address and IDFV collection. The outgoing event plugin sets IP to `0.0.0.0` and removes advertising/vendor identifiers. No ATT permission or advertising identifier is requested. The SDK still needs an opaque device ID for anonymous sessions and stitching.

`EventPolicy` is a deny-by-default event-property boundary. SDK autocapture text, hierarchy and AX labels are removed; only safe `demo.*` identifiers survive. The genuine SDK `[Amplitude] Session Replay ID` property is preserved to maintain linkage. The plugin never creates that property for backfilled data.

Conservative masking remains enabled with replay remote overrides off for this controlled demonstration. Collection rate is 100% for a small demo, not a recommended production rate. Static text is explicitly unmasked; all fields and dynamic account values remain masked. No unmask toggle exposes sensitive data during the presentation.

## Verify in practice

1. Enter a recognizable synthetic canary into a contact or payment-description field, and perform the action. Inspect the event payload: no exact input may be present. Run `Tests/PrivacyPolicyChecks.swift` to verify sensitive-key removal and replay join preservation.
2. Watch a current SDK replay: confirm that sensitive account, document and beneficiary areas are masked, while static guidance and buttons remain readable.
3. Visit PIN, OTP, liveness and authorization screens: the recorder is paused. Return to a normal screen: recording resumes if the presenter has not disabled it.
4. Pause Session Replay from Demo controls; Analytics remains available. Disable all collection to opt out of both pipelines. Re-enable deliberately to continue the demo.
5. Verify user ID is absent before confirmation and set afterward on the same device. Use reset when creating another prospect; never reuse email, phone, tax ID or account number as an identifier.
6. Distinguish SDK initialization, HTTP 200 ingestion acceptance, event queryability, and replay playback: each is a separate readiness check.

Do not commit `Config/Secrets.xcconfig`, `.env*`, `Data/`, derived builds or user-specific Xcode state. The API key must be configured locally; a server-side secret must never enter the app or the repository.

Observed validation on December 9: native replay playback showed gray placeholders for account values, beneficiary information and the amount field, while the static Payment details heading and Review payment button remained readable. The replay was linked to `btgo_customer_00_000`. Native replay metadata may still show server-derived coarse geography; Analytics tracking options are not a blanket control over every product's transport metadata.
