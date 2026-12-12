from __future__ import annotations

import json

import httpx
import pytest
from openai import AsyncOpenAI
from pipecat.frames.frames import TTSAudioRawFrame
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.stt import OpenAISTTService

from voice_agent.cli import ping_provider
from voice_agent.config import load_config
from voice_agent.openrouter_tts import OpenRouterTTSService
from voice_agent.services import build_llm, build_stt, build_tts

from .conftest import ROOT


def test_openrouter_profile_builds_all_services_without_network(base_env):
    cfg = load_config(
        {
            **base_env,
            "KNOWLEDGE_PATH": str(ROOT / "knowledge" / "faq.md"),
            "OPENAI_API_KEY": "",
            "OPENROUTER_API_KEY": "sk-or-v1-test-not-a-real-key",
            "LLM_BASE_URL": "https://openrouter.ai/api/v1",
            "LLM_MODEL": "openai/gpt-4.1-mini",
            "STT_PROVIDER": "openrouter",
            "TTS_PROVIDER": "openrouter",
        }
    )
    cfg.validate()

    assert isinstance(build_stt(cfg), OpenAISTTService)
    assert isinstance(build_llm(cfg, "Use the knowledge tool."), OpenAILLMService)
    assert isinstance(build_tts(cfg), OpenRouterTTSService)


def openrouter_env(base_env, **extra):
    return {
        **base_env,
        "LLM_BASE_URL": "https://openrouter.ai/api/v1",
        "LLM_MODEL": "openai/gpt-4.1-mini",
        "TTS_PROVIDER": "openrouter",
        **extra,
    }


@pytest.mark.parametrize(("speed", "sent"), [("1.0", None), ("1.2", 1.2)])
async def test_openrouter_tts_streams_audio_and_passes_speed(base_env, speed, sent):
    """Hồi quy: TTSSettings gốc không có ``speed`` nên run_tts từng lỗi ở mọi câu."""
    tts = build_tts(load_config(openrouter_env(base_env, TTS_SPEED=speed)))
    tts._sample_rate = 24000
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return httpx.Response(200, content=b"\x00\x01" * 480)

    tts._client = AsyncOpenAI(
        api_key="test",
        base_url="https://openrouter.test/api/v1",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
    )
    frames = [frame async for frame in tts.run_tts("xin chào", "ctx")]
    assert frames and all(isinstance(f, TTSAudioRawFrame) for f in frames)
    assert requests[0].get("speed") == sent
    assert tts.can_generate_metrics()


@pytest.mark.parametrize(
    ("key_status", "credits", "model", "ok"),
    [
        (401, 5, "openai/gpt-4.1-mini", False),
        (200, 5, "openai/gpt-4.1-mini", True),
        (200, 0, "openai/gpt-4.1-mini", False),
        (200, 0, "nvidia/nemotron-3.5-lightning:free", True),
    ],
)
def test_check_detects_bad_key_and_empty_balance(
    base_env, monkeypatch, key_status, credits, model, ok
):
    """Hồi quy: /models công khai nên key sai hoặc hết credit từng được báo là hợp lệ."""

    def fake_get(url, **_):
        if url.endswith("/key"):
            return httpx.Response(key_status, json={"data": {}})
        return httpx.Response(200, json={"data": {"total_credits": credits, "total_usage": 0.2}})

    monkeypatch.setattr(httpx, "get", fake_get)
    cfg = load_config(openrouter_env(base_env, LLM_MODEL=model))
    assert ping_provider(cfg, "openai")[0] is ok
    assert ping_provider(cfg, "openrouter")[0] is ok


def test_stt_prompt_reaches_openai_compatible_service(base_env):
    cfg = load_config({**base_env, "STT_PROMPT": "WebRTC, VAD"})
    assert build_stt(cfg)._settings.prompt == "WebRTC, VAD"
