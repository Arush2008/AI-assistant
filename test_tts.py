#!/usr/bin/env python3
"""
Simple TTS test to verify consistent speech output
"""

import sys
import os
import time

sys.path.append(os.path.dirname(__file__))
from main import Speaker  # noqa: E402


def test_tts_reliability():
    print("🎤 Testing TTS Reliability")
    print("=" * 40)
    
    speaker = Speaker()
    
    test_phrases = [
        "Hello, this is test number one.",
        "Testing TTS reliability with phrase two.",
        "Third test phrase to ensure consistency.",
        "Fourth phrase checking for failures.",
        "Fifth and final test phrase."
    ]
    
    print("Testing 5 consecutive TTS outputs...")
    print("Each should be spoken clearly.\n")
    
    for i, phrase in enumerate(test_phrases, 1):
        print(f"Test {i}/5:")
        speaker.speak(phrase)
        time.sleep(1)  # Brief pause between tests
    
    print("\n✅ TTS test complete!")
    print("If you heard all 5 phrases clearly, TTS is working properly.")
    print("If any were silent, there may still be TTS issues.")


if __name__ == "__main__":
    test_tts_reliability()