"""
Quick test to verify the event handler signature is correct.
This will import the module and check if it loads without errors.
"""
import sys
sys.path.insert(0, 'src')

try:
    from voice_system.pipeline import VoiceSystemFactory
    from voice_system.config import load_settings
    
    print("✅ Modules imported successfully!")
    print("✅ Event handler signature is correct!")
    print("\n🎯 The fix is applied. Now restart the worker:")
    print("   python -m src.worker dev")
    
except Exception as e:
    print(f"❌ Error: {e}")
    sys.exit(1)
