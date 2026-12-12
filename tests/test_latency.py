from __future__ import annotations

import json

import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    MetricsFrame,
    UserStoppedSpeakingFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.metrics.metrics import TTFBMetricsData
from pipecat.observers.base_observer import FramePushed
from pipecat.processors.frame_processor import FrameDirection

from voice_agent.cli import main
from voice_agent.latency import LatencyObserver, percentile, summarize


class Clock:
    now = 100.0

    def __call__(self) -> float:
        return self.now


async def push(observer, frame):
    await observer.on_push_frame(
        FramePushed(
            source=None,
            destination=None,
            frame=frame,
            direction=FrameDirection.DOWNSTREAM,
            timestamp=0,
        )
    )


def ttfb(processor: str, value: float) -> MetricsFrame:
    return MetricsFrame(data=[TTFBMetricsData(processor=processor, value=value)])


async def test_turn_is_measured_from_real_silence_and_sums_both_llm_calls():
    records, clock = [], Clock()
    obs = LatencyObserver(records.append, clock=clock)
    await push(obs, VADUserStartedSpeakingFrame())
    await push(obs, VADUserStoppedSpeakingFrame(stop_secs=0.2, timestamp=100.2))
    await push(obs, ttfb("WhisperSTTService#0", 0.5))
    clock.now = 100.8
    await push(obs, UserStoppedSpeakingFrame())
    await push(obs, ttfb("OpenAILLMService#0", 0.4))
    await push(obs, ttfb("OpenAILLMService#0", 0.6))
    await push(obs, ttfb("OpenRouterTTSService#0", 0.3))
    clock.now = 102.5
    await push(obs, BotStartedSpeakingFrame())
    await push(obs, BotStartedSpeakingFrame())  # câu thứ hai của cùng lượt không đếm lại
    assert records == [
        {
            "total_secs": 2.5,
            "after_turn_secs": 1.7,
            "stt_ttfb": 0.5,
            "llm_ttfb": 1.0,
            "tts_ttfb": 0.3,
        }
    ]


async def test_greeting_and_abandoned_turns_are_not_counted():
    records = []
    obs = LatencyObserver(records.append, clock=Clock())
    await push(obs, BotStartedSpeakingFrame())  # câu chào
    await push(obs, VADUserStoppedSpeakingFrame(stop_secs=0.2, timestamp=100.0))
    await push(obs, UserStoppedSpeakingFrame())
    await push(obs, VADUserStartedSpeakingFrame())  # người dùng nói tiếp
    await push(obs, BotStartedSpeakingFrame())
    assert records == []


def test_summary_uses_nearest_rank_p90():
    assert percentile([float(i) for i in range(1, 11)], 90) == 9.0
    summary = summarize([{"total_secs": 1.0}, {"total_secs": 3.0, "llm_ttfb": 1.0}])
    assert summary["total_secs"] == {"n": 2, "mean": 2.0, "p90": 3.0}
    assert summary["llm_ttfb"]["n"] == 1
    assert "tts_ttfb" not in summary


@pytest.mark.parametrize(("role", "code"), [("latency", 0), ("user", 1)])
def test_latency_command(tmp_path, capsys, role, code):
    row = {"role": role, "text": "x", "total_secs": 1.5}
    (tmp_path / "transcript-a.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert main(["latency", str(tmp_path / "transcript-*.jsonl")]) == code
    assert ("1.50s" in capsys.readouterr().out) is (code == 0)
