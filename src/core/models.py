"""Modelos de dados para organização, logs e histórico de desfazer."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class LogLevel(str, Enum):
    INFO = "info"
    SUCCESS = "success"
    SKIPPED = "skipped"
    WARNING = "warning"
    ERROR = "error"


@dataclass(slots=True)
class OrganizeOptions:
    base_path: str
    selected_extensions: list[str]
    organize_by_year: bool = False
    include_subfolders: bool = True


@dataclass(slots=True)
class LogEntry:
    timestamp: str
    level: LogLevel
    message: str
    detail: str = ""

    @classmethod
    def create(cls, level: LogLevel, message: str, detail: str = "") -> "LogEntry":
        return cls(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            level=level,
            message=message,
            detail=detail,
        )


@dataclass(slots=True)
class UndoRecord:
    original_path: str
    new_path: str


@dataclass(slots=True)
class UndoBatch:
    base_path: str
    created_at: datetime = field(default_factory=datetime.now)
    records: list[UndoRecord] = field(default_factory=list)
    created_dirs: list[str] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.records)


@dataclass(slots=True)
class RunSummary:
    total_files: int = 0
    renamed: int = 0
    skipped: int = 0
    errors: int = 0
    cancelled: bool = False
    elapsed_seconds: float = 0.0
    undo_batch: UndoBatch | None = None
    remaining_files: list[str] = field(default_factory=list)


@dataclass(slots=True)
class UndoSummary:
    total_records: int = 0
    restored: int = 0
    errors: int = 0
    removed_dirs: int = 0
    cancelled: bool = False
