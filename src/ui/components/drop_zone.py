"""Drop Zone minimalista com Drag & Drop, badge de ícone e caminho elidido."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QFontMetrics,
    QMouseEvent,
)
from PySide6.QtWidgets import QFileDialog, QFrame, QHBoxLayout, QLabel, QVBoxLayout
from qfluentwidgets import FluentIcon, IconWidget, qconfig

from src.ui.theme import get_palette


class FolderDropZone(QFrame):
    """Seletor de pasta tátil estilo Linear/Raycast com suporte a Drag & Drop."""

    folder_selected = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._selected_path = ""
        self._is_dragging = False
        self._enabled = True

        self.setObjectName("FolderDropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(86)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(12)

        # Badge circular do ícone
        self.icon_badge = QFrame(self)
        self.icon_badge.setObjectName("IconBadge")
        self.icon_badge.setFixedSize(40, 40)
        badge_layout = QHBoxLayout(self.icon_badge)
        badge_layout.setContentsMargins(0, 0, 0, 0)
        badge_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_widget = IconWidget(FluentIcon.FOLDER_ADD, self.icon_badge)
        self.icon_widget.setFixedSize(18, 18)
        badge_layout.addWidget(self.icon_widget)
        outer.addWidget(self.icon_badge)

        # Texto (título + caminho)
        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        text_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.title_label = QLabel("Escolher pasta", self)
        self.title_label.setMinimumWidth(0)
        self.path_label = QLabel("Arraste ou clique aqui", self)
        self.path_label.setMinimumWidth(0)

        text_col.addWidget(self.title_label)
        text_col.addWidget(self.path_label)
        outer.addLayout(text_col, stretch=1)

        # Hint sutil à direita
        self.action_hint = QLabel("Abrir", self)
        outer.addWidget(self.action_hint, alignment=Qt.AlignmentFlag.AlignVCenter)

        qconfig.themeChanged.connect(self._apply_style)
        self._apply_style()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.setAcceptDrops(enabled)
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if enabled else Qt.CursorShape.ForbiddenCursor
        )
        self._apply_style()

    def set_path(self, path: str) -> None:
        self._selected_path = path
        if path:
            folder_name = os.path.basename(os.path.normpath(path)) or path
            self.title_label.setText(self._elide(folder_name, 165, bold=True))
            self.path_label.setText(self._elide(path, 170, bold=False))
            self.setToolTip(path)
            self.icon_widget.setIcon(FluentIcon.FOLDER)
            self.action_hint.setText("Trocar")
        else:
            self.title_label.setText("Escolher pasta")
            self.path_label.setText("Arraste ou clique aqui")
            self.setToolTip("")
            self.icon_widget.setIcon(FluentIcon.FOLDER_ADD)
            self.action_hint.setText("Abrir")
        self._apply_style()

    def _elide(self, text: str, max_px: int, bold: bool) -> str:
        font = self.title_label.font() if bold else self.path_label.font()
        metrics = QFontMetrics(font)
        return metrics.elidedText(text, Qt.TextElideMode.ElideMiddle, max_px)

    def open_dialog(self) -> None:
        if not self._enabled:
            return
        start_dir = self._selected_path if os.path.isdir(self._selected_path) else ""
        folder = QFileDialog.getExistingDirectory(
            self, "Selecionar pasta de fotos e vídeos", start_dir
        )
        if folder:
            self.set_path(folder)
            self.folder_selected.emit(folder)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._enabled:
            self.open_dialog()
        super().mousePressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._enabled and event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and os.path.isdir(urls[0].toLocalFile()):
                self._is_dragging = True
                self._apply_style()
                event.acceptProposedAction()
                return
        event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._is_dragging = False
        self._apply_style()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._is_dragging = False
        self._apply_style()
        if self._enabled and event.mimeData().hasUrls():
            local_path = event.mimeData().urls()[0].toLocalFile()
            if os.path.isdir(local_path):
                self.set_path(local_path)
                self.folder_selected.emit(local_path)
                event.acceptProposedAction()
                return
        event.ignore()

    def _apply_style(self) -> None:
        p = get_palette()
        has_path = bool(self._selected_path)

        if self._is_dragging:
            bg = p["accent_soft_bg"]
            border = f"1.5px dashed {p['accent']}"
        elif has_path:
            bg = p["card_bg"]
            border = f"1px solid {p['border']}"
        else:
            bg = p["recessed_bg"]
            border = f"1.5px dashed {p['border_strong']}"

        hover_border = p["accent_soft_border"] if self._enabled else p["border"]
        hover_bg = p["hover_bg"] if self._enabled else bg

        self.setStyleSheet(
            f"""
            QFrame#FolderDropZone {{
                background-color: {bg};
                border: {border};
                border-radius: 10px;
            }}
            QFrame#FolderDropZone:hover {{
                background-color: {hover_bg};
                border-color: {hover_border};
            }}
            """
        )

        badge_bg = p["accent_soft_bg"] if (has_path or self._is_dragging) else p["hover_bg"]
        badge_border = p["accent_soft_border"] if (has_path or self._is_dragging) else p["border"]
        self.icon_badge.setStyleSheet(
            f"""
            QFrame#IconBadge {{
                background-color: {badge_bg};
                border: 1px solid {badge_border};
                border-radius: 10px;
            }}
            """
        )

        self.title_label.setStyleSheet(
            f"color: {p['text_primary']}; font-size: 13px; font-weight: 600; background: transparent;"
        )
        self.path_label.setStyleSheet(
            f"color: {p['text_secondary']}; font-size: 11.5px; background: transparent;"
        )
        self.action_hint.setStyleSheet(
            f"color: {p['accent_text']}; font-size: 11.5px; font-weight: 600; background: transparent;"
        )
