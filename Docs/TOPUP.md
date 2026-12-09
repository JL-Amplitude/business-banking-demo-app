# Daily BT Go dataset top-up

Run this from the app folder:

```sh
./topup.sh
```

Or call it from any working directory:

```sh
"/Users/juanluissanchez/Documents/Datos/Amplitude-Apps/Business-banking-demo-app/topup.sh"
```

Requirements: macOS, Python 3.9 or newer, Internet access, and the existing local `Data/` baseline with its receipts and experiment assignment cache. Python standard-library modules are sufficient; no `pip`, Xcode, app launch, or server secret is needed. The shell script is executable.

## Time coverage

The first successful run begins at **December 9, 2026 00:00 UTC**, immediately after the uploaded 45-day baseline. Subsequent runs fill the gap from the last successful checkpoint **up to the current execution time**, including the elapsed part of today. They do not generate future timestamps in Amplitude.

A date is planned once, with a deterministic daily seed. Not-yet-due events remain in the local queue. Running several times on one day, or skipping several days, produces the same event IDs and timestamps for a given history. A run with the same cutoff is a no-op.

The first run also resumes **77 historical experiment follow-ups** that were censored by the original backfill cutoff. Each is emitted only when its scheduled timestamp becomes past. These identities and timestamps were checked against an independent extension of the original experiment generator.

```sh
./topup.sh --dry-run
./topup.sh --until 2026-12-09T12:00:00Z
./topup.sh --help
```

`--dry-run` is an **offline preview**. It uses mock 50/50 assignments for new prospects, writes explicitly non-uploadable preview artifacts, makes no Amplitude requests, and does not create or advance the production checkpoint. Preview totals may differ from actual remote allocation. If an upload is pending, it reports that condition without changing it.

`--until` optionally selects a past ISO timestamp with an explicit timezone. It is an exclusive boundary: the next run begins at that same instant. Future timestamps and timezone-free values are rejected. Normal daily use needs no arguments.

## Continuing the demo story

- Approximately 27–39 new prospects and 85–115 returning-user transfer sessions per full day, using the original traffic scale and acquisition mix. Returning payment sessions are spread from 08:00–20:59 UTC so daytime refreshes include banking activity; they only use customers already activated at that timestamp.
- Existing known users return, while new prospects remain anonymous until confirmation. IDs are opaque and stable; new-day IDs cannot collide with baseline or live-app identities.
- Canonical onboarding retains the original 21-step recovery scenario on app version `1.1.1`. Older-device document glare, cellular liveness timeouts, payment validation, authentication friction, retries, repeated payments and silent exits remain present at recovery-level probabilities. The old regression dates and events are never rewritten or replayed.
- The experiment remains an **isolated counterfactual dataset**, as in the original experiment backfill. Canonical 21-step events must not be interpreted as the treatment's actual flow. `[Experiment Demo]` events describe its 21-step control / 18-step treatment paths.
- Real remote evaluation assigns new eligible prospects using the running `btgo-guided-onboarding` experiment. Its current configuration is 100% rollout with 50/50 allocation. Observed arm counts need not be exactly equal. Existing assignments are cached and never re-bucketed by this process.
- Assignment and anonymous exposure events precede experiment outcomes. Safe experiment properties enable cohort/report splits. When the flag is off, canonical data continues without fabricated exposures. An unexpected variant or a new experiment iteration stops preparation for review.
- The original disclosed experiment assumptions remain fixed: control/treatment completion probabilities 68%/73.5%, verification 82%/88%, median duration 580s/460s. Seven-day first-transfer and optional-setup follow-ups mature over time. **No result is tuned to force significance or a winner, and the process never completes or changes the experiment.**
- `[AppsFlyer] Install`, `[AppsFlyer] Complete Registration` and `[AppsFlyer] Transfer Completed` continue the simulated attribution integration.
- Synthetic feedback includes the same document-glare, payment-uncertainty, verification-help and positive themes. Each batch includes an import-compatible feedback CSV. A returning-customer comment at 10:00 UTC also keeps feedback available in daytime runs.
- Daily English prompt observations and brand/topic/competitor snapshots continue the simulated AI Visibility story, with the original brand identities. They are labeled simulations rather than live LLM results.

Historical experiment follow-ups retain `experiment_dataset=historical_simulation`. Newly enrolled top-up prospects use `topup_simulation`; actual SDK journeys use `live`. All top-up events have `demo_data=true` and `data_source=synthetic_topup`. Canonical daily batches use `btgo_topup_v1_YYYYMMDD`; the frozen run manifest identifies the exact upload window and event counts. There are no fake replay recordings or replay IDs.

**AI boundary:** sending `[AI Feedback]` and `[AI Visibility]` events updates Analytics data, not native AI feature processing. Import the emitted feedback CSV through the native Feedback import flow if fresh native themes are needed. Native AI Visibility reports still require a real report run; simulated snapshots do not refresh that native report.

Use a rolling date range, or **Since October 25, 2026**, to see new activity in Analytics. Previously saved fixed-range charts remain historical views. The running native experiment already uses an open-ended range. If a chart filters `data_source=synthetic_backfill`, include `synthetic_topup` too; include both `historical_simulation` and `topup_simulation` when reviewing simulated experiment cohorts.

## Credentials and local state

The process reads `AMPLITUDE_API_KEY` and `AMPLITUDE_SERVER_ZONE` from the existing ignored `Config/Secrets.xcconfig`, or from environment variables. Conflicting environment/file keys are rejected. Server zones US and EU are supported. An optional `AMPLITUDE_EXPERIMENT_DEPLOYMENT_KEY` environment value may supply a separate client deployment key; the existing demo uses its project API key. Credentials never enter the source, artifacts or logs.

All operational files remain under the already-ignored `Data/TopUp/`:

| File | Purpose |
|---|---|
| `state.json` | Last successful timestamp, known-user pool, assignment cache, deferred events and any pending upload |
| `run.lock` | OS-managed exclusive lock; released automatically on process exit |
| `batch-*/runs/<from>-<until>/events.jsonl` | Frozen production upload payload |
| `batch-*/runs/<from>-<until>/receipt.json` | Acknowledged event offset and interrupted-request marker |
| `batch-*/runs/<from>-<until>/manifest.json` | Event counts, data window and payload/checkpoint hashes |
| `batch-*/runs/<from>-<until>/next_state.json` | Prepared checkpoint, applied only after full acknowledgement |
| Same run folder: `ai_feedback.csv` | Synthetic feedback generated in that interval |
| Same run folder: `ai_visibility_prompts.json` | Simulated prompt observations generated in that interval |
| `preview-*/preview/...` | Offline preview artifacts; explicitly blocked from upload |

**Keep this folder and the original `Data/` baseline backed up with your local demo setup.** A fresh Git clone does not include credentials, user data or checkpoints. Restore the existing local data folder before using a new clone. Do not delete the checkpoint to restart a demo: the program refuses to initialize when prior upload history exists without its checkpoint.

## Interrupted runs

Run `./topup.sh` again. It resumes the unchanged pending payload before generating another interval. Successful chunks are not resent. A crash or lost response retries the same event IDs, relying on Amplitude's finite deduplication window. If an unacknowledged request has been left uncertain for six days, the process stops for ingestion reconciliation instead of blindly resending old events.

The successful timestamp advances only after every produced event is acknowledged. Input hashes, receipt continuity and next-checkpoint hashes are checked before resume. Overlapping processes are rejected. There is no scheduling or background service; execute the script whenever you want the dataset refreshed.

## Validation

```sh
python3 -m unittest discover -s Tests -p 'test_topup.py' -v
```

Offline tests cover partial-day equivalence, no future uploads, returning/new identities, required onboarding steps, deferred outcomes, transport interruption, lost-response retries, frozen-input tampering, partial acknowledgements, overlapping runs, preview isolation and repeated-run no-ops.

References: [Amplitude Batch ingestion](https://amplitude.com/docs/apis/analytics/batch-event-upload), [Experiment remote evaluation](https://amplitude.com/docs/apis/experiment/experiment-evaluation-api). The original baseline generators and receipts remain unchanged.
