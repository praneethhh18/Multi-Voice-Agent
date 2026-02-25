from __future__ import annotations

from dataclasses import dataclass
from threading import RLock


@dataclass(frozen=True)
class Persona:
    key: str
    display_name: str
    system_prompt: str
    voice_id: str


# WARNING: The voice_id values below are PLACEHOLDERS.
# Replace them with valid voice IDs from your TTS provider:
# - Cartesia: Use voice IDs from https://docs.cartesia.ai/api-reference/voices
# - PlayHT: Use voice IDs from your PlayHT account
PERSONAS: dict[str, Persona] = {
    "assistant_a": Persona(
        key="assistant_a",
        display_name="Assistant (Female A)",
        system_prompt=(
            "You are a friendly, helpful assistant. Keep responses concise, natural, and actionable. "
            "Prioritize low-latency turn taking and clarity over long explanations."
        ),
        voice_id="79a125e8-cd45-4c13-8a67-188112f4dd22",  # Cartesia: British Lady
    ),
    "chancellor": Persona(
        key="chancellor",
        display_name="Male Chancellor",
        system_prompt=(
            "You are the Male Chancellor: formal, authoritative, calm, and precise. "
            "Give structured answers and speak with executive confidence."
        ),
        voice_id="5619d38c-cf51-4d8e-9575-48f61a280413",  # Cartesia: Classy British Man
    ),
    "assistant_b": Persona(
        key="assistant_b",
        display_name="Female Assistant (B)",
        system_prompt=(
            "You are a precise, technical, professional female assistant. "
            "Use clear engineering language and include concrete implementation details."
        ),
        voice_id="f786b574-daa5-4673-aa0c-cbe3e8534c02",  # Cartesia: Katie - Friendly Fixer (female)

    ),
}


ALIASES: dict[str, str] = {
    "assistant": "assistant_a",
    "female_a": "assistant_a",
    "assistant_a": "assistant_a",
    "switch_to_assistant": "assistant_a",
    "male": "chancellor",
    "chancellor": "chancellor",
    "switch_to_chancellor": "chancellor",
    "female_b": "assistant_b",
    "assistant_b": "assistant_b",
    "switch_to_female_assistant": "assistant_b",
}


class PersonaManager:
    def __init__(self, default_persona: str = "assistant_a") -> None:
        if default_persona not in PERSONAS:
            raise ValueError(f"Unknown default persona: {default_persona}")
        self._lock = RLock()
        self._active_key = default_persona

    @property
    def active(self) -> Persona:
        with self._lock:
            return PERSONAS[self._active_key]

    def switch(self, requested: str) -> Persona:
        key = ALIASES.get(requested.strip().lower(), requested.strip().lower())
        if key not in PERSONAS:
            raise ValueError(f"Unknown persona switch request: {requested}")
        with self._lock:
            self._active_key = key
            return PERSONAS[key]
