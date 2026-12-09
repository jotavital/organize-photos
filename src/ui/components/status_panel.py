"""Workspace direito Studio Minimal: resumo unificado, progresso, feed e footer fixo."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    FluentIcon,
    IndeterminateProgressBar,
    qconfig,
)

from src.core import LogEntry
from src.ui.components.activity_feed import ActivityFeedWidget
from src.ui.theme import (
    danger_button_qss,
    get_palette,
    primary_button_qss,
    secondary_button_qss,
)


class _StatSegment(QWidget):
    """Segmento individual dentro da barra unificada de estatísticas."""

    def __init__(self, label: str, color_key: str, parent=None) -> None:
        super().__init__(parent)
        self._color_key = color_key
        self._value = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        self.dot = QFrame(self)
        self.dot.setFixedSize(7, 7)

        self.caption_label = QLabel(label, self)
        top_row.addWidget(self.dot, alignment=Qt.AlignmentFlag.AlignVCenter)
        top_row.addWidget(self.caption_label)
        top_row.addStretch()

        self.value_label = QLabel("0", self)

        layout.addLayout(top_row)
        layout.addWidget(self.value_label)

    def set_value(self, value: int) -> None:
        self._value = value
        self.value_label.setText(f"{value:,}".replace(",", "."))

    @property
    def value(self) -> int:
        return self._value

    def apply_style(self, p: dict[str, str]) -> None:
        dot_color = p[self._color_key]
        self.dot.setStyleSheet(
            f"background-color: {dot_color}; border-radius: 3px; border: none;"
        )
        self.caption_label.setStyleSheet(
            f"color: {p['text_secondary']}; font-size: 11.5px; font-weight: 500; background: transparent;"
        )
        num_color = p["text_primary"] if self._value > 0 or self._color_key == "info" else p["text_muted"]
        if self._value > 0 and self._color_key == "error":
            num_color = p["error"]
        self.value_label.setStyleSheet(
            f"color: {num_color}; font-size: 21px; font-weight: 700; background: transparent;"
        )


class StatusPanel(QFrame):
    """Painel principal direito com hierarquia calma e barra inferior fixa."""

    start_clicked = Signal()
    cancel_clicked = Signal()
    undo_clicked = Signal()
    open_folder_clicked = Signal()
    log_exported = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("WorkspaceRoot")
        self._found_count = 0
        self._current_file_raw = "Nenhuma operação em andamento."

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # --- Corpo do Workspace ---
        body = QWidget(self)
        body.setObjectName("WorkspaceBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(24, 20, 24, 18)
        body_layout.setSpacing(16)

        # 1) Cabeçalho contextual
        header_col = QVBoxLayout()
        header_col.setSpacing(3)
        self.headline_label = QLabel("Selecione uma pasta para começar", body)
        self.subtitle_label = QLabel(
            "Escolha ou arraste uma pasta na barra lateral para analisar suas fotos e vídeos.",
            body,
        )
        header_col.addWidget(self.headline_label)
        header_col.addWidget(self.subtitle_label)
        body_layout.addLayout(header_col)

        # 2) Ribbon unificado de métricas (4 segmentos divididos por hairlines)
        self.stats_ribbon = QFrame(body)
        self.stats_ribbon.setObjectName("StatsRibbon")
        ribbon_layout = QHBoxLayout(self.stats_ribbon)
        ribbon_layout.setContentsMargins(0, 0, 0, 0)
        ribbon_layout.setSpacing(0)

        self.found_stat = _StatSegment("Encontrados", "info", self.stats_ribbon)
        self.renamed_stat = _StatSegment("Organizados", "success", self.stats_ribbon)
        self.skipped_stat = _StatSegment("Ignorados", "skipped", self.stats_ribbon)
        self.errors_stat = _StatSegment("Erros", "error", self.stats_ribbon)

        self._ribbon_dividers: list[QFrame] = []
        segments = [self.found_stat, self.renamed_stat, self.skipped_stat, self.errors_stat]
        for idx, seg in enumerate(segments):
            ribbon_layout.addWidget(seg, stretch=1)
            if idx < len(segments) - 1:
                vdiv = QFrame(self.stats_ribbon)
                vdiv.setFixedWidth(1)
                self._ribbon_dividers.append(vdiv)
                ribbon_layout.addWidget(vdiv)

        body_layout.addWidget(self.stats_ribbon)

        # 3) Faixa de progresso enxuta
        progress_col = QVBoxLayout()
        progress_col.setSpacing(7)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(12)
        self.current_file_label = QLabel(self._current_file_raw, body)
        self.progress_meta_label = QLabel("0%  ·  Decorrido 00:00  ·  Restante --:--", body)
        meta_row.addWidget(self.current_file_label, stretch=1)
        meta_row.addWidget(self.progress_meta_label)
        progress_col.addLayout(meta_row)

        self.progress_bar = QProgressBar(body)
        self.progress_bar.setObjectName("StudioProgress")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        progress_col.addWidget(self.progress_bar)

        self.indeterminate_bar = IndeterminateProgressBar(body)
        self.indeterminate_bar.setFixedHeight(6)
        self.indeterminate_bar.setCustomBarColor(QColor("#5E6AD2"), QColor("#6C77E0"))
        self.indeterminate_bar.hide()
        progress_col.addWidget(self.indeterminate_bar)

        body_layout.addLayout(progress_col)

        # 4) Feed estruturado de atividades
        self.activity_feed = ActivityFeedWidget(body)
        self.activity_feed.log_exported.connect(self.log_exported.emit)
        body_layout.addWidget(self.activity_feed, stretch=1)

        outer.addWidget(body, stretch=1)

        # --- Footer fixo de ações ---
        self.footer_bar = QFrame(self)
        self.footer_bar.setObjectName("FooterBar")
        self.footer_bar.setFixedHeight(64)
        footer_layout = QHBoxLayout(self.footer_bar)
        footer_layout.setContentsMargins(24, 0, 24, 0)
        footer_layout.setSpacing(10)

        self.open_folder_btn = QPushButton("  Abrir Pasta", self.footer_bar)
        self.open_folder_btn.setIcon(FluentIcon.FOLDER.icon())
        self.open_folder_btn.setIconSize(QSize(14, 14))
        self.open_folder_btn.setFixedHeight(36)
        self.open_folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_folder_btn.setEnabled(False)

        self.undo_btn = QPushButton("  Desfazer", self.footer_bar)
        self.undo_btn.setIcon(FluentIcon.CANCEL.icon())
        self.undo_btn.setIconSize(QSize(14, 14))
        self.undo_btn.setFixedHeight(36)
        self.undo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.undo_btn.setToolTip("Reverter a última organização desta sessão (Ctrl+Z)")
        self.undo_btn.setEnabled(False)

        self.cancel_btn = QPushButton("  Cancelar", self.footer_bar)
        self.cancel_btn.setIcon(FluentIcon.CLOSE.icon())
        self.cancel_btn.setIconSize(QSize(13, 13))
        self.cancel_btn.setFixedHeight(36)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.setToolTip("Interromper operação atual (Esc)")
        self.cancel_btn.setEnabled(False)

        self.start_btn = QPushButton("  Organizar Arquivos", self.footer_bar)
        self.start_btn.setIcon(FluentIcon.PLAY.icon())
        self.start_btn.setIconSize(QSize(13, 13))
        self.start_btn.setFixedHeight(38)
        self.start_btn.setMinimumWidth(190)
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setEnabled(False)

        footer_layout.addWidget(self.open_folder_btn)
        footer_layout.addWidget(self.undo_btn)
        footer_layout.addStretch()
        footer_layout.addWidget(self.cancel_btn)
        footer_layout.addWidget(self.start_btn)

        outer.addWidget(self.footer_bar)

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

    def _set_current_file_text(self, text: str) -> None:
        self._current_file_raw = text
        metrics = QFontMetrics(self.current_file_label.font())
        max_w = max(240, self.current_file_label.width() - 8)
        self.current_file_label.setText(
            metrics.elidedText(text, Qt.TextElideMode.ElideMiddle, max_w)
        )

    def set_scanning_state(self, scanning: bool) -> None:
        if scanning:
            self.headline_label.setText("Analisando pasta...")
            self.subtitle_label.setText("Verificando fotos e vídeos compatíveis.")
            self._set_current_file_text("Buscando arquivos...")
            self.progress_meta_label.setText("Analisando...")
            self.progress_bar.hide()
            self.indeterminate_bar.show()
            self.indeterminate_bar.start()
            self.start_btn.setEnabled(False)
            self._refresh_button_icons()
        else:
            self.indeterminate_bar.stop()
            self.indeterminate_bar.hide()
            self.progress_bar.show()

    def set_resume_state(self, remaining_count: int, renamed_count: int) -> None:
        plural = "restante" if remaining_count == 1 else "restantes"
        self.headline_label.setText("Organização interrompida")
        self.subtitle_label.setText(
            f"{renamed_count:,} organizado(s)  ·  {remaining_count:,} {plural} para continuar".replace(",", ".")
        )
        self._set_current_file_text(
            "Clique em 'Continuar' para retomar exatamente de onde parou."
        )
        self.start_btn.setText(
            f"  Continuar ({remaining_count:,} {plural})".replace(",", ".")
        )
        self.start_btn.setEnabled(remaining_count > 0)
        self.cancel_btn.setEnabled(False)
        self._refresh_button_icons()

    def set_scan_result(
        self,
        total: int,
        photo_count: int,
        video_count: int,
        has_folder: bool,
    ) -> None:
        self.set_scanning_state(False)
        self._found_count = total
        self.found_stat.set_value(total)
        self._refresh_stat_styles()
        self.open_folder_btn.setEnabled(has_folder)

        if not has_folder:
            self.headline_label.setText("Selecione uma pasta para começar")
            self.subtitle_label.setText(
                "Escolha ou arraste uma pasta na barra lateral para analisar suas fotos e vídeos."
            )
            self._set_current_file_text("Nenhuma pasta selecionada.")
            self.start_btn.setText("  Organizar Arquivos")
            self.start_btn.setEnabled(False)
        elif total == 0:
            self.headline_label.setText("Nenhum arquivo compatível encontrado")
            self.subtitle_label.setText(
                "Ative mais formatos na barra lateral ou marque 'Incluir subpastas'."
            )
            self._set_current_file_text("0 arquivos compatíveis nesta pasta.")
            self.start_btn.setText("  Organizar Arquivos")
            self.start_btn.setEnabled(False)
        else:
            plural = "arquivo pronto" if total == 1 else "arquivos prontos"
            self.headline_label.setText(f"{total:,} {plural} para organizar".replace(",", "."))
            parts = []
            if photo_count:
                parts.append(f"{photo_count:,} {'foto' if photo_count == 1 else 'fotos'}".replace(",", "."))
            if video_count:
                parts.append(f"{video_count:,} {'vídeo' if video_count == 1 else 'vídeos'}".replace(",", "."))
            self.subtitle_label.setText("  ·  ".join(parts) if parts else "Pronto para iniciar.")
            self._set_current_file_text("Pronto para iniciar a organização.")
            self.progress_meta_label.setText("0%  ·  Decorrido 00:00  ·  Restante --:--")
            self.start_btn.setText(
                f"  Organizar {total:,} {'arquivo' if total == 1 else 'arquivos'}".replace(",", ".")
            )
            self.start_btn.setEnabled(True)
        self._refresh_button_icons()

    def _refresh_button_icons(self) -> None:
        p = get_palette()
        muted = QColor(p["btn_disabled_text"])
        sec = QColor(p["text_secondary"])

        self.open_folder_btn.setIcon(
            FluentIcon.FOLDER.icon(color=sec if self.open_folder_btn.isEnabled() else muted)
        )
        self.undo_btn.setIcon(
            FluentIcon.CANCEL.icon(color=sec if self.undo_btn.isEnabled() else muted)
        )
        self.cancel_btn.setIcon(
            FluentIcon.CLOSE.icon(color=QColor(p["error"]) if self.cancel_btn.isEnabled() else muted)
        )
        self.start_btn.setIcon(
            FluentIcon.PLAY.icon(color=QColor("#FFFFFF") if self.start_btn.isEnabled() else muted)
        )

    def reset_run_metrics(self) -> None:
        self.renamed_stat.set_value(0)
        self.skipped_stat.set_value(0)
        self.errors_stat.set_value(0)
        self._refresh_stat_styles()
        self.progress_bar.setValue(0)
        self.progress_meta_label.setText("0%  ·  Decorrido 00:00  ·  Restante --:--")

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
        self.headline_label.setText(f"Organizando {current:,} de {total:,}...".replace(",", "."))
        self._set_current_file_text(f"Processando: {filename}")
        self.progress_meta_label.setText(
            f"{pct}%  ·  Decorrido {self.format_time(elapsed)}  ·  Restante {self.format_time(eta)}"
        )
        self.renamed_stat.set_value(renamed)
        self.skipped_stat.set_value(skipped)
        self.errors_stat.set_value(errors)
        self._refresh_stat_styles()

    def update_undo_progress(self, current: int, total: int, filename: str) -> None:
        pct = int((current / total) * 100) if total > 0 else 0
        self.progress_bar.setValue(pct)
        self.headline_label.setText(f"Desfazendo {current:,} de {total:,}...".replace(",", "."))
        self._set_current_file_text(f"Restaurando: {filename}")
        self.progress_meta_label.setText(f"{pct}%  ·  Restaurando arquivos originais...")

    def set_final_metrics(self, renamed: int, skipped: int, errors: int) -> None:
        self.renamed_stat.set_value(renamed)
        self.skipped_stat.set_value(skipped)
        self.errors_stat.set_value(errors)
        self._refresh_stat_styles()

    def set_running_state(
        self, running: bool, can_undo: bool = False, undo_count: int = 0
    ) -> None:
        self.start_btn.setEnabled(not running and self._found_count > 0)
        self.cancel_btn.setEnabled(running)
        self.set_undo_available(can_undo and not running, undo_count)
        self._refresh_button_icons()

    def set_undo_available(self, available: bool, count: int = 0) -> None:
        self.undo_btn.setEnabled(available)
        if available and count > 0:
            self.undo_btn.setText(f"  Desfazer ({count})")
        else:
            self.undo_btn.setText("  Desfazer")
        self._refresh_button_icons()

    def append_logs(self, entries: list[LogEntry]) -> None:
        self.activity_feed.append_entries(entries)

    def append_log(self, entry: LogEntry) -> None:
        self.activity_feed.append_entry(entry)

    def _refresh_stat_styles(self) -> None:
        p = get_palette()
        for seg in (self.found_stat, self.renamed_stat, self.skipped_stat, self.errors_stat):
            seg.apply_style(p)

    def _apply_styles(self) -> None:
        p = get_palette()

        self.setStyleSheet(
            f"""
            QFrame#WorkspaceRoot {{
                background-color: {p['workspace_bg']};
            }}
            QWidget#WorkspaceBody {{
                background-color: {p['workspace_bg']};
            }}
            QFrame#StatsRibbon {{
                background-color: {p['card_bg']};
                border: 1px solid {p['border']};
                border-radius: 10px;
            }}
            QFrame#FooterBar {{
                background-color: {p['titlebar_bg']};
                border-top: 1px solid {p['divider']};
            }}
            QProgressBar#StudioProgress {{
                background-color: {p['divider']};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar#StudioProgress::chunk {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 {p['accent']},
                    stop: 1 #7C86EE
                );
                border-radius: 3px;
            }}
            """
        )

        self.headline_label.setStyleSheet(
            f"color: {p['text_primary']}; font-size: 19px; font-weight: 700; background: transparent;"
        )
        self.subtitle_label.setStyleSheet(
            f"color: {p['text_secondary']}; font-size: 12.5px; background: transparent;"
        )
        self.current_file_label.setStyleSheet(
            f"color: {p['text_secondary']}; font-size: 12px; background: transparent;"
        )
        self.progress_meta_label.setStyleSheet(
            f"color: {p['text_muted']}; font-family: 'Cascadia Code', 'Consolas', monospace; "
            f"font-size: 11.5px; background: transparent;"
        )

        for vdiv in self._ribbon_dividers:
            vdiv.setStyleSheet(f"background-color: {p['divider']}; border: none;")

        self._refresh_stat_styles()

        self.open_folder_btn.setStyleSheet(secondary_button_qss(p))
        self.undo_btn.setStyleSheet(secondary_button_qss(p))
        self.cancel_btn.setStyleSheet(danger_button_qss(p))
        self.start_btn.setStyleSheet(primary_button_qss(p))

        # Reaplica ícones com cor adequada ao estado e tema atual
        self._refresh_button_icons()
