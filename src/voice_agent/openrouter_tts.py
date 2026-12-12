"""OpenRouter's OpenAI-compatible speech endpoint with provider-specific voices."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from dataclasses import dataclass

from loguru import logger
from openai import AsyncOpenAI
from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService
from pipecat.utils.tracing.service_decorators import traced_tts
from pipecat.utils.types import assert_given


@dataclass
class OpenRouterTTSSettings(TTSSettings):
    """Pipecat's base ``TTSSettings`` has no ``speed`` field, so it is declared here."""

    speed: float | None = None


class OpenRouterTTSService(TTSService):
    """HTTP TTS adapter that accepts OpenRouter voice IDs such as ``vi-VN-Harper``."""

    Settings = OpenRouterTTSSettings
    _settings: OpenRouterTTSSettings

    def __init__(self, *, api_key: str, base_url: str, settings: OpenRouterTTSSettings, **kwargs):
        super().__init__(
            sample_rate=24000,
            push_start_frame=True,
            push_stop_frames=True,
            settings=settings,
            **kwargs,
        )
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    def can_generate_metrics(self) -> bool:
        """Without this Pipecat reports no TTFB for the TTS step."""
        return True

    @traced_tts
    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        model = assert_given(self._settings.model)
        voice = assert_given(self._settings.voice)
        if not model or not voice:
            yield ErrorFrame(error="OpenRouter TTS model and voice must be configured")
            return

        try:
            params = {
                "model": model,
                "input": text,
                "voice": voice,
                "response_format": "pcm",
            }
            if self._settings.speed and self._settings.speed != 1.0:
                params["speed"] = self._settings.speed
            async with self._client.audio.speech.with_streaming_response.create(
                **params
            ) as response:
                if response.status_code != 200:
                    logger.error("OpenRouter TTS returned HTTP {}", response.status_code)
                    yield ErrorFrame(error=f"OpenRouter TTS returned HTTP {response.status_code}")
                    return

                await self.start_tts_usage_metrics(text)
                async for chunk in response.iter_bytes(self.chunk_size):
                    if chunk:
                        await self.stop_ttfb_metrics()
                        yield TTSAudioRawFrame(
                            chunk, self.sample_rate, 1, context_id=context_id
                        )
        except Exception as exc:
            logger.exception("OpenRouter TTS request failed")
            yield ErrorFrame(error=f"OpenRouter TTS failed ({type(exc).__name__})")
