from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    livekit_url: str
    livekit_api_key: str
    livekit_api_secret: str
    bot_identity: str
    bot_name: str

    stt_provider: str
    deepgram_api_key: str | None
    deepgram_model: str

    llm_provider: str
    groq_api_key: str | None
    groq_model: str
    groq_model_assistant_a: str
    groq_model_chancellor: str
    groq_model_assistant_b: str
    ollama_base_url: str
    ollama_model: str
    ollama_model_assistant_a: str
    ollama_model_chancellor: str
    ollama_model_assistant_b: str

    tts_provider: str
    cartesia_api_key: str | None
    playht_api_key: str | None
    playht_user_id: str | None
    voice_assistant_a: str | None
    voice_chancellor: str | None
    voice_assistant_b: str | None

    stt_interrupt_grace_period: float
    tts_chunk_ms: int
    latency_target_ms: int
    cpu_target_percent: int
    cpu_sample_seconds: float



def _req(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value



def load_settings() -> Settings:
    load_dotenv(override=False)

    return Settings(
        livekit_url=_req("LIVEKIT_URL"),
        livekit_api_key=_req("LIVEKIT_API_KEY"),
        livekit_api_secret=_req("LIVEKIT_API_SECRET"),
        bot_identity=os.getenv("BOT_IDENTITY", "voice-orchestrator"),
        bot_name=os.getenv("BOT_NAME", "Voice Orchestrator"),
        stt_provider=os.getenv("STT_PROVIDER", "deepgram").strip().lower(),
        deepgram_api_key=os.getenv("DEEPGRAM_API_KEY"),
        deepgram_model=os.getenv("DEEPGRAM_MODEL", "nova-2"),
        llm_provider=os.getenv("LLM_PROVIDER", "groq").strip().lower(),
        groq_api_key=os.getenv("GROQ_API_KEY"),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
        groq_model_assistant_a=os.getenv("GROQ_MODEL_ASSISTANT_A", os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")),
        groq_model_chancellor=os.getenv("GROQ_MODEL_CHANCELLOR", os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")),
        groq_model_assistant_b=os.getenv("GROQ_MODEL_ASSISTANT_B", os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.1:8b-instruct-q4_K_M"),
        ollama_model_assistant_a=os.getenv("OLLAMA_MODEL_ASSISTANT_A", os.getenv("OLLAMA_MODEL", "llama3.1:8b-instruct-q4_K_M")),
        ollama_model_chancellor=os.getenv("OLLAMA_MODEL_CHANCELLOR", os.getenv("OLLAMA_MODEL", "llama3.1:8b-instruct-q4_K_M")),
        ollama_model_assistant_b=os.getenv("OLLAMA_MODEL_ASSISTANT_B", os.getenv("OLLAMA_MODEL", "llama3.1:8b-instruct-q4_K_M")),
        tts_provider=os.getenv("TTS_PROVIDER", "cartesia").strip().lower(),
        cartesia_api_key=os.getenv("CARTESIA_API_KEY"),
        playht_api_key=os.getenv("PLAYHT_API_KEY"),
        playht_user_id=os.getenv("PLAYHT_USER_ID"),
        voice_assistant_a=os.getenv("VOICE_ASSISTANT_A"),
        voice_chancellor=os.getenv("VOICE_CHANCELLOR"),
        voice_assistant_b=os.getenv("VOICE_ASSISTANT_B"),
        stt_interrupt_grace_period=float(os.getenv("STT_INTERRUPT_GRACE_PERIOD", "0.20")),
        tts_chunk_ms=int(os.getenv("TTS_CHUNK_MS", "20")),
        latency_target_ms=int(os.getenv("LATENCY_TARGET_MS", "800")),
        cpu_target_percent=int(os.getenv("CPU_TARGET_PERCENT", "60")),
        cpu_sample_seconds=float(os.getenv("CPU_SAMPLE_SECONDS", "1.0")),
    )
