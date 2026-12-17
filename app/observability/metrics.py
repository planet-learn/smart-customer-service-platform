"""内存指标：路由、工具、审批、拒答与流式计数集中在此，供 /metrics 复盘。"""

import threading
from collections import defaultdict
from time import perf_counter


class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._tools: dict[str, dict[str, float]] = defaultdict(
            lambda: {"calls": 0, "errors": 0, "total_ms": 0.0}
        )
        self._llm: dict[str, float] = {"calls": 0, "errors": 0, "total_ms": 0.0}

    def inc(self, name: str, value: int = 1) -> None:
        with self._lock:
            self._counters[name] += value

    def observe_tool(self, name: str, started_at: float, ok: bool) -> float:
        duration_ms = (perf_counter() - started_at) * 1000
        with self._lock:
            bucket = self._tools[name]
            bucket["calls"] += 1
            bucket["total_ms"] += duration_ms
            if not ok:
                bucket["errors"] += 1
        return duration_ms

    def observe_llm(self, started_at: float, ok: bool) -> float:
        duration_ms = (perf_counter() - started_at) * 1000
        with self._lock:
            self._llm["calls"] += 1
            self._llm["total_ms"] += duration_ms
            if not ok:
                self._llm["errors"] += 1
        return duration_ms

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "counters": dict(self._counters),
                "tools": {
                    name: {
                        "calls": bucket["calls"],
                        "errors": bucket["errors"],
                        "total_ms": round(bucket["total_ms"], 3),
                    }
                    for name, bucket in self._tools.items()
                },
                "llm": {
                    "calls": self._llm["calls"],
                    "errors": self._llm["errors"],
                    "total_ms": round(self._llm["total_ms"], 3),
                },
            }
