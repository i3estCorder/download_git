import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import tempfile
import shutil
from gitsync.fallback_handler import FallbackHandler
from gitsync.models import SyncConfig, SyncStatus
from gitsync.git_runner import GitRunner, GitCommandError


class TestFallbackHandler(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.target_dir = Path(self.tmp_dir) / "repo"
        self.mock_runner = MagicMock(spec=GitRunner)
        self.fallback = FallbackHandler(git_runner=self.mock_runner)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_purge_directory(self):
        self.target_dir.mkdir(parents=True)
        test_file = self.target_dir / "some_file.txt"
        test_file.write_text("hello")

        self.assertTrue(self.target_dir.exists())
        self.fallback.purge_directory(self.target_dir)
        self.assertFalse(self.target_dir.exists())

    def test_fresh_clone_success(self):
        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir=self.target_dir,
            branch="main",
            depth=1,
            submodules=True
        )

        mock_res = MagicMock()
        mock_res.returncode = 0
        self.mock_runner.run.return_value = mock_res

        res = self.fallback.perform_fresh_clone(config)

        self.assertEqual(res.status, SyncStatus.SUCCESS_FRESH_CLONE)
        # Verify clone command call
        clone_call = self.mock_runner.run.call_args_list[0]
        args = clone_call[0][0]
        self.assertIn("clone", args)
        self.assertIn("https://github.com/vendor/repo.git", args)
        self.assertIn("--branch", args)
        self.assertIn("main", args)
        self.assertIn("--depth", args)
        self.assertIn("1", args)

    def test_fresh_clone_failure_raises(self):
        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir=self.target_dir
        )
        self.mock_runner.run.side_effect = GitCommandError(["clone"], 128, "", "fatal: repo not found")

        with self.assertRaises(GitCommandError):
            self.fallback.perform_fresh_clone(config)

    def test_fresh_clone_backup_purged_on_success(self):
        self.target_dir.mkdir(parents=True)
        test_file = self.target_dir / "old_file.txt"
        test_file.write_text("old content")

        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir=self.target_dir
        )
        mock_res = MagicMock()
        mock_res.returncode = 0

        def side_effect(*args, **kwargs):
            self.target_dir.mkdir(parents=True, exist_ok=True)
            return mock_res
        self.mock_runner.run.side_effect = side_effect

        res = self.fallback.perform_fresh_clone(config)
        self.assertEqual(res.status, SyncStatus.SUCCESS_FRESH_CLONE)
        
        backup_candidates = list(self.target_dir.parent.glob("repo.backup*"))
        self.assertEqual(len(backup_candidates), 0)
        self.assertTrue(self.target_dir.exists())

    def test_fresh_clone_backup_restored_on_failure(self):
        self.target_dir.mkdir(parents=True)
        test_file = self.target_dir / "old_file.txt"
        test_file.write_text("old content")

        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir=self.target_dir
        )
        
        self.mock_runner.run.side_effect = GitCommandError(["clone"], 128, "", "fatal: repo not found")

        with self.assertRaises(GitCommandError):
            self.fallback.perform_fresh_clone(config)

        self.assertTrue(self.target_dir.exists())
        self.assertTrue((self.target_dir / "old_file.txt").exists())
        self.assertEqual((self.target_dir / "old_file.txt").read_text(), "old content")


if __name__ == "__main__":
    unittest.main()
