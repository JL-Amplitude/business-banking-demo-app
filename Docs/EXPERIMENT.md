# Guided onboarding with optional setup after activation

[Running feature experiment](https://app.amplitude.com/experiment/jl-btgo-demo/929469/config/1698518/activity) · [Conditional duration diagnostic](https://app.amplitude.com/analytics/jl-btgo-demo/chart/34eq4wxq)

Flag: `btgo-guided-onboarding`. Project 929469. 100% of onboarding entrants eligible; remote allocation 50% control / 50% treatment. The experiment has no end date and remains running. New observations require someone to use the app; no future synthetic traffic is scheduled.

## Approved hypothesis and flow

Inline preparation and glare prevention, with optional setup after activation, improves valid completion within 24 hours. This is a bundle test and cannot isolate the contribution of any one component.

| Control | Treatment |
|---|---|
| Existing 21 steps | 18 steps |
| Separate Before You Start screen | Preparation inline on Company Identifier |
| Standard document instructions | Visual glare prevention and recapture guidance |
| Card Delivery and Account Alerts before signing | Optional setup checklist after activation |

All 18 required steps, including identity, liveness, KYC, company data, consent, PIN, package/pricing and signing, must be completed before activation. Essential security notifications stay enabled. This app simulates these checks locally; it does not perform real bank verification.

## Metrics

| Role | Definition | Saved metric |
|---|---|---|
| Primary | Onboarding completed within 24h / all exposed prospects | pm8qi7z2 |
| Secondary | Both document and liveness verified within 24h / all exposed | b4ybmpw4 |
| Secondary | First successful transfer within 7d / all exposed | aqlnwo88 |
| Diagnostic | Mean duration among completed onboarding attempts | Separate saved Analytics chart 34eq4wxq |
| Native duration card | Sum of per-user average completion duration / all exposed | epycyxi5 |
| Follow-up | Card delivery and optional alerts completed within 7d / all exposed | oun17p3m |
| Guardrail | Activations missing required checks / all exposed | d4kijzdb |

Native Experiment property averages divide by all exposures, including non-converters. They are not conditional completion times. Saved formula validation rejected the property ratio needed to change that denominator. The duration card is named accordingly, and the approved conditional diagnostic is provided in a separate Analytics chart. Do not treat either duration comparison as the primary experiment result.

The `within_24h` / `within_7d` properties are calculated relative to onboarding intent immediately before exposure, not from calendar dates. Event metrics exclude schema-validation records. An observed zero on the required-check guardrail is a demo instrumentation check, not proof of regulatory compliance.

## Presenter controls

1. Open **Demo controls**, select **Preview control** or **Preview treatment**, then **Back to scenario**.
2. Tap **Open a business account**. Preview selection applies to this new application.
3. For treatment, show the 18-step progress, inline preparation, glare guidance, mandatory signing, then **Finish optional setup** on the active account home screen.
4. **Do this later** keeps the checklist available. **Save optional preferences** completes it.
5. Choose **Remote 50/50** before the next new application to use actual Amplitude assignment and exposure tracking. A new demo prospect resets the SDK identity; logging in preserves its device ID.

Preview mode never creates experiment exposure or metric events. Canonical analytics still carry `experiment_mode=preview`, so exclude them from observational reports. A fetch failure uses the control flow without logging an exposure. Remote enrollment, verification state, activation, optional setup and first-transfer status persist across app restart and login. Switching to the historical customer clears the current enrollment to avoid cross-user attribution.

## Instrumentation

The Unified SDK fetches a remote variant at onboarding intent. Automatic exposure tracking and identity-change re-fetching are disabled. After the assigned first screen renders, the app calls the SDK's explicit `exposure(key:)`, preserving the SDK's experiment iteration key. No synthetic replay IDs are created. The anonymous device is retained when `user_id` is set at confirmation. The assignment remains stable through login.

Companion metric events use `[Experiment Demo]` so the historical counterfactual does not alter canonical onboarding funnel counts. Live app events use `experiment_dataset=live`; backfill uses `historical_simulation`. Current variant is available in `[Experiment] btgo-guided-onboarding` user property for report segmentation. Prefer event-time `experiment_variant` on companion events for stable historical diagnostics. Only the native Experiment analysis is the experiment readout.

## Historical dataset and interpretation

- October 25–December 8, 2026 UTC: all 1,464 existing prospect devices reused.
- Real remote evaluation produced 763 control and 701 treatment assignments. This is a 50/50 allocation, not an artificial guarantee of equal sample sizes.
- 30,188 isolated simulation/exposure events, plus 1,464 reconstructed historical assignment events. All are explicitly synthetic. Historical assignments reflect captured real remote variants, placed at simulated historical timestamps; the SDK did not run in the past.
- Existing known IDs are reused when available. For counterfactual conversions on previously anonymous-only devices, new opaque demo IDs begin only at simulated confirmation. There are 318 such simulated known IDs. No real identities are used.
- Fixed simulation assumptions: completion probabilities 68% control / 73.5% treatment; verification 82% / 88%; median duration 580s / 460s. Outcomes are seeded independently of original observed outcomes. These assumptions are disclosed, not inferred causal effects.
- Historical-only completions: 502/763 control (65.79%), 500/701 treatment (71.33%). Subsequent live demo sessions appear in the running native readout too.
- The verified native readout (including two live treatment sessions) showed 502/763 control (65.79%) versus 502/703 treatment (71.41%); primary sequential p≈0.263, with an absolute-lift interval from −1.78 to +12.49 percentage points: continue running, no primary winner. Do not use a significant secondary metric to declare the test successful.
- Optional setup completion is lower in treatment: this is a real trade-off within the simulated story. The newest cohorts have incomplete seven-day follow-up. There are 1,244 fully mature seven-day exposures at the backfill cutoff; do not present aggregate seven-day rates as final.
- Zero historical variant jumping was observed. Assignment reconstruction addresses the expected exposures-without-assignments warning caused by historical evaluation using `no-track`; the refreshed native Data Quality status is Passing.

## Reproduction and validation

From the app root:

```sh
python3 Scripts/generate_experiment_data.py --evaluate
python3 Scripts/validate_experiment_data.py
python3 Scripts/upload_data.py --file Data/Experiment/events.jsonl --execute
python3 Scripts/backfill_experiment_assignments.py
python3 Scripts/upload_data.py --file Data/Experiment/AssignmentHistory/events.jsonl --execute
```

The generator caches remote assignments, refuses missing assignments, uses deterministic insert IDs, creates no future events, and writes under ignored `Data/`. Upload receipts checkpoint the input SHA256 to prevent unsafe changed-file resumes. Do not regenerate assignments for an existing uploaded batch or re-upload changed content under its original insert IDs. `Config/Secrets.xcconfig` stays local and ignored.

Validation: initial simulator suite 6/6 passed; restart/enrollment and deferred-setup follow-up 2/2 passed; privacy canary and experiment-property preservation checks passed. The independent backfill validator checks identities, required-step presence, window bounds, original-event exclusion, unique IDs and matching HTTP 200 receipts.

References: [Explicit exposure tracking](https://amplitude.com/docs/feature-experiment/track-exposure), [Remote evaluation API](https://amplitude.com/docs/apis/experiment/experiment-evaluation-api), [Native metric denominator calculations](https://amplitude.com/docs/feature-experiment/under-the-hood/experiment-analysis-chart-calculation).
