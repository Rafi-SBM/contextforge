from __future__ import annotations

import json
import logging
from collections import Counter
from uuid import uuid4


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({"level": record.levelname, "message": record.getMessage(), "logger": record.name, "timestamp": self.formatTime(record, self.datefmt)})


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.getLogger("contextforge").handlers[:] = [handler]
    logging.getLogger("contextforge").setLevel(logging.INFO)


class Metrics:
    def __init__(self) -> None:
        self.counters: Counter[str] = Counter()
        self.latencies: list[float] = []

    def increment(self, name: str, value: int = 1) -> None:
        self.counters[name] += value

    def observe_latency(self, seconds: float) -> None:
        self.latencies.append(seconds)

    def prometheus(self) -> str:
        lines = [f"contextforge_{key} {value}" for key, value in sorted(self.counters.items())]
        if self.latencies:
            lines.append(f"contextforge_episode_latency_seconds_sum {sum(self.latencies)}")
            lines.append(f"contextforge_episode_latency_seconds_count {len(self.latencies)}")
        return "\n".join(lines) + "\n"


metrics = Metrics()


def request_id() -> str:
    return str(uuid4())
