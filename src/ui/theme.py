"""Sistema visual Studio Minimal (inspirado em Linear / Raycast / Notion)."""

from __future__ import annotations

from qfluentwidgets import Theme, isDarkTheme, setTheme, setThemeColor

ACCENT_HEX = "#5E6AD2"
ACCENT_HOVER_HEX = "#6C77E0"
ACCENT_PRESSED_HEX = "#4F5BC0"


def init_theme() -> None:
    """Inicializa seguindo o tema do Windows com acento índigo refinado."""
    setThemeColor(ACCENT_HEX)
    setTheme(Theme.AUTO)


def toggle_theme() -> None:
    """Alterna entre modo Claro e Escuro."""
    setTheme(Theme.LIGHT if isDarkTheme() else Theme.DARK)


def get_palette() -> dict[str, str]:
    """Tokens de cor semânticos para superfícies, bordas, textos e status."""
    if isDarkTheme():
        return {
            # Superfícies em camadas (quiet hierarchy)
            "titlebar_bg": "#0D0F13",
            "sidebar_bg": "#0D0F13",
            "workspace_bg": "#12141A",
            "card_bg": "#171A22",
            "recessed_bg": "#0E1015",
            "hover_bg": "#1E222D",
            "row_hover_bg": "#1A1E28",
            "divider": "#20242E",
            "border": "#262B38",
            "border_strong": "#343B4D",
            # Tipografia
            "text_primary": "#F4F5F7",
            "text_secondary": "#9BA1AE",
            "text_muted": "#636A78",
            # Acento índigo contido
            "accent": ACCENT_HEX,
            "accent_hover": ACCENT_HOVER_HEX,
            "accent_pressed": ACCENT_PRESSED_HEX,
            "accent_text": "#A5B4FC",
            "accent_soft_bg": "rgba(99, 102, 241, 0.14)",
            "accent_soft_border": "rgba(129, 140, 248, 0.42)",
            # Status semânticos
            "info": "#818CF8",
            "info_bg": "rgba(129, 140, 248, 0.14)",
            "success": "#34D399",
            "success_bg": "rgba(52, 211, 153, 0.14)",
            "skipped": "#FBBF24",
            "skipped_bg": "rgba(251, 191, 36, 0.14)",
            "warning": "#F59E0B",
            "warning_bg": "rgba(245, 158, 11, 0.14)",
            "error": "#F87171",
            "error_bg": "rgba(248, 113, 113, 0.14)",
            # Botões secundários & destrutivos sutis
            "btn_bg": "#1B1F2A",
            "btn_hover": "#232836",
            "btn_pressed": "#161922",
            "btn_disabled_bg": "#151820",
            "btn_disabled_text": "#4D5363",
            "danger_hover_bg": "rgba(248, 113, 113, 0.14)",
            "danger_border": "rgba(248, 113, 113, 0.42)",
            # Scrollbar
            "scroll_handle": "#2B3040",
            "scroll_handle_hover": "#3D4459",
        }

    return {
        # Superfícies claras estilo Paper / Notion
        "titlebar_bg": "#F7F8FA",
        "sidebar_bg": "#F7F8FA",
        "workspace_bg": "#FFFFFF",
        "card_bg": "#FFFFFF",
        "recessed_bg": "#F4F5F8",
        "hover_bg": "#ECEEF3",
        "row_hover_bg": "#F6F7FA",
        "divider": "#E8EAEF",
        "border": "#DFE2E9",
        "border_strong": "#C7CCD6",
        # Tipografia
        "text_primary": "#111318",
        "text_secondary": "#5C6370",
        "text_muted": "#8A92A2",
        # Acento índigo contido
        "accent": ACCENT_HEX,
        "accent_hover": "#4F5BC0",
        "accent_pressed": "#434EB0",
        "accent_text": "#4338CA",
        "accent_soft_bg": "rgba(94, 106, 210, 0.10)",
        "accent_soft_border": "rgba(94, 106, 210, 0.38)",
        # Status semânticos
        "info": "#4F46E5",
        "info_bg": "rgba(79, 70, 229, 0.10)",
        "success": "#059669",
        "success_bg": "rgba(5, 150, 105, 0.10)",
        "skipped": "#B45309",
        "skipped_bg": "rgba(217, 119, 6, 0.11)",
        "warning": "#B45309",
        "warning_bg": "rgba(217, 119, 6, 0.11)",
        "error": "#DC2626",
        "error_bg": "rgba(220, 38, 38, 0.10)",
        # Botões secundários & destrutivos sutis
        "btn_bg": "#FFFFFF",
        "btn_hover": "#F3F4F8",
        "btn_pressed": "#E8EAF0",
        "btn_disabled_bg": "#F5F6F9",
        "btn_disabled_text": "#A6ADBB",
        "danger_hover_bg": "rgba(220, 38, 38, 0.08)",
        "danger_border": "rgba(220, 38, 38, 0.35)",
        # Scrollbar
        "scroll_handle": "#D0D5DF",
        "scroll_handle_hover": "#B0B7C5",
    }


def scrollbar_qss(p: dict[str, str]) -> str:
    """Scrollbar minimalista e discreta."""
    return f"""
        QScrollBar:vertical {{
            background: transparent;
            width: 8px;
            margin: 4px 2px 4px 2px;
        }}
        QScrollBar::handle:vertical {{
            background: {p['scroll_handle']};
            min-height: 28px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {p['scroll_handle_hover']};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: transparent;
            height: 0px;
        }}
    """


def primary_button_qss(p: dict[str, str]) -> str:
    return f"""
        QPushButton {{
            background-color: {p['accent']};
            color: #FFFFFF;
            border: 1px solid rgba(255, 255, 255, 0.10);
            border-radius: 8px;
            padding: 0 18px;
            font-size: 13px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background-color: {p['accent_hover']};
        }}
        QPushButton:pressed {{
            background-color: {p['accent_pressed']};
        }}
        QPushButton:disabled {{
            background-color: {p['btn_disabled_bg']};
            color: {p['btn_disabled_text']};
            border: 1px solid {p['divider']};
        }}
    """


def secondary_button_qss(p: dict[str, str]) -> str:
    return f"""
        QPushButton {{
            background-color: {p['btn_bg']};
            color: {p['text_primary']};
            border: 1px solid {p['border']};
            border-radius: 8px;
            padding: 0 14px;
            font-size: 13px;
            font-weight: 500;
        }}
        QPushButton:hover {{
            background-color: {p['btn_hover']};
            border-color: {p['border_strong']};
        }}
        QPushButton:pressed {{
            background-color: {p['btn_pressed']};
        }}
        QPushButton:disabled {{
            background-color: {p['btn_disabled_bg']};
            color: {p['btn_disabled_text']};
            border-color: {p['divider']};
        }}
    """


def danger_button_qss(p: dict[str, str]) -> str:
    return f"""
        QPushButton {{
            background-color: transparent;
            color: {p['error']};
            border: 1px solid {p['danger_border']};
            border-radius: 8px;
            padding: 0 14px;
            font-size: 13px;
            font-weight: 500;
        }}
        QPushButton:hover {{
            background-color: {p['danger_hover_bg']};
        }}
        QPushButton:disabled {{
            background-color: transparent;
            color: {p['btn_disabled_text']};
            border-color: {p['divider']};
        }}
    """
