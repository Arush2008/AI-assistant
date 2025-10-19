#!/usr/bin/env python3
"""
Simple VS Code Run Button Launcher
Just sets up environment and imports the start_assistant module
"""

import os
import sys

# Add current directory to path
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
print(f"📁 Working directory: {current_dir}")
print(f"🐍 Python: {sys.executable}")

# Import and run the start assistant
try:
    import start_assistant
    print("✅ Assistant module loaded successfully")
except Exception as e:
    print(f"❌ Failed to import assistant: {e}")
    
    # Fallback to direct main import
    try:
        from main import main as assistant_main
        print("🔄 Using direct main import...")
        sys.argv = ["main.py", "--device-index", "1"]
        assistant_main()
    except Exception as e2:
        print(f"❌ Direct import also failed: {e2}")
        print("💬 Trying chat mode...")
        try:
            from main import typed_loop
            typed_loop("chat")
        except Exception as e3:
            print(f"❌ All methods failed: {e3}")