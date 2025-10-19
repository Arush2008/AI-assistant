#!/usr/bin/env python3
"""
Test performance improvements for various functions
"""

import sys
import os
import time

sys.path.append(os.path.dirname(__file__))
from main import parse_and_execute  # noqa: E402


def test_performance():
    print("⚡ Testing Performance Improvements")
    print("=" * 50)
    
    test_commands = [
        ("exit", "Fast exit test"),
        ("shutdown", "System shutdown test"),
        ("restart", "System restart test"),
        ("open youtube", "App opening test"),
        ("open chrome", "Browser opening test"),
        ("find test", "File search test"),
        ("volume up", "Volume control test"),
    ]
    
    print("Testing command response times...")
    print("Note: Commands will execute but may not complete actions")
    print("Focus is on immediate response speed\n")
    
    for command, description in test_commands:
        print(f"Testing: '{command}' ({description})")
        start_time = time.time()
        
        try:
            if command == "exit":
                # Don't actually exit during test
                print("Skipping actual exit for test purposes")
            else:
                parse_and_execute(command)
        except SystemExit:
            print("Exit command triggered (expected)")
        except Exception as e:
            print(f"Error: {e}")
        
        response_time = time.time() - start_time
        print(f"Response time: {response_time:.3f} seconds")
        print("-" * 30)
        
        # Brief pause between tests
        time.sleep(0.5)
    
    print("\n✅ Performance test complete!")
    print("Commands should respond within ~0.1-0.3 seconds")


if __name__ == "__main__":
    test_performance()