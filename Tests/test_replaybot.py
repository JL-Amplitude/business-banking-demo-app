import importlib.util
import json
from pathlib import Path
import plistlib
import tempfile
import unittest

script = Path(__file__).resolve().parents[1] / 'Scripts/replaybot.py'
# Also support running the staging test before copying it into the repository.
if not script.exists():
    script = Path(__file__).with_name('replaybot.py')
spec = importlib.util.spec_from_file_location('replaybot', script)
replaybot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replaybot)


class ReplayBotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_synthetic_new_devices_and_reuse_of_confirmed_demo_users(self):
        p = self.root / 'Data/manifest.json';p.parent.mkdir()
        p.write_text(json.dumps({'identity_examples': [{'user_id': 'btgo_customer_00_000'}, {'user_id': 'real person@example.com'}]}))
        plan = replaybot.make_plan(self.root, ['onboarding_success', 'transfer_success'], 4, 'remote', 1, 10)
        self.assertEqual(len({a['deviceID'] for a in plan['actors']}), 4)
        self.assertTrue(all(a['deviceID'].startswith('btgo_replay_device_') for a in plan['actors']))
        self.assertTrue(plan['actors'][0]['userID'].startswith('btgo_replay_user_'))
        self.assertEqual(plan['actors'][1]['userID'], 'btgo_customer_00_000')
        self.assertNotEqual(plan['runID'], replaybot.make_plan(self.root, ['onboarding_success'], 1, 'remote', 1, 10)['runID'])

    def test_rejects_bad_scenarios_volume_and_timing(self):
        for scenarios, count, mode, pause, settle in [(['unknown'],1,'remote',1,10),([],1,'remote',1,10),
              (['transfer_success'],0,'remote',1,10),(['transfer_success'],51,'remote',1,10),
              (['transfer_success'],1,'fake_variant',1,10),(['transfer_success'],1,'remote',0,10),
              (['transfer_success'],1,'remote',1,0)]:
            with self.assertRaises(ValueError):
                replaybot.make_plan(self.root, scenarios, count, mode, pause, settle)

    def test_runner_plan_does_not_move_relative_test_paths_or_expose_secrets(self):
        runfile = self.root / 'BTGoDemo.xctestrun'
        data = {'TestConfigurations':[{'TestTargets':[{'BlueprintName':'BTGoDemoUITests',
                'TestBundlePath':'__TESTROOT__/BTGoDemoUITests.xctest','EnvironmentVariables':{'EXISTING':'preserved'}}]}]}
        with runfile.open('wb') as stream:plistlib.dump(data, stream)
        plan = replaybot.make_plan(self.root,['transfer_success'],1,'remote',1,10)
        output = replaybot.inject_plan(runfile,plan,'simulator')
        self.assertEqual(output.parent,runfile.parent)
        with output.open('rb') as stream:result=plistlib.load(stream)
        target=result['TestConfigurations'][0]['TestTargets'][0]
        self.assertEqual(target['EnvironmentVariables']['EXISTING'],'preserved')
        self.assertEqual(json.loads(target['EnvironmentVariables']['BTGO_REPLAY_BOT_CONFIG_JSON']),plan)
        self.assertNotIn('api_key',output.read_text().lower())

    def test_missing_diagnostics_are_not_reported_as_uploaded_recordings(self):
        plan=replaybot.make_plan(self.root,['onboarding_glare_abandon'],1,'remote',1,10)
        result=replaybot.report(self.root,plan,'incomplete')
        self.assertEqual(result['actors'][0]['recording_status'],'not_completed')
        self.assertNotIn('candidate_replay_id',result['actors'][0])

    def test_actual_sdk_ids_are_distinguished_from_verified_replay_availability(self):
        plan=replaybot.make_plan(self.root,['onboarding_glare_abandon'],1,'remote',1,10)
        actor=plan['actors'][0];p=self.root/'attachments';p.mkdir()
        (p/'actual.json').write_text(json.dumps({'replay_bot_run_id':plan['runID'],'replay_bot_persona':actor['persona'],
              'actual_sdk_device_id':actor['deviceID'],'actual_sdk_session_id':123456789,
              'actual_user_id':'','actual_variant':'control','actual_experiment_mode':'remote'}))
        result=replaybot.report(self.root,plan,'completed')
        self.assertEqual(result['actors'][0]['candidate_replay_id'],actor['deviceID']+'/123456789')
        self.assertEqual(result['actors'][0]['recording_status'],'awaiting_amplitude_indexing')
        self.assertTrue(result['actors'][0]['remote_assignment_encountered'])
        self.assertIn('Anonymous device:',(self.root/'report.html').read_text())


if __name__=='__main__':unittest.main()
