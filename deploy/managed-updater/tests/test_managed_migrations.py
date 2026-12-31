import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
from managed_migrations import safe_check_expansion


BASE = 'bbdd6de93857a7c3c1a678488f9a963ba4406896'
TREE = b'4d1eb86552c7ca97ea619d2774bfebf1404ccabd\n'
PATH = 'backend/migrations/254_allow_8k_image_usage.sql'
SQL = b"""-- Match the 8K pricing tier added in 253 while preserving the video exemptions.
ALTER TABLE usage_logs
    DROP CONSTRAINT IF EXISTS usage_logs_image_billing_size_check;

ALTER TABLE usage_logs
    ADD CONSTRAINT usage_logs_image_billing_size_check
    CHECK (
        image_count <= 0
        OR billing_mode = 'video'
        OR COALESCE(video_count, 0) > 0
        OR (
            image_size IS NOT NULL
            AND image_size IN ('1K', '2K', '4K', '8K', 'mixed')
        )
    ) NOT VALID;
"""
OLD = SQL.split(b'\n', 1)[1].replace(b"'8K', ", b'')
VIDEO_COUNT = b'        OR COALESCE(video_count, 0) > 0\n'


class ManagedMigrationsTest(unittest.TestCase):
    def setUp(self):
        git = patch('managed_migrations.subprocess.check_output', side_effect=[TREE, OLD])
        self.show = git.start()
        self.addCleanup(git.stop)

    def test_exact_extension_from_effective_check(self):
        self.assertTrue(safe_check_expansion(PATH, SQL, BASE, ROOT))
        self.show.assert_called_with(
            ['git', '--no-replace-objects', 'show',
             BASE + ':backend/migrations/172_video_per_second_billing_metadata.sql'],
            cwd=ROOT, stderr=subprocess.DEVNULL,
        )

    def test_other_strict_superset_with_same_reviewed_tree(self):
        expanded = SQL.replace(b"'8K'", b"'16K', '32K'")
        self.assertTrue(safe_check_expansion('backend/migrations/255_more_sizes.sql',
                                             expanded, 'a' * 40, ROOT))

    def test_unknown_path_or_history(self):
        for path in (PATH + '.sql', PATH.replace('254', '171'), PATH[:-4] + '_notx.sql'):
            self.assertFalse(safe_check_expansion(path, SQL, BASE, ROOT))
        self.assertFalse(safe_check_expansion(PATH, SQL, '--help', ROOT))
        self.show.assert_not_called()
        self.show.side_effect = [b'0' * 40, OLD]
        self.assertFalse(safe_check_expansion(PATH, SQL, BASE, ROOT))
        for history in (b'', OLD.replace(VIDEO_COUNT, b''), OLD * 2):
            self.show.side_effect = [TREE, history]
            self.assertFalse(safe_check_expansion(PATH, SQL, BASE, ROOT))
        for error in (FileNotFoundError(), subprocess.CalledProcessError(1, 'git')):
            self.show.side_effect = error
            self.assertFalse(safe_check_expansion(PATH, SQL, BASE, ROOT))

    def test_reject_other_changes(self):
        for old, new in (
            (VIDEO_COUNT, b''), (b"OR billing_mode = 'video'", b''),
            (b'image_count <= 0', b'image_count < 0'),
            (b'image_size IS NOT NULL', b'TRUE'),
            (b"'mixed'", b"'MIXED'"), (b"'1K', ", b''),
            (b"'8K', ", b''), (b"'8K'", b"'4K'"), (b"'8K'", b"'8K', '8K'"),
            (b"'8K'", b"'8K', NULL"), (b"'8K'", b"'8K') OR TRUE OR ('x'"),
            (b'NOT VALID', b''), (b'TABLE usage_logs', b'TABLE accounts'),
            (b'usage_logs_image_billing_size_check', b'other_check'),
            (b'ADD CONSTRAINT', b'ADD CONSTRAINT other_check CHECK (true); --'),
            (b'-- Match', b'--\rDELETE FROM users; -- Match'),
            (b';\n', b';\nDROP TABLE users;\n'), (b';\n', b';\n\x00'),
        ):
            with self.subTest(old=old, new=new):
                changed = SQL.replace(old, new, 1)
                self.assertNotEqual(changed, SQL)
                self.assertFalse(safe_check_expansion(PATH, changed, BASE, ROOT))
