"""Workers QThread para manter a UI 100% responsiva e thread-safe."""

from __future__ import annotations

import threading
import time

from PySide6.QtCore import QThread, Signal

from src.core import (
    LogEntry,
    OrganizeOptions,
    PhotoOrganizerCore,
    RunSummary,
    UndoBatch,
    UndoSummary,
)


class ScanWorker(QThread):
    """Varre a pasta selecionada em segundo plano sem travar a interface."""

    scan_finished = Signal(list, int)

    def __init__(
        self,
        core: PhotoOrganizerCore,
        path: str,
        selected_extensions: list[str],
        include_subfolders: bool,
        request_id: int,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._core = core
        self._path = path
        self._selected_extensions = selected_extensions
        self._include_subfolders = include_subfolders
        self._request_id = request_id
        self._stop_event = threading.Event()

    def cancel(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        files = self._core.scan_directory(
            self._path,
            self._selected_extensions,
            include_subfolders=self._include_subfolders,
            stop_event=self._stop_event,
        )
        if not self._stop_event.is_set():
            self.scan_finished.emit(files, self._request_id)


class OrganizeWorker(QThread):
    """Executa a renomeação/organização em segundo plano com throttle de progresso."""

    progress_updated = Signal(int, int, str, float, float, int, int, int)
    log_emitted = Signal(object)  # LogEntry
    finished_run = Signal(object)  # RunSummary

    def __init__(
        self,
        core: PhotoOrganizerCore,
        files: list[str],
        options: OrganizeOptions,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._core = core
        self._files = files
        self._options = options
        self._stop_event = threading.Event()
        self._last_progress_emit = 0.0

    def cancel(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        def on_progress(
            current: int,
            total: int,
            filename: str,
            elapsed: float,
            eta: float,
            renamed: int,
            skipped: int,
            errors: int,
        ) -> None:
            now = time.monotonic()
            if current == total or current == 1 or (now - self._last_progress_emit) >= 0.05:
                self._last_progress_emit = now
                self.progress_updated.emit(
                    current, total, filename, elapsed, eta, renamed, skipped, errors
                )

        def on_log(entry: LogEntry) -> None:
            self.log_emitted.emit(entry)

        summary = self._core.process_renaming(
            files=self._files,
            options=self._options,
            progress_callback=on_progress,
            log_callback=on_log,
            stop_event=self._stop_event,
        )
        self.finished_run.emit(summary)


class UndoWorker(QThread):
    """Desfaz uma execução anterior em segundo plano."""

    progress_updated = Signal(int, int, str)
    log_emitted = Signal(object)  # LogEntry
    finished_undo = Signal(object)  # UndoSummary

    def __init__(
        self,
        core: PhotoOrganizerCore,
        batch: UndoBatch,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._core = core
        self._batch = batch
        self._stop_event = threading.Event()
        self._last_progress_emit = 0.0

    def cancel(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        def on_progress(current: int, total: int, filename: str) -> None:
            now = time.monotonic()
            if current == total or current == 1 or (now - self._last_progress_emit) >= 0.05:
                self._last_progress_emit = now
                self.progress_updated.emit(current, total, filename)

        def on_log(entry: LogEntry) -> None:
            self.log_emitted.emit(entry)

        summary = self._core.undo_run(
            batch=self._batch,
            progress_callback=on_progress,
            log_callback=on_log,
            stop_event=self._stop_event,
        )
        self.finished_undo.emit(summary)
