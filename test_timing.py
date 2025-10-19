#!/usr/bin/env python3
"""
Test improved response timing and echo prevention
"""

import time
import sys
import os

sys.path.append(os.path.dirname(__file__))
from main import Speaker  # noqa: E402


def test_response_timing():
    print("⏰ Testing Response Timing & Echo Prevention")
    print("=" * 55)
    
    speaker = Speaker()
    
    test_responses = [
        "Hello back to you. How can I assist you today?",
        "Narendra Modi has been serving as the Prime Minister of India "
        "since May 2014.",
        "Paris is the capital of France, not the other way around.",
        "Opening YouTube",
        "Thinking..."
    ]
    
    print("Testing TTS timing with various response lengths:")
    print("Note: Longer responses should have longer delays")
    print()
    
    for i, response in enumerate(test_responses, 1):
        print(f"Test {i}/{len(test_responses)}: '{response}'")
        print(f"Length: {len(response)} characters")
        
        start_time = time.time()
        speaker.speak(response)
        end_time = time.time()
        
        total_time = end_time - start_time
        print(f"Total time (TTS + delay): {total_time:.2f} seconds")
        print("-" * 40)
    
    print("\n✅ Response timing test complete!")
    print("Longer responses should have taken more total time")
    print("This prevents the microphone from activating too soon")


if __name__ == "__main__":
    test_response_timing()