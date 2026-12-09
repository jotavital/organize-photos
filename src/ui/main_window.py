"""Janela principal Studio Minimal com barra de título unificada e atalhos de teclado."""

from __future__ import annotations

import os
from os.path import exists, splitext

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QCloseEvent, QColor, QDesktopServices, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout
from shiboken6 import isValid as qt_is_valid
from qfluentwidgets import (
    FluentIcon,
    FluentTitleBar,
    InfoBar,
    InfoBarPosition,
    MessageBox,
    TransparentToolButton,
    isDarkTheme,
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
from src.version import APP_NAME, APP_VERSION


class StudioTitleBar(FluentTitleBar):
    """Barra de título unificada (44px) com ícone, título, badge de versão e alternador de tema."""

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.setObjectName("StudioTitleBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(44)

        self.hBoxLayout.setContentsMargins(16, 0, 0, 0)
        self.hBoxLayout.setSpacing(10)

        self.iconLabel.setFixedSize(18, 18)
        self.iconLabel.setScaledContents(True)

        # Badge sutil de versão logo após o título
        self.version_badge = QLabel(f"v{APP_VERSION}", self)
        self.version_badge.setObjectName("VersionBadge")
        self.hBoxLayout.insertWidget(
            2,
            self.version_badge,
            0,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        )

        # Botão de tema claro/escuro alinhado à direita, antes dos botões da janela
        self.theme_btn = TransparentToolButton(FluentIcon.BRIGHTNESS, self)
        self.theme_btn.setFixedSize(32, 32)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.setToolTip("Alternar tema Claro / Escuro")
        insert_idx = max(0, self.hBoxLayout.count() - 1)
        self.hBoxLayout.insertWidget(
            insert_idx,
            self.theme_btn,
            0,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        )

        # Alinha os botões nativos (minimizar/maximizar/fechar) ao centro vertical da barra
        self.vBoxLayout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.buttonLayout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        for btn in (self.minBtn, self.maxBtn, self.closeBtn):
            btn.setFixedSize(44, 32)

        self.apply_style()

    def setIcon(self, icon) -> None:
        self.iconLabel.setPixmap(QIcon(icon).pixmap(18, 18))

    def apply_style(self) -> None:
        p = get_palette()
        self.setStyleSheet(
            f"""
            StudioTitleBar {{
                background-color: {p['titlebar_bg']};
                border-bottom: 1px solid {p['divider']};
            }}
            """
        )
        self.titleLabel.setStyleSheet(
            f"color: {p['text_primary']}; font-size: 13px; font-weight: 600; "
            f"background: transparent; margin: 0; padding: 0;"
        )
        self.version_badge.setStyleSheet(
            f"""
            QLabel#VersionBadge {{
                background-color: {p['card_bg']};
                color: {p['text_muted']};
                border: 1px solid {p['border']};
                border-radius: 5px;
                padding: 1px 6px;
                font-size: 10.5px;
                font-weight: 600;
            }}
            """
        )

        # Atualiza cores dos ícones dos botões de janela (min/max/close) conforme tema
        btn_fg = QColor(p["text_secondary"])
        btn_hover_bg = QColor(p["hover_bg"])
        for btn in (self.minBtn, self.maxBtn):
            btn.setNormalColor(btn_fg)
            btn.setHoverColor(QColor(p["text_primary"]))
            btn.setHoverBackgroundColor(btn_hover_bg)
            btn.setPressedColor(QColor(p["text_primary"]))
            btn.setPressedBackgroundColor(QColor(p["border"]))
        self.closeBtn.setNormalColor(btn_fg)

        # Alterna tooltip e ícone visualmente claro
        self.theme_btn.setToolTip(
            "Mudar para tema Claro" if isDarkTheme() else "Mudar para tema Escuro"
        )


class MainWindow(FramelessWindow):
    """Janela principal em duas colunas fixas estilo Studio Minimal."""

    def __init__(self) -> None:
        super().__init__()
        self.core = PhotoOrganizerCore()

        self._files_to_process: list[str] = []
        self._pending_resume_files: list[str] = []
        self._last_run_options: OrganizeOptions | None = None
        self._resume_base_total: int = 0
        self._resume_base_processed: int = 0
        self._resume_base_renamed: int = 0
        self._resume_base_skipped: int = 0
        self._resume_base_errors: int = 0
        self._resume_base_elapsed: float = 0.0
        self._scan_request_id: int = 0
        self._scan_worker: ScanWorker | None = None
        self._organize_worker: OrganizeWorker | None = None
        self._undo_worker: UndoWorker | None = None
        self._undo_stack: list[UndoBatch] = []

        self._setup_window()
        self._setup_ui()
        self._setup_shortcuts()
        self._connect_signals()

        qconfig.themeChanged.connect(self._apply_window_style)
        self._apply_window_style()

    def _setup_window(self) -> None:
        self.studio_title_bar = StudioTitleBar(self)
        self.setTitleBar(self.studio_title_bar)
        self.setWindowTitle(APP_NAME)
        self.resize(1160, 740)
        self.setMinimumSize(960, 620)

        icon_path = self.core.get_resource_path(os.path.join("assets", "app_icon.ico"))
        if exists(icon_path):
            icon = QIcon(icon_path)
            self.setWindowIcon(icon)
            self.studio_title_bar.setIcon(icon)

        self.titleBar.raise_()

    def _setup_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, self.studio_title_bar.height(), 0, 0)
        root_layout.setSpacing(0)

        split_row = QHBoxLayout()
        split_row.setContentsMargins(0, 0, 0, 0)
        split_row.setSpacing(0)

        self.config_panel = ConfigPanel(
            image_extensions=self.core.image_extensions,
            video_extensions=self.core.video_extensions,
            parent=self,
        )
        self.status_panel = StatusPanel(self)

        split_row.addWidget(self.config_panel)
        split_row.addWidget(self.status_panel, stretch=1)
        root_layout.addLayout(split_row, stretch=1)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+O"), self).activated.connect(
            self._shortcut_open_folder
        )
        QShortcut(QKeySequence("Ctrl+Z"), self).activated.connect(self._confirm_undo)
        QShortcut(QKeySequence("Escape"), self).activated.connect(
            self._cancel_current_task
        )

    def _connect_signals(self) -> None:
        self.studio_title_bar.theme_btn.clicked.connect(toggle_theme)
        self.config_panel.folder_changed.connect(lambda _: self._trigger_scan())
        self.config_panel.options_changed.connect(self._trigger_scan)

        self.status_panel.start_clicked.connect(self._start_organizing)
        self.status_panel.cancel_clicked.connect(self._cancel_current_task)
        self.status_panel.undo_clicked.connect(self._confirm_undo)
        self.status_panel.open_folder_clicked.connect(self._open_selected_folder)
        self.status_panel.log_exported.connect(self._on_log_exported)

    def _apply_window_style(self) -> None:
        p = get_palette()
        self.setStyleSheet(f"MainWindow {{ background-color: {p['workspace_bg']}; }}")
        self.studio_title_bar.apply_style()

    def _shortcut_open_folder(self) -> None:
        if not self._is_busy():
            self.config_panel.open_folder_dialog()

    @staticmethod
    def _is_worker_running(worker) -> bool:
        return worker is not None and qt_is_valid(worker) and worker.isRunning()

    def _clear_scan_worker(self, worker: ScanWorker) -> None:
        if self._scan_worker is worker:
            self._scan_worker = None

    def _is_busy(self) -> bool:
        return self._is_worker_running(self._organize_worker) or self._is_worker_running(
            self._undo_worker
        )

    def _is_scanning(self) -> bool:
        return self._is_worker_running(self._scan_worker)

    def _clear_resume_state(self) -> None:
        self._pending_resume_files = []
        self._last_run_options = None
        self._resume_base_total = 0
        self._resume_base_processed = 0
        self._resume_base_renamed = 0
        self._resume_base_skipped = 0
        self._resume_base_errors = 0
        self._resume_base_elapsed = 0.0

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

        self._clear_resume_state()
        self._files_to_process = []

        folder = self.config_panel.selected_path
        if not folder:
            self.status_panel.set_scan_result(0, 0, 0, has_folder=False)
            return

        selected_exts = self.config_panel.get_selected_extensions()
        if not selected_exts:
            self.status_panel.set_scan_result(0, 0, 0, has_folder=True)
            return

        if self._is_worker_running(self._scan_worker):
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
        worker.finished.connect(lambda w=worker: self._clear_scan_worker(w))
        worker.finished.connect(worker.deleteLater)
        self._scan_worker = worker
        worker.start()

    def _on_scan_finished(self, files: list[str], request_id: int) -> None:
        if request_id != self._scan_request_id:
            return
        self._files_to_process = files

        img_exts = set(self.core.image_extensions)
        photo_count = sum(1 for f in files if splitext(f)[1].upper() in img_exts)
        video_count = len(files) - photo_count

        self.status_panel.set_scan_result(
            total=len(files),
            photo_count=photo_count,
            video_count=video_count,
            has_folder=bool(self.config_panel.selected_path),
        )
        self._sync_undo_button()

    # --- Organização ---

    def _start_organizing(self) -> None:
        if self._is_busy() or self._is_scanning():
            return

        resuming = bool(self._pending_resume_files)
        if resuming:
            files_to_run = list(self._pending_resume_files)
            options = self._last_run_options or OrganizeOptions(
                base_path=self.config_panel.selected_path,
                selected_extensions=self.config_panel.get_selected_extensions(),
                organize_by_year=self.config_panel.organize_by_year,
                include_subfolders=self.config_panel.include_subfolders,
            )
            self._pending_resume_files = []
        else:
            if not self._files_to_process:
                return
            self._clear_resume_state()
            files_to_run = list(self._files_to_process)
            self._resume_base_total = len(files_to_run)
            options = OrganizeOptions(
                base_path=self.config_panel.selected_path,
                selected_extensions=self.config_panel.get_selected_extensions(),
                organize_by_year=self.config_panel.organize_by_year,
                include_subfolders=self.config_panel.include_subfolders,
            )

        self._last_run_options = options
        self.config_panel.set_controls_enabled(False)
        if not resuming:
            self.status_panel.reset_run_metrics()
        self.status_panel.set_running_state(True)

        worker = OrganizeWorker(
            core=self.core,
            files=files_to_run,
            options=options,
            parent=self,
        )
        worker.progress_updated.connect(self._on_organize_progress)
        worker.logs_emitted.connect(self.status_panel.append_logs)
        worker.finished_run.connect(self._on_organize_finished)
        worker.finished.connect(worker.deleteLater)
        self._organize_worker = worker
        worker.start()

    def _on_organize_progress(
        self,
        current: int,
        total: int,
        filename: str,
        elapsed: float,
        eta: float,
        renamed: int,
        skipped: int,
        errors: int,
    ) -> None:
        cum_total = max(self._resume_base_total, self._resume_base_processed + total)
        self.status_panel.update_progress(
            current=self._resume_base_processed + current,
            total=cum_total,
            filename=filename,
            elapsed=self._resume_base_elapsed + elapsed,
            eta=eta,
            renamed=self._resume_base_renamed + renamed,
            skipped=self._resume_base_skipped + skipped,
            errors=self._resume_base_errors + errors,
        )

    def _on_organize_finished(self, summary: RunSummary) -> None:
        self._organize_worker = None
        self.config_panel.set_controls_enabled(True)

        if summary.undo_batch is not None and summary.undo_batch.count > 0:
            self._undo_stack.append(summary.undo_batch)

        total_renamed = self._resume_base_renamed + summary.renamed
        total_skipped = self._resume_base_skipped + summary.skipped
        total_errors = self._resume_base_errors + summary.errors

        self.status_panel.set_final_metrics(total_renamed, total_skipped, total_errors)

        can_undo = bool(self._undo_stack)
        undo_count = self._undo_stack[-1].count if can_undo else 0
        self.status_panel.set_running_state(
            False, can_undo=can_undo, undo_count=undo_count
        )

        if summary.cancelled and summary.remaining_files:
            processed_this_run = summary.total_files - len(summary.remaining_files)
            self._resume_base_processed += max(0, processed_this_run)
            self._resume_base_renamed = total_renamed
            self._resume_base_skipped = total_skipped
            self._resume_base_errors = total_errors
            self._resume_base_elapsed += summary.elapsed_seconds
            self._pending_resume_files = list(summary.remaining_files)

            self.status_panel.set_resume_state(
                remaining_count=len(self._pending_resume_files),
                renamed_count=total_renamed,
            )
            InfoBar.warning(
                title="Operação interrompida",
                content=(
                    f"{total_renamed} arquivo(s) organizado(s). "
                    f"Clique em 'Continuar' para retomar os {len(self._pending_resume_files)} restante(s)."
                ),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP_RIGHT,
                duration=5000,
                parent=self,
            )
            return

        self._clear_resume_state()

        if summary.cancelled:
            self.status_panel.headline_label.setText("Organização cancelada")
            InfoBar.warning(
                title="Operação cancelada",
                content=f"{total_renamed} arquivo(s) foram organizados antes do cancelamento.",
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP_RIGHT,
                duration=4500,
                parent=self,
            )
        elif total_errors > 0:
            self.status_panel.headline_label.setText("Concluído com avisos")
            InfoBar.warning(
                title="Concluído com erros",
                content=(
                    f"{total_renamed} organizado(s), {total_skipped} ignorado(s), "
                    f"{total_errors} erro(s). Confira as atividades."
                ),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP_RIGHT,
                duration=5500,
                parent=self,
            )
        else:
            self.status_panel.headline_label.setText("Organização concluída!")
            InfoBar.success(
                title="Tudo pronto!",
                content=(
                    f"{total_renamed} arquivo(s) organizado(s) e "
                    f"{total_skipped} já estavam corretos."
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
            if self._is_worker_running(self._organize_worker):
                self._organize_worker.cancel()
            if self._is_worker_running(self._undo_worker):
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
        self._clear_resume_state()
        self.config_panel.set_controls_enabled(False)
        self.status_panel.progress_bar.setValue(0)
        self.status_panel.set_running_state(True)

        worker = UndoWorker(core=self.core, batch=batch, parent=self)
        worker.progress_updated.connect(self.status_panel.update_undo_progress)
        worker.logs_emitted.connect(self.status_panel.append_logs)
        worker.finished_undo.connect(self._on_undo_finished)
        worker.finished.connect(worker.deleteLater)
        self._undo_worker = worker
        worker.start()

    def _on_undo_finished(self, summary: UndoSummary) -> None:
        self._undo_worker = None
        self.config_panel.set_controls_enabled(True)

        can_undo = bool(self._undo_stack)
        undo_count = self._undo_stack[-1].count if can_undo else 0
        self.status_panel.set_running_state(
            False, can_undo=can_undo, undo_count=undo_count
        )

        if summary.errors > 0:
            InfoBar.warning(
                title="Desfazer concluído com avisos",
                content=(
                    f"{summary.restored} restaurado(s) e {summary.errors} erro(s). "
                    "Confira as atividades."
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
            title="Registro exportado",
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

            if self._is_worker_running(self._organize_worker):
                self._organize_worker.cancel()
                self._organize_worker.wait(3000)
            if self._is_worker_running(self._undo_worker):
                self._undo_worker.cancel()
                self._undo_worker.wait(3000)

        if self._is_worker_running(self._scan_worker):
            self._scan_worker.cancel()
            self._scan_worker.wait(1000)

        event.accept()
