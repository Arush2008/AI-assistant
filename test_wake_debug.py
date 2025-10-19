#!/usr/bin/env python3
"""
Test script to debug the "hi" wake word response
"""

import os
from dotenv import load_dotenv
load_dotenv()

import main
import re

def test_wake_word_response():
    """Test what happens when just 'hi' is said"""
    
    # Initialize speaker
    speaker = main.Speaker()
    
    # Simulate what happens in the voice loop when "hi" is detected
    heard = "hi"
    print(f"Simulating heard: '{heard}'")
    
    # Check if it matches wake word
    matches = main.matches_wake_word(heard)
    print(f"Matches wake word: {matches}")
    
    if matches:
        # This is the same logic from the voice loop
        WAKE_WORD = main.WAKE_WORD
        pattern = re.compile(rf"(?:^|\b){re.escape(WAKE_WORD)}[\s,:-]*(.*)")
        m = pattern.search(heard)
        
        if m:
            inline_cmd = m.group(1).strip()
            print(f"Extracted inline command: '{inline_cmd}'")
            
            if inline_cmd:
                print("Would execute inline command")
            else:
                print("No inline command, should speak prompt")
                print("About to speak: I'm listening. What's your command?")
                speaker.speak("I'm listening. What's your command?")
                print("Spoke the prompt successfully")
    
    # Test with "hi what is python" to see inline command path
    print("\n" + "="*50)
    heard2 = "hi what is python"
    print(f"Simulating heard: '{heard2}'")
    
    matches2 = main.matches_wake_word(heard2)
    print(f"Matches wake word: {matches2}")
    
    if matches2:
        pattern = re.compile(rf"(?:^|\b){re.escape(WAKE_WORD)}[\s,:-]*(.*)")
        m = pattern.search(heard2)
        
        if m:
            inline_cmd = m.group(1).strip()
            print(f"Extracted inline command: '{inline_cmd}'")
            
            if inline_cmd:
                print("Would execute inline command directly")
            else:
                print("No inline command, should speak prompt")

if __name__ == "__main__":
    test_wake_word_response()