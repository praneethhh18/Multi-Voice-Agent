from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from pipecat.frames.frames import (
    Frame,
    InterruptionTaskFrame,
    ManuallySwitchServiceFrame,
    TTSSpeakFrame,
    TranscriptionFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from .persona import PersonaManager

logger = logging.getLogger(__name__)


class PersonaCommandRouter(FrameProcessor):
    """Consumes data-channel commands and updates active persona in-flight.

    Expected commands over LiveKit data channel:
    - {"type":"persona", "value":"switch_to_chancellor"}
    - "switch_to_female_assistant"
    """

    def __init__(
        self,
        persona_manager: PersonaManager,
        agent_services: dict[str, FrameProcessor],
        consume_commands: bool = True,
    ) -> None:
        super().__init__()
        self._persona_manager = persona_manager
        self._agent_services = agent_services
        self._consume_commands = consume_commands

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        # Handle Start/Cancel lifecycle frames in the base processor.
        await super().process_frame(frame, direction)

        chat_text = _extract_transport_text(frame)
        command = _extract_command(frame, chat_text=chat_text)
        if command:
            logger.info("Persona command detected: %s", command)
            try:
                persona = self._persona_manager.switch(command)
                logger.info("Switched persona to %s (voice_id: %s)", persona.display_name, persona.voice_id)
                agent_service = self._agent_services.get(persona.key)
                if agent_service is None:
                    raise RuntimeError(f"No service mapping found for persona: {persona.key}")

                # Stop current speech first so the new voice starts immediately.
                await self.push_frame(InterruptionTaskFrame(), FrameDirection.UPSTREAM)
                await self.push_frame(
                    ManuallySwitchServiceFrame(service=agent_service),
                    FrameDirection.DOWNSTREAM,
                )
                # Deterministic spoken confirmation in the newly-active TTS voice.
                ack_text = _switch_ack(persona.key)
                await self.push_frame(
                    TTSSpeakFrame(ack_text),
                    FrameDirection.DOWNSTREAM,
                )
                if self._consume_commands:
                    return
            except ValueError as e:
                logger.warning("Failed to switch persona - command '%s': %s", command, str(e))
            except Exception as e:
                logger.error("Unexpected error during persona switch: %s", str(e))

        # Support LiveKit Playground chat text as direct user text input.
        if chat_text and self._consume_commands:
            logger.info("Chat input: %s", chat_text)
            await self.push_frame(
                TranscriptionFrame(
                    text=chat_text,
                    user_id="chat-user",
                    timestamp=str(int(time.time())),
                    finalized=True,
                ),
                FrameDirection.DOWNSTREAM,
            )
            return

        await self.push_frame(frame, direction)



def _extract_command(frame: Any, chat_text: str | None = None) -> str | None:
    if isinstance(frame, TranscriptionFrame) and frame.finalized and frame.text:
        return _command_from_text(frame.text)

    if chat_text:
        return _command_from_text(chat_text)

    return None


def _extract_transport_text(frame: Any) -> str | None:
    # LiveKit input transport uses OutputTransportMessage* frames internally.
    frame_name = frame.__class__.__name__
    if "TransportMessage" not in frame_name:
        return None

    raw = getattr(frame, "message", None)
    if raw is None:
        return None
    return _coerce_transport_text(raw)


def _command_from_text(text: str) -> str | None:
    normalized = re.sub(r"[^a-z0-9 ]+", " ", text.lower()).strip()
    if not normalized:
        return None

    compact = re.sub(r"\s+", " ", normalized)
    tokens = set(compact.split(" "))

    explicit = {
        "switch_to_assistant": "switch_to_assistant",
        "switch_to_chancellor": "switch_to_chancellor",
        "switch_to_female_assistant": "switch_to_female_assistant",
    }
    if compact in explicit:
        return explicit[compact]

    if "chancellor" in tokens:
        return "switch_to_chancellor"
    if any(t.startswith("chancel") for t in tokens):
        return "switch_to_chancellor"
    if ("male" in tokens or "man" in tokens) and (
        "chancellor" in tokens or any(t.startswith("chancel") for t in tokens) or "voice" in tokens
    ):
        return "switch_to_chancellor"

    if "female" in tokens and "assistant" in tokens:
        return "switch_to_female_assistant"
    if "assistant" in tokens and "b" in tokens:
        return "switch_to_female_assistant"
    if ("assistant" in tokens or "voice" in tokens) and ("female" in tokens and "b" in tokens):
        return "switch_to_female_assistant"

    # Avoid accidental trigger on generic "assistant" mentions unless switch intent exists.
    if "assistant" in tokens and ("switch" in tokens or "change" in tokens or "become" in tokens or "back" in tokens):
        return "switch_to_assistant"

    return None


def _switch_ack(persona_key: str) -> str:
    if persona_key == "chancellor":
        return "Switched. Male Chancellor active."
    if persona_key == "assistant_b":
        return "Switched. Female Assistant B active."
    return "Switched. Assistant active."


def _coerce_transport_text(payload: Any) -> str | None:
    if payload is None:
        return None

    if isinstance(payload, bytes):
        payload = payload.decode("utf-8", errors="ignore")

    if isinstance(payload, str):
        raw = payload.strip()
        if not raw:
            return None
        if raw.startswith("{") or raw.startswith("["):
            try:
                decoded = json.loads(raw)
            except json.JSONDecodeError:
                return raw
            return _coerce_transport_text(decoded)
        return raw

    if isinstance(payload, dict):
        if payload.get("type") == "persona":
            value = payload.get("value")
            return str(value).strip() if value else None
        for key in ("message", "text", "value", "content", "body"):
            val = payload.get(key)
            text = _coerce_transport_text(val)
            if text:
                return text
        for val in payload.values():
            text = _coerce_transport_text(val)
            if text:
                return text
        return None

    if isinstance(payload, list):
        for item in payload:
            text = _coerce_transport_text(item)
            if text:
                return text
        return None

    return str(payload).strip() or None
