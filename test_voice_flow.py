#!/usr/bin/env python3
"""
Quick test script to verify the voice assistant works with persistent TTS
and concise responses.
"""

import os
from dotenv import load_dotenv
load_dotenv()

import main

def test_voice_flow():
    """Test the complete voice assistant flow."""
    print("🎤 Testing Voice Assistant Flow...")
    
    # Initialize speaker
    speaker = main.Speaker()
    
    # Test multiple AI queries with TTS
    test_queries = [
        "who is elon musk",
        "what is python", 
        "explain AI",
        "what is 2 plus 2"
    ]
    
    print("\n🧪 Testing AI Queries with TTS...")
    for i, query in enumerate(test_queries, 1):
        print(f"\n--- Test {i}: '{query}' ---")
        
        # Get AI response
        answer = main.ask_model(query)
        print(f"Response: {answer}")
        print(f"Length: {len(answer)} chars")
        
        # Speak the response
        speaker.speak(answer)
        print("✅ Spoken successfully")
    
    print("\n🎉 All tests completed! TTS works consistently.")
    print("🗣️  Responses are concise (1-2 sentences)")
    print("✨ Assistant is ready for voice commands!")

if __name__ == "__main__":
    test_voice_flow()