import logging
from pathlib import Path
from typing import Optional
from gitsync.git_runner import GitRunner, GitCommandError

logger = logging.getLogger("gitsync.verifier")


class IntegrityVerifier:
    """Verifies repository health, locks, and remote configuration."""

    def __init__(self, git_runner: Optional[GitRunner] = None):
        self.git_runner = git_runner or GitRunner()

    def clean_stale_locks(self, repo_dir: Path) -> int:
        """Finds and removes any .lock files in .git directory."""
        git_dir = repo_dir / ".git"
        if not git_dir.exists():
            return 0

        removed_count = 0
        try:
            # Handle directory or submodule file
            search_dir = git_dir if git_dir.is_dir() else repo_dir
            for lock_path in search_dir.glob("**/*.lock"):
                if lock_path.is_file():
                    try:
                        lock_path.unlink()
                        logger.warning(f"Removed stale lock file: {lock_path}")
                        removed_count += 1
                    except OSError as err:
                        logger.error(f"Failed to remove lock file {lock_path}: {err}")
        except Exception as e:
            logger.error(f"Error while scanning lock files in {repo_dir}: {e}")

        return removed_count

    def is_git_repository(self, repo_dir: Path) -> bool:
        """Checks whether repo_dir is a valid Git repository root."""
        git_item = repo_dir / ".git"
        if not git_item.exists():
            return False

        try:
            res = self.git_runner.run(
                ["rev-parse", "--is-inside-work-tree"],
                cwd=repo_dir,
                check=False
            )
            return res.returncode == 0 and res.stdout.strip() == "true"
        except Exception:
            return False

    def normalize_url(self, url: str) -> str:
        """Normalizes git URL for flexible comparison."""
        cleaned = url.strip().rstrip("/")
        if cleaned.endswith(".git"):
            cleaned = cleaned[:-4]
        return cleaned

    def verify_remote_url(self, repo_dir: Path, expected_url: str, remote_name: str = "origin") -> bool:
        """Verifies if the remote URL matches expected_url."""
        try:
            res = self.git_runner.run(
                ["remote", "get-url", remote_name],
                cwd=repo_dir,
                check=True
            )
            actual_url = res.stdout.strip()
            return self.normalize_url(actual_url) == self.normalize_url(expected_url)
        except (GitCommandError, Exception) as e:
            logger.warning(f"Failed to get remote URL for '{remote_name}' in {repo_dir}: {e}")
            return False

    def verify_repo_health(self, repo_dir: Path) -> bool:
        """Executes git fsck check to verify object database integrity."""
        try:
            # Run quick fsck check ignoring reflog metadata errors
            self.git_runner.run(
                ["fsck", "--no-full", "--no-dangling", "--no-reflogs"],
                cwd=repo_dir,
                check=True
            )
            return True
        except GitCommandError as e:
            logger.error(f"Repository fsck failed for {repo_dir}: {e.stderr}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error checking repo health for {repo_dir}: {e}")
            return False
