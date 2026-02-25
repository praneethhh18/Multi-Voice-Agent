# LiveKit + Pipecat Multi-Agent Voice System

Low-latency real-time voice orchestration with dynamic persona switching:
- Assistant (Female A)
- Male Chancellor
- Female Assistant (B)

## What this implements
- LiveKit worker lifecycle via `livekit-agents`
- Pipecat speech pipeline (`VAD -> STT -> LLM -> TTS`)
- Runtime multi-agent switching over LiveKit data channel
- Three independent agent chains (separate context + LLM service + TTS service per agent)
- Barge-in support (`allow_interruptions` + `STT_INTERRUPT_GRACE_PERIOD`)
- Audio chunk tuning (`TTS_CHUNK_MS`, default `20`)
- Latency probe (`user transcript -> TTS start`, target `<800ms`)
- CPU watchdog (`<60%` target)

## Project layout
- `src/worker.py`: LiveKit worker entrypoint
- `src/voice_system/pipeline.py`: provider wiring and Pipecat pipeline assembly
- `src/voice_system/persona.py`: persona definitions + manager
- `src/voice_system/commands.py`: data-channel command parser + switch router
- `src/voice_system/metrics.py`: latency and CPU monitoring

## Setup
1. Create env and install dependencies:
```powershell
./scripts/setup.ps1
```
This uses Python `3.11` explicitly.
2. Copy env template and configure keys:
```powershell
Copy-Item .env.example .env
```
3. Run worker:
```powershell
.\.venv\Scripts\Activate.ps1
python -m src.worker dev
```

4. In another terminal, dispatch a single test job:
```powershell
.\.venv\Scripts\Activate.ps1
python scripts/dispatch_test_job.py --room voice-test-room --agent-name voice-orchestrator
```
This command now resets the room by default to avoid stale participants and overlapping tracks.

5. In another terminal, create a participant token:
```powershell
.\.venv\Scripts\Activate.ps1
python scripts/create_participant_token.py --room voice-test-room --identity praneeth --name Praneeth
```
Open:
`https://meet.livekit.io/custom?liveKitUrl=<LIVEKIT_URL>&token=<TOKEN>`

For production worker mode:
```powershell
python -m src.worker start
```

## Persona switching protocol
Send a LiveKit data message to the bot participant with one of:
- `switch_to_chancellor`
- `switch_to_assistant`
- `switch_to_female_assistant`

JSON format is also supported:
```json
{"type":"persona", "value":"switch_to_chancellor"}
```

Each switch changes the active agent chain (not just prompt text), so the selected
agent uses its own conversation context, LLM instance, and TTS voice.

You can send persona commands from terminal:
```powershell
python scripts/send_persona_command.py --room voice-test-room --command switch_to_chancellor
python scripts/send_persona_command.py --room voice-test-room --command switch_to_assistant
python scripts/send_persona_command.py --room voice-test-room --command switch_to_female_assistant
```

You can also speak exact phrases:
- `switch to chancellor`
- `switch to assistant`
- `switch to female assistant`

Optional per-agent model overrides in `.env`:
- `GROQ_MODEL_ASSISTANT_A`
- `GROQ_MODEL_CHANCELLOR`
- `GROQ_MODEL_ASSISTANT_B`
- `OLLAMA_MODEL_ASSISTANT_A`
- `OLLAMA_MODEL_CHANCELLOR`
- `OLLAMA_MODEL_ASSISTANT_B`

Optional per-agent voice overrides in `.env`:
- `VOICE_ASSISTANT_A`
- `VOICE_CHANCELLOR`
- `VOICE_ASSISTANT_B`

## CPU-first recommendations
- Use `LLM_PROVIDER=groq` for minimal TTFT, or `ollama` with 4-bit GGUF locally.
- Use `STT_PROVIDER=faster_whisper` for full local STT testing on CPU.
- Keep `TTS_CHUNK_MS=20` for faster first-byte playback.

## Test protocol
1. Latency benchmark: validate `<800ms` from user end-of-speech proxy to TTS start.
2. Persona stress test: send rapid switch commands while speaking.
3. CPU monitor: ensure logs remain below `CPU_TARGET_PERCENT`.

## Notes
- Voice IDs in `src/voice_system/persona.py` are placeholders; replace with valid provider voice IDs.
- If a provider API path changes in future Pipecat versions, update import paths in `src/voice_system/pipeline.py`.
