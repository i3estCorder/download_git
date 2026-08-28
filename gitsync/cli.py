import sys
import argparse
import logging
from pathlib import Path
from typing import List, Optional
from gitsync.models import SyncConfig, SyncStatus
from gitsync.orchestrator import GitSyncOrchestrator


def setup_logging(verbose: bool = False):
    """Sets up console logging format and level."""
    log_level = logging.DEBUG if verbose else logging.INFO
    log_format = "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"
    logging.basicConfig(
        level=log_level,
        format=log_format,
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)]
    )


def parse_args(args: Optional[List[str]] = None) -> argparse.Namespace:
    """Parses command line arguments."""
    parser = argparse.ArgumentParser(
        description="Vendor Git Incremental Synchronizer (Zero-Dependency Python 3 Tool)"
    )
    parser.add_argument(
        "--url",
        required=True,
        help="Remote Git repository URL (e.g. https://github.com/vendor/repo.git)"
    )
    parser.add_argument(
        "--dir",
        required=True,
        type=Path,
        help="Local target directory path to synchronize into"
    )
    parser.add_argument(
        "--branch", "--tag", "--ref", "--revision",
        default="main",
        dest="branch",
        help="Target branch, tag, commit hash, or ref to synchronize (default: main)"
    )
    parser.add_argument(
        "--depth",
        type=int,
        default=None,
        help="Shallow clone depth (e.g., 1). Omit for full clone."
    )
    parser.add_argument(
        "--no-submodules",
        dest="submodules",
        action="store_false",
        default=True,
        help="Disable recursive Git submodules initialization and synchronization"
    )
    parser.add_argument(
        "--lfs",
        action="store_true",
        default=False,
        help="Enable Git LFS pull after sync"
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=600,
        help="Execution timeout per Git command in seconds (default: 600)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        default=False,
        help="Enable verbose DEBUG level logging"
    )
    return parser.parse_args(args)


def main(argv: Optional[List[str]] = None) -> int:
    """Main CLI entrypoint."""
    parsed = parse_args(argv)
    setup_logging(parsed.verbose)

    config = SyncConfig(
        remote_url=parsed.url,
        target_dir=parsed.dir,
        branch=parsed.branch,
        depth=parsed.depth,
        submodules=parsed.submodules,
        lfs=parsed.lfs,
        timeout_seconds=parsed.timeout
    )

    orchestrator = GitSyncOrchestrator()
    result = orchestrator.sync(config)

    if result.is_success:
        logging.info(f"SUCCESS ({result.status.value}): {result.message}")
        return 0
    else:
        logging.error(f"FAILURE ({result.status.value}): {result.message}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
