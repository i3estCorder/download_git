import os
import stat
import shutil
import logging
from pathlib import Path
from typing import Optional
from gitsync.models import SyncConfig, SyncResult, SyncStatus
from gitsync.git_runner import GitRunner, GitCommandError

logger = logging.getLogger("gitsync.fallback_handler")


class FallbackHandler:
    """Handles directory purging and clean fresh repository clone."""

    def __init__(self, git_runner: Optional[GitRunner] = None):
        self.git_runner = git_runner or GitRunner()

    def _remove_readonly(self, func, path, excinfo):
        """On error callback for shutil.rmtree to handle read-only files (e.g. .git objects)."""
        try:
            os.chmod(path, stat.S_IWRITE | stat.S_IWUSR)
            func(path)
        except Exception as e:
            logger.error(f"Failed to force-remove read-only file/dir {path}: {e}")

    def purge_directory(self, target_dir: Path) -> None:
        """Completely purges target directory if it exists."""
        if target_dir.exists():
            logger.info(f"Purging directory for fresh clone: {target_dir}")
            try:
                shutil.rmtree(target_dir, onerror=self._remove_readonly)
            except Exception as e:
                logger.error(f"Error purging directory {target_dir}: {e}")
                raise

    def perform_fresh_clone(self, config: SyncConfig) -> SyncResult:
        """Safely performs a fresh git clone, backing up and restoring existing directory on failure."""
        logger.warning(f"Initiating Fresh Clone Fallback for '{config.remote_url}' into '{config.target_dir}'")
        
        backup_dir = None
        if config.target_dir.exists():
            counter = 0
            while True:
                suffix = f".backup_{counter}" if counter > 0 else ".backup"
                candidate = config.target_dir.with_name(config.target_dir.name + suffix)
                if not candidate.exists():
                    backup_dir = candidate
                    break
                counter += 1
            
            logger.info(f"Backing up existing directory {config.target_dir} to {backup_dir}")
            try:
                config.target_dir.rename(backup_dir)
            except Exception as e:
                logger.error(f"Failed to backup directory {config.target_dir} before fresh clone: {e}")
                raise

        config.target_dir.parent.mkdir(parents=True, exist_ok=True)

        clone_args = ["clone", "--progress", config.remote_url, str(config.target_dir)]
        if config.branch:
            clone_args.extend(["--branch", config.branch])

        if config.depth and config.depth > 0:
            clone_args.extend(["--depth", str(config.depth), "--single-branch"])

        try:
            self.git_runner.run(clone_args, timeout=config.timeout_seconds, stream_output=True)
            logger.info(f"Fresh clone completed successfully into {config.target_dir}")

            # Post-clone setup
            if config.submodules:
                logger.info("Initializing and updating submodules...")
                self.git_runner.run(
                    ["submodule", "update", "--init", "--recursive", "--force"],
                    cwd=config.target_dir,
                    timeout=config.timeout_seconds
                )

            if config.lfs:
                logger.info("Pulling Git LFS artifacts...")
                try:
                    self.git_runner.run(
                        ["lfs", "pull"],
                        cwd=config.target_dir,
                        timeout=config.timeout_seconds
                    )
                except GitCommandError as lfs_err:
                    logger.warning(f"Git LFS pull failed (is git-lfs installed?): {lfs_err}")

            # Clean up the backup directory if cloning succeeded
            if backup_dir and backup_dir.exists():
                logger.info(f"Purging backup directory {backup_dir}")
                try:
                    shutil.rmtree(backup_dir, onerror=self._remove_readonly)
                except Exception as rmtree_err:
                    logger.warning(f"Failed to purge backup directory {backup_dir}: {rmtree_err}")

            return SyncResult(
                status=SyncStatus.SUCCESS_FRESH_CLONE,
                message=f"Successfully performed fresh clone of {config.remote_url}",
                details={"target_dir": str(config.target_dir), "branch": config.branch}
            )
        except Exception as e:
            logger.critical(f"Fresh clone failed: {e}. Restoring backup if available.")
            # Rollback: delete failed/partial clone and restore backup
            if config.target_dir.exists():
                try:
                    shutil.rmtree(config.target_dir, onerror=self._remove_readonly)
                except Exception as clean_err:
                    logger.error(f"Failed to clean up failed clone directory {config.target_dir}: {clean_err}")
            
            if backup_dir and backup_dir.exists():
                logger.info(f"Restoring backup directory {backup_dir} -> {config.target_dir}")
                try:
                    backup_dir.rename(config.target_dir)
                except Exception as restore_err:
                    logger.critical(f"CRITICAL: Failed to restore backup from {backup_dir} to {config.target_dir}: {restore_err}")
            
            raise
