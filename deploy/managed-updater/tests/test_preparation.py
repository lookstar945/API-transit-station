import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class PreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location('preparation_server', source / 'server.py')
        cls.server = importlib.util.module_from_spec(spec)
        with patch.object(sys, 'path', [str(source), *sys.path]), patch.object(Path, 'read_text', return_value='x' * 40):
            spec.loader.exec_module(cls.server)

    def setUp(self):
        self.run_info = {'id': 42, 'head_sha': 'b' * 40, 'conclusion': 'failure', 'status': 'completed',
                         'html_url': 'https://github.com/example/app/actions/runs/42'}
        self.runs = {'workflow_runs': [self.run_info]}
        self.ready = {'manifest': {'version': '1.2.3', 'commit': 'a' * 40}, 'release': {}}

    def test_only_exposes_known_stage_from_failed_step(self):
        server = self.server
        for name, stage in [('Verify release and deployment contracts', 'verify'),
                            ('Synchronize official stable release and preserve custom integrations', 'sync'),
                            ('Set up Docker Buildx', 'setup'), ('Build the exact prepared source', 'build'),
                            ('Check frontend types and managed update behavior', 'build'),
                            ('Stop repeated build of unchanged failing source', 'build'),
                            ('Publish complete source and Docker image as one managed release', 'publish'),
                            ('sensitive detail', None)]:
            jobs = {'jobs': [{'steps': [{'name': 'Set up job', 'conclusion': 'success'},
                                       {'name': name, 'conclusion': 'failure'}]}]}
            with self.subTest(name=name), patch.object(server.API, 'json', side_effect=[self.runs, jobs]) as api:
                status = server.preparation_status('1.2.3', None)
                self.assertEqual(status['state'], 'failed')
                self.assertEqual(status.get('failed_step'), stage)
                self.assertNotIn(name, str(status))
                self.assertEqual(api.call_count, 2)
                api.assert_called_with(f'repos/{server.REPOSITORY}/actions/runs/42/jobs', 'GET', None, timeout=4)

    def test_same_version_fix_failure_keeps_validated_update_available(self):
        server = self.server
        for error in [server.GitHubError(403), TimeoutError(), {'jobs': None}]:
            with self.subTest(error=error), patch.object(server, 'github', side_effect=[self.runs, error]), \
                    patch.object(server, 'docker', return_value={'Config': {'Labels': {}}}):
                status = server.preparation_status('1.2.3', self.ready)
                result = server.check_result('1.2.3', {'ready': self.ready, 'preparation': status})
                self.assertTrue(result['has_update'])
                self.assertEqual(result['managed_release']['preparation']['state'], 'failed')
                self.assertNotIn('failed_step', status)
                self.assertEqual(status['url'], self.run_info['html_url'])

    def test_published_commit_recheck_cannot_override_ready_unless_official_is_newer(self):
        self.run_info['head_sha'] = self.ready['manifest']['commit']
        with patch.object(self.server, 'github', side_effect=[self.runs, self.runs, {'jobs': []}]) as api:
            self.assertEqual(self.server.preparation_status('1.2.3', self.ready)['state'], 'ready')
            self.assertEqual(api.call_count, 1)
            self.assertEqual(self.server.preparation_status('1.2.4', self.ready)['state'], 'failed')

    def test_missing_actions_access_preserves_catalog_state(self):
        with patch.object(self.server, 'github', side_effect=self.server.GitHubError(403)):
            self.assertEqual(self.server.preparation_status('1.2.3', self.ready)['state'], 'ready')
            self.assertEqual(self.server.preparation_status('1.2.4', self.ready)['state'], 'waiting')

    def test_in_progress_or_invalid_run_id_skips_jobs(self):
        self.run_info['id'] = '../logs'
        with patch.object(self.server, 'github', return_value=self.runs) as api:
            self.assertEqual(self.server.preparation_status('1.2.3', None)['state'], 'failed')
            self.run_info['status'] = 'in_progress'
            self.assertEqual(self.server.preparation_status('1.2.3', None)['state'], 'preparing')
            self.assertEqual(api.call_count, 2)
