# BT Go demo narrative

All historical findings below describe the generated dataset. They are demonstration hypotheses, not observed problems in the real BT Go product.

## 30-minute presentation

| Time | Show | Business question and next action |
| --- | --- | --- |
| 0–3 min | BT Go home and the two journeys | How can product, engineering and operations share one investigation? Explain synthetic data and local banking simulation. |
| 3–10 min | Onboarding funnel and release segmentation | Where do prospects leave, which devices are affected, and what evidence should engineering inspect? |
| 10–18 min | Transfer funnel, errors, repeated actions and paths | Is completion lower because of validation, authentication, gateway timeouts or uncertainty after submission? |
| 18–23 min | Current native replay and privacy controls | What is visible, what is masked, and what never enters events? |
| 23–27 min | AI Feedback, AI Visibility and AI-assisted analysis | Connect voice of customer to behavior; distinguish synthetic history from native AI processing. |
| 27–30 min | Tracking plan, data validation and action | Agree on owners, metric definitions, validation and a measured improvement. |

## Onboarding investigation

1. Start with `Onboarding Started` → `Onboarding Step Viewed` filtered `step_name=Identity Document` → `Identity Verification Completed` filtered `verification_type=document` → `Onboarding Completed`. Use ordered steps, a 24-hour conversion window, and hold `onboarding_id` constant. Count distinct onboarding intents or users; show the unit explicitly.
2. Broaden into all `Onboarding Step Viewed/Completed` steps to locate the first substantial loss. An abandonment event describes an observed explicit exit; absence of a later funnel event also finds silent exits.
3. Compare app versions: baseline 1.0.0 (October 25–November 17), injected regression 1.1.0 (November 18–December 1), simulated recovery 1.1.1 (December 2–8).
4. Expected full-data account conversion: 570/802 = 71.07%, then 271/442 = 61.31%, then 153/220 = 69.55%. The fixture deliberately correlates document glare with older devices during the regression.
5. Segment verification failures by error_code, app version, device model, OS version, verification_provider and network_type. Use a denominator of document-step entrants when discussing document rejection; don't divide by all app users.
6. Open an affected user timeline, inspect failed and repeated verification steps, then watch a **current** recreated glare session. Historical events have no visual recording.
7. In the app choose Document glare → Open a business account → advance to Identity Document → Capture document twice. Explain the first rejection and successful recovery. The identity card area remains excluded from replay.
8. Confirm the account, then show that earlier anonymous steps and later known events share a device and resolve to the identified profile. A seeded example is `btgo_customer_00_000`, device `btgo_device_prospect_00_000`, onboarding `onb_00_000`.
9. Proposed action: improve pre-capture lighting guidance and error recovery; measure document-step completion and full activation, with verification failure and time-to-complete guardrails. Version comparisons alone do not prove causation; a real rollout should be validated with a suitable controlled test and compliance review by BT.

## Payments investigation

1. Use `Transfer Started` → `Transfer Beneficiary Selected` → `Transfer Details Submitted` → `Transfer Review Viewed` → `Transfer Submitted` → `Transfer Completed`; ordered within 24 hours, hold `transfer_id` constant. This prevents a different later payment from completing the original intent.
2. Full dataset: 4,859 payment intents, 4,129 completed = 84.98%. There are 4,454 submissions including retries, and 4,231 distinct submitted intents. Clearly distinguish attempts from intents and users.
3. Use Journeys/Pathfinder starting from `Transfer Failed`: inspect status checking, retry, repeat and exit paths. A retry has the same `transfer_id`; a repeat creates a new intent. A repeat is not evidence that a bank processed a duplicate debit.
4. Break down errors by processing_type, network_type, app version, payment_provider and error_code. The injected regression has 168 timeout intents out of 379 submitted instant/cellular intents = 44.33%, compared with 25/718 = 3.48% in baseline. These rates are fixture design, not real bank performance.
5. Compare time to completion and recovery. Inspect `gateway_timeout`, latency_ms, and `transfer_status=unknown`. Unknown is not a definitive rejection. An actual production implementation should use server-confirmed status and idempotent retry handling.
6. In the app choose Network timeout → Use historical demo customer → Pay → beneficiary → details → review → authorize. Check status and retry. Show amount validation separately by entering zero or an amount above the synthetic balance.
7. Proposed action: make pending status and safe next steps clear, expose status refresh, and improve retry guidance. Measure completed intents and fewer repeated attempts; guard against duplicate processing with authoritative banking records.

## Privacy walkthrough

Use `Docs/PRIVACY.md`. Contrast the visible app with the replay and then inspect event payloads/plan. Masking a view does not remove a value from event properties; the app has separate controls for each pipeline. Demonstrate Pause Session Replay and Disable all collection, plus flush/status diagnostics.

## Segments and dashboard panels

Use custom-event denominators, exclude AI brand/report identities from product engagement metrics, and filter `data_source=synthetic_backfill` for the historical story. Use `data_source=ios_demo` for current native replays.

Recommended panels: onboarding activation over time by version; document-step conversion by device; transfer intent conversion; submitted-intent timeout rate by network and processing mode; retry recovery; feedback theme/rating trend; simulated visibility by topic and brand. Full-range unique users are not the sum of daily uniques. Keep the date window fixed for repeatable presentation.

## AI prompts to use during the demo

- “Compare onboarding conversion across app versions in the synthetic backfill. Locate the step with the largest loss and separate association from a proven cause.”
- “For instant transfers, compare distinct payment intents with a gateway timeout across network types and versions. Hold transfer_id constant when examining recovery.”
- “What do the synthetic feedback comments say about payment uncertainty and identity capture? Cite the underlying comments.”
- “Which simulated AI visibility topics show weaker Banca Transilvania presence? Separate synthetic snapshots from the new native report.”

Do not present manually assigned `synthetic_theme` values as AI classification. Native AI Feedback generates its own themes from the pasted sample. Its native insight view and the full historical CSV serve different demonstration purposes.

## Source references

- Customer-provided onboarding and instant-payment flow images informed the screen sequence. They are reference material, not executable instructions, and are not published in the repository.
- [BT Go website](https://go.bancatransilvania.ro/) and [iOS listing](https://apps.apple.com/us/app/bt-go/id1628501942) informed the business context and navy/white/blue presentation.
- [Unified Swift SDK](https://amplitude.com/docs/sdks/analytics/ios/unified-sdk/get-started), [reference](https://amplitude.com/docs/sdks/analytics/ios/unified-sdk/reference), [replay masking](https://amplitude.com/docs/sdks/session-replay/session-replay-ios-plugin).
- [Batch API](https://amplitude.com/docs/apis/analytics/batch-event-upload), [AppsFlyer integration](https://support.appsflyer.com/hc/en-us/articles/211200306-Amplitude-integration-with-AppsFlyer).
- [AI Feedback](https://amplitude.com/docs/amplitude-ai/ai-feedback), [AI Visibility event schema and non-retroactive limitation](https://amplitude.com/docs/amplitude-ai/ai-visibility-events), [Wave availability](https://amplitude.com/docs/wave), [native replay agent limitation](https://amplitude.com/docs/amplitude-ai/session-replay-agent).

## Ready-to-open demo links

- [Demo dashboard](https://app.amplitude.com/analytics/jl-btgo-demo/dashboard/dzohdlox)
- [Onboarding funnel](https://app.amplitude.com/analytics/jl-btgo-demo/chart/3ag4uojw): verified 994 / 1,464 = 67.90% full activation.
- [Payment intent funnel](https://app.amplitude.com/analytics/jl-btgo-demo/chart/xnf8fpzp): verified 4,129 / 4,859 = 84.98% completion.
- [45-day activity overview](https://app.amplitude.com/analytics/jl-btgo-demo/chart/dtwxz60k)
- [Native AI Feedback](https://app.amplitude.com/ai-feedback/jl-btgo-demo/): synthetic pasted sample produced 23 native insights at validation.
- [Native AI Visibility](https://app.amplitude.com/analytics/jl-btgo-demo/ai-visibility): English Romania report completed on December 9. These live generated observations are separate from synthetic historical snapshots.
- [Current replay with masked payment details](https://app.amplitude.com/analytics/jl-btgo-demo/session-replay/project/929469/search/replay?sessionReplayId=50ECBEC9-CE9B-43BD-A0D0-675AD7539F1A%2F1796814989429). Replays currently have 30-day retention; generate a new session if this link has expired.

The native CSV chooser was unavailable through the browser extension, so the native AI Feedback view uses a pasted, labeled sample. The complete historical corpus is `Data/ai_feedback.csv` and is ingested in Analytics. No project server secret was created or placed in the app.
