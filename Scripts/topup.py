#!/usr/bin/env python3
"""Resumable UTC top-up. Frozen batches, atomic checkpoints, no future uploads.
Only Python's standard library is needed. See Docs/TOPUP.md.
"""
import argparse
import copy
import csv
import fcntl
import hashlib
import json
import math
import os
import random
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from topup_model import generate_day, STEPS, START

FLAG = 'btgo-guided-onboarding'
ITERATION = 'exp-1'
MODEL = 'btgo_topup_v1'
BASELINE = int(datetime(2026, 12, 9, tzinfo=timezone.utc).timestamp() * 1000)
DAY = 86400000


def digest(value):
    return hashlib.sha256(value).hexdigest()


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    with temporary.open('w') as stream:
        json.dump(value, stream, separators=(',', ':'), sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def read_json(path):
    return json.loads(path.read_text())


def read_events(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds')


def read_configuration(root):
    config = {}
    path = root / 'Config/Secrets.xcconfig'
    if path.exists():
        for line in path.read_text().splitlines():
            if '=' in line and not line.lstrip().startswith('//'):
                name, value = line.split('=', 1)
                config[name.strip()] = value.strip()
    key = os.environ.get('AMPLITUDE_API_KEY') or config.get('AMPLITUDE_API_KEY', '')
    if os.environ.get('AMPLITUDE_API_KEY') and config.get('AMPLITUDE_API_KEY') not in [None, '', key]:
        raise ValueError('Environment API key differs from Config/Secrets.xcconfig; choose one destination explicitly.')
    zone = os.environ.get('AMPLITUDE_SERVER_ZONE') or config.get('AMPLITUDE_SERVER_ZONE', 'US')
    if not key or 'YOUR_' in key or '$(' in key:
        raise ValueError('Configure AMPLITUDE_API_KEY in ignored Config/Secrets.xcconfig or the environment.')
    if zone not in ['US', 'EU']:
        raise ValueError('AMPLITUDE_SERVER_ZONE must be US or EU.')
    deployment = os.environ.get('AMPLITUDE_EXPERIMENT_DEPLOYMENT_KEY', key)
    return key, deployment, zone


def request_json(request, opener=urllib.request.urlopen):
    # Never print request headers, payloads, response bodies, or credentials on failure.
    for attempt in range(5):
        try:
            with opener(request, timeout=30) as response:
                status = response.status
                body = json.load(response)
            if status != 200:
                raise ValueError(f'Amplitude returned HTTP {status}.')
            return body
        except urllib.error.HTTPError as error:
            if error.code not in [408, 429, 500, 502, 503, 504] or attempt == 4:
                raise ValueError(f'Amplitude request failed (HTTP {error.code}); checkpoint retained.') from None
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 4:
                raise ValueError('Amplitude network request failed; checkpoint retained. Run topup.sh again.') from None
        time.sleep(min(2 ** attempt, 16))


def evaluate(device, deployment, zone):
    host = 'api.lab.eu.amplitude.com' if zone == 'EU' else 'api.lab.amplitude.com'
    query = urllib.parse.urlencode({'device_id': device, 'flag_keys': FLAG})
    request = urllib.request.Request(f'https://{host}/v1/vardata?{query}', headers={
        'Authorization': 'Api-Key ' + deployment,
        'X-Amp-Exp-Track': 'no-track', 'X-Amp-Exp-Exposure-Track': 'no-track'})
    result = request_json(request).get(FLAG, {})
    variant = result.get('key', 'off')
    if variant in ['off', None]:
        return {'variant': 'off', 'experiment_key': result.get('expKey')}
    if variant not in ['control', 'treatment'] or result.get('expKey') != ITERATION:
        raise ValueError('Experiment variants or iteration changed. Review the top-up model before sending new exposures.')
    return {'variant': variant, 'experiment_key': result['expKey']}


def experiment_events(base, assignment, known_user, legacy=False):
    """Reproduce the original disclosed probabilities; never tune for significance.
    Also reconstruct censored outcomes for old cohorts using their original RNG seed.
    """
    device = base['device_id']
    variant = assignment['variant']
    if variant == 'off':
        return []
    t0 = base['time']
    rng = random.Random(int(digest(('outcome_v1/' + device).encode()), 16))
    verified = rng.random() < (.82 if variant == 'control' else .88)
    complete = verified and rng.random() < ((.68 / .82) if variant == 'control' else (.735 / .88))
    duration = int(max(180, rng.lognormvariate(math.log(580 if variant == 'control' else 460), .26)))
    steps = STEPS if variant == 'control' else [s for s in STEPS if s not in ['Before You Start', 'Card Delivery', 'Account Alerts']]
    last = len(steps) - 1 if complete else (steps.index('Identity Document') if not verified else rng.randrange(steps.index('Security PIN'), len(steps)))
    dataset = 'historical_simulation' if legacy else 'topup_simulation'
    onboarding_id = 'exp_' + base['event_properties']['onboarding_id']
    rows = []

    def emit(name, timestamp, properties=None, user=None):
        event = {k: base[k] for k in ['device_id', 'platform', 'os_name', 'os_version', 'device_model', 'device_manufacturer', 'country', 'language'] if k in base}
        event.update(event_type=name, time=timestamp, session_id=t0, ip='0.0.0.0', app_version='1.2.0-demo',
                     insert_id=digest(f'{MODEL}/{device}/{name}/{timestamp}'.encode())[:32])
        event['event_properties'] = {'demo_data': True, 'data_source': 'synthetic_topup', 'batch_id': MODEL,
            'experiment_dataset': dataset, 'experiment_mode': 'remote', 'experiment_key': FLAG,
            'experiment_variant': variant, 'onboarding_id': onboarding_id,
            'simulation_model': 'fixed_probabilities_v1', **(properties or {})}
        event['user_properties'] = {**base.get('user_properties', {}), 'demo_data': True, '[Experiment] ' + FLAG: variant}
        if user:
            event['user_id'] = user
        rows.append(event)

    emit('[Experiment] Assignment', t0, {'[Experiment] ' + FLAG + '.variant': variant,
         'assignment_reconstructed': True, 'reconstruction_source': 'captured_remote_evaluation'})
    emit('$exposure', t0 + 1, {'flag_key': FLAG, 'variant': variant, 'experiment_key': assignment['experiment_key']})
    emit('[Experiment Demo] Onboarding Started', t0 + 2, {'flag_key': FLAG})
    for i, step in enumerate(steps[:last + 1]):
        emit('[Experiment Demo] Onboarding Step Viewed', t0 + 3 + int(duration * 1000 * (i + 1) / (len(steps) + 1)),
             {'step_name': step, 'step_index': i + 1, 'step_count': len(steps)})
    if verified:
        emit('[Experiment Demo] Verification Completed', t0 + int(duration * .35) * 1000, {'within_24h': True})
    if complete:
        user = known_user or ('btgo_exp_customer_' + device.removeprefix('btgo_device_prospect_') if legacy else 'btgo_exp_' + device)
        timestamp = t0 + duration * 1000
        emit('[Experiment Demo] Onboarding Completed', timestamp,
             {'duration_seconds': duration, 'within_24h': True, 'required_checks_passed': True}, user)
        if variant == 'control':
            emit('[Experiment Demo] Optional Setup Completed', timestamp + 1000, {'within_7d': True}, user)
        elif rng.random() < .78:
            setup_time = timestamp + int(rng.uniform(.25, 6.8) * DAY)
            emit('[Experiment Demo] Optional Setup Completed', setup_time, {'within_7d': setup_time - t0 <= 7 * DAY}, user)
        if rng.random() < .68:
            transfer_time = timestamp + int(rng.uniform(.05, 6.7) * DAY)
            emit('[Experiment Demo] First Transfer Completed', transfer_time, {'within_7d': transfer_time - t0 <= 7 * DAY}, user)
    # Existing historical events are immutable; recover only outcomes beyond their cutoff.
    return [e for e in rows if e['time'] >= BASELINE] if legacy else rows


def verify_baseline(root):
    files = ['Data/events.jsonl', 'Data/Experiment/events.jsonl', 'Data/Experiment/AssignmentHistory/events.jsonl']
    hashes = {}
    for name in files:
        path = root / name
        receipt_path = path.parent / 'upload_receipts.json'
        if not path.exists() or not receipt_path.exists():
            raise ValueError(f'Missing uploaded baseline or receipt: {name}. Restore the existing local Data folder; do not regenerate an uploaded batch.')
        fingerprint = digest(path.read_bytes())
        receipt = read_json(receipt_path)
        if fingerprint != receipt.get('sha256') or receipt.get('accepted') != len(read_events(path)):
            raise ValueError(f'Baseline upload is incomplete or its file changed: {name}.')
        hashes[name] = fingerprint
    manifest = read_json(root / 'Data/manifest.json')
    if manifest.get('end') != '2026-12-08' or manifest.get('batch_id') != 'btgo_2026_12_09_v1':
        raise ValueError('Unexpected baseline. Review its coverage before initializing top-up.')
    return hashes


def bootstrap(root, fingerprint, hashes):
    original = read_events(root / 'Data/events.jsonl')
    assignments = read_json(root / 'Data/Experiment/assignments.json')
    starts = {e['device_id']: e for e in original if e['event_type'] == 'Onboarding Started'}
    if set(starts) != set(assignments):
        raise ValueError('Historical assignment cache does not match the baseline prospects.')
    profiles = {}
    for event in original:
        if event.get('user_id') and not event['event_type'].startswith(('[AI ', '[Demo AI')):
            profiles[event['device_id']] = [event['user_id'], event['device_id'], event.get('user_properties', {}).get('customer_type', 'small_business')]
    known = {device: profile[0] for device, profile in profiles.items()}
    future = []
    for device, base in starts.items():
        future.extend(experiment_events(base, assignments[device], known.get(device), legacy=True))
    return {'version': 1, 'model': MODEL, 'project_id': 929469, 'destination_fingerprint': fingerprint,
            'baseline_hashes': hashes, 'cursor_ms': BASELINE, 'next_day': '2026-12-09',
            'pool': list(profiles.values()), 'assignments': assignments,
            'assignment_times': {device: event['time'] for device, event in starts.items()},
            'pending_events': future, 'pending_batch': None, 'completed_runs': 0}


def prepare(state, target, evaluator):
    state = copy.deepcopy(state)
    start = state['cursor_ms']
    cursor_day = datetime.fromisoformat(state['next_day']).replace(tzinfo=timezone.utc)
    # Generate complete daily plans, then hold all not-yet-due events locally.
    while int(cursor_day.timestamp() * 1000) < target:
        day = (cursor_day - START).days
        rows, new_profiles = generate_day(day, state['pool'])
        state['pending_events'].extend(rows)
        state['pool'].extend(new_profiles)
        cursor_day += timedelta(days=1)
    state['next_day'] = cursor_day.date().isoformat()
    known = {p[1]: p[0] for p in state['pool']}
    new_starts = sorted([e for e in state['pending_events'] if e['event_type'] == 'Onboarding Started' and start <= e['time'] < target], key=lambda e: (e['time'], e['device_id']))
    for event in new_starts:
        device = event['device_id']
        if device not in state['assignments']:
            state['assignments'][device] = evaluator(device)
            state['assignment_times'][device] = event['time']
        state['pending_events'].extend(experiment_events(event, state['assignments'][device], known.get(device)))
    due, future = [], []
    for event in state['pending_events']:
        if event['time'] >= target:
            future.append(event)
        elif event['time'] >= start:
            event = copy.deepcopy(event)
            device = event['device_id']
            assigned = state['assignments'].get(device)
            if assigned and assigned['variant'] != 'off' and event['time'] >= state['assignment_times'][device]:
                event.setdefault('user_properties', {})['[Experiment] ' + FLAG] = assigned['variant']
            due.append(event)
        else:
            raise ValueError('Unprocessed event precedes the checkpoint. Refusing to skip it.')
    due.sort(key=lambda e: (e['time'], 0 if e['event_type'] == '[Experiment] Assignment' else 1, e['insert_id']))
    if len(due) != len({e['insert_id'] for e in due}):
        raise ValueError('Duplicate event IDs in planned batch.')
    if any(not start <= e['time'] < target for e in due):
        raise ValueError('Event outside the top-up window.')
    if any(e['event_type'] == '$exposure' and e.get('user_id') for e in due):
        raise ValueError('New onboarding exposures must be anonymous.')
    state['pending_events'] = future
    state['cursor_ms'] = target
    state['pending_batch'] = None
    state['completed_runs'] += 1
    return due, state


def write_exports(folder, events):
    feedback = []
    prompts = []
    for e in events:
        p = e['event_properties']
        if e['event_type'] == '[AI Feedback] Feedback':
            feedback.append({'Feedback': p['feedback_text'], 'Timestamp': p['feedback_timestamp'],
                'User ID': e.get('user_id', ''), 'Device ID': e['device_id'], 'Feedback ID': p['feedback_id'],
                'Product Area': p['product_area'], 'Rating': p['feedback_rating'], 'Synthetic Theme': p['synthetic_theme'], 'Demo Data': 'true'})
        if e['event_type'] == '[Demo AI Visibility] Prompt Evaluated':
            prompts.append(p)
    columns = ['Feedback', 'Timestamp', 'User ID', 'Device ID', 'Feedback ID', 'Product Area', 'Rating', 'Synthetic Theme', 'Demo Data']
    with (folder / 'ai_feedback.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(feedback)
    atomic_json(folder / 'ai_visibility_prompts.json', prompts)
    return len(feedback), len(prompts)


def freeze_batch(directory, state, events, next_state, preview=False):
    label = f"{state['cursor_ms']}-{next_state['cursor_ms']}"
    folder = directory / ('preview' if preview else 'runs') / label
    folder.mkdir(parents=True, exist_ok=False)
    path = folder / 'events.jsonl'
    with path.open('w') as stream:
        for event in events:
            stream.write(json.dumps(event, sort_keys=True, separators=(',', ':')) + '\n')
    feedback, prompts = write_exports(folder, events)
    atomic_json(folder / 'next_state.json', next_state)
    manifest = {'model': MODEL, 'project_id': 929469, 'synthetic': True, 'preview_only': preview,
        'from_inclusive_utc': iso(state['cursor_ms']), 'until_exclusive_utc': iso(next_state['cursor_ms']),
        'events': len(events), 'feedback_rows': feedback, 'prompt_observations': prompts,
        'new_exposures': dict(Counter(e['event_properties']['variant'] for e in events if e['event_type'] == '$exposure')),
        'event_counts': dict(Counter(e['event_type'] for e in events)),
        'deferred_events': len(next_state['pending_events']), 'sha256': digest(path.read_bytes()),
        'next_state_sha256': digest((folder / 'next_state.json').read_bytes()),
        'note': 'Frozen synthetic continuation. No automatic native AI processing or historical Session Replay creation. No guaranteed experiment winner.'}
    atomic_json(folder / 'manifest.json', manifest)
    atomic_json(folder / 'receipt.json', {'sha256': manifest['sha256'], 'accepted': 0, 'receipts': [], 'inflight': None})
    return folder, manifest


def upload_batch(folder, key, zone, sender=None, now_ms=None):
    manifest = read_json(folder / 'manifest.json')
    if manifest.get('preview_only'):
        raise ValueError('Preview batches cannot be uploaded.')
    path = folder / 'events.jsonl'
    events = read_events(path)
    receipt_path = folder / 'receipt.json'
    receipt = read_json(receipt_path)
    checksum = digest(path.read_bytes())
    if checksum != manifest['sha256'] or checksum != receipt['sha256'] or len(events) != manifest['events']:
        raise ValueError('Frozen upload input changed; refusing to resume.')
    if digest((folder / 'next_state.json').read_bytes()) != manifest['next_state_sha256']:
        raise ValueError('Frozen next checkpoint changed; refusing to resume.')
    offset = receipt['accepted']
    if not isinstance(offset, int) or not 0 <= offset <= len(events):
        raise ValueError('Invalid receipt offset.')
    acknowledged = 0
    for entry in receipt['receipts']:
        count = entry.get('events_ingested', 0)
        if entry.get('code') != 200 or not isinstance(count, int) or not 1 <= count <= 1000:
            raise ValueError('Invalid acknowledgement ledger.')
        acknowledged += count
        if entry.get('accepted_through') != acknowledged:
            raise ValueError('Non-contiguous acknowledgement ledger.')
    if acknowledged != offset:
        raise ValueError('Receipt offset does not match acknowledged events.')
    now_ms = now_ms or int(time.time() * 1000)
    if receipt['inflight'] and now_ms - receipt['inflight']['attempted_at_ms'] >= 6 * DAY:
        raise ValueError('An unacknowledged request is older than six days. Reconcile its ingestion before resuming; server deduplication is time-limited.')
    host = 'api.eu.amplitude.com' if zone == 'EU' else 'api2.amplitude.com'
    while offset < len(events):
        batch = events[offset:offset + 1000]
        if receipt['inflight'] is None:
            receipt['inflight'] = {'offset': offset, 'count': len(batch), 'attempted_at_ms': now_ms}
            atomic_json(receipt_path, receipt)
        if receipt['inflight']['offset'] != offset or receipt['inflight']['count'] != len(batch):
            raise ValueError('In-flight request does not match receipt offset.')
        payload = json.dumps({'api_key': key, 'events': batch}).encode()
        if len(payload) >= 20_000_000:
            raise ValueError('Batch exceeds Amplitude payload limit.')
        if sender:
            result = sender(batch)
        else:
            result = request_json(urllib.request.Request(f'https://{host}/batch', data=payload, headers={'Content-Type': 'application/json'}))
        count = result.get('events_ingested', result.get('num_events_ingested'))
        if result.get('code') != 200 or count != len(batch):
            raise ValueError('Amplitude did not acknowledge the entire batch; checkpoint retained.')
        offset += len(batch)
        receipt['accepted'] = offset
        receipt['inflight'] = None
        # Store only acknowledgement fields, never request bodies or arbitrary server text.
        receipt['receipts'].append({'accepted_through': offset, 'events_ingested': count, 'code': 200})
        atomic_json(receipt_path, receipt)
        print(f'Accepted {offset}/{len(events)}', flush=True)
    return receipt


def complete_pending(directory, state, key, zone, sender=None):
    folder = directory / state['pending_batch']
    upload_batch(folder, key, zone, sender=sender)
    next_state = read_json(folder / 'next_state.json')
    atomic_json(directory / 'state.json', next_state)
    print(f"Dataset current through {iso(next_state['cursor_ms'])} (UTC, exclusive boundary).", flush=True)
    return next_state


def parse_until(value, now):
    if value is None:
        return now
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise ValueError()
        target = int(parsed.timestamp() * 1000)
    except ValueError:
        raise ValueError('--until requires an ISO timestamp with timezone, e.g. 2026-12-09T12:00:00Z.') from None
    if target > now:
        raise ValueError('Future --until timestamps are not allowed.')
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='Offline preview with mock assignments; never uploaded and never advances the checkpoint.')
    parser.add_argument('--until', help='Optional past ISO timestamp with timezone. Default: current time, including the elapsed part of today.')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    key, deployment, zone = read_configuration(root)
    fingerprint = digest((key + '/' + deployment + '/' + zone).encode())
    directory = root / 'Data/TopUp'
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'run.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another top-up is running; this run made no changes.') from None
        now = int(time.time() * 1000)
        target = parse_until(args.until, now)
        hashes = verify_baseline(root)
        checkpoint = directory / 'state.json'
        if not checkpoint.exists():
            for receipt_path in directory.glob('batch-*/runs/*/receipt.json'):
                previous = read_json(receipt_path)
                if previous.get('accepted') or previous.get('inflight'):
                    raise ValueError('Top-up checkpoint is missing but upload history exists. Restore state.json from backup before continuing.')
        state = read_json(checkpoint) if checkpoint.exists() else bootstrap(root, fingerprint, hashes)
        if state.get('version') != 1 or state.get('project_id') != 929469 or not BASELINE <= state.get('cursor_ms', 0) <= now:
            raise ValueError('Invalid checkpoint version, project or timestamp; check the laptop clock and local state.')
        if state['model'] != MODEL or state['destination_fingerprint'] != fingerprint or state['baseline_hashes'] != hashes:
            raise ValueError('Checkpoint model, destination or baseline changed; refusing to mix datasets.')
        if state['pending_batch']:
            if args.dry_run:
                print('Interrupted upload pending. Run without --dry-run to resume its frozen batch; preview did not change it.')
                return
            pending_state = read_json(directory / state['pending_batch'] / 'next_state.json')
            if pending_state['cursor_ms'] > now:
                raise ValueError('Pending upload cutoff is ahead of the laptop clock; correct the clock before resuming.')
            print('Resuming interrupted upload before generating new data.', flush=True)
            state = complete_pending(directory, state, key, zone)
        if target <= state['cursor_ms']:
            print('No gap to fill. Checkpoint unchanged.')
            return
        if args.dry_run:
            # Never persist these mock assignments into the production checkpoint/cache.
            evaluator = lambda device: {'variant': 'control' if int(digest(device.encode()), 16) % 2 else 'treatment', 'experiment_key': ITERATION}
        else:
            evaluator = lambda device: evaluate(device, deployment, zone)
        print(f'Amplitude demo project 929469 · {zone} data residency', flush=True)
        print(f"{'PREVIEW ONLY' if args.dry_run else 'Top-up'}: {iso(state['cursor_ms'])} → {iso(target)}", flush=True)
        events, next_state = prepare(state, target, evaluator)
        if args.dry_run:
            preview_root = Path(tempfile.mkdtemp(prefix='preview-', dir=directory))
            folder, manifest = freeze_batch(preview_root, state, events, next_state, preview=True)
        else:
            # Discard only an orphan from preparation that never had a pending checkpoint;
            # use a unique parent, so previous artifacts remain available for auditing.
            run_root = Path(tempfile.mkdtemp(prefix='batch-', dir=directory))
            folder, manifest = freeze_batch(run_root, state, events, next_state)
            state['pending_batch'] = str(folder.relative_to(directory))
            atomic_json(checkpoint, state)
        print(f"Prepared {len(events)} events, {manifest['feedback_rows']} feedback comments, {manifest['prompt_observations']} prompt observations; {manifest['new_exposures']} new exposures.")
        print('Artifacts: ' + str(folder))
        if args.dry_run:
            print('Offline preview only: mock variant allocation; no Amplitude requests or checkpoint advancement.')
            return
        complete_pending(directory, state, key, zone)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, json.JSONDecodeError) as error:
        print('Top-up stopped: ' + str(error), file=sys.stderr)
        sys.exit(1)
