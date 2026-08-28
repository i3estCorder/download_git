import enum
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any


class SyncStatus(enum.Enum):
    SUCCESS_INCREMENTAL = "SUCCESS_INCREMENTAL"
    SUCCESS_FRESH_CLONE = "SUCCESS_FRESH_CLONE"
    FAILED_UNRECOVERABLE = "FAILED_UNRECOVERABLE"


@dataclass
class SyncConfig:
    remote_url: str
    target_dir: Path
    branch: str = "main"
    depth: Optional[int] = None
    submodules: bool = True
    lfs: bool = False
    timeout_seconds: int = 600

    def __post_init__(self):
        if isinstance(self.target_dir, str):
            self.target_dir = Path(self.target_dir)


@dataclass
class SyncResult:
    status: SyncStatus
    message: str
    details: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_success(self) -> bool:
        return self.status in (SyncStatus.SUCCESS_INCREMENTAL, SyncStatus.SUCCESS_FRESH_CLONE)
