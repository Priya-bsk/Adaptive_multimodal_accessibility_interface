"""
Lightweight local logging (PRD section 37).

Note: the PRD's suggested folder name "logging/" would shadow Python's
standard library `logging` module if this project's root is ever added to
sys.path in a way that lets `import logging` resolve to this package
instead. To avoid that footgun, this package is named `eventlog/` while
keeping the same responsibility described in the PRD.

Stores newline-delimited JSON (JSONL) locally. No raw camera/microphone
data is ever logged.
"""

import json
import os
from collections import deque
from dataclasses import asdict
from typing import Deque, Union

from config.settings import SETTINGS
from models.events import LogRecordAction, LogRecordDecision


class EventLogger:
    def __init__(self, log_dir: str = SETTINGS.LOG_DIR, log_file: str = SETTINGS.LOG_FILE,
                 max_recent: int = SETTINGS.MAX_RECENT_EVENTS):
        self.log_dir = log_dir
        self.path = os.path.join(log_dir, log_file)
        os.makedirs(log_dir, exist_ok=True)
        self.recent: Deque[dict] = deque(maxlen=max_recent)

    def _write(self, record: dict):
        record = {"type": record.pop("_type"), **record}
        self.recent.append(record)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    def log_decision(self, record: LogRecordDecision):
        d = asdict(record)
        d["_type"] = "decision"
        self._write(d)

    def log_action(self, record: LogRecordAction):
        d = asdict(record)
        d["_type"] = "action"
        self._write(d)

    def get_recent(self, n: int = 10):
        return list(self.recent)[-n:]
