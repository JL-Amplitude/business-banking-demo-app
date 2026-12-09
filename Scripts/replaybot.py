#!/usr/bin/env python3
"""Run genuine native iOS demo sessions. Requires Xcode and an iPhone Simulator.
No replay recording is fabricated or backdated. SDK masking stays enabled.
"""
import argparse
import fcntl
import html
import json
import os
import plistlib
import re
import subprocess
import sys
import uuid
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

SCENARIOS = ['onboarding_success', 'onboarding_glare_recovery', 'onboarding_glare_abandon',
             'transfer_success', 'transfer_timeout_retry', 'transfer_timeout_abandon', 'transfer_repeat']
LIBRARY = 'https://app.amplitude.com/analytics/jl-btgo-demo/session-replay?appId=929469'


def make_plan(root, scenarios, sessions, mode, pause, settle):
    unknown = set(scenarios) - set(SCENARIOS)
    if unknown or not scenarios:
        raise ValueError('Choose supported scenarios: ' + ', '.join(SCENARIOS))
    if not 1 <= sessions <= 50 or not .5 <= pause <= 5 or not 8 <= settle <= 60:
        raise ValueError('Sessions: 1–50; pause: 0.5–5 seconds; settle: 8–60 seconds.')
    if mode not in ['remote', 'control', 'treatment']:
        raise ValueError('Experiment mode must be remote, control or treatment.')
    run = datetime.now(timezone.utc).strftime('%Y%m%dt%H%M%Sz_') + uuid.uuid4().hex[:8]
    users = []
    manifest_path = root / 'Data/manifest.json'
    if manifest_path.exists():
        users = [e['user_id'] for e in json.loads(manifest_path.read_text()).get('identity_examples', [])]
    users = [u for u in users if re.fullmatch(r'btgo_[a-zA-Z0-9_]{1,120}', u)]
    actors = []
    for i in range(sessions):
        scenario = scenarios[i % len(scenarios)]
        persona = f'actor_{i+1:03}'
        user = f'btgo_replay_user_{run}_{persona}'
        if scenario.startswith('transfer') and users:
            user = users[i % len(users)]
        actors.append({'persona': persona, 'scenario': scenario, 'deviceID': f'btgo_replay_device_{run}_{persona}',
                       'userID': user, 'experimentMode': mode})
    return {'runID': run, 'actors': actors, 'pauseSeconds': pause, 'settleSeconds': settle}


def inject_plan(runfile, plan, destination):
    with runfile.open('rb') as stream:
        data = plistlib.load(stream)
    targets = []
    for configuration in data.get('TestConfigurations', []):
        targets.extend(configuration.get('TestTargets', []))
    if not targets:
        targets = [value for key, value in data.items() if not key.startswith('__') and isinstance(value, dict)]
    matching = [target for target in targets if target.get('BlueprintName') == 'BTGoDemoUITests'
                or target.get('TestTargetName') == 'BTGoDemoUITests']
    if len(matching) != 1:
        raise ValueError('Could not uniquely locate the BTGoDemoUITests runner in the generated xctestrun file.')
    target = matching[0]
    target.setdefault('EnvironmentVariables', {})['BTGO_REPLAY_BOT_CONFIG_JSON'] = json.dumps(plan, separators=(',', ':'))
    # Keep beside the original: __TESTROOT__ relative paths must stay valid.
    output = runfile.parent / ('ReplayBot-' + plan['runID'] + '.xctestrun')
    with output.open('wb') as stream:
        plistlib.dump(data, stream)
    return output


def simulator(requested):
    result = subprocess.run(['xcrun', 'simctl', 'list', 'devices', 'available', '--json'], check=True, capture_output=True, text=True)
    devices = [d for runtime, entries in json.loads(result.stdout)['devices'].items() if 'iOS' in runtime for d in entries if d['name'].startswith('iPhone')]
    if requested:
        devices = [d for d in devices if d['udid'] == requested]
    else:
        devices.sort(key=lambda d: (d.get('state') != 'Booted', d['name'] != 'iPhone 17 Pro', d['name']))
    if not devices:
        raise ValueError('No matching iPhone Simulator found. Install an iOS runtime in Xcode.')
    device = devices[0]
    if device['state'] != 'Booted':
        subprocess.run(['xcrun', 'simctl', 'boot', device['udid']], check=True)
    subprocess.run(['xcrun', 'simctl', 'bootstatus', device['udid'], '-b'], check=True, stdout=subprocess.DEVNULL)
    return device


def run_command(command, root, log):
    with log.open('w') as stream:
        result = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise ValueError(f'Xcode command failed. Inspect {log}. Completed sessions may already have uploaded; a rerun creates new sessions.')


def report(folder, plan, status):
    recordings = {}
    for path in (folder / 'attachments').glob('*.json'):
        try:
            value = json.loads(path.read_text())
            if isinstance(value, dict) and value.get('replay_bot_run_id') == plan['runID']:
                recordings[value['replay_bot_persona']] = value
        except (ValueError, KeyError):
            pass
    result = {'status': status, 'synthetic': True, 'run_id': plan['runID'], 'project_id': 929469,
              'replay_library': LIBRARY, 'actors': [],
              'note': 'SDK sessions are real current recordings of a synthetic app. Candidate IDs use actual SDK device/session values; recording availability is not asserted until Amplitude indexes them. Preview experiment modes do not emit exposures.'}
    for actor in plan['actors']:
        actual = recordings.get(actor['persona'])
        entry = {**actor, 'actual_sdk': actual, 'remote_assignment_encountered': bool(actual and actor['scenario'].startswith('onboarding') and actual.get('actual_experiment_mode') == 'remote'), 'recording_status': 'awaiting_amplitude_indexing' if actual else 'not_completed'}
        if actual and actual.get('actual_sdk_session_id', -1) > 0:
            entry['candidate_replay_id'] = actual['actual_sdk_device_id'] + '/' + str(actual['actual_sdk_session_id'])
            entry['candidate_replay_url'] = 'https://app.amplitude.com/analytics/jl-btgo-demo/session-replay/project/929469/search/replay?' + urllib.parse.urlencode({'sessionReplayId': entry['candidate_replay_id']})
        result['actors'].append(entry)
    (folder / 'report.json').write_text(json.dumps(result, indent=2))
    rows = ''.join('<tr><td>' + html.escape(a['persona']) + '</td><td>' + html.escape(a['scenario']) + '</td><td>' +
                   html.escape((a['actual_sdk'] or {}).get('actual_user_id') or ('Anonymous device: ' + a['deviceID'])) + '</td><td>' + html.escape(str((a['actual_sdk'] or {}).get('actual_variant', 'pending')) if a['scenario'].startswith('onboarding') else 'Not exposed in this session') + '</td><td>' +
                   (('<a href="' + html.escape(a['candidate_replay_url']) + '">Open after indexing</a><br>' + html.escape(a['candidate_replay_id'])) if a.get('candidate_replay_url') else 'Not completed') + '</td></tr>' for a in result['actors'])
    (folder / 'report.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>BT Go Replay Bot</title>'
        '<style>body{font:15px/1.6 system-ui;margin:40px;color:#101748}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:12px;overflow-wrap:anywhere}code{background:#eef1fa}</style>'
        '<h1>BT Go Replay Bot</h1><p>Run: <code>' + html.escape(plan['runID']) + '</code> · ' + html.escape(status) + '</p>'
        '<p><a href="' + LIBRARY + '">Open Amplitude Session Replay</a>. Filter using the event property <code>replay_bot_run_id</code> on <code>Replay Bot Session Started</code>, or use the user profile. Set Analytics dates to include today.</p>'
        '<p>Remote mode uses real flag assignment and exposure. Preview modes are excluded from experiment statistics. This traffic is synthetic and can be filtered with <code>replay_bot=true</code>; it is not evidence about real BT customers.</p>'
        '<table><tr><th>Actor</th><th>Scenario</th><th>User</th><th>Actual variant</th><th>SDK device/session (availability pending indexing)</th></tr>' + rows + '</table></html>')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sessions', type=int, help='Number of sessions; defaults to one per selected scenario (7).')
    parser.add_argument('--scenarios', default=','.join(SCENARIOS), help='Comma-separated scenario names; see Docs/REPLAY_BOT.md.')
    parser.add_argument('--experiment-mode', choices=['remote', 'control', 'treatment'], default='remote', help='Remote: real experiment. Control/treatment: previews, excluded from experiment statistics.')
    parser.add_argument('--pause', type=float, default=1, help='Base reading pause in seconds (0.5–5).')
    parser.add_argument('--settle', type=float, default=10, help='Keep each session alive for upload (8–60 seconds).')
    parser.add_argument('--simulator', help='Optional iPhone Simulator UDID.')
    parser.add_argument('--derived-data', type=Path, help='Optional existing build cache.')
    parser.add_argument('--plan-only', action='store_true', help='Write a local plan without launching Xcode or sending any data.')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    scenarios = [s.strip() for s in args.scenarios.split(',') if s.strip()]
    plan = make_plan(root, scenarios, args.sessions if args.sessions is not None else len(scenarios), args.experiment_mode, args.pause, args.settle)
    directory = root / 'Data/ReplayBot'
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'run.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another replay bot is using this simulator; wait for it to finish.') from None
        folder = directory / plan['runID']
        folder.mkdir()
        (folder / 'plan.json').write_text(json.dumps(plan, indent=2))
        print(f"Replay bot run {plan['runID']}: {len(plan['actors'])} sessions; experiment mode {args.experiment_mode}.", flush=True)
        if args.plan_only:
            print('Plan only. No app launched or data sent. Plan: ' + str(folder / 'plan.json'))
            return
        secret = root / 'Config/Secrets.xcconfig'
        match = re.search(r'^\s*AMPLITUDE_API_KEY\s*=\s*(\S+)\s*$', secret.read_text(), re.MULTILINE) if secret.exists() else None
        if not match or 'YOUR_' in match.group(1) or '$(' in match.group(1):
            raise ValueError('Configure the ignored Config/Secrets.xcconfig before generating live SDK sessions.')
        device = simulator(args.simulator)
        print('Simulator: ' + device['name'] + '. Building the instrumented app…', flush=True)
        derived = args.derived_data.resolve() if args.derived_data else directory / 'DerivedData'
        destination = 'platform=iOS Simulator,id=' + device['udid']
        base = ['xcodebuild', '-project', str(root / 'BTGoDemo.xcodeproj'), '-scheme', 'BTGoDemo',
                '-configuration', 'Debug', '-destination', destination, '-derivedDataPath', str(derived), '-parallel-testing-enabled', 'NO']
        run_command(base + ['build-for-testing'], root, folder / 'build.log')
        candidates = sorted([p for p in (derived / 'Build/Products').glob('*.xctestrun') if not p.name.startswith('ReplayBot-')], key=lambda p: p.stat().st_mtime, reverse=True)
        if not candidates:
            raise ValueError('Xcode did not generate an xctestrun file; inspect build.log.')
        runfile = inject_plan(candidates[0], plan, destination)
        print('Driving native scenarios. Keep the simulator available; do not interact with the app until finished.', flush=True)
        status = 'completed'
        try:
            run_command(['xcodebuild', 'test-without-building', '-xctestrun', str(runfile), '-destination', destination,
                '-only-testing:BTGoDemoUITests/BTGoReplayBotTests/testGenerateSessions', '-parallel-testing-enabled', 'NO',
                '-resultBundlePath', str(folder / 'sessions.xcresult')], root, folder / 'sessions.log')
        except ValueError:
            status = 'incomplete'
            raise
        finally:
            bundle = folder / 'sessions.xcresult'
            if bundle.exists():
                with (folder / 'export.log').open('w') as stream:
                    subprocess.run(['xcrun', 'xcresulttool', 'export', 'attachments', '--path', str(bundle), '--output-path', str(folder / 'attachments')], stdout=stream, stderr=subprocess.STDOUT)
            result = report(folder, plan, status)
            print('Session report: ' + str(folder / 'report.html'), flush=True)
            print('Completed SDK diagnostics: ' + str(sum(a['actual_sdk'] is not None for a in result['actors'])), flush=True)
        if not all(a['actual_sdk'] for a in result['actors']):
            raise ValueError('Some SDK session reports are missing; inspect sessions.log and export.log before claiming recording availability.')
        print('Finished. Allow Amplitude to process the recordings, then inspect the linked funnel, journey or exposure events.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print('Replay bot stopped: ' + str(error), file=sys.stderr)
        sys.exit(1)
