import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import tempfile
import shutil
from gitsync.orchestrator import GitSyncOrchestrator
from gitsync.models import SyncConfig, SyncStatus, SyncResult
from gitsync.git_runner import GitRunner, GitCommandError
from gitsync.verifier import IntegrityVerifier
from gitsync.fallback_handler import FallbackHandler


class TestGitSyncOrchestrator(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.target_dir = Path(self.tmp_dir) / "repo"
        self.mock_runner = MagicMock(spec=GitRunner)
        self.mock_verifier = MagicMock(spec=IntegrityVerifier)
        self.mock_fallback = MagicMock(spec=FallbackHandler)

        self.mock_runner.is_git_available.return_value = True

        self.orchestrator = GitSyncOrchestrator(
            git_runner=self.mock_runner,
            verifier=self.mock_verifier,
            fallback_handler=self.mock_fallback
        )

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_sync_triggers_fresh_clone_when_dir_does_not_exist(self):
        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir=self.target_dir
        )
        self.mock_fallback.perform_fresh_clone.return_value = SyncResult(
            status=SyncStatus.SUCCESS_FRESH_CLONE,
            message="Fresh clone done"
        )

        res = self.orchestrator.sync(config)
        self.assertEqual(res.status, SyncStatus.SUCCESS_FRESH_CLONE)
        self.mock_fallback.perform_fresh_clone.assert_called_once_with(config)

    def test_sync_triggers_fresh_clone_when_not_a_git_repo(self):
        self.target_dir.mkdir(parents=True)
        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir=self.target_dir
        )
        self.mock_verifier.is_git_repository.return_value = False
        self.mock_fallback.perform_fresh_clone.return_value = SyncResult(
            status=SyncStatus.SUCCESS_FRESH_CLONE,
            message="Fresh clone done"
        )

        res = self.orchestrator.sync(config)
        self.assertEqual(res.status, SyncStatus.SUCCESS_FRESH_CLONE)

    def test_sync_incremental_success(self):
        self.target_dir.mkdir(parents=True)
        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir=self.target_dir,
            branch="main",
            submodules=True
        )
        self.mock_verifier.is_git_repository.return_value = True
        self.mock_verifier.verify_remote_url.return_value = True
        self.mock_verifier.verify_repo_health.return_value = True

        mock_res = MagicMock()
        mock_res.returncode = 0
        self.mock_runner.run.return_value = mock_res

        res = self.orchestrator.sync(config)

        self.assertEqual(res.status, SyncStatus.SUCCESS_INCREMENTAL)
        self.mock_verifier.clean_stale_locks.assert_called_once_with(self.target_dir)

    def test_sync_fallback_when_incremental_fails(self):
        self.target_dir.mkdir(parents=True)
        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir=self.target_dir
        )
        self.mock_verifier.is_git_repository.return_value = True
        self.mock_verifier.verify_remote_url.return_value = True
        self.mock_verifier.verify_repo_health.return_value = True

        # Simulate fetch failure
        self.mock_runner.run.side_effect = GitCommandError(["fetch"], 1, "", "network error")
        self.mock_fallback.perform_fresh_clone.return_value = SyncResult(
            status=SyncStatus.SUCCESS_FRESH_CLONE,
            message="Fresh clone after fetch failure"
        )

        res = self.orchestrator.sync(config)
        self.assertEqual(res.status, SyncStatus.SUCCESS_FRESH_CLONE)
        self.mock_fallback.perform_fresh_clone.assert_called_once_with(config)


if __name__ == "__main__":
    unittest.main()
