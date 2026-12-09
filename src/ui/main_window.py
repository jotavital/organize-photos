"""Janela principal moderna em PySide6 + Fluent Widgets."""

from __future__ import annotations

import os
from os.path import exists

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QCloseEvent, QDesktopServices, QIcon
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout
from qfluentwidgets import (
    CaptionLabel,
    FluentIcon,
    FluentTitleBar,
    InfoBar,
    InfoBarPosition,
    MessageBox,
    SubtitleLabel,
    TransparentToolButton,
    qconfig,
)
from qframelesswindow import FramelessWindow

from src.core import (
    OrganizeOptions,
    PhotoOrganizerCore,
    RunSummary,
    UndoBatch,
    UndoSummary,
)
from src.ui.components import ConfigPanel, StatusPanel
from src.ui.theme import get_palette, toggle_theme
from src.ui.workers import OrganizeWorker, ScanWorker, UndoWorker
from src.version import APP_DESCRIPTION, APP_NAME, APP_VERSION


class MainWindow(FramelessWindow):
    """Janela única moderna com configurações à esquerda e status/log à direita."""

    def __init__(self) -> None:
        super().__init__()
        self.core = PhotoOrganizerCore()

        self._files_to_process: list[str] = []
        self._scan_request_id: int = 0
        self._scan_worker: ScanWorker | None = None
        self._organize_worker: OrganizeWorker | None = None
        self._undo_worker: UndoWorker | None = None
        self._undo_stack: list[UndoBatch] = []

        self._setup_window()
        self._setup_ui()
        self._connect_signals()

        qconfig.themeChanged.connect(self._apply_window_style)
        self._apply_window_style()

    def _setup_window(self) -> None:
        self.setTitleBar(FluentTitleBar(self))
        self.titleBar.raise_()
        self.setWindowTitle(APP_NAME)
        self.resize(1120, 720)
        self.setMinimumSize(940, 620)

        icon_path = self.core.get_resource_path(os.path.join("assets", "app_icon.ico"))
        if exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        # Dá respiro ao ícone e título na barra de título Fluent
        self.titleBar.hBoxLayout.setContentsMargins(14, 0, 0, 0)
        self.titleBar.hBoxLayout.setSpacing(8)

    def _setup_ui(self) -> None:
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(20, self.titleBar.height() + 8, 20, 20)
        outer_layout.setSpacing(16)

        # --- Cabeçalho ---
        header_row = QHBoxLayout()
        header_row.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)

        title_line = QHBoxLayout()
        title_line.setSpacing(8)
        self.header_title = SubtitleLabel(APP_NAME, self)
        self.version_label = CaptionLabel(f"v{APP_VERSION}", self)
        title_line.addWidget(self.header_title)
        title_line.addWidget(self.version_label, alignment=Qt.AlignmentFlag.AlignBottom)
        title_line.addStretch()

        self.header_desc = CaptionLabel(APP_DESCRIPTION, self)

        title_col.addLayout(title_line)
        title_col.addWidget(self.header_desc)
        header_row.addLayout(title_col)
        header_row.addStretch()

        self.theme_btn = TransparentToolButton(FluentIcon.BRIGHTNESS, self)
        self.theme_btn.setToolTip("Alternar tema Claro / Escuro")
        self.theme_btn.setFixedSize(36, 36)
        header_row.addWidget(self.theme_btn)

        outer_layout.addLayout(header_row)

        # --- Corpo Principal (2 colunas) ---
        body_row = QHBoxLayout()
        body_row.setSpacing(16)

        self.config_panel = ConfigPanel(
            image_extensions=self.core.image_extensions,
            video_extensions=self.core.video_extensions,
            parent=self,
        )
        self.status_panel = StatusPanel(self)

        body_row.addWidget(self.config_panel)
        body_row.addWidget(self.status_panel, stretch=1)
        outer_layout.addLayout(body_row, stretch=1)

    def _connect_signals(self) -> None:
        self.theme_btn.clicked.connect(toggle_theme)
        self.config_panel.folder_changed.connect(lambda _: self._trigger_scan())
        self.config_panel.options_changed.connect(self._trigger_scan)

        self.status_panel.start_clicked.connect(self._start_organizing)
        self.status_panel.cancel_clicked.connect(self._cancel_current_task)
        self.status_panel.undo_clicked.connect(self._confirm_undo)
        self.status_panel.open_folder_clicked.connect(self._open_selected_folder)
        self.status_panel.log_exported.connect(self._on_log_exported)

    def _apply_window_style(self) -> None:
        p = get_palette()
        self.setStyleSheet(f"MainWindow {{ background-color: {p['window_bg']}; }}")
        self.header_desc.setStyleSheet(f"color: {p['text_secondary']};")
        self.version_label.setStyleSheet(
            f"color: {p['text_secondary']}; padding-bottom: 2px;"
        )

    def _is_busy(self) -> bool:
        org_running = self._organize_worker is not None and self._organize_worker.isRunning()
        undo_running = self._undo_worker is not None and self._undo_worker.isRunning()
        return org_running or undo_running

    def _sync_undo_button(self) -> None:
        if self._undo_stack and not self._is_busy():
            last_batch = self._undo_stack[-1]
            self.status_panel.set_undo_available(True, last_batch.count)
        else:
            self.status_panel.set_undo_available(False, 0)

    # --- Varredura assíncrona ---

    def _trigger_scan(self) -> None:
        if self._is_busy():
            return

        folder = self.config_panel.selected_path
        if not folder:
            self._files_to_process = []
            self.status_panel.set_scan_result(0, has_folder=False)
            return

        selected_exts = self.config_panel.get_selected_extensions()
        if not selected_exts:
            self._files_to_process = []
            self.status_panel.set_scan_result(0, has_folder=True)
            return

        if self._scan_worker is not None and self._scan_worker.isRunning():
            self._scan_worker.cancel()

        self._scan_request_id += 1
        req_id = self._scan_request_id
        self.status_panel.set_scanning_state(True)

        worker = ScanWorker(
            core=self.core,
            path=folder,
            selected_extensions=selected_exts,
            include_subfolders=self.config_panel.include_subfolders,
            request_id=req_id,
            parent=self,
        )
        worker.scan_finished.connect(self._on_scan_finished)
        worker.finished.connect(worker.deleteLater)
        self._scan_worker = worker
        worker.start()

    def _on_scan_finished(self, files: list[str], request_id: int) -> None:
        if request_id != self._scan_request_id:
            return
        self._files_to_process = files
        self.status_panel.set_scan_result(
            len(files), has_folder=bool(self.config_panel.selected_path)
        )
        self._sync_undo_button()

    # --- Organização ---

    def _start_organizing(self) -> None:
        if self._is_busy() or not self._files_to_process:
            return

        options = OrganizeOptions(
            base_path=self.config_panel.selected_path,
            selected_extensions=self.config_panel.get_selected_extensions(),
            organize_by_year=self.config_panel.organize_by_year,
            include_subfolders=self.config_panel.include_subfolders,
        )

        self.config_panel.set_controls_enabled(False)
        self.status_panel.reset_run_metrics()
        self.status_panel.set_running_state(True)

        worker = OrganizeWorker(
            core=self.core,
            files=list(self._files_to_process),
            options=options,
            parent=self,
        )
        worker.progress_updated.connect(self.status_panel.update_progress)
        worker.log_emitted.connect(self.status_panel.append_log)
        worker.finished_run.connect(self._on_organize_finished)
        worker.finished.connect(worker.deleteLater)
        self._organize_worker = worker
        worker.start()

    def _on_organize_finished(self, summary: RunSummary) -> None:
        self._organize_worker = None
        self.config_panel.set_controls_enabled(True)

        if summary.undo_batch is not None and summary.undo_batch.count > 0:
            self._undo_stack.append(summary.undo_batch)

        self.status_panel.renamed_card.set_value(summary.renamed)
        self.status_panel.skipped_card.set_value(summary.skipped)
        self.status_panel.errors_card.set_value(summary.errors)

        can_undo = bool(self._undo_stack)
        undo_count = self._undo_stack[-1].count if can_undo else 0
        self.status_panel.set_running_state(False, can_undo=can_undo, undo_count=undo_count)

        if summary.cancelled:
            self.status_panel.status_label.setText("Organização cancelada")
            InfoBar.warning(
                title="Operação cancelada",
                content=f"{summary.renamed} arquivo(s) foram organizados antes do cancelamento.",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP_RIGHT,
                duration=4500,
                parent=self,
            )
        elif summary.errors > 0:
            self.status_panel.status_label.setText("Concluído com avisos")
            InfoBar.warning(
                title="Concluído com erros",
                content=(
                    f"{summary.renamed} organizado(s), {summary.skipped} ignorado(s), "
                    f"{summary.errors} erro(s). Veja o log."
                ),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP_RIGHT,
                duration=5500,
                parent=self,
            )
        else:
            self.status_panel.status_label.setText("Organização concluída!")
            InfoBar.success(
                title="Tudo pronto!",
                content=(
                    f"{summary.renamed} arquivo(s) organizado(s) e "
                    f"{summary.skipped} já estavam corretos."
                ),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP_RIGHT,
                duration=4500,
                parent=self,
            )

        self._trigger_scan()

    # --- Cancelar ---

    def _cancel_current_task(self) -> None:
        if not self._is_busy():
            return

        dialog = MessageBox(
            "Cancelar operação",
            "Deseja realmente interromper o processo em andamento?",
            self,
        )
        dialog.yesButton.setText("Sim, cancelar")
        dialog.cancelButton.setText("Continuar")
        if dialog.exec():
            if self._organize_worker and self._organize_worker.isRunning():
                self._organize_worker.cancel()
            if self._undo_worker and self._undo_worker.isRunning():
                self._undo_worker.cancel()
            self.status_panel.current_file_label.setText(
                "Cancelando... Aguarde terminar o arquivo atual."
            )
            self.status_panel.cancel_btn.setEnabled(False)

    # --- Desfazer (Undo em memória) ---

    def _confirm_undo(self) -> None:
        if self._is_busy() or not self._undo_stack:
            return

        last_batch = self._undo_stack[-1]
        dialog = MessageBox(
            "Desfazer última organização",
            (
                f"Isso vai restaurar {last_batch.count} arquivo(s) para seus nomes e "
                "pastas originais desta sessão. Deseja continuar?"
            ),
            self,
        )
        dialog.yesButton.setText("Sim, desfazer")
        dialog.cancelButton.setText("Cancelar")
        if not dialog.exec():
            return

        batch = self._undo_stack.pop()
        self.config_panel.set_controls_enabled(False)
        self.status_panel.progress_bar.setValue(0)
        self.status_panel.percent_label.setText("0%")
        self.status_panel.set_running_state(True)

        worker = UndoWorker(core=self.core, batch=batch, parent=self)
        worker.progress_updated.connect(self.status_panel.update_undo_progress)
        worker.log_emitted.connect(self.status_panel.append_log)
        worker.finished_undo.connect(self._on_undo_finished)
        worker.finished.connect(worker.deleteLater)
        self._undo_worker = worker
        worker.start()

    def _on_undo_finished(self, summary: UndoSummary) -> None:
        self._undo_worker = None
        self.config_panel.set_controls_enabled(True)

        can_undo = bool(self._undo_stack)
        undo_count = self._undo_stack[-1].count if can_undo else 0
        self.status_panel.set_running_state(False, can_undo=can_undo, undo_count=undo_count)

        if summary.errors > 0:
            InfoBar.warning(
                title="Desfazer concluído com avisos",
                content=(
                    f"{summary.restored} restaurado(s) e {summary.errors} erro(s). "
                    "Confira o log."
                ),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP_RIGHT,
                duration=5000,
                parent=self,
            )
        else:
            InfoBar.success(
                title="Alterações desfeitas",
                content=f"{summary.restored} arquivo(s) restaurado(s) ao estado original.",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP_RIGHT,
                duration=4500,
                parent=self,
            )

        self._trigger_scan()

    # --- Utilitários ---

    def _open_selected_folder(self) -> None:
        folder = self.config_panel.selected_path
        if folder and exists(folder):
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def _on_log_exported(self, path: str) -> None:
        InfoBar.success(
            title="Log exportado",
            content=f"Arquivo salvo em: {os.path.basename(path)}",
            orient=Qt.Orientation.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP_RIGHT,
            duration=3500,
            parent=self,
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._is_busy():
            dialog = MessageBox(
                "Processo em andamento",
                "Uma operação ainda está sendo executada. Deseja cancelar e sair?",
                self,
            )
            dialog.yesButton.setText("Cancelar e sair")
            dialog.cancelButton.setText("Continuar")
            if not dialog.exec():
                event.ignore()
                return

            if self._organize_worker and self._organize_worker.isRunning():
                self._organize_worker.cancel()
                self._organize_worker.wait(3000)
            if self._undo_worker and self._undo_worker.isRunning():
                self._undo_worker.cancel()
                self._undo_worker.wait(3000)

        if self._scan_worker and self._scan_worker.isRunning():
            self._scan_worker.cancel()
            self._scan_worker.wait(1000)

        event.accept()
