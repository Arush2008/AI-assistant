#!/usr/bin/env python3
"""
Test echo filtering functionality
"""

import sys
import os

sys.path.append(os.path.dirname(__file__))


def test_echo_filtering():
    print("🔇 Testing Echo Filtering")
    print("=" * 40)
    
    # Test phrases that should be filtered out
    echo_test_cases = [
        "thinking",
        "narendra modi has been serving as prime minister",
        "paris does not have a capital it is a city itself",
        "a monarch who holds supreme power and authority",
        "what's your command",
        "i'm listening",
        "conversation mode"
    ]
    
    print("Testing echo detection on these phrases:")
    print("(These should all be filtered out as TTS echo)")
    print()
    
    # Define filtering keywords (same as in main.py)
    tts_keywords = [
        "thinking", "narendra modi", "prime minister", "serving",
        "paris", "capital", "france", "city", "located",
        "monarch", "king", "supreme power", "authority",
        "what's your command", "i'm listening"
    ]
    
    response_keywords = [
        "has been serving", "does not have a capital",
        "is a city itself", "holds supreme power"
    ]
    
    for i, phrase in enumerate(echo_test_cases, 1):
        phrase_lower = phrase.lower()
        
        # Check TTS keywords
        tts_match = any(keyword in phrase_lower for keyword in tts_keywords)
        
        # Check response patterns
        response_match = any(
            pattern in phrase_lower for pattern in response_keywords
        )
        
        # Check length (>8 words)
        too_long = len(phrase.split()) > 8
        
        should_filter = tts_match or response_match or too_long
        
        status = "🔇 FILTERED" if should_filter else "⚠️  PASSED"
        reason = []
        if tts_match:
            reason.append("TTS keyword")
        if response_match:
            reason.append("response pattern")
        if too_long:
            reason.append("too long")
        
        reason_str = f" ({', '.join(reason)})" if reason else ""
        
        print(f"{i}. {status}: '{phrase}'{reason_str}")
    
    print("\n✅ Echo filtering test complete!")
    print("All 'FILTERED' items should be ignored by the assistant")


if __name__ == "__main__":
    test_echo_filtering()