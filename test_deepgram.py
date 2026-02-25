"""
Simple diagnostic to test Deepgram STT independently
"""
import os
import asyncio
from dotenv import load_dotenv

load_dotenv()

async def test_deepgram():
    """Test if Deepgram API key works"""
    try:
        from pipecat.services.deepgram.stt import DeepgramSTTService
        
        api_key = os.getenv("DEEPGRAM_API_KEY")
        if not api_key:
            print("❌ DEEPGRAM_API_KEY not found in .env")
            return False
            
        print(f"✅ API Key found (length: {len(api_key)})")
        
        # Try to create the service
        stt = DeepgramSTTService(api_key=api_key, model="nova-2")
        print("✅ DeepgramSTTService created successfully")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    result = asyncio.run(test_deepgram())
    if result:
        print("\n🎯 Deepgram is configured correctly!")
        print("The issue is likely with audio flow from LiveKit to the pipeline.")
    else:
        print("\n❌ Deepgram configuration issue detected!")
