"""Painel lateral esquerdo de configurações e filtros de extensão."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    CardWidget,
    FluentIcon,
    PillPushButton,
    PushButton,
    ScrollArea,
    StrongBodyLabel,
    SwitchButton,
    TransparentPushButton,
    qconfig,
)

from src.ui.components.drop_zone import FolderDropZone
from src.ui.theme import get_palette


class ConfigPanel(ScrollArea):
    """Painel esquerdo com seleção de pasta, opções e chips de extensões."""

    folder_changed = Signal(str)
    options_changed = Signal()

    def __init__(
        self,
        image_extensions: list[str],
        video_extensions: list[str],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._image_extensions = image_extensions
        self._video_extensions = video_extensions
        self._ext_buttons: dict[str, PillPushButton] = {}
        self._selected_path = ""

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFixedWidth(340)
        self.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.setWidget(container)

        root_layout = QVBoxLayout(container)
        root_layout.setContentsMargins(0, 0, 8, 0)
        root_layout.setSpacing(14)

        # --- Card 1: Pasta de Origem ---
        folder_card = CardWidget(container)
        folder_layout = QVBoxLayout(folder_card)
        folder_layout.setContentsMargins(16, 14, 16, 14)
        folder_layout.setSpacing(10)

        folder_header = QHBoxLayout()
        folder_title = StrongBodyLabel("Pasta de Origem", folder_card)
        folder_header.addWidget(folder_title)
        folder_header.addStretch()

        self.browse_btn = PushButton(FluentIcon.FOLDER, "Procurar", folder_card)
        self.browse_btn.setFixedHeight(30)
        folder_header.addWidget(self.browse_btn)
        folder_layout.addLayout(folder_header)

        self.drop_zone = FolderDropZone(folder_card)
        folder_layout.addWidget(self.drop_zone)
        root_layout.addWidget(folder_card)

        # --- Card 2: Opções de Organização ---
        options_card = CardWidget(container)
        options_layout = QVBoxLayout(options_card)
        options_layout.setContentsMargins(16, 14, 16, 14)
        options_layout.setSpacing(12)

        options_title = StrongBodyLabel("Opções de Organização", options_card)
        options_layout.addWidget(options_title)

        # Toggle: Incluir subpastas
        sub_row = QHBoxLayout()
        sub_text_col = QVBoxLayout()
        sub_text_col.setSpacing(2)
        sub_label = BodyLabel("Incluir subpastas", options_card)
        self.sub_desc = CaptionLabel("Varre também diretórios internos.", options_card)
        sub_text_col.addWidget(sub_label)
        sub_text_col.addWidget(self.sub_desc)
        sub_row.addLayout(sub_text_col)
        sub_row.addStretch()

        self.subfolders_switch = SwitchButton(options_card)
        self.subfolders_switch.setOnText("")
        self.subfolders_switch.setOffText("")
        self.subfolders_switch.setChecked(True)
        sub_row.addWidget(self.subfolders_switch)
        options_layout.addLayout(sub_row)

        # Toggle: Criar pastas por ano
        year_row = QHBoxLayout()
        year_text_col = QVBoxLayout()
        year_text_col.setSpacing(2)
        year_label = BodyLabel("Criar pastas por ano", options_card)
        self.year_desc = CaptionLabel(
            "Renomeia cada arquivo na pasta original.", options_card
        )
        year_text_col.addWidget(year_label)
        year_text_col.addWidget(self.year_desc)
        year_row.addLayout(year_text_col)
        year_row.addStretch()

        self.year_switch = SwitchButton(options_card)
        self.year_switch.setOnText("")
        self.year_switch.setOffText("")
        self.year_switch.setChecked(False)
        year_row.addWidget(self.year_switch)
        options_layout.addLayout(year_row)

        root_layout.addWidget(options_card)

        # --- Card 3: Tipos de Arquivo (Chips agrupados) ---
        ext_card = CardWidget(container)
        ext_layout = QVBoxLayout(ext_card)
        ext_layout.setContentsMargins(16, 14, 16, 14)
        ext_layout.setSpacing(10)

        ext_header = QHBoxLayout()
        ext_title = StrongBodyLabel("Tipos de Arquivo", ext_card)
        ext_header.addWidget(ext_title)
        ext_header.addStretch()

        self.all_btn = TransparentPushButton("Todos", ext_card)
        self.all_btn.setFixedHeight(26)
        self.all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.photos_only_btn = TransparentPushButton("Fotos", ext_card)
        self.photos_only_btn.setFixedHeight(26)
        self.photos_only_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.videos_only_btn = TransparentPushButton("Vídeos", ext_card)
        self.videos_only_btn.setFixedHeight(26)
        self.videos_only_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        ext_header.addWidget(self.all_btn)
        ext_header.addWidget(self.photos_only_btn)
        ext_header.addWidget(self.videos_only_btn)
        ext_layout.addLayout(ext_header)

        # Grupo Fotos
        self.photos_caption = CaptionLabel("FOTOS", ext_card)
        ext_layout.addWidget(self.photos_caption)
        ext_layout.addLayout(self._build_chip_grid(self._image_extensions, ext_card))

        # Grupo Vídeos
        self.videos_caption = CaptionLabel("VÍDEOS", ext_card)
        ext_layout.addWidget(self.videos_caption)
        ext_layout.addLayout(self._build_chip_grid(self._video_extensions, ext_card))

        root_layout.addWidget(ext_card)
        root_layout.addStretch()

        # Conexões
        self.browse_btn.clicked.connect(self.drop_zone.open_dialog)
        self.drop_zone.folder_selected.connect(self._on_folder_selected)
        self.subfolders_switch.checkedChanged.connect(lambda _: self.options_changed.emit())
        self.year_switch.checkedChanged.connect(self._on_year_toggled)
        self.all_btn.clicked.connect(self._select_all)
        self.photos_only_btn.clicked.connect(self._select_photos_only)
        self.videos_only_btn.clicked.connect(self._select_videos_only)

        qconfig.themeChanged.connect(self._apply_caption_colors)
        self._apply_caption_colors()

    def _build_chip_grid(self, extensions: list[str], parent: QWidget) -> QGridLayout:
        grid = QGridLayout()
        grid.setSpacing(6)
        cols = 3
        for idx, ext in enumerate(extensions):
            btn = PillPushButton(ext.lstrip("."), parent)
            btn.setChecked(True)
            btn.setFixedHeight(30)
            btn.clicked.connect(lambda _checked=False: self.options_changed.emit())
            self._ext_buttons[ext] = btn
            grid.addWidget(btn, idx // cols, idx % cols)
        return grid

    def _on_folder_selected(self, path: str) -> None:
        self._selected_path = path
        self.folder_changed.emit(path)

    def _on_year_toggled(self, checked: bool) -> None:
        if checked:
            self.year_desc.setText("Move arquivos para pasta_raiz/ANO/.")
        else:
            self.year_desc.setText("Renomeia cada arquivo na pasta original.")
        self.options_changed.emit()

    def _select_all(self) -> None:
        all_checked = all(btn.isChecked() for btn in self._ext_buttons.values())
        target = not all_checked
        for btn in self._ext_buttons.values():
            btn.setChecked(target)
        self.options_changed.emit()

    def _select_photos_only(self) -> None:
        for ext, btn in self._ext_buttons.items():
            btn.setChecked(ext in self._image_extensions)
        self.options_changed.emit()

    def _select_videos_only(self) -> None:
        for ext, btn in self._ext_buttons.items():
            btn.setChecked(ext in self._video_extensions)
        self.options_changed.emit()

    def _apply_caption_colors(self) -> None:
        p = get_palette()
        style = f"color: {p['text_secondary']};"
        self.sub_desc.setStyleSheet(style)
        self.year_desc.setStyleSheet(style)
        self.photos_caption.setStyleSheet(f"{style} font-weight: 600; letter-spacing: 0.5px;")
        self.videos_caption.setStyleSheet(f"{style} font-weight: 600; letter-spacing: 0.5px;")

        chip_qss = f"""
            PillPushButton {{
                background-color: {p['log_bg']};
                color: {p['text_secondary']};
                border: 1px solid {p['border']};
                border-radius: 15px;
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
            PillPushButton:checked:hover {{
                background-color: #1D4ED8;
            }}
            PillPushButton:disabled {{
                opacity: 0.45;
            }}
        """
        for btn in self._ext_buttons.values():
            btn.setStyleSheet(chip_qss)

        quick_btn_qss = f"""
            TransparentPushButton {{
                background-color: {p['log_bg']};
                color: {p['info']};
                border: 1px solid {p['border']};
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
                padding: 2px 8px;
            }}
            TransparentPushButton:hover {{
                background-color: #2563EB;
                color: #FFFFFF;
                border-color: #3B82F6;
            }}
            TransparentPushButton:pressed {{
                background-color: #1D4ED8;
            }}
        """
        self.all_btn.setStyleSheet(quick_btn_qss)
        self.photos_only_btn.setStyleSheet(quick_btn_qss)
        self.videos_only_btn.setStyleSheet(quick_btn_qss)

    @property
    def selected_path(self) -> str:
        return self._selected_path

    @property
    def include_subfolders(self) -> bool:
        return self.subfolders_switch.isChecked()

    @property
    def organize_by_year(self) -> bool:
        return self.year_switch.isChecked()

    def get_selected_extensions(self) -> list[str]:
        return [ext for ext, btn in self._ext_buttons.items() if btn.isChecked()]

    def set_controls_enabled(self, enabled: bool) -> None:
        self.drop_zone.set_enabled(enabled)
        self.browse_btn.setEnabled(enabled)
        self.subfolders_switch.setEnabled(enabled)
        self.year_switch.setEnabled(enabled)
        self.all_btn.setEnabled(enabled)
        self.photos_only_btn.setEnabled(enabled)
        self.videos_only_btn.setEnabled(enabled)
        for btn in self._ext_buttons.values():
            btn.setEnabled(enabled)
