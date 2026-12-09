"""Painel direito com cards de resumo, progresso, log filtrável e barra de ações."""

from __future__ import annotations

import html
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import (
    CaptionLabel,
    CardWidget,
    FluentIcon,
    IndeterminateProgressBar,
    PillPushButton,
    PrimaryPushButton,
    ProgressBar,
    PushButton,
    SimpleCardWidget,
    StrongBodyLabel,
    TextEdit,
    TitleLabel,
    TransparentToolButton,
    qconfig,
)

from src.core import LogEntry, LogLevel
from src.ui.theme import get_palette


class MetricCard(SimpleCardWidget):
    """Card compacto para exibir um contador de resumo."""

    def __init__(self, label: str, color_key: str, parent=None) -> None:
        super().__init__(parent)
        self._color_key = color_key

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(2)

        self.value_label = TitleLabel("0", self)
        self.caption_label = CaptionLabel(label, self)

        layout.addWidget(self.value_label)
        layout.addWidget(self.caption_label)

        qconfig.themeChanged.connect(self._apply_style)
        self._apply_style()

    def set_value(self, value: int) -> None:
        self.value_label.setText(str(value))

    def _apply_style(self) -> None:
        p = get_palette()
        self.value_label.setStyleSheet(f"color: {p[self._color_key]}; font-size: 24px;")
        self.caption_label.setStyleSheet(f"color: {p['text_secondary']};")


class StatusPanel(QWidget):
    """Painel principal direito com resumo, progresso, log em tempo real e ações."""

    start_clicked = Signal()
    cancel_clicked = Signal()
    undo_clicked = Signal()
    open_folder_clicked = Signal()
    log_exported = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._logs: list[LogEntry] = []
        self._active_filter: str = "all"

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(14)

        # --- Linha 1: Cards de Resumo ---
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(10)

        self.found_card = MetricCard("Encontrados", "badge_total", self)
        self.renamed_card = MetricCard("Organizados", "success", self)
        self.skipped_card = MetricCard("Ignorados", "skipped", self)
        self.errors_card = MetricCard("Erros", "error", self)

        metrics_row.addWidget(self.found_card)
        metrics_row.addWidget(self.renamed_card)
        metrics_row.addWidget(self.skipped_card)
        metrics_row.addWidget(self.errors_card)
        root_layout.addLayout(metrics_row)

        # --- Linha 2: Card de Progresso ---
        progress_card = CardWidget(self)
        progress_layout = QVBoxLayout(progress_card)
        progress_layout.setContentsMargins(16, 14, 16, 14)
        progress_layout.setSpacing(8)

        status_top = QHBoxLayout()
        self.status_label = StrongBodyLabel("Aguardando seleção de pasta...", progress_card)
        self.percent_label = StrongBodyLabel("0%", progress_card)
        status_top.addWidget(self.status_label)
        status_top.addStretch()
        status_top.addWidget(self.percent_label)
        progress_layout.addLayout(status_top)

        self.current_file_label = CaptionLabel(
            "Selecione ou arraste uma pasta à esquerda para começar.", progress_card
        )
        progress_layout.addWidget(self.current_file_label)

        self.progress_bar = ProgressBar(progress_card)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)

        self.indeterminate_bar = IndeterminateProgressBar(progress_card)
        self.indeterminate_bar.hide()
        progress_layout.addWidget(self.indeterminate_bar)

        time_row = QHBoxLayout()
        self.elapsed_label = CaptionLabel("Decorrido: 00:00", progress_card)
        self.eta_label = CaptionLabel("Restante: --:--", progress_card)
        time_row.addWidget(self.elapsed_label)
        time_row.addStretch()
        time_row.addWidget(self.eta_label)
        progress_layout.addLayout(time_row)

        root_layout.addWidget(progress_card)

        # --- Linha 3: Card de Log em Tempo Real ---
        log_card = CardWidget(self)
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(16, 14, 16, 14)
        log_layout.setSpacing(10)

        log_header = QHBoxLayout()
        log_title = StrongBodyLabel("Registro de Atividades", log_card)
        log_header.addWidget(log_title)
        log_header.addStretch()

        self._filter_buttons: dict[str, PillPushButton] = {}
        filters = [
            ("all", "Todos"),
            ("success", "Organizados"),
            ("skipped", "Ignorados"),
            ("error", "Erros"),
        ]
        for key, text in filters:
            btn = PillPushButton(text, log_card)
            btn.setFixedHeight(26)
            btn.setChecked(key == "all")
            btn.clicked.connect(lambda _c=False, k=key: self._set_filter(k))
            self._filter_buttons[key] = btn
            log_header.addWidget(btn)

        self.export_log_btn = TransparentToolButton(FluentIcon.SAVE, log_card)
        self.export_log_btn.setToolTip("Exportar log (.txt)")
        self.export_log_btn.clicked.connect(self._export_log)
        log_header.addWidget(self.export_log_btn)

        self.clear_log_btn = TransparentToolButton(FluentIcon.DELETE, log_card)
        self.clear_log_btn.setToolTip("Limpar log")
        self.clear_log_btn.clicked.connect(self.clear_logs)
        log_header.addWidget(self.clear_log_btn)

        log_layout.addLayout(log_header)

        self.log_view = TextEdit(log_card)
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText(
            "Os detalhes de cada arquivo processado aparecerão aqui em tempo real..."
        )
        log_layout.addWidget(self.log_view, stretch=1)

        root_layout.addWidget(log_card, stretch=1)

        # --- Linha 4: Barra de Ações ---
        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)

        self.start_btn = PrimaryPushButton(FluentIcon.PLAY, "Iniciar Organização", self)
        self.start_btn.setFixedHeight(42)
        self.start_btn.setEnabled(False)

        self.cancel_btn = PushButton(FluentIcon.CLOSE, "Cancelar", self)
        self.cancel_btn.setFixedHeight(42)
        self.cancel_btn.setEnabled(False)

        self.undo_btn = PushButton(FluentIcon.CANCEL, "Desfazer", self)
        self.undo_btn.setFixedHeight(42)
        self.undo_btn.setEnabled(False)

        self.open_folder_btn = PushButton(FluentIcon.FOLDER, "Abrir Pasta", self)
        self.open_folder_btn.setFixedHeight(42)
        self.open_folder_btn.setEnabled(False)

        actions_row.addWidget(self.start_btn, stretch=2)
        actions_row.addWidget(self.cancel_btn, stretch=1)
        actions_row.addWidget(self.undo_btn, stretch=1)
        actions_row.addWidget(self.open_folder_btn)
        root_layout.addLayout(actions_row)

        # Conexões
        self.start_btn.clicked.connect(self.start_clicked.emit)
        self.cancel_btn.clicked.connect(self.cancel_clicked.emit)
        self.undo_btn.clicked.connect(self.undo_clicked.emit)
        self.open_folder_btn.clicked.connect(self.open_folder_clicked.emit)

        qconfig.themeChanged.connect(self._apply_styles)
        self._apply_styles()

    @staticmethod
    def format_time(seconds: float) -> str:
        seconds = max(0, int(seconds))
        m, s = divmod(seconds, 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def set_scanning_state(self, scanning: bool) -> None:
        if scanning:
            self.status_label.setText("Analisando pasta...")
            self.current_file_label.setText("Buscando arquivos compatíveis...")
            self.percent_label.setText("")
            self.progress_bar.hide()
            self.indeterminate_bar.show()
            self.indeterminate_bar.start()
            self.start_btn.setEnabled(False)
        else:
            self.indeterminate_bar.stop()
            self.indeterminate_bar.hide()
            self.progress_bar.show()

    def set_scan_result(self, count: int, has_folder: bool) -> None:
        self.set_scanning_state(False)
        self.found_card.set_value(count)
        self.open_folder_btn.setEnabled(has_folder)
        if not has_folder:
            self.status_label.setText("Aguardando seleção de pasta...")
            self.current_file_label.setText(
                "Selecione ou arraste uma pasta à esquerda para começar."
            )
            self.start_btn.setEnabled(False)
        elif count == 0:
            self.status_label.setText("Nenhum arquivo compatível encontrado")
            self.current_file_label.setText(
                "Verifique os tipos de arquivo ou ative 'Incluir subpastas'."
            )
            self.start_btn.setEnabled(False)
        else:
            self.status_label.setText(f"{count} arquivo(s) pronto(s) para organizar")
            self.current_file_label.setText("Clique em 'Iniciar Organização' para começar.")
            self.start_btn.setEnabled(True)

    def reset_run_metrics(self) -> None:
        self.renamed_card.set_value(0)
        self.skipped_card.set_value(0)
        self.errors_card.set_value(0)
        self.progress_bar.setValue(0)
        self.percent_label.setText("0%")
        self.elapsed_label.setText("Decorrido: 00:00")
        self.eta_label.setText("Restante: --:--")

    def update_progress(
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
        pct = int((current / total) * 100) if total > 0 else 0
        self.progress_bar.setValue(pct)
        self.percent_label.setText(f"{pct}%")
        self.status_label.setText(f"Organizando ({current}/{total})")
        self.current_file_label.setText(f"Processando: {filename}")
        self.elapsed_label.setText(f"Decorrido: {self.format_time(elapsed)}")
        self.eta_label.setText(f"Restante: {self.format_time(eta)}")
        self.renamed_card.set_value(renamed)
        self.skipped_card.set_value(skipped)
        self.errors_card.set_value(errors)

    def update_undo_progress(self, current: int, total: int, filename: str) -> None:
        pct = int((current / total) * 100) if total > 0 else 0
        self.progress_bar.setValue(pct)
        self.percent_label.setText(f"{pct}%")
        self.status_label.setText(f"Desfazendo ({current}/{total})")
        self.current_file_label.setText(f"Restaurando: {filename}")

    def set_running_state(self, running: bool, can_undo: bool = False, undo_count: int = 0) -> None:
        self.start_btn.setEnabled(not running and int(self.found_card.value_label.text()) > 0)
        self.cancel_btn.setEnabled(running)
        self.set_undo_available(can_undo and not running, undo_count)

    def set_undo_available(self, available: bool, count: int = 0) -> None:
        self.undo_btn.setEnabled(available)
        if available and count > 0:
            self.undo_btn.setText(f"Desfazer ({count})")
        else:
            self.undo_btn.setText("Desfazer")

    def append_log(self, entry: LogEntry) -> None:
        self._logs.append(entry)
        if self._matches_filter(entry):
            self.log_view.append(self._format_entry_html(entry))
            sb = self.log_view.verticalScrollBar()
            sb.setValue(sb.maximum())

    def clear_logs(self) -> None:
        self._logs.clear()
        self.log_view.clear()

    def _set_filter(self, filter_key: str) -> None:
        self._active_filter = filter_key
        for key, btn in self._filter_buttons.items():
            btn.setChecked(key == filter_key)
        self._rerender_logs()

    def _matches_filter(self, entry: LogEntry) -> bool:
        if self._active_filter == "all":
            return True
        if self._active_filter == "success":
            return entry.level == LogLevel.SUCCESS
        if self._active_filter == "skipped":
            return entry.level == LogLevel.SKIPPED
        if self._active_filter == "error":
            return entry.level in (LogLevel.ERROR, LogLevel.WARNING)
        return True

    def _format_entry_html(self, entry: LogEntry) -> str:
        p = get_palette()
        badge_map = {
            LogLevel.INFO: ("INFO", p["info"]),
            LogLevel.SUCCESS: ("OK", p["success"]),
            LogLevel.SKIPPED: ("IGN", p["skipped"]),
            LogLevel.WARNING: ("AVISO", p["warning"]),
            LogLevel.ERROR: ("ERRO", p["error"]),
        }
        tag, color = badge_map[entry.level]
        msg = html.escape(entry.message)
        detail = (
            f" <span style='color:{p['text_secondary']}'>({html.escape(entry.detail)})</span>"
            if entry.detail
            else ""
        )
        return (
            f"<span style='color:{p['text_secondary']}'>[{entry.timestamp}]</span> "
            f"<b style='color:{color}'>[{tag}]</b> "
            f"<span style='color:{p['text_primary']}'>{msg}</span>{detail}"
        )

    def _rerender_logs(self) -> None:
        lines = [
            self._format_entry_html(entry)
            for entry in self._logs
            if self._matches_filter(entry)
        ]
        self.log_view.setHtml("<br>".join(lines))
        sb = self.log_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _export_log(self) -> None:
        if not self._logs:
            return
        default_name = f"organize-photos-log-{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.txt"
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar registro de atividades",
            default_name,
            "Arquivos de texto (*.txt)",
        )
        if not save_path:
            return
        with open(save_path, "w", encoding="utf-8") as fh:
            for entry in self._logs:
                detail = f" ({entry.detail})" if entry.detail else ""
                fh.write(
                    f"[{entry.timestamp}] [{entry.level.value.upper()}] "
                    f"{entry.message}{detail}\n"
                )
        self.log_exported.emit(save_path)

    def _apply_styles(self) -> None:
        p = get_palette()
        self.current_file_label.setStyleSheet(f"color: {p['text_secondary']};")
        self.elapsed_label.setStyleSheet(f"color: {p['text_secondary']};")
        self.eta_label.setStyleSheet(f"color: {p['text_secondary']};")
        self.log_view.setStyleSheet(
            f"""
            TextEdit {{
                background-color: {p['log_bg']};
                border: 1px solid {p['border']};
                border-radius: 8px;
                font-family: 'Cascadia Code', 'Consolas', 'Courier New', monospace;
                font-size: 12px;
                padding: 8px;
            }}
            """
        )
        filter_qss = f"""
            PillPushButton {{
                background-color: {p['log_bg']};
                color: {p['text_secondary']};
                border: 1px solid {p['border']};
                border-radius: 13px;
                padding: 0 10px;
                font-weight: 500;
            }}
            PillPushButton:hover {{
                border-color: {p['border_hover']};
                color: {p['text_primary']};
            }}
            PillPushButton:checked {{
                background-color: #2563EB;
                color: #FFFFFF;
                border: 1px solid #3B82F6;
                font-weight: 600;
            }}
        """
        for btn in self._filter_buttons.values():
            btn.setStyleSheet(filter_qss)

        if self._logs:
            self._rerender_logs()
