"""Extração de data original de captura de imagens e vídeos."""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
from datetime import datetime
from os.path import exists, getctime, getmtime, join, splitext

import piexif
from PIL import Image as PilImage
from pillow_heif import register_heif_opener

from .resources import get_bundled_resource_path

register_heif_opener()

IMAGE_EXTENSIONS: tuple[str, ...] = (
    ".JPG",
    ".JPEG",
    ".HEIC",
    ".PNG",
    ".JFIF",
    ".DNG",
    ".WEBP",
)

VIDEO_EXTENSIONS: tuple[str, ...] = (
    ".MOV",
    ".MP4",
    ".M4V",
    ".AVI",
    ".GIF",
    ".MKV",
)


def _resolve_ffprobe_path() -> str | None:
    bundled = get_bundled_resource_path(join("bin", "ffprobe.exe"))
    if exists(bundled):
        return bundled
    return shutil.which("ffprobe")


def _to_local_naive(dt: datetime) -> datetime:
    """Converte datetimes com timezone (ex: UTC do ffprobe) para horário local naive."""
    if dt.tzinfo is not None:
        return dt.astimezone().replace(tzinfo=None)
    return dt


def get_date_from_ffprobe(file_path: str) -> datetime | None:
    """Extrai a data de criação de um vídeo usando ffprobe."""
    ffprobe_path = _resolve_ffprobe_path()
    if not ffprobe_path:
        return None

    try:
        cmd = [
            ffprobe_path,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            file_path,
        ]

        startupinfo = None
        creationflags = 0
        if platform.system() == "Windows":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            startupinfo=startupinfo,
            creationflags=creationflags,
            timeout=30,
        )
        if result.returncode != 0 or not result.stdout:
            return None

        data = json.loads(result.stdout)
        date_str = None

        if "format" in data and "tags" in data["format"]:
            tags = data["format"]["tags"]
            date_str = tags.get("creation_time") or tags.get("date")

        if not date_str and "streams" in data:
            for stream in data["streams"]:
                tags = stream.get("tags") or {}
                if "creation_time" in tags:
                    date_str = tags["creation_time"]
                    break

        if not date_str:
            return None

        try:
            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            return _to_local_naive(dt)
        except ValueError:
            clean_str = date_str.split(".")[0]
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                try:
                    return datetime.strptime(clean_str, fmt)
                except ValueError:
                    continue
        return None
    except Exception:
        return None


def get_date_from_exif(file_path: str) -> datetime | None:
    """Extrai a data de captura de uma imagem via EXIF fechando o handle imediatamente."""
    try:
        with PilImage.open(file_path) as img:
            exif_bytes = img.info.get("exif")
            if not exif_bytes:
                return None

        exif_dict = piexif.load(exif_bytes)
        tags_to_check = (
            ("Exif", 36867),  # DateTimeOriginal
            ("Exif", 36868),  # DateTimeDigitized
            ("Exif", 306),    # DateTime
            ("0th", 306),     # DateTime
        )
        for group, tag_id in tags_to_check:
            raw_val = exif_dict.get(group, {}).get(tag_id)
            if not raw_val:
                continue
            try:
                val = (
                    raw_val.decode("utf-8", errors="ignore").strip("\x00 ").strip()
                    if isinstance(raw_val, bytes)
                    else str(raw_val).strip()
                )
                if val and val != "0000:00:00 00:00:00":
                    return datetime.strptime(val, "%Y:%m:%d %H:%M:%S")
            except ValueError:
                continue
        return None
    except Exception:
        return None


def get_smart_date(file_path: str) -> tuple[datetime, str]:
    """Retorna (datetime, origem) usando vídeo -> EXIF -> data do sistema."""
    file_extension = splitext(file_path)[1].upper()

    if file_extension in VIDEO_EXTENSIONS:
        dt = get_date_from_ffprobe(file_path)
        if dt:
            return dt, "Vídeo"

    if file_extension in IMAGE_EXTENSIONS:
        dt = get_date_from_exif(file_path)
        if dt:
            return dt, "EXIF"

    mtime = getmtime(file_path)
    timestamp = mtime
    if platform.system() == "Windows":
        try:
            ctime = getctime(file_path)
            timestamp = min(ctime, mtime)
        except OSError:
            pass

    return datetime.fromtimestamp(timestamp), "Sistema"
