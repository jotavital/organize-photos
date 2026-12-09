"""Resolução de caminhos para recursos empacotados (PyInstaller) e desenvolvimento."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def get_bundled_resource_path(relative_path: str) -> str:
    """Retorna o caminho absoluto para um recurso empacotado ou local."""
    base_dir = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
    return str(base_dir / relative_path)
