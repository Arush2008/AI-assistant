#!/usr/bin/env python3
"""
Test script to verify TTS reliability and echo prevention
"""

import os
from dotenv import load_dotenv
load_dotenv()

import main
import time

def test_tts_reliability():
    """Test that TTS works consistently"""
    print("🎤 Testing TTS Reliability...")
    
    speaker = main.Speaker()
    
    # Test multiple TTS calls in sequence
    for i in range(5):
        print(f"\n--- Test {i+1} ---")
        speaker.speak("I'm listening. What's your command?")
        print("✅ TTS completed")
        time.sleep(0.5)  # Brief pause between tests
    
    print("\n🎉 All TTS tests completed successfully!")

def test_echo_filter():
    """Test that TTS echo filtering works"""
    print("\n🔇 Testing Echo Filter...")
    
    # Simulate what happens when TTS output is detected as input
    test_commands = [
        "what's your command",
        "whats your command", 
        "i'm listening",
        "thinking",
        "hello world",  # This should NOT be filtered
        "what is python"  # This should NOT be filtered
    ]
    
    for cmd in test_commands:
        cmd_lower = cmd.lower()
        tts_phrases = [
            "what's your command", "whats your command",
            "i'm listening", "im listening", 
            "thinking", "please try again"
        ]
        
        is_echo = any(phrase in cmd_lower for phrase in tts_phrases)
        status = "🔇 FILTERED" if is_echo else "✅ ALLOWED"
        print(f"{status}: '{cmd}'")
    
    print("\n🎉 Echo filter test completed!")

if __name__ == "__main__":
    test_tts_reliability()
    test_echo_filter()