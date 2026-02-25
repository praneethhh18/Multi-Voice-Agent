# Quick Test Instructions

## The Problem
Audio is being received but NOT being transcribed by Deepgram.

## The Fix
Disabled VAD (Voice Activity Detection) which was blocking audio.

## Test Now

1. **Stop the worker** (Ctrl+C)

2. **Restart:**
   ```powershell
   python -m src.worker dev
   ```

3. **Dispatch:**
   ```powershell
   python scripts/dispatch_test_job.py --room voice-test-room
   ```

4. **Connect and speak loudly into your microphone**

## What to Look For

With VAD disabled, you should now see:

```
DeepgramSTTService: Received audio
deepgram: transcript: "your words here"
TranscriptionFrame
```

**If you STILL don't see transcription**, the issue is with Deepgram API key or network.

Check your `.env` file has valid `DEEPGRAM_API_KEY`.
