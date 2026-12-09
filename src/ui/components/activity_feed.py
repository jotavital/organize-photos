"""Feed estruturado de atividades de alta performance (QListView + Delegate customizado)."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QPushButton,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import FluentIcon, IconWidget, TransparentToolButton, qconfig

from src.core import LogEntry, LogLevel
from src.ui.theme import get_palette, scrollbar_qss

ENTRY_ROLE = Qt.ItemDataRole.UserRole + 1


class ActivityLogModel(QAbstractListModel):
    """Modelo de dados leve com filtro instantâneo para milhares de registros."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._all_entries: list[LogEntry] = []
        self._visible_entries: list[LogEntry] = []
        self._filter_key: str = "all"

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._visible_entries)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._visible_entries)):
            return None
        entry = self._visible_entries[index.row()]
        if role == ENTRY_ROLE:
            return entry
        if role == Qt.ItemDataRole.DisplayRole:
            return entry.message
        if role == Qt.ItemDataRole.ToolTipRole:
            detail = f"\n{entry.detail}" if entry.detail else ""
            return f"[{entry.timestamp}] {entry.message}{detail}"
        return None

    def _matches(self, entry: LogEntry) -> bool:
        if self._filter_key == "all":
            return True
        if self._filter_key == "success":
            return entry.level == LogLevel.SUCCESS
        if self._filter_key == "skipped":
            return entry.level == LogLevel.SKIPPED
        if self._filter_key == "error":
            return entry.level in (LogLevel.ERROR, LogLevel.WARNING)
        return True

    def add_entries(self, entries: list[LogEntry]) -> bool:
        if not entries:
            return False
        self._all_entries.extend(entries)
        matching = [e for e in entries if self._matches(e)]
        if not matching:
            return False
        start = len(self._visible_entries)
        end = start + len(matching) - 1
        self.beginInsertRows(QModelIndex(), start, end)
        self._visible_entries.extend(matching)
        self.endInsertRows()
        return True

    def add_entry(self, entry: LogEntry) -> bool:
        return self.add_entries([entry])

    def set_filter(self, filter_key: str) -> None:
        self._filter_key = filter_key
        self.beginResetModel()
        self._visible_entries = [e for e in self._all_entries if self._matches(e)]
        self.endResetModel()

    def clear(self) -> None:
        self.beginResetModel()
        self._all_entries.clear()
        self._visible_entries.clear()
        self.endResetModel()

    @property
    def all_entries(self) -> list[LogEntry]:
        return self._all_entries

    @property
    def total_count(self) -> int:
        return len(self._all_entries)


def _rgba_to_qcolor(css_color: str) -> QColor:
    if css_color.startswith("rgba("):
        parts = css_color[5:-1].split(",")
        r, g, b = int(parts[0]), int(parts[1]), int(parts[2])
        a = int(float(parts[3].strip()) * 255)
        return QColor(r, g, b, a)
    return QColor(css_color)


class ActivityItemDelegate(QStyledItemDelegate):
    """Pinta cada registro do feed com badges, seta de renomeação e metadados alinhados."""

    ROW_HEIGHT = 38

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(option.rect.width(), self.ROW_HEIGHT)

    def paint(
        self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex
    ) -> None:
        entry: LogEntry | None = index.data(ENTRY_ROLE)
        if entry is None:
            return

        p = get_palette()
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = option.rect

        # Fundo sutil no hover
        if option.state & QStyle.StateFlag.State_MouseOver:
            painter.fillRect(rect, QColor(p["row_hover_bg"]))

        # Linha separadora inferior discreta
        painter.setPen(QPen(QColor(p["divider"]), 1))
        painter.drawLine(rect.left() + 12, rect.bottom(), rect.right() - 12, rect.bottom())

        # Cores por nível
        badge_map = {
            LogLevel.SUCCESS: ("OK", p["success"], p["success_bg"]),
            LogLevel.SKIPPED: ("IGN", p["skipped"], p["skipped_bg"]),
            LogLevel.ERROR: ("ERRO", p["error"], p["error_bg"]),
            LogLevel.WARNING: ("AVISO", p["warning"], p["warning_bg"]),
            LogLevel.INFO: ("INFO", p["info"], p["info_bg"]),
        }
        tag_text, fg_hex, bg_css = badge_map[entry.level]

        # 1) Badge de status à esquerda
        badge_w = 44
        badge_h = 20
        badge_rect = QRect(
            rect.left() + 12,
            rect.top() + (rect.height() - badge_h) // 2,
            badge_w,
            badge_h,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_rgba_to_qcolor(bg_css))
        painter.drawRoundedRect(badge_rect, 5, 5)

        badge_font = QFont("Segoe UI", 8)
        badge_font.setWeight(QFont.Weight.Bold)
        painter.setFont(badge_font)
        painter.setPen(QColor(fg_hex))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, tag_text)

        # 2) Timestamp à direita
        right_cursor = rect.right() - 14
        ts_font = QFont("Cascadia Code", 9)
        painter.setFont(ts_font)
        ts_metrics = QFontMetrics(ts_font)
        ts_w = ts_metrics.horizontalAdvance(entry.timestamp)
        ts_rect = QRect(right_cursor - ts_w, rect.top(), ts_w, rect.height())
        painter.setPen(QColor(p["text_muted"]))
        painter.drawText(
            ts_rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            entry.timestamp,
        )
        right_cursor = ts_rect.left() - 12

        # 3) Chip de fonte (EXIF / Vídeo / Sistema) ou detalhe curto à direita
        source_chip = ""
        error_detail = ""
        if entry.detail:
            if entry.detail.startswith("Fonte: "):
                source_chip = entry.detail.replace("Fonte: ", "").strip()
            else:
                error_detail = entry.detail

        if source_chip:
            chip_font = QFont("Segoe UI", 8)
            chip_font.setWeight(QFont.Weight.DemiBold)
            chip_metrics = QFontMetrics(chip_font)
            chip_w = chip_metrics.horizontalAdvance(source_chip) + 14
            chip_h = 20
            chip_rect = QRect(
                right_cursor - chip_w,
                rect.top() + (rect.height() - chip_h) // 2,
                chip_w,
                chip_h,
            )
            painter.setPen(QPen(QColor(p["border"]), 1))
            painter.setBrush(QColor(p["card_bg"]))
            painter.drawRoundedRect(chip_rect, 5, 5)

            painter.setFont(chip_font)
            painter.setPen(QColor(p["text_secondary"]))
            painter.drawText(chip_rect, Qt.AlignmentFlag.AlignCenter, source_chip)
            right_cursor = chip_rect.left() - 12

        # 4) Mensagem principal no centro (destaque especial para "origem → destino")
        msg_left = badge_rect.right() + 12
        avail_w = max(40, right_cursor - msg_left)
        msg_font = QFont("Segoe UI", 9)
        msg_metrics = QFontMetrics(msg_font)

        if " → " in entry.message:
            src_part, dst_part = entry.message.split(" → ", 1)
            arrow = "  →  "
            arrow_w = msg_metrics.horizontalAdvance(arrow)
            half_budget = max(20, (avail_w - arrow_w) // 2)

            src_elided = msg_metrics.elidedText(
                src_part, Qt.TextElideMode.ElideMiddle, half_budget
            )
            src_w = msg_metrics.horizontalAdvance(src_elided)
            dst_budget = max(20, avail_w - src_w - arrow_w)
            dst_elided = msg_metrics.elidedText(
                dst_part, Qt.TextElideMode.ElideMiddle, dst_budget
            )

            painter.setFont(msg_font)
            painter.setPen(QColor(p["text_secondary"]))
            painter.drawText(
                QRect(msg_left, rect.top(), src_w, rect.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                src_elided,
            )

            painter.setPen(QColor(p["text_muted"]))
            painter.drawText(
                QRect(msg_left + src_w, rect.top(), arrow_w, rect.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                arrow,
            )

            bold_font = QFont("Segoe UI", 9)
            bold_font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(bold_font)
            painter.setPen(QColor(p["text_primary"]))
            painter.drawText(
                QRect(msg_left + src_w + arrow_w, rect.top(), dst_budget, rect.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                dst_elided,
            )
        else:
            full_msg = f"{entry.message} — {error_detail}" if error_detail else entry.message
            elided = msg_metrics.elidedText(
                full_msg, Qt.TextElideMode.ElideRight, avail_w
            )
            painter.setFont(msg_font)
            color = p["error"] if entry.level == LogLevel.ERROR else p["text_primary"]
            painter.setPen(QColor(color))
            painter.drawText(
                QRect(msg_left, rect.top(), avail_w, rect.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                elided,
            )

        painter.restore()


class ActivityFeedWidget(QFrame):
    """Container completo de atividades com filtros segmentados, empty state e exportação."""

    log_exported = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ActivityContainer")
        self._active_filter = "all"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # --- Toolbar superior ---
        self.toolbar = QFrame(self)
        self.toolbar.setObjectName("ActivityToolbar")
        self.toolbar.setFixedHeight(46)
        tb_layout = QHBoxLayout(self.toolbar)
        tb_layout.setContentsMargins(14, 0, 10, 0)
        tb_layout.setSpacing(10)

        self.title_label = QLabel("Atividades", self.toolbar)
        self.count_badge = QLabel("0", self.toolbar)
        self.count_badge.setObjectName("CountBadge")
        self.count_badge.setFixedHeight(20)
        self.count_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tb_layout.addWidget(self.title_label)
        tb_layout.addWidget(self.count_badge, alignment=Qt.AlignmentFlag.AlignVCenter)
        tb_layout.addStretch()

        # Filtros segmentados
        self.filter_track = QFrame(self.toolbar)
        self.filter_track.setObjectName("FilterTrack")
        ft_layout = QHBoxLayout(self.filter_track)
        ft_layout.setContentsMargins(3, 3, 3, 3)
        ft_layout.setSpacing(2)

        self._filter_buttons: dict[str, QPushButton] = {}
        for key, label in (
            ("all", "Todos"),
            ("success", "Organizados"),
            ("skipped", "Ignorados"),
            ("error", "Erros"),
        ):
            btn = QPushButton(label, self.filter_track)
            btn.setCheckable(True)
            btn.setChecked(key == "all")
            btn.setFixedHeight(24)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: self._set_filter(k))
            self._filter_buttons[key] = btn
            ft_layout.addWidget(btn)

        tb_layout.addWidget(self.filter_track)

        self.export_btn = TransparentToolButton(FluentIcon.SAVE, self.toolbar)
        self.export_btn.setToolTip("Exportar registro (.txt)")
        self.export_btn.setFixedSize(30, 30)
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._export_log)

        self.clear_btn = TransparentToolButton(FluentIcon.DELETE, self.toolbar)
        self.clear_btn.setToolTip("Limpar atividades")
        self.clear_btn.setFixedSize(30, 30)
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.setEnabled(False)
        self.clear_btn.clicked.connect(self.clear)

        tb_layout.addWidget(self.export_btn)
        tb_layout.addWidget(self.clear_btn)
        layout.addWidget(self.toolbar)

        # --- Stack: Empty State / Lista de Alta Performance ---
        self.stack = QStackedWidget(self)
        layout.addWidget(self.stack, stretch=1)

        # Página 0: Empty State
        self.empty_page = QWidget(self.stack)
        empty_layout = QVBoxLayout(self.empty_page)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.setSpacing(8)

        self.empty_icon_badge = QFrame(self.empty_page)
        self.empty_icon_badge.setObjectName("EmptyIconBadge")
        self.empty_icon_badge.setFixedSize(44, 44)
        eib_layout = QHBoxLayout(self.empty_icon_badge)
        eib_layout.setContentsMargins(0, 0, 0, 0)
        eib_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_icon = IconWidget(FluentIcon.DOCUMENT, self.empty_icon_badge)
        self.empty_icon.setFixedSize(20, 20)
        eib_layout.addWidget(self.empty_icon)

        self.empty_title = QLabel("Nenhuma atividade registrada", self.empty_page)
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_subtitle = QLabel(
            "O progresso de cada foto e vídeo aparecerá aqui em tempo real.",
            self.empty_page,
        )
        self.empty_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        empty_layout.addWidget(self.empty_icon_badge, alignment=Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(self.empty_title)
        empty_layout.addWidget(self.empty_subtitle)
        self.stack.addWidget(self.empty_page)

        # Página 1: QListView
        self.model = ActivityLogModel(self)
        self.list_view = QListView(self.stack)
        self.list_view.setModel(self.model)
        self.list_view.setItemDelegate(ActivityItemDelegate(self.list_view))
        self.list_view.setUniformItemSizes(True)
        self.list_view.setMouseTracking(True)
        self.list_view.setSelectionMode(QListView.SelectionMode.NoSelection)
        self.list_view.setFrameShape(QFrame.Shape.NoFrame)
        self.list_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.stack.addWidget(self.list_view)

        self.stack.setCurrentIndex(0)

        qconfig.themeChanged.connect(self._apply_styles)
        self._apply_styles()

    def append_entries(self, entries: list[LogEntry]) -> None:
        if not entries:
            return
        was_empty = self.model.total_count == 0
        added_visible = self.model.add_entries(entries)
        self.count_badge.setText(str(self.model.total_count))
        if was_empty:
            self.export_btn.setEnabled(True)
            self.clear_btn.setEnabled(True)
        self._sync_stack_visibility()
        if added_visible:
            self.list_view.scrollToBottom()

    def append_entry(self, entry: LogEntry) -> None:
        self.append_entries([entry])

    def clear(self) -> None:
        self.model.clear()
        self.count_badge.setText("0")
        self.export_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        self._sync_stack_visibility()

    def _set_filter(self, filter_key: str) -> None:
        self._active_filter = filter_key
        for key, btn in self._filter_buttons.items():
            btn.setChecked(key == filter_key)
        self.model.set_filter(filter_key)
        self._sync_stack_visibility()

    def _sync_stack_visibility(self) -> None:
        if self.model.rowCount() == 0:
            if self.model.total_count > 0:
                self.empty_title.setText("Nenhum item neste filtro")
                self.empty_subtitle.setText(
                    "Alterne para 'Todos' para ver todos os registros desta sessão."
                )
            else:
                self.empty_title.setText("Nenhuma atividade registrada")
                self.empty_subtitle.setText(
                    "O progresso de cada foto e vídeo aparecerá aqui em tempo real."
                )
            self.stack.setCurrentIndex(0)
        else:
            self.stack.setCurrentIndex(1)

    def _export_log(self) -> None:
        entries = self.model.all_entries
        if not entries:
            return
        default_name = (
            f"organizador-fotos-log-{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.txt"
        )
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar registro de atividades",
            default_name,
            "Arquivos de texto (*.txt)",
        )
        if not save_path:
            return
        with open(save_path, "w", encoding="utf-8") as fh:
            for entry in entries:
                detail = f" ({entry.detail})" if entry.detail else ""
                fh.write(
                    f"[{entry.timestamp}] [{entry.level.value.upper()}] "
                    f"{entry.message}{detail}\n"
                )
        self.log_exported.emit(save_path)

    def _apply_styles(self) -> None:
        p = get_palette()
        self.setStyleSheet(
            f"""
            QFrame#ActivityContainer {{
                background-color: {p['recessed_bg']};
                border: 1px solid {p['border']};
                border-radius: 10px;
            }}
            QFrame#ActivityToolbar {{
                background-color: {p['card_bg']};
                border-bottom: 1px solid {p['divider']};
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
            }}
            QListView {{
                background-color: transparent;
                border: none;
                outline: none;
            }}
            {scrollbar_qss(p)}
            """
        )

        self.title_label.setStyleSheet(
            f"color: {p['text_primary']}; font-size: 13px; font-weight: 600; background: transparent;"
        )
        self.count_badge.setStyleSheet(
            f"""
            QLabel#CountBadge {{
                background-color: {p['recessed_bg']};
                color: {p['text_secondary']};
                border: 1px solid {p['divider']};
                border-radius: 9px;
                padding: 1px 7px;
                font-size: 11px;
                font-weight: 600;
            }}
            """
        )

        self.filter_track.setStyleSheet(
            f"""
            QFrame#FilterTrack {{
                background-color: {p['recessed_bg']};
                border: 1px solid {p['divider']};
                border-radius: 7px;
            }}
            QPushButton {{
                background: transparent;
                color: {p['text_secondary']};
                border: 1px solid transparent;
                border-radius: 5px;
                padding: 0 12px;
                font-size: 11.5px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                color: {p['text_primary']};
            }}
            QPushButton:checked {{
                background-color: {p['card_bg']};
                color: {p['text_primary']};
                border: 1px solid {p['border']};
            }}
            """
        )

        self.empty_icon_badge.setStyleSheet(
            f"""
            QFrame#EmptyIconBadge {{
                background-color: {p['card_bg']};
                border: 1px solid {p['border']};
                border-radius: 12px;
            }}
            """
        )
        self.empty_title.setStyleSheet(
            f"color: {p['text_primary']}; font-size: 13.5px; font-weight: 600; background: transparent;"
        )
        self.empty_subtitle.setStyleSheet(
            f"color: {p['text_muted']}; font-size: 12px; background: transparent;"
        )
        self.list_view.viewport().update()
