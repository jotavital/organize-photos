"""Runner de desenvolvimento com reinício automático ao salvar arquivos Python."""

from __future__ import annotations

import subprocess
import sys
import time
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer


class RestartHandler(FileSystemEventHandler):
    def __init__(self, script: str) -> None:
        self.script = script
        self.process: subprocess.Popen | None = None
        self.restart()

    def restart(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
        print(f"Reiniciando {self.script}...")
        self.process = subprocess.Popen([sys.executable, self.script])

    def on_modified(self, event) -> None:
        if not event.is_directory and event.src_path.endswith((".py", ".pyw")):
            self.restart()


if __name__ == "__main__":
    handler = RestartHandler("main.pyw")
    observer = Observer()
    observer.schedule(handler, path=".", recursive=True)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        if handler.process and handler.process.poll() is None:
            handler.process.terminate()
    observer.join()
