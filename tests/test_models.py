import unittest
from pathlib import Path
from gitsync.models import SyncConfig, SyncResult, SyncStatus


class TestModels(unittest.TestCase):
    def test_sync_config_defaults(self):
        config = SyncConfig(
            remote_url="https://github.com/vendor/repo.git",
            target_dir="/tmp/repo"
        )
        self.assertEqual(config.remote_url, "https://github.com/vendor/repo.git")
        self.assertEqual(config.target_dir, Path("/tmp/repo"))
        self.assertEqual(config.branch, "main")
        self.assertIsNone(config.depth)
        self.assertTrue(config.submodules)
        self.assertFalse(config.lfs)
        self.assertEqual(config.timeout_seconds, 600)

    def test_sync_config_custom_values(self):
        config = SyncConfig(
            remote_url="git@github.com:vendor/repo.git",
            target_dir=Path("/custom/path"),
            branch="v1.2.0",
            depth=1,
            submodules=False,
            lfs=True,
            timeout_seconds=300
        )
        self.assertEqual(config.branch, "v1.2.0")
        self.assertEqual(config.depth, 1)
        self.assertFalse(config.submodules)
        self.assertTrue(config.lfs)
        self.assertEqual(config.timeout_seconds, 300)

    def test_sync_result(self):
        res = SyncResult(
            status=SyncStatus.SUCCESS_INCREMENTAL,
            message="Incremental sync completed",
            details={"fetched": True}
        )
        self.assertEqual(res.status, SyncStatus.SUCCESS_INCREMENTAL)
        self.assertTrue(res.is_success)
        self.assertEqual(res.message, "Incremental sync completed")


if __name__ == "__main__":
    unittest.main()
