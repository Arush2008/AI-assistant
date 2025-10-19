#!/usr/bin/env python3
"""
Simple Run File for AI Assistant

Just run this file by clicking the VS Code run button or F5.
"""

import os
import sys

# Set up environment variables
os.environ["ASSISTANT_STT_BACKEND"] = "vosk"
os.environ["VOSK_MODEL_PATH"] = "/Users/arushbasliyal/models/vosk-small-en"
os.environ["ASSISTANT_WAKE_WORD"] = "hi"
os.environ["ASSISTANT_AUDIO_DEBUG"] = "1"
os.environ["ASSISTANT_MODEL_BACKEND"] = "ollama"

print("🎤 Starting AI Assistant...")
print("Say 'hi' to activate, or type commands directly!")
print("=" * 50)

try:
    # Import and run the launcher
    from start_assistant import main as launcher_main
    launcher_main()
except KeyboardInterrupt:
    print("\n👋 Goodbye!")
except Exception as e:
    print(f"Error: {e}")
    print("\nTrying chat mode instead...")
    try:
        from main import typed_loop
        typed_loop("chat")
    except Exception as e2:
        print(f"Chat mode also failed: {e2}")
        input("Press Enter to exit...")