#!/usr/bin/env python3
"""
Simple VS Code launcher that auto-selects microphone
"""

import os
import sys

# Setup environment
current_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(current_dir)
sys.path.insert(0, current_dir)

# Set environment variables
os.environ["ASSISTANT_STT_BACKEND"] = "vosk"
os.environ["VOSK_MODEL_PATH"] = "/Users/arushbasliyal/models/vosk-small-en"
os.environ["ASSISTANT_WAKE_WORD"] = "hi"
os.environ["ASSISTANT_AUDIO_DEBUG"] = "1"
os.environ["ASSISTANT_MODEL_BACKEND"] = "ollama"
os.environ["OLLAMA_HOST"] = "http://localhost:11434"
os.environ["ASSISTANT_OLLAMA_MODEL"] = "llama3.1:8b"

print("🎤 Starting AI Assistant from VS Code...")
print("🎯 Auto-selecting MacBook Air Microphone...")

# Set command line arguments to automatically use device 1
sys.argv = ["main.py", "--device-index", "1"]

# Import and run main directly
try:
    from main import main as assistant_main
    assistant_main()
except KeyboardInterrupt:
    print("\n👋 Assistant stopped by user")
except Exception as e:
    print(f"❌ Error: {e}")
    print("💬 Trying chat mode fallback...")
    try:
        from main import typed_loop
        typed_loop("chat")
    except Exception as e2:
        print(f"❌ Chat mode also failed: {e2}")
