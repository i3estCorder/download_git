import unittest
import tempfile
import shutil
import subprocess
from pathlib import Path
from gitsync.models import SyncConfig, SyncStatus
from gitsync.orchestrator import GitSyncOrchestrator
from gitsync.git_runner import GitRunner


class TestIntegrationGitSync(unittest.TestCase):
    """Integration test suite using real temporary Git repositories on disk."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.tmp_path = Path(self.tmp_dir)

        # 1. Create a remote bare repository
        self.remote_dir = self.tmp_path / "remote.git"
        subprocess.run(["git", "init", "--bare", str(self.remote_dir)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # 2. Create a working repository to populate remote
        self.seed_dir = self.tmp_path / "seed"
        subprocess.run(["git", "init", "-b", "main", str(self.seed_dir)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["git", "config", "user.name", "TestUser"], cwd=self.seed_dir, check=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.seed_dir, check=True)

        (self.seed_dir / "README.md").write_text("# Initial Commit\n")
        (self.seed_dir / ".gitignore").write_text("*.log\nbuild/\n")
        subprocess.run(["git", "add", "."], cwd=self.seed_dir, check=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=self.seed_dir, check=True)

        subprocess.run(["git", "remote", "add", "origin", str(self.remote_dir)], cwd=self.seed_dir, check=True)
        subprocess.run(["git", "push", "-u", "origin", "main"], cwd=self.seed_dir, check=True)

        # Target directory for gitsync
        self.target_dir = self.tmp_path / "local_repo"
        self.orchestrator = GitSyncOrchestrator()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_initial_fresh_clone_and_subsequent_incremental_sync(self):
        config = SyncConfig(
            remote_url=str(self.remote_dir),
            target_dir=self.target_dir,
            branch="main",
            submodules=False
        )

        # Step 1: Initial sync (Fresh clone because target_dir doesn't exist)
        res1 = self.orchestrator.sync(config)
        self.assertEqual(res1.status, SyncStatus.SUCCESS_FRESH_CLONE)
        self.assertTrue((self.target_dir / "README.md").exists())

        # Step 2: Push new commit to remote
        (self.seed_dir / "feature.txt").write_text("New feature")
        subprocess.run(["git", "add", "."], cwd=self.seed_dir, check=True)
        subprocess.run(["git", "commit", "-m", "Add feature"], cwd=self.seed_dir, check=True)
        subprocess.run(["git", "push", "origin", "main"], cwd=self.seed_dir, check=True)

        # Step 3: Incremental sync
        res2 = self.orchestrator.sync(config)
        self.assertEqual(res2.status, SyncStatus.SUCCESS_INCREMENTAL)
        self.assertTrue((self.target_dir / "feature.txt").exists())
        self.assertEqual((self.target_dir / "feature.txt").read_text(), "New feature")

    def test_untracked_and_ignored_artifact_cleanup(self):
        config = SyncConfig(
            remote_url=str(self.remote_dir),
            target_dir=self.target_dir,
            branch="main",
            submodules=False
        )
        self.orchestrator.sync(config)

        # Create dirty state: untracked files and ignored build artifacts
        (self.target_dir / "dirty_untracked.txt").write_text("junk")
        (self.target_dir / "app.log").write_text("ignored log file")
        build_dir = self.target_dir / "build"
        build_dir.mkdir()
        (build_dir / "output.bin").write_text("binary blob")

        self.assertTrue((self.target_dir / "dirty_untracked.txt").exists())
        self.assertTrue((self.target_dir / "app.log").exists())
        self.assertTrue((build_dir / "output.bin").exists())

        # Sync again
        res = self.orchestrator.sync(config)
        self.assertEqual(res.status, SyncStatus.SUCCESS_INCREMENTAL)

        # Verify dirty files & directories are purged completely
        self.assertFalse((self.target_dir / "dirty_untracked.txt").exists())
        self.assertFalse((self.target_dir / "app.log").exists())
        self.assertFalse(build_dir.exists())

    def test_remote_force_push_handling(self):
        config = SyncConfig(
            remote_url=str(self.remote_dir),
            target_dir=self.target_dir,
            branch="main",
            submodules=False
        )
        self.orchestrator.sync(config)

        # Force push on remote: reset seed repository commit history and force push
        (self.seed_dir / "rewritten.txt").write_text("Rewritten history")
        subprocess.run(["git", "add", "."], cwd=self.seed_dir, check=True)
        subprocess.run(["git", "commit", "--amend", "-m", "Rewritten initial commit"], cwd=self.seed_dir, check=True)
        subprocess.run(["git", "push", "--force", "origin", "main"], cwd=self.seed_dir, check=True)

        # Incremental sync should handle force-push via hard reset to origin/main
        res = self.orchestrator.sync(config)
        self.assertEqual(res.status, SyncStatus.SUCCESS_INCREMENTAL)
        self.assertTrue((self.target_dir / "rewritten.txt").exists())

    def test_stale_lock_file_recovery(self):
        config = SyncConfig(
            remote_url=str(self.remote_dir),
            target_dir=self.target_dir,
            branch="main",
            submodules=False
        )
        self.orchestrator.sync(config)

        # Inject stale lock file
        stale_lock = self.target_dir / ".git" / "index.lock"
        stale_lock.write_text("stale lock content")
        self.assertTrue(stale_lock.exists())

        # Sync should remove lock file and succeed
        res = self.orchestrator.sync(config)
        self.assertEqual(res.status, SyncStatus.SUCCESS_INCREMENTAL)
        self.assertFalse(stale_lock.exists())

    def test_corrupted_git_repo_self_healing_fallback(self):
        config = SyncConfig(
            remote_url=str(self.remote_dir),
            target_dir=self.target_dir,
            branch="main",
            submodules=False
        )
        self.orchestrator.sync(config)

        # Deliberately corrupt .git directory (break HEAD or objects)
        head_file = self.target_dir / ".git" / "HEAD"
        head_file.write_text("corrupted invalid ref content\n")

        # Sync should detect invalid git repo/health and execute self-healing fresh clone
        res = self.orchestrator.sync(config)
        self.assertEqual(res.status, SyncStatus.SUCCESS_FRESH_CLONE)
        self.assertTrue((self.target_dir / "README.md").exists())

    def test_tag_sync_without_fallback(self):
        # Create a tag in seed and push it to remote
        subprocess.run(["git", "tag", "v1.0.0"], cwd=self.seed_dir, check=True)
        subprocess.run(["git", "push", "origin", "v1.0.0"], cwd=self.seed_dir, check=True)

        config_tag = SyncConfig(
            remote_url=str(self.remote_dir),
            target_dir=self.target_dir,
            branch="v1.0.0",
            submodules=False
        )

        # Initial sync to tag should be FRESH_CLONE (since local doesn't exist)
        res1 = self.orchestrator.sync(config_tag)
        self.assertEqual(res1.status, SyncStatus.SUCCESS_FRESH_CLONE)

        # Subsequent sync to the same tag should be INCREMENTAL (no fallback!)
        res2 = self.orchestrator.sync(config_tag)
        self.assertEqual(res2.status, SyncStatus.SUCCESS_INCREMENTAL)



if __name__ == "__main__":
    unittest.main()
