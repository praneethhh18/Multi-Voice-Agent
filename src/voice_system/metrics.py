from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

import psutil
from pipecat.frames.frames import Frame, LLMTextFrame, TTSStartedFrame, TranscriptionFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

logger = logging.getLogger(__name__)


@dataclass
class LatencyStats:
    samples: int = 0
    max_ms: float = 0.0
    avg_ms: float = 0.0


class LatencyProbe(FrameProcessor):
    def __init__(self, target_ms: int) -> None:
        super().__init__()
        self._target_ms = target_ms
        self._last_user_transcript_time: float | None = None
        self.stats = LatencyStats()

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        # Handle Start/Cancel lifecycle frames in the base processor.
        await super().process_frame(frame, direction)

        if isinstance(frame, TranscriptionFrame):
            if frame.finalized and frame.text.strip():
                logger.info("User(final): %s", frame.text.strip())
            self._last_user_transcript_time = time.perf_counter()

        if isinstance(frame, LLMTextFrame) and frame.text.strip():
            logger.info("Assistant(text): %s", frame.text.strip())

        if isinstance(frame, TTSStartedFrame) and self._last_user_transcript_time is not None:
            delta_ms = (time.perf_counter() - self._last_user_transcript_time) * 1000
            self._last_user_transcript_time = None
            self.stats.samples += 1
            self.stats.max_ms = max(self.stats.max_ms, delta_ms)
            self.stats.avg_ms = (
                (self.stats.avg_ms * (self.stats.samples - 1) + delta_ms) / self.stats.samples
            )

            if delta_ms > self._target_ms:
                logger.warning("Latency target breached: %.1fms > %dms", delta_ms, self._target_ms)
            else:
                logger.info("Latency OK: %.1fms <= %dms", delta_ms, self._target_ms)

        await self.push_frame(frame, direction)


async def cpu_watchdog(target_percent: int, sample_seconds: float) -> None:
    while True:
        value = psutil.cpu_percent(interval=None)
        if value > target_percent:
            logger.warning("CPU target breached: %.1f%% > %d%%", value, target_percent)
        else:
            logger.info("CPU load: %.1f%%", value)
        await asyncio.sleep(sample_seconds)
