"""Detect repeated identical tool calls within one conversation."""

from __future__ import annotations

import hashlib
import json
from collections import deque
from dataclasses import dataclass
from typing import Any, Literal

WINDOW_SIZE = 10
WARN_REPEATS = 3
STOP_REPEATS = 5

LoopVerdict = Literal["ok", "warn", "stop"]


@dataclass(frozen=True)
class LoopCheck:
    verdict: LoopVerdict
    count: int


class LoopDetector:
    """Sliding-window detector for repeated identical tool calls."""

    def __init__(
        self,
        *,
        window_size: int = WINDOW_SIZE,
        warn_repeats: int = WARN_REPEATS,
        stop_repeats: int = STOP_REPEATS,
    ) -> None:
        self._warn_repeats = warn_repeats
        self._stop_repeats = stop_repeats
        self._recent: deque[str] = deque(maxlen=window_size)

    @staticmethod
    def _signature(tool_name: str, arguments: dict[str, Any] | None) -> str:
        canonical = json.dumps(
            arguments or {},
            sort_keys=True,
            ensure_ascii=True,
            default=str,
            separators=(",", ":"),
        )
        payload = f"{tool_name}\x00{canonical}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def observe(self, tool_name: str, arguments: dict[str, Any] | None) -> LoopCheck:
        signature = self._signature(tool_name, arguments)
        self._recent.append(signature)
        count = sum(1 for entry in self._recent if entry == signature)
        if count >= self._stop_repeats:
            return LoopCheck("stop", count)
        if count >= self._warn_repeats:
            return LoopCheck("warn", count)
        return LoopCheck("ok", count)


__all__ = ["STOP_REPEATS", "WARN_REPEATS", "LoopCheck", "LoopDetector", "LoopVerdict"]
