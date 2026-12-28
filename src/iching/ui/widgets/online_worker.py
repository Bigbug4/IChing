# -*- coding: utf-8 -*-
"""在线增强后台线程：避免网络等待阻塞 UI，支持取消。"""

from __future__ import annotations

import threading
from typing import Optional

from PySide6.QtCore import QThread, Signal

from ...core.models import Reading
from ...services.online import EnhanceOutcome, OnlineEnhancer


class OnlineWorker(QThread):
    """执行一次在线请求；结果通过 outcome_ready 信号回传主线程。"""

    outcome_ready = Signal(object)

    def __init__(
        self,
        enhancer: OnlineEnhancer,
        *,
        reading: Optional[Reading] = None,
        connection_test: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.enhancer = enhancer
        self.reading = reading
        self.connection_test = connection_test
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        try:
            if self.connection_test:
                outcome: EnhanceOutcome = self.enhancer.test_connection(cancel_event=self.cancel_event)
            else:
                assert self.reading is not None
                outcome = self.enhancer.enhance(self.reading, cancel_event=self.cancel_event)
        except Exception as exc:  # noqa: BLE001 - 后台线程异常不得导致进程崩溃
            outcome = EnhanceOutcome(
                ok=False, error_code="network", error_message=f"在线增强不可用（{type(exc).__name__}），已保留离线解读"
            )
        self.outcome_ready.emit(outcome)
