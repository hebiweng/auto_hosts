from __future__ import annotations

import threading
from datetime import datetime


class TaskState:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.task_log: list[str] = []
        self.result_content = ""
        self.hosts_lines: list[str] = []
        self.is_running = False
        self.invalid_hosts: list[dict] = []
        self.cancel_event = threading.Event()

    def reset_for_run(self) -> None:
        with self._lock:
            self.task_log = []
            self.result_content = ""
            self.hosts_lines = []
            self.invalid_hosts = []
            self.is_running = True
            self.cancel_event.clear()

    def finish_run(self) -> None:
        with self._lock:
            self.is_running = False

    def cancel(self) -> None:
        self.cancel_event.set()

    def append_log(self, msg: str) -> None:
        time_str = datetime.now().strftime("%H:%M:%S")
        log_line = "" if msg == "" else f"[{time_str}] {msg}"
        with self._lock:
            self.task_log.append(log_line)
            if len(self.task_log) > 500:
                self.task_log = self.task_log[-500:]
        print(log_line)

    def set_result(self, content: str) -> None:
        with self._lock:
            self.result_content = content
