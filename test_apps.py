#!/usr/bin/env python3
"""
Test application opening functionality
"""

import sys
import os

sys.path.append(os.path.dirname(__file__))
from main import parse_and_execute  # noqa: E402


def test_app_opening():
    print("🚀 Testing Application Opening")
    print("=" * 50)
    
    test_commands = [
        "open youtube",
        "open discord",
        "open roblox",
        "open spotify",
        "open chrome",
        "launch steam",
        "start netflix",
        "open visual studio code",
        "open calculator",
        "open terminal"
    ]
    
    print("Testing various app opening commands...")
    print("Note: Apps may not actually open if not installed")
    print("But you should hear the assistant respond to each command\n")
    
    for i, command in enumerate(test_commands, 1):
        print(f"Test {i}/{len(test_commands)}: '{command}'")
        try:
            parse_and_execute(command)
        except Exception as e:
            print(f"Error: {e}")
        print("-" * 30)
    
    print("\n✅ App opening test complete!")
    print("Check if the assistant responded appropriately to each command.")


if __name__ == "__main__":
    test_app_opening()