"""Gera arquivo version_info.txt para embutir metadados de versão no .exe Windows."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.version import (  # noqa: E402
    APP_AUTHOR,
    APP_DESCRIPTION,
    APP_INTERNAL_NAME,
    APP_NAME,
    APP_VERSION,
)


def parse_version_tuple(raw: str) -> tuple[int, int, int, int]:
    cleaned = raw.lstrip("vV").strip()
    parts = [int(p) for p in re.findall(r"\d+", cleaned)[:4]]
    while len(parts) < 4:
        parts.append(0)
    return tuple(parts)  # type: ignore[return-value]


def main() -> None:
    raw_version = os.environ.get("BUILD_VERSION") or APP_VERSION
    v_tuple = parse_version_tuple(raw_version)
    v_str = ".".join(str(x) for x in v_tuple)

    content = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={v_tuple},
    prodvers={v_tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
        StringTable(
          '041604B0',
          [
            StringStruct('CompanyName', '{APP_AUTHOR}'),
            StringStruct('FileDescription', '{APP_DESCRIPTION}'),
            StringStruct('FileVersion', '{v_str}'),
            StringStruct('InternalName', '{APP_INTERNAL_NAME}'),
            StringStruct('OriginalFilename', 'OrganizadorDeFotos.exe'),
            StringStruct('ProductName', '{APP_NAME}'),
            StringStruct('ProductVersion', '{v_str}')
          ]
        )
      ]
    ),
    VarFileInfo([VarStruct('Translation', [1046, 1200])])
  ]
)
"""
    output_path = ROOT / "version_info.txt"
    output_path.write_text(content, encoding="utf-8")
    print(f"version_info.txt gerado com versão {v_str}")


if __name__ == "__main__":
    main()
