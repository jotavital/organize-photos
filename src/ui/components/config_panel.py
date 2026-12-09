"""Sidebar silenciosa Studio Minimal com Drop Zone, prévia ao vivo e filtros de formato."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import SwitchButton, qconfig

from src.ui.components.drop_zone import FolderDropZone
from src.ui.theme import get_palette, scrollbar_qss


def _make_divider(parent: QWidget) -> QFrame:
    line = QFrame(parent)
    line.setObjectName("SidebarDivider")
    line.setFixedHeight(1)
    return line


class ConfigPanel(QFrame):
    """Painel esquerdo minimalista sem poluição visual."""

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
        self._ext_buttons: dict[str, QPushButton] = {}
        self._dividers: list[QFrame] = []
        self._section_labels: list[QLabel] = []
        self._selected_path = ""

        self.setObjectName("SidebarRoot")
        self.setFixedWidth(348)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(self.scroll)

        container = QWidget()
        container.setObjectName("SidebarContent")
        self.scroll.setWidget(container)

        root = QVBoxLayout(container)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(18)

        # --- Seção 1: Pasta de Origem ---
        sec_folder = QVBoxLayout()
        sec_folder.setSpacing(10)
        lbl_folder = self._create_section_label("PASTA DE ORIGEM", container)
        sec_folder.addWidget(lbl_folder)

        self.drop_zone = FolderDropZone(container)
        sec_folder.addWidget(self.drop_zone)
        root.addLayout(sec_folder)

        div1 = _make_divider(container)
        self._dividers.append(div1)
        root.addWidget(div1)

        # --- Seção 2: Regras de Organização ---
        sec_rules = QVBoxLayout()
        sec_rules.setSpacing(12)
        lbl_rules = self._create_section_label("REGRAS DE ORGANIZAÇÃO", container)
        sec_rules.addWidget(lbl_rules)

        # Row: Incluir subpastas
        sub_row = QHBoxLayout()
        sub_row.setSpacing(10)
        sub_text = QVBoxLayout()
        sub_text.setSpacing(2)
        self.sub_title = QLabel("Incluir subpastas", container)
        self.sub_desc = QLabel("Varre diretórios internos", container)
        self.sub_desc.setWordWrap(True)
        sub_text.addWidget(self.sub_title)
        sub_text.addWidget(self.sub_desc)
        sub_row.addLayout(sub_text, stretch=1)

        self.subfolders_switch = SwitchButton(container)
        self.subfolders_switch.setOnText("")
        self.subfolders_switch.setOffText("")
        self.subfolders_switch.setChecked(True)
        self.subfolders_switch.setCursor(Qt.CursorShape.PointingHandCursor)
        sub_row.addWidget(self.subfolders_switch, alignment=Qt.AlignmentFlag.AlignVCenter)
        sec_rules.addLayout(sub_row)

        # Row: Pastas por ano
        year_row = QHBoxLayout()
        year_row.setSpacing(10)
        year_text = QVBoxLayout()
        year_text.setSpacing(2)
        self.year_title = QLabel("Pastas por ano", container)
        self.year_desc = QLabel("Agrupa em subpastas como 2025/", container)
        self.year_desc.setWordWrap(True)
        year_text.addWidget(self.year_title)
        year_text.addWidget(self.year_desc)
        year_row.addLayout(year_text, stretch=1)

        self.year_switch = SwitchButton(container)
        self.year_switch.setOnText("")
        self.year_switch.setOffText("")
        self.year_switch.setChecked(False)
        self.year_switch.setCursor(Qt.CursorShape.PointingHandCursor)
        year_row.addWidget(self.year_switch, alignment=Qt.AlignmentFlag.AlignVCenter)
        sec_rules.addLayout(year_row)

        # Prévia ao vivo do resultado
        self.preview_box = QFrame(container)
        self.preview_box.setObjectName("PreviewBox")
        prev_layout = QVBoxLayout(self.preview_box)
        prev_layout.setContentsMargins(12, 10, 12, 10)
        prev_layout.setSpacing(5)

        self.preview_caption = QLabel("EXEMPLO DO RESULTADO", self.preview_box)
        self.preview_value = QLabel(self.preview_box)
        self.preview_value.setTextFormat(Qt.TextFormat.RichText)
        self.preview_value.setWordWrap(True)

        prev_layout.addWidget(self.preview_caption)
        prev_layout.addWidget(self.preview_value)
        sec_rules.addWidget(self.preview_box)

        root.addLayout(sec_rules)

        div2 = _make_divider(container)
        self._dividers.append(div2)
        root.addWidget(div2)

        # --- Seção 3: Formatos ---
        sec_fmt = QVBoxLayout()
        sec_fmt.setSpacing(12)

        fmt_header = QHBoxLayout()
        fmt_header.setSpacing(8)
        lbl_fmt = self._create_section_label("FORMATOS", container)
        fmt_header.addWidget(lbl_fmt)
        fmt_header.addStretch()

        # Controle segmentado compacto (Todos | Fotos | Vídeos)
        self.preset_track = QFrame(container)
        self.preset_track.setObjectName("PresetTrack")
        track_layout = QHBoxLayout(self.preset_track)
        track_layout.setContentsMargins(3, 3, 3, 3)
        track_layout.setSpacing(2)

        self.preset_all = self._make_preset_btn("Todos", self.preset_track)
        self.preset_photos = self._make_preset_btn("Fotos", self.preset_track)
        self.preset_videos = self._make_preset_btn("Vídeos", self.preset_track)

        for b in (self.preset_all, self.preset_photos, self.preset_videos):
            b.setMinimumWidth(0)

        track_layout.addWidget(self.preset_all)
        track_layout.addWidget(self.preset_photos)
        track_layout.addWidget(self.preset_videos)
        fmt_header.addWidget(self.preset_track)
        sec_fmt.addLayout(fmt_header)

        # Grupo Fotos
        self.photos_group_label = QLabel("", container)
        sec_fmt.addWidget(self.photos_group_label)
        sec_fmt.addLayout(self._build_tag_grid(self._image_extensions, container))

        # Grupo Vídeos
        self.videos_group_label = QLabel("", container)
        sec_fmt.addWidget(self.videos_group_label)
        sec_fmt.addLayout(self._build_tag_grid(self._video_extensions, container))

        root.addLayout(sec_fmt)
        root.addStretch()

        # Conexões
        self.drop_zone.folder_selected.connect(self._on_folder_selected)
        self.subfolders_switch.checkedChanged.connect(lambda _: self.options_changed.emit())
        self.year_switch.checkedChanged.connect(self._on_year_toggled)
        self.preset_all.clicked.connect(self._select_all)
        self.preset_photos.clicked.connect(self._select_photos_only)
        self.preset_videos.clicked.connect(self._select_videos_only)

        qconfig.themeChanged.connect(self._apply_styles)
        self._sync_format_ui()
        self._apply_styles()

    def _create_section_label(self, text: str, parent: QWidget) -> QLabel:
        lbl = QLabel(text, parent)
        self._section_labels.append(lbl)
        return lbl

    @staticmethod
    def _make_preset_btn(text: str, parent: QWidget) -> QPushButton:
        btn = QPushButton(text, parent)
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFixedHeight(22)
        return btn

    def _build_tag_grid(self, extensions: list[str], parent: QWidget) -> QGridLayout:
        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        cols = 4
        for idx, ext in enumerate(extensions):
            btn = QPushButton(ext.lstrip("."), parent)
            btn.setCheckable(True)
            btn.setChecked(True)
            btn.setFixedHeight(28)
            btn.setMinimumWidth(0)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(self._on_ext_toggled)
            self._ext_buttons[ext] = btn
            grid.addWidget(btn, idx // cols, idx % cols)
        for c in range(cols):
            grid.setColumnStretch(c, 1)
        return grid

    def _on_folder_selected(self, path: str) -> None:
        self._selected_path = path
        self.folder_changed.emit(path)

    def _on_year_toggled(self, _checked: bool) -> None:
        self._update_preview_text()
        self.options_changed.emit()

    def _on_ext_toggled(self, _checked: bool = False) -> None:
        self._sync_format_ui()
        self.options_changed.emit()

    def _select_all(self) -> None:
        all_checked = all(btn.isChecked() for btn in self._ext_buttons.values())
        target = not all_checked
        for btn in self._ext_buttons.values():
            btn.setChecked(target)
        self._sync_format_ui()
        self.options_changed.emit()

    def _select_photos_only(self) -> None:
        for ext, btn in self._ext_buttons.items():
            btn.setChecked(ext in self._image_extensions)
        self._sync_format_ui()
        self.options_changed.emit()

    def _select_videos_only(self) -> None:
        for ext, btn in self._ext_buttons.items():
            btn.setChecked(ext in self._video_extensions)
        self._sync_format_ui()
        self.options_changed.emit()

    def _sync_format_ui(self) -> None:
        photos_checked = sum(
            1 for ext in self._image_extensions if self._ext_buttons[ext].isChecked()
        )
        videos_checked = sum(
            1 for ext in self._video_extensions if self._ext_buttons[ext].isChecked()
        )
        total_photos = len(self._image_extensions)
        total_videos = len(self._video_extensions)

        self.photos_group_label.setText(f"Fotos  ·  {photos_checked}/{total_photos}")
        self.videos_group_label.setText(f"Vídeos  ·  {videos_checked}/{total_videos}")

        self.preset_all.setChecked(
            photos_checked == total_photos and videos_checked == total_videos
        )
        self.preset_photos.setChecked(
            photos_checked == total_photos and videos_checked == 0
        )
        self.preset_videos.setChecked(
            photos_checked == 0 and videos_checked == total_videos
        )

    def _update_preview_text(self) -> None:
        p = get_palette()
        if self.year_switch.isChecked():
            dest_html = (
                f"<span style='color:{p['accent_text']}; font-weight:600;'>2025/</span>"
                f"<span style='color:{p['text_primary']}; font-weight:600;'>2025-08-14 18-32-10.jpg</span>"
            )
        else:
            dest_html = (
                f"<span style='color:{p['text_primary']}; font-weight:600;'>2025-08-14 18-32-10.jpg</span>"
                f" <span style='color:{p['text_muted']};'>(mesma pasta)</span>"
            )

        self.preview_value.setText(
            f"<span style='color:{p['text_muted']};'>IMG_4821.jpg  →</span><br>"
            f"{dest_html}"
        )

    def _apply_styles(self) -> None:
        p = get_palette()

        self.setStyleSheet(
            f"""
            QFrame#SidebarRoot {{
                background-color: {p['sidebar_bg']};
                border-right: 1px solid {p['divider']};
            }}
            QWidget#SidebarContent {{
                background-color: {p['sidebar_bg']};
            }}
            {scrollbar_qss(p)}
            """
        )

        for div in self._dividers:
            div.setStyleSheet(f"background-color: {p['divider']}; border: none;")

        for lbl in self._section_labels:
            lbl.setStyleSheet(
                f"color: {p['text_muted']}; font-size: 10.5px; font-weight: 700; "
                f"letter-spacing: 0.9px; background: transparent;"
            )

        row_title_qss = (
            f"color: {p['text_primary']}; font-size: 13px; font-weight: 500; background: transparent;"
        )
        row_desc_qss = (
            f"color: {p['text_secondary']}; font-size: 11.5px; background: transparent;"
        )
        self.sub_title.setStyleSheet(row_title_qss)
        self.sub_desc.setStyleSheet(row_desc_qss)
        self.year_title.setStyleSheet(row_title_qss)
        self.year_desc.setStyleSheet(row_desc_qss)

        # Preview box
        self.preview_box.setStyleSheet(
            f"""
            QFrame#PreviewBox {{
                background-color: {p['recessed_bg']};
                border: 1px solid {p['divider']};
                border-radius: 8px;
            }}
            """
        )
        self.preview_caption.setStyleSheet(
            f"color: {p['text_muted']}; font-size: 10px; font-weight: 700; "
            f"letter-spacing: 0.8px; background: transparent;"
        )
        self.preview_value.setStyleSheet(
            "font-family: 'Cascadia Code', 'Consolas', monospace; font-size: 11.5px; background: transparent;"
        )
        self._update_preview_text()

        # Segmented preset track
        self.preset_track.setStyleSheet(
            f"""
            QFrame#PresetTrack {{
                background-color: {p['recessed_bg']};
                border: 1px solid {p['divider']};
                border-radius: 7px;
            }}
            QPushButton {{
                background: transparent;
                color: {p['text_secondary']};
                border: none;
                border-radius: 5px;
                padding: 0 8px;
                font-size: 11px;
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

        # Group sub-headers
        grp_qss = (
            f"color: {p['text_secondary']}; font-size: 11.5px; font-weight: 500; background: transparent;"
        )
        self.photos_group_label.setStyleSheet(grp_qss)
        self.videos_group_label.setStyleSheet(grp_qss)

        # Quiet refined format tags (no loud solid blocks!)
        tag_qss = f"""
            QPushButton {{
                background-color: transparent;
                color: {p['text_muted']};
                border: 1px solid {p['divider']};
                border-radius: 6px;
                font-size: 11px;
                font-weight: 600;
                padding: 0 4px;
            }}
            QPushButton:hover {{
                background-color: {p['hover_bg']};
                border-color: {p['border_strong']};
                color: {p['text_primary']};
            }}
            QPushButton:checked {{
                background-color: {p['accent_soft_bg']};
                color: {p['accent_text']};
                border: 1px solid {p['accent_soft_border']};
            }}
            QPushButton:checked:hover {{
                border-color: {p['accent']};
            }}
            QPushButton:disabled {{
                color: {p['btn_disabled_text']};
                border-color: {p['divider']};
            }}
        """
        for btn in self._ext_buttons.values():
            btn.setStyleSheet(tag_qss)

    def open_folder_dialog(self) -> None:
        self.drop_zone.open_dialog()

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
        self.subfolders_switch.setEnabled(enabled)
        self.year_switch.setEnabled(enabled)
        self.preset_all.setEnabled(enabled)
        self.preset_photos.setEnabled(enabled)
        self.preset_videos.setEnabled(enabled)
        for btn in self._ext_buttons.values():
            btn.setEnabled(enabled)
