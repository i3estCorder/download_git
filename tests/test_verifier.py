import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import tempfile
import shutil
from gitsync.verifier import IntegrityVerifier
from gitsync.git_runner import GitRunner, GitCommandError


class TestIntegrityVerifier(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.repo_dir = Path(self.tmp_dir) / "repo"
        self.git_dir = self.repo_dir / ".git"
        self.git_dir.mkdir(parents=True)
        self.mock_runner = MagicMock(spec=GitRunner)
        self.verifier = IntegrityVerifier(git_runner=self.mock_runner)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_clean_stale_locks(self):
        lock_file = self.git_dir / "index.lock"
        lock_file.write_text("lock content")
        sub_lock = self.git_dir / "refs" / "heads" / "main.lock"
        sub_lock.parent.mkdir(parents=True)
        sub_lock.write_text("lock content")

        self.assertTrue(lock_file.exists())
        self.assertTrue(sub_lock.exists())

        removed_count = self.verifier.clean_stale_locks(self.repo_dir)

        self.assertEqual(removed_count, 2)
        self.assertFalse(lock_file.exists())
        self.assertFalse(sub_lock.exists())

    def test_is_git_repository_false_when_no_git_dir(self):
        non_git = Path(self.tmp_dir) / "empty"
        non_git.mkdir()
        self.assertFalse(self.verifier.is_git_repository(non_git))

    def test_is_git_repository_true_when_rev_parse_succeeds(self):
        mock_res = MagicMock()
        mock_res.returncode = 0
        mock_res.stdout = "true\n"
        self.mock_runner.run.return_value = mock_res
        self.assertTrue(self.verifier.is_git_repository(self.repo_dir))

    def test_verify_remote_url_match(self):
        mock_res = MagicMock()
        mock_res.stdout = "https://github.com/vendor/repo.git\n"
        self.mock_runner.run.return_value = mock_res

        self.assertTrue(self.verifier.verify_remote_url(self.repo_dir, "https://github.com/vendor/repo.git"))
        self.assertTrue(self.verifier.verify_remote_url(self.repo_dir, "https://github.com/vendor/repo"))

    def test_verify_remote_url_mismatch(self):
        mock_res = MagicMock()
        mock_res.stdout = "https://github.com/vendor/old_repo.git\n"
        self.mock_runner.run.return_value = mock_res

        self.assertFalse(self.verifier.verify_remote_url(self.repo_dir, "https://github.com/vendor/new_repo.git"))

    def test_verify_repo_health_success(self):
        mock_res = MagicMock()
        mock_res.returncode = 0
        self.mock_runner.run.return_value = mock_res

        self.assertTrue(self.verifier.verify_repo_health(self.repo_dir))

    def test_verify_repo_health_failure(self):
        self.mock_runner.run.side_effect = GitCommandError(["fsck"], 1, "", "dangling commit")

        self.assertFalse(self.verifier.verify_repo_health(self.repo_dir))


if __name__ == "__main__":
    unittest.main()
