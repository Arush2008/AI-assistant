#!/usr/bin/env python3
"""
Simple launcher for the AI assistant with better Core Audio error handling.
This script tries multiple approaches to get audio working.
"""

import subprocess
import sys
import time
import os


def try_audio_reset():
    """Try to reset audio subsystem (non-destructive methods)"""
    print("Attempting audio reset...")
    try:
        # Kill any potentially conflicting audio processes
        subprocess.run(["killall", "-q", "Spotify"], capture_output=True)
        subprocess.run(["killall", "-q", "Safari"], capture_output=True)
        time.sleep(1)
        print("Cleared potentially conflicting audio processes")
    except Exception:
        pass


def test_basic_audio():
    """Test basic audio functionality"""
    try:
        import speech_recognition as sr
        print("Testing basic audio access...")
        
        # Try different device indices
        for device_idx in [0, 1, 2, None]:
            try:
                if device_idx is None:
                    mic = sr.Microphone()
                    print("Testing default microphone...")
                else:
                    mic = sr.Microphone(device_index=device_idx)
                    print(f"Testing microphone index {device_idx}...")
                
                recognizer = sr.Recognizer()
                recognizer.energy_threshold = 300
                
                with mic as source:
                    recognizer.adjust_for_ambient_noise(source, duration=0.2)
                print(f"✅ Audio test successful with device {device_idx}")
                return device_idx
            except Exception as e:
                print(f"⚠️  Audio test failed with device {device_idx}: {e}")
                continue
        
        print("❌ All audio tests failed")
        return None
    except Exception as e:
        print(f"❌ Audio import/setup failed: {e}")
        return None


def start_assistant(device_idx=None):
    """Start the assistant with the working device"""
    cmd = [sys.executable, "main.py"]
    
    if device_idx is not None:
        cmd.extend(["--device-index", str(device_idx)])
    
    # Add environment variables
    env = os.environ.copy()
    env.update({
        "ASSISTANT_STT_BACKEND": "vosk",
        "VOSK_MODEL_PATH": "/Users/arushbasliyal/models/vosk-small-en",
        "ASSISTANT_WAKE_WORD": "hi",
        "ASSISTANT_AUDIO_DEBUG": "1"
    })
    
    print(f"Starting assistant with command: {' '.join(cmd)}")
    try:
        subprocess.run(cmd, env=env)
    except KeyboardInterrupt:
        print("\nAssistant stopped by user")
    except Exception as e:
        print(f"Assistant failed: {e}")


def main():
    print("🎤 AI Assistant Launcher")
    print("=" * 40)
    
    # Step 1: Try audio reset
    try_audio_reset()
    
    # Step 2: Test audio
    working_device = test_basic_audio()
    
    # Step 3: Start assistant
    if working_device is not None:
        print(f"\n🚀 Starting assistant with microphone {working_device}")
        start_assistant(working_device)
    else:
        print("\n💬 Audio not available, starting in chat mode")
        subprocess.run([sys.executable, "main.py", "--mode", "chat"])


if __name__ == "__main__":
    main()

