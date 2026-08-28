import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
from gitsync.cli import parse_args, main
from gitsync.models import SyncStatus, SyncResult


class TestCLI(unittest.TestCase):
    def test_parse_args_required(self):
        args = parse_args(["--url", "https://github.com/vendor/repo.git", "--dir", "/tmp/repo"])
        self.assertEqual(args.url, "https://github.com/vendor/repo.git")
        self.assertEqual(args.dir, Path("/tmp/repo"))
        self.assertEqual(args.branch, "main")
        self.assertIsNone(args.depth)
        self.assertTrue(args.submodules)
        self.assertFalse(args.lfs)

    def test_parse_args_custom(self):
        args = parse_args([
            "--url", "git@github.com:vendor/repo.git",
            "--dir", "/custom/path",
            "--branch", "release-2.0",
            "--depth", "5",
            "--no-submodules",
            "--lfs",
            "--timeout", "1200",
            "-v"
        ])
        self.assertEqual(args.branch, "release-2.0")
        self.assertEqual(args.depth, 5)
        self.assertFalse(args.submodules)
        self.assertTrue(args.lfs)
        self.assertEqual(args.timeout, 1200)
        self.assertTrue(args.verbose)

    @patch("gitsync.cli.GitSyncOrchestrator")
    def test_main_cli_success_returns_zero(self, mock_orchestrator_cls):
        mock_orch = MagicMock()
        mock_orch.sync.return_value = SyncResult(
            status=SyncStatus.SUCCESS_INCREMENTAL,
            message="Done"
        )
        mock_orchestrator_cls.return_value = mock_orch

        exit_code = main(["--url", "https://github.com/vendor/repo.git", "--dir", "/tmp/repo"])
        self.assertEqual(exit_code, 0)

    @patch("gitsync.cli.GitSyncOrchestrator")
    def test_main_cli_failure_returns_one(self, mock_orchestrator_cls):
        mock_orch = MagicMock()
        mock_orch.sync.return_value = SyncResult(
            status=SyncStatus.FAILED_UNRECOVERABLE,
            message="Fatal"
        )
        mock_orchestrator_cls.return_value = mock_orch

        exit_code = main(["--url", "https://github.com/vendor/repo.git", "--dir", "/tmp/repo"])
        self.assertEqual(exit_code, 1)

    def test_parse_args_aliases(self):
        # Test --tag alias
        args_tag = parse_args(["--url", "https://github.com/vendor/repo.git", "--dir", "/tmp/repo", "--tag", "v1.0.0"])
        self.assertEqual(args_tag.branch, "v1.0.0")

        # Test --ref alias
        args_ref = parse_args(["--url", "https://github.com/vendor/repo.git", "--dir", "/tmp/repo", "--ref", "feature/abc"])
        self.assertEqual(args_ref.branch, "feature/abc")

        # Test --revision alias
        args_rev = parse_args(["--url", "https://github.com/vendor/repo.git", "--dir", "/tmp/repo", "--revision", "abcdef12"])
        self.assertEqual(args_rev.branch, "abcdef12")


if __name__ == "__main__":
    unittest.main()
