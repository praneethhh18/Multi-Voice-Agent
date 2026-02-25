from __future__ import annotations

import importlib
import logging
import os
import uuid
from dataclasses import dataclass
from typing import Set

from livekit import api as lkapi
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.service_switcher import ServiceSwitcher, ServiceSwitcherStrategyManual
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.frames.frames import Frame, TTSSpeakFrame, UserAudioRawFrame
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.processors.frameworks.rtvi import RTVIConfig, RTVIObserver
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.transports.livekit.transport import LiveKitParams, LiveKitTransport

from .commands import PersonaCommandRouter
from .config import Settings
from .metrics import LatencyProbe
from .persona import PERSONAS, PersonaManager

logger = logging.getLogger(__name__)


@dataclass
class AgentRuntime:
    key: str
    chain: FrameProcessor


class ParticipantAudioGate(FrameProcessor):
    """Drops audio from ignored participants (including stale/self bot tracks)."""

    def __init__(self, allowed_ids: Set[str], ignored_ids: Set[str]) -> None:
        super().__init__()
        self._allowed_ids = allowed_ids
        self._ignored_ids = ignored_ids

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)

        if isinstance(frame, UserAudioRawFrame):
            user_id = (frame.user_id or "").strip()
            if user_id in self._ignored_ids:
                return
            # Default deny until participant classification is known.
            if user_id not in self._allowed_ids:
                return

        await self.push_frame(frame, direction)


class VoiceSystemFactory:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        os.environ["STT_INTERRUPT_GRACE_PERIOD"] = str(settings.stt_interrupt_grace_period)

    def create_transport(self, room_name: str) -> LiveKitTransport:
        token = self._create_room_token(room_name=room_name)
        chunk_frames_10ms = max(1, int(self._settings.tts_chunk_ms / 10))

        params = LiveKitParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            camera_out_enabled=False,
            vad_enabled=False,  # Disabled VAD - send all audio to STT
            transcription_enabled=False,
            audio_in_passthrough=True,
            audio_out_10ms_chunks=chunk_frames_10ms,
        )

        return LiveKitTransport(
            url=self._settings.livekit_url,
            token=token,
            room_name=room_name,
            params=params,
        )

    def create_pipeline(self, room_name: str) -> tuple[PipelineTask, PersonaManager, LatencyProbe]:
        persona_manager = PersonaManager(default_persona="assistant_a")

        transport = self.create_transport(room_name=room_name)
        stt = self._create_stt()
        runtimes = self._create_agent_runtimes()
        allowed_participants: Set[str] = set()
        ignored_participants: Set[str] = set()
        greeted_participants: Set[str] = set()

        agent_switcher = ServiceSwitcher(
            services=[runtimes["assistant_a"].chain, runtimes["chancellor"].chain, runtimes["assistant_b"].chain],
            strategy_type=ServiceSwitcherStrategyManual,
        )

        message_command_router = PersonaCommandRouter(
            persona_manager,
            agent_services={k: v.chain for k, v in runtimes.items()},
            consume_commands=True,
        )
        speech_command_router = PersonaCommandRouter(
            persona_manager,
            agent_services={k: v.chain for k, v in runtimes.items()},
            consume_commands=True,
        )
        latency_probe = LatencyProbe(target_ms=self._settings.latency_target_ms)
        audio_gate = ParticipantAudioGate(allowed_ids=allowed_participants, ignored_ids=ignored_participants)

        pipeline = Pipeline(
            [
                transport.input(),
                audio_gate,
                latency_probe,
                message_command_router,
                stt,
                speech_command_router,
                agent_switcher,
                transport.output(),
            ]
        )

        task = PipelineTask(
            pipeline,
            params=PipelineParams(
                allow_interruptions=True,
                enable_metrics=True,
                enable_usage_metrics=True,
            ),
            observers=[RTVIObserver(config=RTVIConfig(config=[]))],
        )

        async def _classify_participant(participant_id: str) -> bool:
            info = await transport.get_participant_metadata(participant_id)
            identity = self._resolve_participant_identity(transport, participant_id).lower()
            name = str(info.get("name") or "").strip().lower()
            metadata = str(info.get("metadata") or "").strip().lower()
            bot_tokens = {
                self._settings.bot_identity.strip().lower(),
                self._settings.bot_name.strip().lower(),
                "voice-orchestrator",
                "agent-",
                "voice-orchestrator-",
            }
            is_bot = any(
                token and (token in name or token in metadata or token in identity)
                for token in bot_tokens
            )
            if is_bot:
                ignored_participants.add(participant_id)
            else:
                allowed_participants.add(participant_id)
            logger.info(
                "Participant %s classified as %s (identity=%s name=%s)",
                participant_id,
                "bot" if is_bot else "human",
                identity,
                info.get("name", ""),
            )
            return is_bot

        @transport.event_handler("on_participant_connected")
        async def _on_participant_connected(participant_id: str) -> None:
            await _classify_participant(participant_id)

        @transport.event_handler("on_participant_disconnected")
        async def _on_participant_disconnected(participant_id: str) -> None:
            allowed_participants.discard(participant_id)
            ignored_participants.discard(participant_id)
            greeted_participants.discard(participant_id)

        @transport.event_handler("on_first_participant_joined")
        async def _on_first_participant_joined(*args) -> None:
            # Pipecat LiveKit callback signatures can vary by version.
            participant_id = args[-1] if args else "unknown"
            logger.info("First participant joined: %s", participant_id)
            is_bot = await _classify_participant(participant_id)
            if is_bot or participant_id in greeted_participants:
                return
            greeted_participants.add(participant_id)
            logger.info("Human participant joined and marked active: %s", participant_id)
            # Send one short greeting so Agents Playground immediately receives an audio track.
            await task.queue_frame(
                TTSSpeakFrame(
                    "Voice system ready. Say switch to chancellor, switch to assistant, or switch to female assistant."
                )
            )

        return task, persona_manager, latency_probe

    @staticmethod
    async def run_task(task: PipelineTask) -> None:
        # LiveKit job runners execute in worker threads on Windows; disabling
        # signal handlers avoids "signal only works in main thread" failures.
        runner = PipelineRunner(handle_sigint=False, handle_sigterm=False)
        await runner.run(task)

    def _create_room_token(self, room_name: str) -> str:
        identity = f"{self._settings.bot_identity}-{uuid.uuid4().hex[:8]}"
        token = (
            lkapi.AccessToken(api_key=self._settings.livekit_api_key, api_secret=self._settings.livekit_api_secret)
            .with_identity(identity)
            .with_name(self._settings.bot_name)
            .with_grants(
                lkapi.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_subscribe=True,
                    can_publish=True,
                    can_publish_data=True,
                )
            )
        )
        return token.to_jwt()

    def _create_stt(self):
        provider = self._settings.stt_provider
        if provider == "deepgram":
            if not self._settings.deepgram_api_key:
                raise ValueError("DEEPGRAM_API_KEY is required when STT_PROVIDER=deepgram")
            cls = _load("pipecat.services.deepgram.stt", "DeepgramSTTService")
            return cls(api_key=self._settings.deepgram_api_key, model=self._settings.deepgram_model)

        if provider == "faster_whisper":
            cls = _load("pipecat.services.faster_whisper.stt", "FasterWhisperSTTService")
            return cls(model="small", device="cpu", compute_type="int8")

        raise ValueError(f"Unsupported STT_PROVIDER: {provider}")

    def _create_llm(self):
        return self._create_llm_for_key("assistant_a")

    def _create_llm_for_key(self, persona_key: str):
        provider = self._settings.llm_provider
        if provider == "groq":
            if not self._settings.groq_api_key:
                raise ValueError("GROQ_API_KEY is required when LLM_PROVIDER=groq")
            cls = _load("pipecat.services.groq.llm", "GroqLLMService")
            model_map = {
                "assistant_a": self._settings.groq_model_assistant_a,
                "chancellor": self._settings.groq_model_chancellor,
                "assistant_b": self._settings.groq_model_assistant_b,
            }
            model_name = model_map.get(persona_key, self._settings.groq_model)
            logger.info("Configuring LLM for %s: provider=groq model=%s", persona_key, model_name)
            return cls(api_key=self._settings.groq_api_key, model=model_name)

        if provider == "ollama":
            cls = _load("pipecat.services.ollama.llm", "OllamaLLMService")
            model_map = {
                "assistant_a": self._settings.ollama_model_assistant_a,
                "chancellor": self._settings.ollama_model_chancellor,
                "assistant_b": self._settings.ollama_model_assistant_b,
            }
            model_name = model_map.get(persona_key, self._settings.ollama_model)
            logger.info("Configuring LLM for %s: provider=ollama model=%s", persona_key, model_name)
            return cls(base_url=self._settings.ollama_base_url, model=model_name)

        raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")

    def _create_tts(self, voice_id: str):
        provider = self._settings.tts_provider
        if provider == "cartesia":
            if not self._settings.cartesia_api_key:
                raise ValueError("CARTESIA_API_KEY is required when TTS_PROVIDER=cartesia")
            cls = _load("pipecat.services.cartesia.tts", "CartesiaTTSService")
            return cls(api_key=self._settings.cartesia_api_key, voice_id=voice_id)

        if provider == "playht":
            if not self._settings.playht_api_key or not self._settings.playht_user_id:
                raise ValueError(
                    "PLAYHT_API_KEY and PLAYHT_USER_ID are required when TTS_PROVIDER=playht"
                )
            cls = _load("pipecat.services.playht.tts", "PlayHTTTSService")
            return cls(
                api_key=self._settings.playht_api_key,
                user_id=self._settings.playht_user_id,
                voice=voice_id,
            )

        raise ValueError(f"Unsupported TTS_PROVIDER: {provider}")

    def _create_agent_runtimes(self) -> dict[str, AgentRuntime]:
        runtimes: dict[str, AgentRuntime] = {}
        voice_map = {
            "assistant_a": self._settings.voice_assistant_a or PERSONAS["assistant_a"].voice_id,
            "chancellor": self._settings.voice_chancellor or PERSONAS["chancellor"].voice_id,
            "assistant_b": self._settings.voice_assistant_b or PERSONAS["assistant_b"].voice_id,
        }
        for key, persona in PERSONAS.items():
            llm = self._create_llm_for_key(key)
            selected_voice = voice_map[key]
            tts = self._create_tts(voice_id=selected_voice)
            logger.info("Configuring persona runtime: %s voice_id=%s", persona.display_name, selected_voice)
            context = OpenAILLMContext(
                [
                    {
                        "role": "system",
                        "content": persona.system_prompt,
                    }
                ]
            )
            context_aggregator = llm.create_context_aggregator(context)
            # Each persona has isolated context and model instance.
            chain = Pipeline(
                [
                    context_aggregator.user(),
                    llm,
                    tts,
                    context_aggregator.assistant(),
                ]
            )
            runtimes[key] = AgentRuntime(
                key=key,
                chain=chain,
            )
        return runtimes

    @staticmethod
    def _resolve_participant_identity(transport: LiveKitTransport, participant_id: str) -> str:
        # Accessing identity via remote_participants gives stronger bot detection than name/metadata only.
        try:
            participant = transport._client.room.remote_participants.get(participant_id)
            if participant and participant.identity:
                return str(participant.identity)
        except Exception:
            pass
        return ""



def _load(module_path: str, attr: str):
    module = importlib.import_module(module_path)
    try:
        return getattr(module, attr)
    except AttributeError as exc:
        raise ImportError(f"{attr} not found in {module_path}") from exc
