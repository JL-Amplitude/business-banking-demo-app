"""Offline regression tests for windowing, identities and transactional upload recovery."""
import copy
import fcntl
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Scripts'))
import topup


def assignment(device):
    return {'variant': 'control' if int(topup.digest(device.encode()), 16) % 2 else 'treatment', 'experiment_key': 'exp-1'}


def baseline(root):
    device = 'btgo_device_prospect_44_000'
    base = {'device_id': device, 'event_type': 'Onboarding Started', 'time': topup.BASELINE - 3600000,
            'platform': 'iOS', 'os_version': '26.2', 'event_properties': {'onboarding_id': 'onb_44_000'},
            'user_properties': {'customer_type': 'small_business'}}
    done = {**base, 'event_type': 'Onboarding Completed', 'time': base['time'] + 600000, 'user_id': 'btgo_customer_44_000'}
    original = [base, done]
    for name, events in [('Data/events.jsonl', original), ('Data/Experiment/events.jsonl', []), ('Data/Experiment/AssignmentHistory/events.jsonl', [])]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(''.join(json.dumps(e) + '\n' for e in events))
        topup.atomic_json(path.parent / 'upload_receipts.json', {'sha256': topup.digest(path.read_bytes()), 'accepted': len(events)})
    topup.atomic_json(root / 'Data/manifest.json', {'end': '2026-12-08', 'batch_id': 'btgo_2026_12_09_v1'})
    topup.atomic_json(root / 'Data/Experiment/assignments.json', {device: assignment(device)})
    return topup.bootstrap(root, 'test-destination', topup.verify_baseline(root))


class TopUpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = baseline(self.root)

    def test_partitioning_including_partial_days_is_exactly_repeatable(self):
        end = topup.BASELINE + 3 * topup.DAY + 12 * 3600000
        whole, _ = topup.prepare(self.state, end, assignment)
        state = self.state
        parts = []
        for target in [topup.BASELINE + 8 * 3600000, topup.BASELINE + 16 * 3600000,
                       topup.BASELINE + topup.DAY, end]:
            events, state = topup.prepare(state, target, assignment)
            parts.extend(events)
        self.assertEqual(whole, parts)
        self.assertEqual(len(parts), len({e['insert_id'] for e in parts}))
        self.assertTrue(all(topup.BASELINE <= e['time'] < end for e in parts))

    def test_full_story_and_anonymous_experiment_identity(self):
        events, state = topup.prepare(self.state, topup.BASELINE + 4 * topup.DAY, assignment)
        kinds = {e['event_type'] for e in events}
        self.assertTrue({'[AppsFlyer] Install', '[AppsFlyer] Complete Registration', '[AppsFlyer] Transfer Completed',
                         'Identity Verification Failed', 'Transfer Failed', 'Transfer Retried',
                         '[AI Feedback] Feedback', '[AI Visibility] Brand Snapshot', '[Demo AI Visibility] Prompt Evaluated'} <= kinds)
        exposures = [e for e in events if e['event_type'] == '$exposure']
        self.assertTrue(exposures)
        self.assertTrue(all('user_id' not in e for e in exposures))
        self.assertEqual(len(exposures), len({e['device_id'] for e in exposures}))
        self.assertTrue(any(e.get('user_id') == 'btgo_customer_44_000' and e['event_type'] == 'Transfer Started' for e in events))
        self.assertGreater(len(state['pool']), 1)
        by_device = {}
        for e in events:
            if e['event_type'].startswith('[Experiment Demo]'):
                by_device.setdefault(e['device_id'], []).append(e)
        for journey in by_device.values():
            completions = [e for e in journey if e['event_type'] == '[Experiment Demo] Onboarding Completed']
            if not completions:
                continue
            completed = completions[0]
            self.assertTrue(completed['event_properties']['required_checks_passed'])
            self.assertTrue(completed.get('user_id'))
            self.assertTrue(all(not e.get('user_id') for e in journey if e['time'] < completed['time']))
            viewed = {e['event_properties']['step_name'] for e in journey if e['event_type'].endswith('Step Viewed')}
            self.assertTrue({'Identity Document', 'Video Verification', 'Terms and Consents', 'Document Signing'} <= viewed)
            if completed['event_properties']['experiment_variant'] == 'treatment':
                self.assertEqual(len(viewed), 18)
                self.assertFalse(viewed & {'Before You Start', 'Card Delivery', 'Account Alerts'})
            else:
                self.assertEqual(len(viewed), 21)

    def test_new_customers_cannot_transfer_before_activation(self):
        events, _ = topup.prepare(self.state, topup.BASELINE + 3 * topup.DAY, assignment)
        activations = {e['device_id']: e['time'] for e in events if e['event_type'] == 'Account Activated'}
        for e in events:
            if e['event_type'] == 'Transfer Started' and e['device_id'] in activations:
                self.assertGreaterEqual(e['time'], activations[e['device_id']])

    def test_followups_are_deferred_and_assignments_stay_fixed(self):
        events, state = topup.prepare(self.state, topup.BASELINE + topup.DAY, assignment)
        self.assertTrue(any(e['event_type'] == '[Experiment Demo] First Transfer Completed' for e in state['pending_events']))
        original_assignments = copy.deepcopy(state['assignments'])
        later, next_state = topup.prepare(state, topup.BASELINE + 8 * topup.DAY, assignment)
        for device, value in original_assignments.items():
            self.assertEqual(value, next_state['assignments'][device])
        self.assertTrue(all(e['time'] >= topup.BASELINE + topup.DAY for e in later))
        self.assertTrue(all(e['time'] >= topup.BASELINE + 8 * topup.DAY for e in next_state['pending_events']))

    def frozen(self, count=2101, preview=False):
        events, after = topup.prepare(self.state, topup.BASELINE + 2 * topup.DAY, assignment)
        folder, _ = topup.freeze_batch(self.root / 'topup', self.state, events[:count], after, preview)
        return folder, after

    def test_resume_only_unacknowledged_chunks_and_advance_after_success(self):
        folder, after = self.frozen()
        directory = self.root / 'topup'
        state = copy.deepcopy(self.state)
        state['pending_batch'] = str(folder.relative_to(directory))
        topup.atomic_json(directory / 'state.json', state)
        calls = []
        def failing(batch):
            calls.append([e['insert_id'] for e in batch])
            if len(calls) == 2:
                raise TimeoutError('simulated lost response')
            return {'code': 200, 'events_ingested': len(batch)}
        with self.assertRaises(TimeoutError):
            topup.complete_pending(directory, state, 'test-key', 'US', failing)
        self.assertEqual(topup.read_json(folder / 'receipt.json')['accepted'], 1000)
        self.assertEqual(topup.read_json(directory / 'state.json')['cursor_ms'], topup.BASELINE)
        def success(batch):
            calls.append([e['insert_id'] for e in batch])
            return {'code': 200, 'events_ingested': len(batch)}
        result = topup.complete_pending(directory, state, 'test-key', 'US', success)
        self.assertEqual(calls[1], calls[2])
        self.assertEqual([len(c) for c in calls], [1000, 1000, 1000, 101])
        self.assertEqual(result['cursor_ms'], after['cursor_ms'])
        again = []
        topup.upload_batch(folder, 'test-key', 'US', lambda batch: again.append(batch))
        self.assertFalse(again)

    def test_changed_frozen_input_and_checkpoint_are_rejected(self):
        folder, _ = self.frozen(5)
        (folder / 'events.jsonl').write_text((folder / 'events.jsonl').read_text() + '\n')
        with self.assertRaisesRegex(ValueError, 'changed'):
            topup.upload_batch(folder, 'test-key', 'US')

    def test_tampered_next_state_is_rejected_before_upload(self):
        folder, _ = self.frozen(5)
        topup.atomic_json(folder / 'next_state.json', {'cursor_ms': 9999999999999})
        with self.assertRaisesRegex(ValueError, 'checkpoint changed'):
            topup.upload_batch(folder, 'test-key', 'US')

    def test_preview_batches_can_never_be_uploaded(self):
        folder, _ = self.frozen(5, preview=True)
        with self.assertRaisesRegex(ValueError, 'Preview batches'):
            topup.upload_batch(folder, 'test-key', 'US')

    def test_partial_server_acknowledgement_does_not_skip_rows(self):
        folder, _ = self.frozen(5)
        with self.assertRaisesRegex(ValueError, 'entire batch'):
            topup.upload_batch(folder, 'test-key', 'US', lambda batch: {'code': 200, 'events_ingested': 4})
        receipt = topup.read_json(folder / 'receipt.json')
        self.assertEqual(receipt['accepted'], 0)
        self.assertIsNotNone(receipt['inflight'])

    def test_corrupt_offset_or_expired_uncertain_upload_fails_closed(self):
        folder, _ = self.frozen(5)
        receipt = topup.read_json(folder / 'receipt.json')
        receipt['accepted'] = 1
        topup.atomic_json(folder / 'receipt.json', receipt)
        with self.assertRaisesRegex(ValueError, 'offset does not match'):
            topup.upload_batch(folder, 'test-key', 'US')
        receipt['accepted'] = 0
        receipt['inflight'] = {'offset': 0, 'count': 5, 'attempted_at_ms': 1000}
        topup.atomic_json(folder / 'receipt.json', receipt)
        with self.assertRaisesRegex(ValueError, 'six days'):
            topup.upload_batch(folder, 'test-key', 'US', now_ms=7 * topup.DAY)

    def test_baseline_changes_are_not_silently_accepted(self):
        (self.root / 'Data/events.jsonl').write_text('{}\n')
        with self.assertRaisesRegex(ValueError, 'changed'):
            topup.verify_baseline(self.root)

    def test_future_or_timezone_free_cutoff_is_rejected(self):
        for value in ['2030-01-01T00:00:00Z', '2026-12-09T12:00:00']:
            with self.assertRaises(ValueError):
                topup.parse_until(value, topup.BASELINE + topup.DAY)

    def test_dry_run_is_offline_and_does_not_create_checkpoint(self):
        with patch.object(topup, '__file__', str(self.root / 'Scripts/topup.py')), \
             patch.object(topup, 'read_configuration', return_value=('test-key', 'test-key', 'US')), \
             patch.object(topup.time, 'time', return_value=(topup.BASELINE + 12 * 3600000) / 1000), \
             patch.object(topup, 'request_json', side_effect=AssertionError('Network forbidden in preview')), \
             patch.object(sys, 'argv', ['topup.py', '--dry-run']):
            topup.main()
        self.assertFalse((self.root / 'Data/TopUp/state.json').exists())
        self.assertTrue(list((self.root / 'Data/TopUp').glob('preview-*/preview/*/manifest.json')))

    def test_end_to_end_same_cutoff_repeated_is_a_no_op(self):
        calls = []
        def upload(request):
            payload = json.loads(request.data)
            calls.append([e['insert_id'] for e in payload['events']])
            return {'code': 200, 'events_ingested': len(payload['events'])}
        with patch.object(topup, '__file__', str(self.root / 'Scripts/topup.py')), \
             patch.object(topup, 'read_configuration', return_value=('test-key', 'test-key', 'US')), \
             patch.object(topup.time, 'time', return_value=(topup.BASELINE + 12 * 3600000) / 1000), \
             patch.object(topup, 'evaluate', side_effect=lambda device, *args: assignment(device)), \
             patch.object(topup, 'request_json', side_effect=upload), \
             patch.object(sys, 'argv', ['topup.py']):
            topup.main()
            count = len(calls)
            self.assertGreater(count, 0)
            topup.main()
            self.assertEqual(len(calls), count)
        state = topup.read_json(self.root / 'Data/TopUp/state.json')
        self.assertEqual(state['cursor_ms'], topup.BASELINE + 12 * 3600000)
        self.assertIsNone(state['pending_batch'])
        (self.root / 'Data/TopUp/state.json').unlink()
        with patch.object(topup, '__file__', str(self.root / 'Scripts/topup.py')), \
             patch.object(topup, 'read_configuration', return_value=('test-key', 'test-key', 'US')), \
             patch.object(topup.time, 'time', return_value=(topup.BASELINE + 12 * 3600000) / 1000), \
             patch.object(sys, 'argv', ['topup.py']):
            with self.assertRaisesRegex(ValueError, 'checkpoint is missing'):
                topup.main()

    def test_clock_rollback_cannot_upload_a_pending_future_window(self):
        directory = self.root / 'Data/TopUp'
        events, after = topup.prepare(self.state, topup.BASELINE + 2 * topup.DAY, assignment)
        folder, _ = topup.freeze_batch(directory / 'batch-test', self.state, events, after)
        state = copy.deepcopy(self.state)
        state['destination_fingerprint'] = topup.digest(b'test-key/test-key/US')
        state['pending_batch'] = str(folder.relative_to(directory))
        topup.atomic_json(directory / 'state.json', state)
        with patch.object(topup, '__file__', str(self.root / 'Scripts/topup.py')), \
             patch.object(topup, 'read_configuration', return_value=('test-key', 'test-key', 'US')), \
             patch.object(topup.time, 'time', return_value=(topup.BASELINE + 12 * 3600000) / 1000), \
             patch.object(topup, 'request_json', side_effect=AssertionError('Network forbidden')), \
             patch.object(sys, 'argv', ['topup.py']):
            with self.assertRaisesRegex(ValueError, 'ahead of the laptop clock'):
                topup.main()

    def test_overlapping_run_is_rejected_before_generation(self):
        directory = self.root / 'Data/TopUp'
        directory.mkdir()
        with (directory / 'run.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch.object(topup, '__file__', str(self.root / 'Scripts/topup.py')), \
                 patch.object(topup, 'read_configuration', return_value=('test-key', 'test-key', 'US')), \
                 patch.object(sys, 'argv', ['topup.py']):
                with self.assertRaisesRegex(ValueError, 'Another top-up'):
                    topup.main()


if __name__ == '__main__':
    unittest.main()
