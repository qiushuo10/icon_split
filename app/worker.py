from __future__ import annotations

import traceback

from PySide6.QtCore import QObject, Signal, Slot

from app.processor import (
    ExtractOptions,
    ExtractResult,
    extract_and_split_ui,
)


class ExtractWorker(QObject):
    finished = Signal()
    succeeded = Signal(object)
    failed = Signal(str)
    log_message = Signal(str)

    def __init__(self, options: ExtractOptions) -> None:
        super().__init__()
        self._options = options

    @Slot()
    def run(self) -> None:
        try:
            result = extract_and_split_ui(
                self._options,
                log_callback=self.log_message.emit,
            )
            self.succeeded.emit(result)
        except Exception as exc:  # pragma: no cover - GUI error path
            details = "".join(
                traceback.format_exception(type(exc), exc, exc.__traceback__)
            )
            self.failed.emit(details)
        finally:
            self.finished.emit()


__all__ = [
    "ExtractOptions",
    "ExtractResult",
    "ExtractWorker",
]
