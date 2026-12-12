"""Đo latency từng lượt và tổng hợp trung bình / p90 (bài nâng cao C).

``total_secs`` tính từ lúc người dùng thực sự ngừng nói (đã trừ ``VAD_STOP_SECS``) đến lúc bot
phát tiếng đầu tiên — đúng khoảng chờ mà người dùng cảm nhận. ``after_turn_secs`` tính từ lúc
pipeline kết luận "đã nói xong" (``UserStoppedSpeakingFrame``).
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable

from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    MetricsFrame,
    UserStoppedSpeakingFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.metrics.metrics import TTFBMetricsData
from pipecat.observers.base_observer import BaseObserver, FramePushed

METRICS = ("total_secs", "after_turn_secs", "stt_ttfb", "llm_ttfb", "tts_ttfb")


class LatencyObserver(BaseObserver):
    """Gọi ``on_turn(record)`` một lần cho mỗi lượt bot trả lời người dùng."""

    def __init__(self, on_turn: Callable[[dict], None], clock: Callable[[], float] = time.time):
        # Một frame đi qua nhiều processor; chỉ cần thấy nó một lần.
        super().__init__(observe_every_push=False)
        self._on_turn = on_turn
        self._clock = clock
        self._reset()

    def _reset(self) -> None:
        self._silence_at: float | None = None
        self._turn_end_at: float | None = None
        self._ttfb: dict[str, float] = {}

    async def on_push_frame(self, data: FramePushed) -> None:
        frame = data.frame
        if isinstance(frame, VADUserStartedSpeakingFrame):
            self._reset()  # người dùng nói tiếp hoặc chen ngang: bỏ lượt đang đo
        elif isinstance(frame, VADUserStoppedSpeakingFrame):
            self._silence_at = frame.timestamp - frame.stop_secs
        elif isinstance(frame, UserStoppedSpeakingFrame):
            self._turn_end_at = self._clock()
        elif isinstance(frame, MetricsFrame):
            self._add_ttfb(frame)
        elif isinstance(frame, BotStartedSpeakingFrame):
            self._finish()

    def _add_ttfb(self, frame: MetricsFrame) -> None:
        if self._silence_at is None:
            return
        for item in frame.data:
            if not isinstance(item, TTFBMetricsData) or not item.value:
                continue
            kind = next((k for k in ("stt", "llm", "tts") if k in item.processor.lower()), None)
            if kind == "llm":
                # Lượt có tool gọi LLM hai lần: người dùng phải chờ cả hai.
                self._ttfb["llm_ttfb"] = self._ttfb.get("llm_ttfb", 0.0) + item.value
            elif kind:
                self._ttfb.setdefault(f"{kind}_ttfb", item.value)

    def _finish(self) -> None:
        # Câu chào không có lượt nói của người dùng đứng trước nên không được tính.
        if self._silence_at is None or self._turn_end_at is None:
            return
        now = self._clock()
        record = {
            "total_secs": now - self._silence_at,
            "after_turn_secs": now - self._turn_end_at,
            **self._ttfb,
        }
        self._reset()
        self._on_turn({k: round(v, 3) for k, v in record.items()})


def percentile(values: list[float], pct: float) -> float:
    """Percentile kiểu nearest-rank, đủ dùng cho vài chục lượt."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(pct / 100 * len(ordered)) - 1)]


def summarize(rows: list[dict]) -> dict[str, dict[str, float]]:
    summary = {}
    for metric in METRICS:
        values = [row[metric] for row in rows if metric in row]
        if values:
            summary[metric] = {
                "n": len(values),
                "mean": sum(values) / len(values),
                "p90": percentile(values, 90),
            }
    return summary


def format_report(rows: list[dict]) -> str:
    lines = [f"{'metric':<16} {'n':>3} {'mean':>7} {'p90':>7}"]
    for metric, s in summarize(rows).items():
        lines.append(f"{metric:<16} {s['n']:>3} {s['mean']:>6.2f}s {s['p90']:>6.2f}s")
    return "\n".join(lines)
