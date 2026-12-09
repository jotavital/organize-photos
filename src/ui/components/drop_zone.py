"""Área interativa com Drag & Drop para seleção de pasta."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent, QMouseEvent
from PySide6.QtWidgets import QFileDialog, QFrame, QVBoxLayout
from qfluentwidgets import CaptionLabel, FluentIcon, IconWidget, StrongBodyLabel, qconfig

from src.ui.theme import get_palette


class FolderDropZone(QFrame):
    """Card clicável com suporte a arrastar e soltar pasta."""

    folder_selected = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._selected_path = ""
        self._is_dragging = False
        self._enabled = True

        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(112)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_widget = IconWidget(FluentIcon.FOLDER_ADD, self)
        self.icon_widget.setFixedSize(28, 28)
        layout.addWidget(self.icon_widget, alignment=Qt.AlignmentFlag.AlignCenter)

        self.title_label = StrongBodyLabel("Selecionar ou arrastar pasta", self)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title_label)

        self.path_label = CaptionLabel("Nenhuma pasta selecionada", self)
        self.path_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.path_label.setWordWrap(True)
        layout.addWidget(self.path_label)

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
            self.title_label.setText(folder_name)
            self.path_label.setText(path)
            self.icon_widget.setIcon(FluentIcon.FOLDER)
        else:
            self.title_label.setText("Selecionar ou arrastar pasta")
            self.path_label.setText("Nenhuma pasta selecionada")
            self.icon_widget.setIcon(FluentIcon.FOLDER_ADD)
        self._apply_style()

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
        border_color = p["border_hover"] if self._is_dragging else p["border"]
        bg = p["surface_bg"]
        opacity_hint = "" if self._enabled else "opacity: 0.6;"
        self.setStyleSheet(
            f"""
            FolderDropZone {{
                background-color: {bg};
                border: 2px dashed {border_color};
                border-radius: 10px;
                {opacity_hint}
            }}
            FolderDropZone:hover {{
                border-color: {p['border_hover'] if self._enabled else p['border']};
            }}
            """
        )
        self.path_label.setStyleSheet(f"color: {p['text_secondary']};")
