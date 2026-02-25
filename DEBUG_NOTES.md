# Audio Flow Debugging

## Current Status

After extensive debugging, we've identified that:

1. ✅ LiveKit connection works
2. ✅ Audio tracks are subscribed  
3. ✅ Audio stream processing starts
4. ❌ **NO audio frames reach Deepgram STT**

## Root Cause

The issue is that **audio frames are not flowing through the pipeline**. The warning "audio not received for more than 1.0" indicates that the LiveKitInputTransport is not receiving audio data from the browser.

## Possible Causes

1. **Browser microphone permissions** - Not granted or blocked
2. **LiveKit room configuration** - Audio not being published
3. **Pipecat transport configuration** - Incorrect audio input settings
4. **Deepgram API key** - Invalid or expired

## Next Steps

1. Verify Deepgram API key is valid
2. Test with a simple audio file instead of live microphone
3. Check browser console for errors
4. Enable debug logging for Deepgram service

## Test Command

```powershell
# Test Deepgram API key
python -c "from deepgram import Deepgram; import os; from dotenv import load_dotenv; load_dotenv(); dg = Deepgram(os.getenv('DEEPGRAM_API_KEY')); print('✅ Deepgram client created')"
```
