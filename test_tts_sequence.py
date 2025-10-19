#!/usr/bin/env python3
"""
Minimal assistant test to reproduce the TTS issue
"""
import os
from dotenv import load_dotenv
load_dotenv()

import main
import time

def main_test():
    """Test the exact sequence that happens during voice activation"""
    
    print("🎤 Testing voice assistant TTS issue...")
    
    # Initialize components like in simple_run.py
    speaker = main.Speaker()
    
    # Test that TTS works initially
    print("\n1. Testing initial TTS...")
    speaker.speak("Assistant ready. Say 'hi' to activate. You can also type commands anytime.")
    
    # Wait a moment to simulate voice detection
    print("\n2. Simulating wake word detection...")
    time.sleep(1)
    
    # Simulate what happens when wake word is detected  
    print("   Wake word 'hi' detected!")
    
    # This is the exact line from the voice loop
    print("\n3. Testing prompt TTS...")
    speaker.speak("I'm listening. What's your command?")
    
    # Simulate command recognition
    print("\n4. Simulating command recognition...")
    time.sleep(1)
    
    # Test AI response TTS
    print("\n5. Testing AI response TTS...")
    speaker.speak("Thinking...")
    
    # Get a real AI response
    answer = main.ask_model("what is 2 plus 2")
    print(f"   AI Answer: {answer}")
    
    # Speak the AI response
    speaker.speak(answer)
    
    print("\n✅ Test completed. All TTS calls should have been spoken.")

if __name__ == "__main__":
    main_test()