# BT Go Business Banking Demo

Native English-language iOS demo for Banca Transilvania: investigate onboarding drop-off and instant-payment friction with Amplitude Analytics and Session Replay. All account details, payments, errors, feedback and historical performance are synthetic. The app never connects to banking systems or uses a camera, real biometrics or real funds.

## Open and run

1. Open `BTGoDemo.xcodeproj` in Xcode 26.2 or newer. The deployment target is iOS 16.
2. The local demo checkout already contains an ignored `Config/Secrets.xcconfig`. For a new clone, copy `Config/Secrets.example.xcconfig` to `Config/Secrets.xcconfig` and set your project API key and US/EU server zone.
3. Select the **BTGoDemo** scheme and an iPhone simulator, then Run. For a physical device select your own development team in Signing & Capabilities.
4. Open **Demo controls** to choose Success, Document glare, Network timeout, Bank rejected or Authentication failed. A failure is recoverable so the presenter can complete the journey.
5. **Use historical demo customer** logs in as the seeded `btgo_customer_00_000`. Its current SDK session can appear alongside historical behavior on the same user profile. This does not make an old historical session into a replay.

Dependencies use Swift Package Manager. `AmplitudeUnified` is pinned to 0.1.1; the resolved dependency graph is committed. Xcode embeds the replay/core frameworks; the app has an explicit `@executable_path/Frameworks` runtime search path for standalone launches.

The API key is read from the built Info.plist using an ignored xcconfig. No server secret belongs in the iOS app. As with all client SDKs, a project ingestion key is present in the compiled application; keeping it out of Git does not make it an application binary secret.

## Implemented journeys

**Onboarding:** readiness → company identifier → personal data → consents → identity document → video verification → security PIN → contact → SMS → email → company details → registered office → turnover → funds → operations → countries → currencies → package → card delivery → alerts → signing → confirmation. Users remain anonymous until confirmation. Document glare can be triggered once and recovered by recapture; explicit exit and silent funnel drop-off are distinct.

**Transfers:** login → home → saved beneficiary → amount/details → Instant/Urgent/Normal → review → simulated authorization/PIN fallback → submit → pending/error or completion → status/history → retry or repeat. Amount validation rejects nonpositive amounts and values above the synthetic balance. A retry preserves `transfer_id`; a repeat starts a new intent. The app sends amount bands, never the entered amount.

## Amplitude implementation

- Unified Swift SDK initializes Analytics, Session Replay and the Experiment client. The approved onboarding feature experiment uses the deployed `btgo-guided-onboarding` flag.
- Autocapture: sessions, app lifecycle, screen views, element interactions and frustration signals. Network autocapture is intentionally off.
- Custom critical events support meaningful funnels. `Screen Viewed` is a semantic supplement because a single UIKit controller renders the demo screens.
- `EventPolicy` removes raw autocapture text, accessibility labels and hierarchy; only controlled `demo.*` control identifiers and the SDK-generated replay join key survive. Custom event properties pass a strict allowlist.
- Conservative replay masking, explicit sensitive-view blocks and complete recording pauses on PIN, OTP, liveness and authorization screens. Static UI copy is selectively unmasked. Web views are not captured.
- No IBAN, exact payment amount, balance, input value, address, real personal identifier, payment description, camera image or biometric data is sent as event properties. Feedback text in this demo comes only from fixed synthetic choices.
- Device IDs persist when anonymous users confirm an account. User IDs are opaque and stable on login. Starting a new prospect resets the SDK identity for shared-device safety.
- Native project events were added to the main tracking plan. `Transfer Failed` has an official event description; `transfer_id` has a shared description and format validation. The complete versioned contract is `Docs/tracking-plan.json`.

## Data and reproduction

Project: **Business Banking Data**, ID **929469**, org **520870**, connection **[JL] Business Banking Demo**. Dates: **October 25–December 8, 2026**, 45 complete UTC days before preparation on December 9.

```sh
python3 Scripts/generate_data.py
python3 Scripts/validate_data.py
python3 Scripts/analyze_data.py
python3 Scripts/upload_data.py              # local validation only
python3 Scripts/upload_data.py --execute    # sends to configured project
```

The authorized initial backfill is already uploaded. Do not remove its checkpoint and reupload casually: API deduplication has a finite window. Keep `Data/upload_receipts.json`; the uploader hashes its input and resumes only the unchanged file. A genuinely new dataset should have a new batch ID, date window and separate output folder.

`Data/` is deliberately ignored. It includes events.jsonl, ingestion receipts, manifest, analysis, 543 feedback CSV rows and 280 labeled prompt observations. `[AppsFlyer]` events simulate attribution; there is no real AppsFlyer connection. Conversion funnels use custom events, not both a custom event and its attribution copy.

`demo_data=true` marks every historical row. `data_source=synthetic_backfill` separates it from live SDK sessions (`ios_demo`); `batch_id=btgo_2026_12_09_v1` identifies this import. Synthetic AI snapshots use separate brand identities: exclude AI report events from product active-user metrics.

## AI and replay limits

- Historical analytics events cannot reconstruct a genuine native Session Replay. Generate current replays through real app sessions; never forge old replay IDs or backdate a recording.
- Native AI Feedback has a clearly marked pasted sample analyzed into real AI-generated themes. The complete 543-row corpus is available in CSV and Analytics. Importing `[AI Feedback] Feedback` events through Batch does not run native feedback processing by itself.
- A native English BT Go AI Visibility report was started for Romania. Its live results are distinct from the 45-day simulated snapshots and `[Demo AI Visibility] Prompt Evaluated` events. Native AI Visibility does not accept a retroactive report backfill; synthetic snapshots are for Analytics demonstration only.
- Autocapture alone does not grant Wave access. The connected org reports a Starter plan; confirm Wave entitlement before the customer demo. Current documentation lists Wave for Growth/Enterprise. Native iOS replay agent analysis is not currently supported; native replays can still be viewed manually. Do not promise autonomous native-replay diagnosis.

See `Docs/DEMO_GUIDE.md` for the presentation and investigation sequence and `Docs/PRIVACY.md` for privacy validation.

## Validation

```sh
xcodebuild -project BTGoDemo.xcodeproj -scheme BTGoDemo \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro' \
  -derivedDataPath DerivedData CODE_SIGNING_ALLOWED=NO test
swiftc BTGoDemo/EventPolicy.swift Tests/PrivacyPolicyChecks.swift -o /tmp/btgo-privacy-checks
/tmp/btgo-privacy-checks
```

UI tests cover onboarding recovery, transfers, privacy switches, and a live SDK smoke journey. The live smoke test intentionally sends synthetic data and records a current demo replay when project replay collection is available. Tests prefixed with the normal UI-testing launch argument opt out after initialization; use the live smoke test to validate actual uploads.

## Onboarding feature experiment

The approved 21-step control / 18-step treatment experiment is implemented and running with remote 50/50 allocation. See [the experiment guide](Docs/EXPERIMENT.md) for presenter controls, metrics, historical simulation, validation and the duration-denominator limitation.

## Daily dataset top-up

Run `./topup.sh` to fill the gap from the last successful execution through the current time, including the elapsed part of today. It continues users, events, simulated AppsFlyer attribution, feedback, AI snapshots and experiment outcomes while preserving the original demo story. Use `./topup.sh --dry-run` for an offline preview.

See [the top-up guide](Docs/TOPUP.md) for credentials, checkpoints, exports, interrupted-run recovery and the native AI processing boundary. Keep the existing local `Data/` folder and its receipts; it is deliberately excluded from Git.

## Native Session Replay bot

Run `./replaybot.sh` to drive seven real current Simulator sessions covering onboarding success, document-glare recovery/abandonment, payment success, timeout retry/abandonment and repeat payments. The actual SDK creates the recordings and event joins; nothing is backdated. Use `./replaybot.sh --plan-only` to inspect actors without sending data.

The default uses real remote experiment assignment. Explicit control/treatment previews record the UI but remain excluded from experiment exposures and metrics. Reports and recording links are written under ignored `Data/ReplayBot/`. See [the replay bot guide](Docs/REPLAY_BOT.md) for all options, user identity behavior, finding recordings from charts and privacy boundaries.
