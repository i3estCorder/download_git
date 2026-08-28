import unittest
from unittest.mock import patch, MagicMock
import subprocess
from pathlib import Path
from gitsync.git_runner import GitRunner, GitCommandError


class TestGitRunner(unittest.TestCase):
    def setUp(self):
        self.runner = GitRunner()

    @patch("subprocess.run")
    def test_run_success(self, mock_subprocess_run):
        mock_completed = MagicMock()
        mock_completed.returncode = 0
        mock_completed.stdout = "git version 2.39.0\n"
        mock_completed.stderr = ""
        mock_subprocess_run.returncode = 0
        mock_subprocess_run.return_value = mock_completed

        result = self.runner.run(["version"])
        self.assertEqual(result.stdout.strip(), "git version 2.39.0")

        # Verify GIT_TERMINAL_PROMPT environment variable was passed
        kwargs = mock_subprocess_run.call_args[1]
        self.assertEqual(kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")

    @patch("subprocess.run")
    def test_run_failure_raises_git_command_error(self, mock_subprocess_run):
        mock_completed = MagicMock()
        mock_completed.returncode = 128
        mock_completed.stdout = ""
        mock_completed.stderr = "fatal: not a git repository\n"
        mock_subprocess_run.return_value = mock_completed

        with self.assertRaises(GitCommandError) as ctx:
            self.runner.run(["status"], cwd=Path("/tmp/fake"))

        self.assertEqual(ctx.exception.returncode, 128)
        self.assertIn("fatal: not a git repository", ctx.exception.stderr)

    @patch("subprocess.run")
    def test_run_no_check_returns_failed_process(self, mock_subprocess_run):
        mock_completed = MagicMock()
        mock_completed.returncode = 1
        mock_completed.stdout = ""
        mock_completed.stderr = "error"
        mock_subprocess_run.return_value = mock_completed

        result = self.runner.run(["status"], check=False)
        self.assertEqual(result.returncode, 1)

    @patch("subprocess.run")
    def test_is_git_available(self, mock_subprocess_run):
        mock_completed = MagicMock()
        mock_completed.returncode = 0
        mock_subprocess_run.return_value = mock_completed
        self.assertTrue(self.runner.is_git_available())


if __name__ == "__main__":
    unittest.main()
