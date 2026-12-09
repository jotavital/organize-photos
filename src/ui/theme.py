"""Helpers de tema e paleta de cores Fluent (Claro / Escuro)."""

from __future__ import annotations

from qfluentwidgets import Theme, isDarkTheme, setTheme, setThemeColor

ACCENT_COLOR = "#2563EB"


def init_theme() -> None:
    """Inicializa o tema seguindo o sistema operacional com acento azul moderno."""
    setThemeColor(ACCENT_COLOR)
    setTheme(Theme.AUTO)


def toggle_theme() -> None:
    """Alterna manualmente entre modo Claro e Escuro."""
    setTheme(Theme.LIGHT if isDarkTheme() else Theme.DARK)


def get_palette() -> dict[str, str]:
    """Retorna cores semânticas harmonizadas para o tema ativo."""
    if isDarkTheme():
        return {
            "window_bg": "#1C1E26",
            "surface_bg": "#232630",
            "log_bg": "#15171E",
            "border": "#323645",
            "border_hover": "#3B82F6",
            "text_primary": "#F3F4F6",
            "text_secondary": "#9CA3AF",
            "info": "#60A5FA",
            "success": "#34D399",
            "skipped": "#FBBF24",
            "warning": "#F59E0B",
            "error": "#F87171",
            "badge_total": "#60A5FA",
        }
    return {
        "window_bg": "#F3F4F8",
        "surface_bg": "#FFFFFF",
        "log_bg": "#F8FAFC",
        "border": "#D8DCE6",
        "border_hover": "#2563EB",
        "text_primary": "#111827",
        "text_secondary": "#6B7280",
        "info": "#2563EB",
        "success": "#059669",
        "skipped": "#D97706",
        "warning": "#D97706",
        "error": "#DC2626",
        "badge_total": "#2563EB",
    }
