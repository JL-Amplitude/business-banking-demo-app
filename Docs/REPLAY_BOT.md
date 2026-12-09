# Native iOS Session Replay bot

The bot drives the actual UIKit app in an iPhone Simulator using XCUITest. The installed Analytics and Session Replay SDKs generate real current events and recordings. It does not synthesize replay payloads, forge replay IDs, use Batch ingestion, or add recordings to old historical sessions.

## Run

From the app folder:

```sh
./replaybot.sh
```

This runs one session for each of the seven scenarios below. Each actor has a fresh synthetic device and SDK storage namespace. The normal manual demo identity and experiment enrollment remain separate. Allow several minutes; the first run also builds the app. Keep the Simulator available and do not interact with its app while the bot runs.

Requirements: Xcode with an installed iOS Simulator runtime, Python 3.9+, Internet access and the existing ignored `Config/Secrets.xcconfig`. The SDK project key is embedded by the normal Xcode build, never copied into bot plans or reports. Native automation is enabled only in Debug Simulator builds.

```sh
# Preview the session plan without building, launching or sending data.
./replaybot.sh --plan-only

# A shorter live run: onboarding/first transfer plus payment-error recovery.
./replaybot.sh --scenarios onboarding_success,transfer_timeout_retry --sessions 2

# More users, cycling through all seven scenarios.
./replaybot.sh --sessions 14

# Control over pacing and the installed Simulator.
./replaybot.sh --sessions 7 --pause 1.5 --settle 12 --simulator YOUR_SIMULATOR_UDID

./replaybot.sh --help
```

The default is seven sessions, one-second reading pauses and a ten-second upload settling period per session. Extra pauses highlight friction and review screens. Supported limits: 1–50 sessions, 0.5–5 second base pauses, 8–60 seconds settling. No scheduling or background service is installed.

## Scenarios

| Scenario | Actual app behavior |
|---|---|
| `onboarding_success` | Anonymous intent → assigned flow → required checks/signing → confirmation; treatment completes optional setup; first successful payment follows |
| `onboarding_glare_recovery` | Document rejection → reading/hesitation → recapture → successful onboarding; optional setup deferred in treatment |
| `onboarding_glare_abandon` | Anonymous onboarding → document glare → explicit save and exit; no confirmed user ID or completion |
| `transfer_success` | Known customer login → beneficiary/details → review → authorization → success |
| `transfer_timeout_retry` | Timeout/pending result → status investigation → retry with the same intent → success |
| `transfer_timeout_abandon` | Timeout/pending result → explicit leave; no successful completion for that intent |
| `transfer_repeat` | Successful transfer → payment history/details → repeat payment with a new intent → success |

Failures remain simulated by the demo app. The recordings capture real UI interactions with those simulated states, not real bank requests or funds movement.

## Users and identity

New onboarding actors use unique opaque `btgo_replay_user_...` IDs, assigned only at confirmation. Their SDK device IDs stay unchanged across anonymous intent, steps, login and payment. Abandoned applications remain anonymous.

Transfer actors reuse existing confirmed synthetic users from `Data/manifest.json` when it is present. Their new recording appears alongside that customer's historical activity. Without that local manifest, the bot uses fresh synthetic demo customer IDs. It never uses real customer identities.

Each app launch uses a unique Analytics storage namespace and a fresh device ID, letting the SDK create an actual new session without changing device clocks or backdating anything. Normal app identity defaults are not overwritten. Bot experiment-enrollment persistence has its own namespace too.

## Experiment linkage

The default `--experiment-mode remote` fetches the real running `btgo-guided-onboarding` flag. Exposure is tracked by the app only when the assigned flow is rendered. The same session contains `[Experiment] Exposure`, canonical funnel events, companion `[Experiment Demo]` metrics and a genuine SDK replay ID.

The live flag retains its existing 50/50 allocation. The bot does not force assignments or guarantee equal arm counts in a small run. Increase `--sessions` to obtain more natural samples. The report shows the actual assigned variant for onboarding actors. Transfer-only actors are not reported as newly exposed.

For guaranteed visual comparison, use preview modes:

```sh
./replaybot.sh --scenarios onboarding_success --experiment-mode control
./replaybot.sh --scenarios onboarding_success --experiment-mode treatment
```

These record the corresponding UI flow, but retain the app's preview behavior: **no experiment exposure or experiment metric events**. Their canonical analytics have `experiment_mode=preview`. Use remote mode for experiment-linked recordings.

All bot traffic is explicitly synthetic. Remote bot sessions intentionally contribute to the demo experiment's exposure/outcome data. They are scenario demonstrations, not randomized evidence of actual customer behavior; do not infer a treatment effect from them. Use the bot event properties to separate them when analyzing the broader simulated dataset.

## Find recordings from funnels, Journeys and Experiment

1. Set the Analytics date range to include **today** (or Since October 25, 2026). A chart fixed to the historical 45-day range will not include current recordings.
2. In the onboarding or transfer funnel, select the converting or dropped-off users/step and use the available Session Replay / View Replays action. Keep `onboarding_id` or `transfer_id` constant when following an intent.
3. In Journeys, select the path or user list around glare, timeout, retry or abandonment, then open the recorded session.
4. From Experiment, inspect the exposed cohort/variant or the `[Experiment] Exposure` event and open Session Replay for those users/sessions. The exact action depends on the Amplitude screen; recordings are linked through their real SDK event/session identity.
5. The bot's HTML report also contains direct candidate recording links. Allow Amplitude to process uploads before expecting playback. A generated link alone is not proof of an indexed recording.

Useful **event properties**, present on bot custom events and autocapture events:

- `replay_bot=true`
- `replay_bot_run_id=<run ID>`
- `replay_bot_persona=actor_001`, etc.
- `replay_bot_scenario=<scenario>`
- `replay_bot_experiment_mode=remote|control|treatment`

Search the current run using `Replay Bot Session Started` or `Replay Bot Session Completed`, or filter a critical event such as `Onboarding Started` or `Transfer Started` by its run ID. The SDK's real `[Amplitude] Session Replay ID` remains preserved. These event-time filters are preferable to an enduring user-profile bot flag when a historical customer also has non-bot activity.

## Output and verification

Everything generated is under the ignored `Data/ReplayBot/<run ID>/`:

- `plan.json`: actors, synthetic identities, scenarios and pacing; no credentials.
- `build.log`, `sessions.log`: Xcode build and UI-run logs.
- `sessions.xcresult`: actual XCTest results and screenshots.
- `attachments/`: screenshots and app-reported SDK diagnostics.
- `report.json`, `report.html`: actual SDK device/session IDs, identity, assignment and direct candidate replay links.

SDK diagnostics are read from a Simulator-only diagnostic control. The bot does not manufacture an analytics replay property. Reports initially mark availability as awaiting Amplitude indexing; native Replay API/UI confirmation is the availability check. A successful Analytics HTTP response is not by itself proof that replay processing has finished.

Only one bot process runs at a time in this checkout. Failed runs retain diagnostics and logs. Already completed actors may have uploaded recordings; a new invocation creates new users/devices and sessions rather than pretending to resume an interrupted UI interaction. Narrow `--scenarios` if you want to retry a specific path. Default UI-test runs skip the bot unless its dedicated runner configuration is supplied.

`--derived-data /path/to/cache` optionally reuses an existing Xcode build cache. The default cache stays in `Data/ReplayBot/DerivedData`. Generated xctestrun files remain beside Xcode's original so relative test-bundle paths remain valid.

## Banking privacy

The bot preserves the app's conservative replay masking, blocked sensitive labels and inputs, and full recording pauses on restricted verification/PIN/authorization screens. It does not unmask account details or weaken tracking exclusions. Those intervals can appear as recording gaps. No real documents, camera, biometrics, credentials or banking APIs are involved.

The bot is separate from `topup.sh`: top-up extends synthetic analytics history; replaybot drives current app sessions to create real SDK recordings. Both use the same project and event taxonomy, but only real app sessions can provide native visual recordings.

References: [Amplitude iOS Session Replay](https://amplitude.com/docs/sdks/session-replay/session-replay-ios-plugin), [Unified SDK reference](https://amplitude.com/docs/sdks/analytics/ios/unified-sdk/reference).
