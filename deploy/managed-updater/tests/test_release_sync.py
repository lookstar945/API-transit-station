import runpy
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


TOOL = Path(__file__).resolve().parents[3] / 'tools/prepare-managed-release.py'


class ReleaseSyncTests(unittest.TestCase):
    def setUp(self):
        self.tool = runpy.run_path(str(TOOL))['sync_official'].__globals__

    def test_conflicts_never_select_a_side_or_advance_baseline(self):
        path = 'frontend/src/components/common/VersionBadge.vue'
        git = Mock(side_effect=[(1, 'conflicts'), (0, path)])
        with patch.dict(self.tool, git=git), patch('subprocess.check_output', return_value=b'patch'):
            with self.assertRaisesRegex(RuntimeError, 'VersionBadge.vue'):
                self.tool['merge_official']('old', 'new')
        self.assertEqual([c.args[0] for c in git.call_args_list], ['apply', 'diff'])

    def test_empty_workflow_only_diff_is_not_an_apply_error(self):
        with patch('subprocess.check_output', return_value=b''):
            self.tool['merge_official']('old', 'new')

    def test_second_check_replacement_needs_manual_review(self):
        git = Mock(return_value=(0, 'A\tfirst.sql\nA\tsecond.sql'))
        with patch.dict(self.tool, git=git, safe_check_expansion=Mock(return_value=True)), \
                patch('subprocess.check_output', return_value=b'ALTER TABLE t DROP CONSTRAINT c;'):
            with self.assertRaisesRegex(RuntimeError, 'second.sql'):
                self.tool['check_migrations']('old', 'new')

    def test_retry_is_bounded_and_reads_only(self):
        error = self.tool['GitHubError']
        api = self.tool['API']
        with patch('time.sleep'), patch.object(self.tool['GitHub'], 'json') as request:
            request.side_effect = [error(503), TimeoutError(), {'ok': True}]
            self.assertEqual(api.json('repos/test/example'), {'ok': True})
            for method, status, count in [('GET', 403, 1), ('GET', 404, 1),
                                           ('GET', 502, 3), ('POST', 503, 1), ('PATCH', 503, 1)]:
                request.reset_mock()
                request.side_effect = error(status)
                with self.assertRaises(error):
                    api.json('repos/test/example', method)
                self.assertEqual(request.call_count, count)
