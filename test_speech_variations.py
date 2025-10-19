#!/usr/bin/env python3
"""
Test speech recognition variations and app name normalization
"""

import sys
import os

sys.path.append(os.path.dirname(__file__))
from main import normalize_app_name, open_application  # noqa: E402


def test_speech_variations():
    print("🎤 Testing Speech Recognition Variations")
    print("=" * 50)
    
    test_cases = [
        # YouTube variations
        ("you tube", "youtube"),
        ("u tube", "youtube"),
        ("you two", "youtube"),
        
        # Roblox variations
        ("road blocks", "roblox"),
        ("roadblocks", "roblox"),
        ("row blocks", "roblox"),
        
        # Other app variations
        ("this cord", "discord"),
        ("spot if i", "spotify"),
        ("mine craft", "minecraft"),
        ("v s code", "vscode"),
        ("visual studio code", "vscode"),
    ]
    
    print("Testing app name normalization:")
    print()
    
    for spoken, expected in test_cases:
        normalized = normalize_app_name(spoken)
        status = "✅" if normalized == expected else "❌"
        print(f"{status} '{spoken}' → '{normalized}' (expected: '{expected}')")
    
    print("\n" + "=" * 50)
    print("Testing actual app opening with problematic names:")
    print()
    
    problematic_names = ["you tube", "road blocks", "this cord"]
    
    for name in problematic_names:
        print(f"Testing: 'open {name}'")
        result = open_application(name)
        print(f"Result: {result}")
        print("-" * 30)
    
    print("\n✅ Speech variation test complete!")


if __name__ == "__main__":
    test_speech_variations()