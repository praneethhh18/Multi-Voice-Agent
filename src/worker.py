from __future__ import annotations

import asyncio
import contextlib
import logging
import os

from livekit.agents import JobContext, WorkerOptions, cli
from dotenv import load_dotenv

from .voice_system.config import load_settings
from .voice_system.metrics import cpu_watchdog
from .voice_system.pipeline import VoiceSystemFactory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
load_dotenv(override=False)


async def entrypoint(ctx: JobContext) -> None:
    settings = load_settings()
    factory = VoiceSystemFactory(settings)

    room_name = None
    if hasattr(ctx, "room") and getattr(ctx, "room"):
        room_name = getattr(ctx.room, "name", None)
    if room_name is None and hasattr(ctx, "job") and getattr(ctx, "job"):
        room = getattr(ctx.job, "room", None)
        room_name = getattr(room, "name", None) if room else None
    if not room_name:
        room_name = os.getenv("LIVEKIT_ROOM")

    if not room_name:
        raise RuntimeError("Unable to resolve room name from JobContext")

    task, persona_manager, latency_probe = factory.create_pipeline(room_name=room_name)
    logger.info("Voice worker started with default persona: %s", persona_manager.active.display_name)

    cpu_task = asyncio.create_task(
        cpu_watchdog(settings.cpu_target_percent, settings.cpu_sample_seconds)
    )

    try:
        await factory.run_task(task)
    finally:
        cpu_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cpu_task
        logger.info(
            "Latency summary: samples=%d avg=%.1fms max=%.1fms",
            latency_probe.stats.samples,
            latency_probe.stats.avg_ms,
            latency_probe.stats.max_ms,
        )


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name=os.getenv("AGENT_NAME", os.getenv("BOT_IDENTITY", "voice-orchestrator")),
        )
    )
