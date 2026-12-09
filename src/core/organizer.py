"""Lógica principal de varredura, organização e desfazer."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from os.path import basename, dirname, exists, join, normpath, relpath, splitext

from .metadata import IMAGE_EXTENSIONS, VIDEO_EXTENSIONS, get_smart_date
from .models import (
    LogEntry,
    LogLevel,
    OrganizeOptions,
    RunSummary,
    UndoBatch,
    UndoRecord,
    UndoSummary,
)
from .resources import get_bundled_resource_path

ProgressCallback = Callable[[int, int, str, float, float, int, int, int], None]
UndoProgressCallback = Callable[[int, int, str], None]
LogCallback = Callable[[LogEntry], None]


class PhotoOrganizerCore:
    """Serviço responsável por escanear, organizar e desfazer renomeações."""

    def __init__(self) -> None:
        self.image_extensions: list[str] = list(IMAGE_EXTENSIONS)
        self.video_extensions: list[str] = list(VIDEO_EXTENSIONS)
        self.all_extensions: list[str] = self.image_extensions + self.video_extensions

    @staticmethod
    def get_resource_path(relative_path: str) -> str:
        return get_bundled_resource_path(relative_path)

    def scan_directory(
        self,
        path: str,
        selected_extensions: list[str],
        include_subfolders: bool = True,
        stop_event: threading.Event | None = None,
    ) -> list[str]:
        """Lista arquivos compatíveis na pasta (com suporte a cancelamento)."""
        if not path or not exists(path) or not selected_extensions:
            return []

        ext_tuple = tuple(ext.upper() for ext in selected_extensions)
        files_found: list[str] = []

        if include_subfolders:
            for root, _dirs, file_list in os.walk(path):
                if stop_event and stop_event.is_set():
                    return []
                for filename in file_list:
                    if filename.upper().endswith(ext_tuple):
                        files_found.append(join(root, filename))
        else:
            try:
                with os.scandir(path) as entries:
                    for entry in entries:
                        if stop_event and stop_event.is_set():
                            return []
                        if entry.is_file() and entry.name.upper().endswith(ext_tuple):
                            files_found.append(entry.path)
            except OSError:
                return []

        files_found.sort()
        return files_found

    def process_renaming(
        self,
        files: list[str],
        options: OrganizeOptions,
        progress_callback: ProgressCallback | None = None,
        log_callback: LogCallback | None = None,
        stop_event: threading.Event | None = None,
    ) -> RunSummary:
        """Renomeia e organiza os arquivos conforme as opções selecionadas."""
        total_files = len(files)
        summary = RunSummary(total_files=total_files)
        undo_batch = UndoBatch(base_path=options.base_path)
        created_dirs_set: set[str] = set()
        start_time = time.time()

        if log_callback:
            mode_desc = (
                "criando pastas por ano"
                if options.organize_by_year
                else "mantendo cada arquivo na pasta original"
            )
            log_callback(
                LogEntry.create(
                    LogLevel.INFO,
                    f"Iniciando organização de {total_files} arquivo(s) ({mode_desc}).",
                )
            )

        for index, file_path in enumerate(files):
            if stop_event and stop_event.is_set():
                summary.cancelled = True
                summary.remaining_files = list(files[index:])
                if log_callback:
                    log_callback(
                        LogEntry.create(
                            LogLevel.WARNING,
                            f"Operação interrompida ({len(summary.remaining_files)} arquivo(s) restante(s)).",
                        )
                    )
                break

            file_name_original = basename(file_path)

            if not exists(file_path):
                summary.skipped += 1
                if log_callback:
                    log_callback(
                        LogEntry.create(
                            LogLevel.SKIPPED,
                            f"Ignorado (já movido ou removido): {file_name_original}",
                        )
                    )
                continue

            try:
                file_extension = splitext(file_path)[1]
                dt_obj, date_source = get_smart_date(file_path)
                formatted_date = dt_obj.strftime("%Y-%m-%d %H-%M-%S")

                if options.organize_by_year:
                    target_folder = join(options.base_path, str(dt_obj.year))
                    if not exists(target_folder):
                        os.makedirs(target_folder, exist_ok=True)
                        norm_dir = normpath(target_folder)
                        if norm_dir not in created_dirs_set:
                            created_dirs_set.add(norm_dir)
                            undo_batch.created_dirs.append(norm_dir)
                else:
                    target_folder = dirname(file_path)

                final_name = f"{formatted_date}{file_extension}"
                final_path = join(target_folder, final_name)

                if normpath(file_path).lower() == normpath(final_path).lower():
                    summary.skipped += 1
                    if log_callback:
                        log_callback(
                            LogEntry.create(
                                LogLevel.SKIPPED,
                                f"Já organizado: {file_name_original}",
                                detail=f"Fonte: {date_source}",
                            )
                        )
                else:
                    count = 0
                    renamed_this = False
                    skipped_same = False

                    while True:
                        if not exists(final_path):
                            os.rename(file_path, final_path)
                            undo_batch.records.append(
                                UndoRecord(original_path=file_path, new_path=final_path)
                            )
                            summary.renamed += 1
                            renamed_this = True
                            break
                        if os.path.samefile(file_path, final_path):
                            summary.skipped += 1
                            skipped_same = True
                            break
                        count += 1
                        final_name = f"{formatted_date} ({count}){file_extension}"
                        final_path = join(target_folder, final_name)

                    if log_callback:
                        if renamed_this:
                            rel_dst = relpath(final_path, options.base_path)
                            log_callback(
                                LogEntry.create(
                                    LogLevel.SUCCESS,
                                    f"{file_name_original} → {rel_dst}",
                                    detail=f"Fonte: {date_source}",
                                )
                            )
                        elif skipped_same:
                            log_callback(
                                LogEntry.create(
                                    LogLevel.SKIPPED,
                                    f"Já organizado: {file_name_original}",
                                    detail=f"Fonte: {date_source}",
                                )
                            )
            except Exception as exc:
                summary.errors += 1
                if log_callback:
                    log_callback(
                        LogEntry.create(
                            LogLevel.ERROR,
                            f"Erro em {file_name_original}",
                            detail=str(exc),
                        )
                    )

            elapsed_time = time.time() - start_time
            items_processed = index + 1
            avg_time = elapsed_time / items_processed
            est_remaining = avg_time * (total_files - items_processed)

            if progress_callback:
                progress_callback(
                    items_processed,
                    total_files,
                    file_name_original,
                    elapsed_time,
                    est_remaining,
                    summary.renamed,
                    summary.skipped,
                    summary.errors,
                )

        summary.elapsed_seconds = time.time() - start_time
        if undo_batch.count > 0:
            summary.undo_batch = undo_batch

        if log_callback and not summary.cancelled:
            log_callback(
                LogEntry.create(
                    LogLevel.INFO,
                    (
                        f"Concluído: {summary.renamed} organizado(s), "
                        f"{summary.skipped} ignorado(s), {summary.errors} erro(s)."
                    ),
                )
            )

        return summary

    def undo_run(
        self,
        batch: UndoBatch,
        progress_callback: UndoProgressCallback | None = None,
        log_callback: LogCallback | None = None,
        stop_event: threading.Event | None = None,
    ) -> UndoSummary:
        """Reverte os arquivos movidos/renomeados em uma execução anterior."""
        total = batch.count
        summary = UndoSummary(total_records=total)

        if log_callback:
            log_callback(
                LogEntry.create(
                    LogLevel.INFO,
                    f"Desfazendo última organização ({total} arquivo(s))...",
                )
            )

        for idx, record in enumerate(reversed(batch.records), start=1):
            if stop_event and stop_event.is_set():
                summary.cancelled = True
                if log_callback:
                    log_callback(
                        LogEntry.create(
                            LogLevel.WARNING,
                            "Desfazer interrompido pelo usuário.",
                        )
                    )
                break

            current_name = basename(record.new_path)
            if progress_callback:
                progress_callback(idx, total, current_name)

            try:
                if not exists(record.new_path):
                    raise FileNotFoundError(
                        f"Arquivo não encontrado para restaurar: {record.new_path}"
                    )

                parent_dir = dirname(record.original_path)
                if parent_dir and not exists(parent_dir):
                    os.makedirs(parent_dir, exist_ok=True)

                if exists(record.original_path):
                    raise FileExistsError(
                        f"Destino original já existe: {record.original_path}"
                    )

                os.rename(record.new_path, record.original_path)
                summary.restored += 1

                if log_callback:
                    rel_orig = relpath(record.original_path, batch.base_path)
                    log_callback(
                        LogEntry.create(
                            LogLevel.SUCCESS,
                            f"Restaurado: {current_name} → {rel_orig}",
                        )
                    )
            except Exception as exc:
                summary.errors += 1
                if log_callback:
                    log_callback(
                        LogEntry.create(
                            LogLevel.ERROR,
                            f"Falha ao desfazer {current_name}",
                            detail=str(exc),
                        )
                    )

        # Remove pastas de ano criadas que ficaram vazias
        for created_dir in reversed(batch.created_dirs):
            try:
                if exists(created_dir) and not os.listdir(created_dir):
                    os.rmdir(created_dir)
                    summary.removed_dirs += 1
            except OSError:
                continue

        if log_callback and not summary.cancelled:
            extra = (
                f", {summary.removed_dirs} pasta(s) vazia(s) removida(s)"
                if summary.removed_dirs
                else ""
            )
            log_callback(
                LogEntry.create(
                    LogLevel.INFO,
                    (
                        f"Desfazer concluído: {summary.restored} restaurado(s), "
                        f"{summary.errors} erro(s){extra}."
                    ),
                )
            )

        return summary
