#!/usr/bin/env python3
"""
VS Code Run Button Compatible AI Assistant Launcher

This script is designed to work when you click the "Run" button in VS Code.
It handles environment setup, audio configuration, and graceful fallbacks.
"""

import os
import sys
import subprocess

def setup_environment():
    """Setup environment variables for VS Code execution"""
    # Add current directory to Python path
    current_dir = os.path.dirname(os.path.abspath(__file__))
    if current_dir not in sys.path:
        sys.path.insert(0, current_dir)
    
    # Change to the script directory
    os.chdir(current_dir)
    
    # Set up environment variables
    env_vars = {
        "ASSISTANT_STT_BACKEND": "vosk",
        "VOSK_MODEL_PATH": "/Users/arushbasliyal/models/vosk-small-en",
        "ASSISTANT_WAKE_WORD": "hi",
        "ASSISTANT_AUDIO_DEBUG": "1",
        "ASSISTANT_MODEL_BACKEND": "ollama",
        "OLLAMA_HOST": "http://localhost:11434",
        "ASSISTANT_OLLAMA_MODEL": "llama3.1:8b"
    }
    
    for key, value in env_vars.items():
        os.environ[key] = value
    
    print("🔧 Environment configured for VS Code")
    print(f"📁 Working directory: {current_dir}")
    print(f"🐍 Python: {sys.executable}")

def check_dependencies():
    """Check if all dependencies are available"""
    missing = []
    
    try:
        import speech_recognition
        print("✅ speech_recognition")
    except ImportError:
        missing.append("SpeechRecognition")
    
    try:
        import requests
        print("✅ requests") 
    except ImportError:
        missing.append("requests")
        
    try:
        import pyttsx3
        print("✅ pyttsx3")
    except ImportError:
        missing.append("pyttsx3")
        
    try:
        import vosk
        print("✅ vosk")
    except ImportError:
        missing.append("vosk")
        
    try:
        import pyaudio
        print("✅ pyaudio")
    except ImportError:
        missing.append("pyaudio")
    
    if missing:
        print(f"❌ Missing dependencies: {', '.join(missing)}")
        print("💡 Install with: pip install " + " ".join(missing))
        return False
    
    return True

def check_ollama():
    """Check if Ollama is available"""
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=2)
        if response.status_code == 200:
            print("✅ Ollama is running")
            return True
        else:
            print("⚠️  Ollama responded but with error")
            return False
    except Exception:
        print("❌ Ollama not available - will use OpenAI if configured")
        return False

def check_vosk_model():
    """Check if Vosk model exists"""
    model_path = "/Users/arushbasliyal/models/vosk-small-en"
    if os.path.exists(model_path):
        print("✅ Vosk model found")
        return True
    else:
        print("❌ Vosk model not found")
        print(f"📍 Expected at: {model_path}")
        return False

def run_in_subprocess():
    """Run the assistant in a subprocess with proper environment"""
    try:
        # Use the same Python that VS Code is using
        python_exe = sys.executable
        script_path = os.path.join(os.path.dirname(__file__), "start_assistant.py")
        
        print(f"🚀 Running: {python_exe} {script_path}")
        
        # Run in subprocess with current environment
        process = subprocess.Popen(
            [python_exe, script_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1
        )
        
        # Stream output in real time
        while True:
            output = process.stdout.readline()
            if output == '' and process.poll() is not None:
                break
            if output:
                print(output.strip())
        
        return_code = process.poll()
        return return_code == 0
        
    except Exception as e:
        print(f"❌ Subprocess failed: {e}")
        return False

def run_directly():
    """Run the assistant directly in current process"""
    try:
        print("🔄 Trying direct execution...")
        
        # Import main module
        from main import main as assistant_main
        
        # Override sys.argv to simulate command line
        original_argv = sys.argv.copy()
        sys.argv = ["main.py", "--device-index", "1"]
        
        try:
            assistant_main()
            return True
        finally:
            sys.argv = original_argv
            
    except Exception as e:
        print(f"❌ Direct execution failed: {e}")
        return False

def run_chat_fallback():
    """Run in chat mode as last resort"""
    try:
        print("� Starting chat mode fallback...")
        from main import typed_loop
        typed_loop("chat")
        return True
    except Exception as e:
        print(f"❌ Chat mode failed: {e}")
        return False

def main():
    """Main launcher function"""
    print("🎤 AI Assistant - VS Code Launcher")
    print("=" * 40)
    
    # Step 1: Setup environment
    setup_environment()
    
    # Step 2: Check dependencies
    print("\n📦 Checking dependencies...")
    if not check_dependencies():
        input("❌ Please install missing dependencies and try again. Press Enter to exit...")
        return
    
    # Step 3: Check external services
    print("\n🌐 Checking external services...")
    ollama_ok = check_ollama()
    vosk_ok = check_vosk_model()
    
    if not vosk_ok:
        print("⚠️  Voice recognition will use Google API (requires internet)")
    
    # Step 4: Try different execution methods
    print("\n🚀 Starting assistant...")
    
    success = False
    
    # Method 1: Subprocess (most reliable for VS Code)
    if not success:
        print("📊 Method 1: Subprocess execution")
        success = run_in_subprocess()
    
    # Method 2: Direct execution
    if not success:
        print("📊 Method 2: Direct execution")
        success = run_directly()
    
    # Method 3: Chat fallback
    if not success:
        print("📊 Method 3: Chat mode fallback")
        success = run_chat_fallback()
    
    if not success:
        print("❌ All methods failed. Please check your setup.")
        input("Press Enter to exit...")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 Stopped by user")
    except Exception as e:
        print(f"💥 Unexpected error: {e}")
        input("Press Enter to exit...")