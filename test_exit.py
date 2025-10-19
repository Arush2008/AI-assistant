#!/usr/bin/env python3
"""
Test exit command functionality
"""

import sys
import os

sys.path.append(os.path.dirname(__file__))
from main import parse_and_execute  # noqa: E402


def test_exit_command():
    print("🚪 Testing Exit Command")
    print("=" * 30)
    print()
    
    exit_variations = [
        "exit",
        "quit", 
        "goodbye",
        "stop assistant"
    ]
    
    print("Testing exit command variations:")
    print("Note: Each will actually exit, so test one at a time!")
    print()
    
    for variation in exit_variations:
        print(f"Test command: '{variation}'")
        print(f"Run: python -c \"from main import parse_and_execute; parse_and_execute('{variation}')\"")
        print()
    
    print("Manual test:")
    print("Uncomment one line below to test an exit command:")
    print()
    
    # Uncomment ONE of these to test:
    # parse_and_execute("exit")
    # parse_and_execute("quit") 
    # parse_and_execute("goodbye")
    # parse_and_execute("stop assistant")
    
    print("✅ Exit command test script ready!")
    print("Uncomment one test line above to verify exit works")


if __name__ == "__main__":
    test_exit_command()