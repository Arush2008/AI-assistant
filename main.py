"""
AI Assistant Main Script (clean consolidated)

Features:
- Voice mode with wake word and SpeechRecognition (Google) + TTS via pyttsx3
- Chat mode (text-only) with the same commands
- Commands: open apps, open websites, file search, system controls, automation
- Model backends: OpenAI (cloud) or Ollama (local); auto-selected by env vars

Environment variables:
- OPENAI_API_KEY           (required for OpenAI backend)
- ASSISTANT_GPT_MODEL      (default: gpt-4o-mini)
- ASSISTANT_MODEL_BACKEND  (openai|ollama, default: openai)
- ASSISTANT_OLLAMA_MODEL   (default: llama3.1:8b)
- OLLAMA_HOST              (default: http://localhost:11434)
- ASSISTANT_WAKE_WORD      (default: d)
- ASSISTANT_MODE           (voice|chat, default: voice)
"""

from __future__ import annotations

import os
import re
import sys
import platform
import subprocess
import webbrowser
import argparse
import threading
import queue
import difflib
import time
from typing import List, Optional
import array

# Load environment variables from a local .env file if available
try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except Exception:
    # If python-dotenv isn't installed, we'll just rely on the shell env vars
    pass

import speech_recognition as sr
import requests  # type: ignore
try:
    import vosk  # type: ignore
except Exception:
    vosk = None  # type: ignore

# Optional imports
try:
    import pyttsx3  # type: ignore
except Exception:
    pyttsx3 = None  # type: ignore

try:
    import pyautogui  # type: ignore
    pyautogui.FAILSAFE = True
except Exception:
    pyautogui = None  # type: ignore

try:
    import pyaudio as pyaudio_lib  # type: ignore
except Exception:
    pyaudio_lib = None  # type: ignore

# -------------------- Config --------------------
WAKE_WORD = os.getenv("ASSISTANT_WAKE_WORD", "hi").lower()
DEFAULT_GPT_MODEL = os.getenv("ASSISTANT_GPT_MODEL", "gpt-4o-mini")
_ENV_BACKEND = os.getenv("ASSISTANT_MODEL_BACKEND")
MODEL_BACKEND = _ENV_BACKEND.lower() if _ENV_BACKEND else "auto"
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("ASSISTANT_OLLAMA_MODEL", "llama3.1:8b")
RECOGNITION_TIMEOUT = 10
PHRASE_TIME_LIMIT = 12
ACTIVE_BACKEND = "auto"
STT_BACKEND = os.getenv("ASSISTANT_STT_BACKEND", "auto").lower()

# Tunables for wake vs command phases (overridable via env)
WAKE_TIMEOUT = int(os.getenv("ASSISTANT_WAKE_TIMEOUT", "1"))  # Reduced from 2
WAKE_PHRASE_LIMIT = int(os.getenv("ASSISTANT_WAKE_PHRASE_LIMIT", "1"))
COMMAND_TIMEOUT = int(
    os.getenv("ASSISTANT_COMMAND_TIMEOUT", "8")  # Reduced from 10
)
COMMAND_PHRASE_LIMIT = int(os.getenv(
    "ASSISTANT_COMMAND_PHRASE_LIMIT", "8"  # Reduced from 12
))
VOSK_MODEL_PATH = os.getenv("VOSK_MODEL_PATH")
_vosk_model = None
MIN_UTTERANCE_SECONDS = float(
    os.getenv("ASSISTANT_MIN_UTTERANCE_SECONDS", "0.35")
)
AUDIO_DEBUG = os.getenv("ASSISTANT_AUDIO_DEBUG", "0") in {
    "1",
    "true",
    "yes",
    "on",
}

STT_ACTIVE = "auto"


def _choose_stt_backend() -> str:
    global STT_ACTIVE
    b = STT_BACKEND
    if b not in {"auto", "google", "vosk"}:
        b = "auto"
    if b == "auto":
        # Prefer offline if model is present
        if _ensure_vosk_model() is not None:
            STT_ACTIVE = "vosk"
        else:
            STT_ACTIVE = "google"
    else:
        STT_ACTIVE = b
    return STT_ACTIVE


def _ensure_vosk_model():
    global _vosk_model
    if _vosk_model is not None:
        return _vosk_model
    try:
        if vosk is None:
            return None
        if not VOSK_MODEL_PATH or not os.path.isdir(VOSK_MODEL_PATH):
            return None
        _vosk_model = vosk.Model(VOSK_MODEL_PATH)  # type: ignore[attr-defined]
        return _vosk_model
    except Exception as e:
        print(f"Vosk model load error: {e}")
        return None


def _transcribe_with_vosk(audio: sr.AudioData) -> Optional[str]:
    try:
        model = _ensure_vosk_model()
        if model is None:
            return None
        wav = audio.get_wav_data(convert_rate=16000, convert_width=2)
        rec = vosk.KaldiRecognizer(model, 16000)  # type: ignore[attr-defined]
        if rec.AcceptWaveform(wav):
            import json as _json

            res = _json.loads(rec.Result())
            text = (res.get("text") or "").strip()
            return text or None
        else:
            import json as _json

            res = _json.loads(rec.PartialResult())
            text = (res.get("partial") or "").strip()
            return text or None
    except Exception as e:
        print(f"Vosk transcription error: {e}")
        return None


# -------------------- TTS --------------------


class Speaker:
    def __init__(self) -> None:
        self._lock = threading.Lock()

    def speak(self, text: str) -> None:
        text = text.strip()
        if not text:
            return
        
        print(f"Assistant: {text}")
        
        # Always create a fresh engine for each speech to avoid stuck states
        with self._lock:
            engine = None
            try:
                if pyttsx3 is not None:
                    # Create completely fresh engine each time
                    engine = pyttsx3.init()
                    rate = engine.getProperty("rate")
                    engine.setProperty("rate", int(rate * 0.9))
                    
                    engine.say(text)
                    engine.runAndWait()
                    
                    # Clean up immediately after use
                    engine.stop()
                    del engine
                    
                    # Longer pause to prevent microphone from picking up TTS
                    # Scale delay based on text length for longer responses
                    delay = max(0.5, min(2.0, len(text) / 50))
                    time.sleep(delay)
                else:
                    print("TTS not available")
                    
            except Exception as e:
                print(f"TTS failed: {e}")
                # Ensure cleanup even on error
                if engine:
                    try:
                        engine.stop()
                        del engine
                    except Exception:
                        pass


speaker = Speaker()


# -------------------- Speech --------------------


def recognize_speech(
    recognizer: sr.Recognizer,
    microphone: sr.Microphone,
    *,
    timeout: Optional[int] = None,
    phrase_time_limit: Optional[int] = None,
    speak_on_fail: bool = True,
    log_on_fail: bool = True,
) -> Optional[str]:
    """Capture one utterance and return recognized lowercased text.

    Args:
        timeout: seconds to wait for phrase to start
        phrase_time_limit: max seconds for the phrase
        speak_on_fail: whether to voice a failure message on no-recognition
    """
    to = timeout if timeout is not None else RECOGNITION_TIMEOUT
    ptl = (
        phrase_time_limit
        if phrase_time_limit is not None
        else PHRASE_TIME_LIMIT
    )
    try:
        # Check if microphone is valid before using it
        if microphone is None:
            if log_on_fail:
                print("Microphone error: No microphone available")
            return None
            
        with microphone as source:
            # Quick per-utterance calibration to adapt to noise
            try:
                recognizer.adjust_for_ambient_noise(source, duration=0.1)
            except Exception as e:
                if log_on_fail:
                    print(f"Audio calibration warning: {e}")
                pass
            try:
                audio = recognizer.listen(
                    source, timeout=to, phrase_time_limit=ptl
                )
            except sr.WaitTimeoutError:
                return None
            except Exception as e:
                if log_on_fail:
                    print(f"Audio capture error: {e}")
                return None
    except Exception as mic_error:
        if log_on_fail:
            print(f"Microphone error: {mic_error}")
        return None
    # Ignore very short clips which cause Bad Request
    try:
        raw = audio.get_raw_data()
        sr_hz = getattr(audio, "sample_rate", 16000) or 16000
        sw = getattr(audio, "sample_width", 2) or 2
        duration = (len(raw) / float(sr_hz * sw)) if sr_hz and sw else 0.0
    except Exception:
        duration = 0.0
    
    # Be more lenient with minimum duration for wake words
    # Reduced from MIN_UTTERANCE_SECONDS for wake word detection
    min_duration = 0.3
    if duration < min_duration:
        if log_on_fail:
            print(
                f"[AUDIO] Audio too short: {duration:.2f}s "
                f"(need >{min_duration}s)"
            )
        return None
        
    # Audio debug logging removed for cleaner output
    
    # Decide STT backend
    backend = _choose_stt_backend()
    
    try:
        if backend == "vosk":
            text = _transcribe_with_vosk(audio)
            return text.lower() if text else None
        
        # Google STT
        recognized = recognizer.recognize_google(audio).lower()
        return recognized
        
    except sr.UnknownValueError:
        # Try offline fallback if available
        if log_on_fail:
            print("Recognition failed, trying offline...")
        offline = _transcribe_with_vosk(audio)
        if offline:
            return offline.lower()
        if speak_on_fail and log_on_fail:
            speaker.speak("I didn't catch that. Please try again.")
        return None
    except sr.RequestError as e:
        # Service error: try offline fallback
        if log_on_fail:
            print(f"Service error: {e}, trying offline...")
        offline = _transcribe_with_vosk(audio)
        if offline:
            return offline.lower()
        if speak_on_fail and log_on_fail:
            speaker.speak(
                "Speech recognition service is unavailable right now."
            )
        return None


def _tokens(s: str) -> list[str]:
    s2 = re.sub(r"[^a-z0-9\s]", " ", s.lower())
    return [t for t in s2.split() if t]


def matches_wake_word(text: str, threshold: float = 0.55) -> bool:
    """Return True if the recognized text likely contains the wake word.

    Uses exact substring match first, then fuzzy token similarity.
    Also checks common phonetic variations.
    """
    ww = WAKE_WORD.lower().strip()
    t = text.lower()
    
    # Common phonetic variations for "hi"
    variations = [ww, "high", "hi", "hey", "hai", "bye", "i", "my"]
    
    # Check exact matches first
    for var in variations:
        if var in t:
            return True
    
    # Fuzzy compare each token to wake word and variations
    for tok in _tokens(t):
        # Check against main wake word
        if difflib.SequenceMatcher(None, tok, ww).ratio() >= threshold:
            return True
        # Check against variations with slightly lower threshold
        # Skip main wake word as we already checked it
        for var in variations[1:]:
            ratio = difflib.SequenceMatcher(None, tok, var).ratio()
            if ratio >= max(threshold - 0.1, 0.4):
                return True
    return False


# -------------------- Model backends --------------------
# New OpenAI client (preferred) with legacy fallback


_openai_client = None
_openai_legacy = None
try:
    from openai import OpenAI as OpenAIClient  # type: ignore
except Exception:
    OpenAIClient = None  # type: ignore

if OpenAIClient is not None:
    try:
        _openai_client = OpenAIClient(api_key=os.getenv("OPENAI_API_KEY"))
    except Exception:
        _openai_client = None

try:
    import openai as openai_legacy  # type: ignore
    openai_legacy.api_key = os.getenv("OPENAI_API_KEY")
    _openai_legacy = openai_legacy
except Exception:
    _openai_legacy = None


def ask_openai(prompt: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return (
            "OpenAI API key is not set. Set OPENAI_API_KEY "
            "(e.g., in a .env file) to enable cloud AI answers, "
            "or switch to a local model by setting "
            "ASSISTANT_MODEL_BACKEND=ollama and ensure Ollama is running."
        )
    if _openai_client is not None:
        try:
            resp = _openai_client.chat.completions.create(
                model=DEFAULT_GPT_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.5,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            print(f"OpenAI (new SDK) error: {e}")
    try:
        legacy = _openai_legacy
        if legacy is None:
            import openai as legacy  # type: ignore
            legacy.api_key = api_key
        resp = legacy.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
        )
        return resp.choices[0].message["content"].strip()  # type: ignore[index]
    except Exception as e:
        return f"Failed to get response from OpenAI: {e}"


def ask_ollama(prompt: str) -> str:
    try:
        url = f"{OLLAMA_HOST.rstrip('/')}/api/generate"
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.5},
        }
        resp = requests.post(url, json=payload, timeout=120)
        resp.raise_for_status()
        data = resp.json()
        text = (
            data.get("response")
            or data.get("message", {}).get("content", "")
        )
        return (text or "(No response)").strip()
    except Exception as e:
        return f"Failed to get response from local model (Ollama): {e}"


def is_ollama_available() -> bool:
    try:
        url = f"{OLLAMA_HOST.rstrip('/')}/api/tags"
        r = requests.get(url, timeout=2)
        return r.status_code == 200
    except Exception:
        return False


def init_backend() -> str:
    global ACTIVE_BACKEND
    backend = MODEL_BACKEND
    if backend not in {"openai", "ollama", "auto"}:
        backend = "auto"
    if backend == "auto":
        api_key = os.getenv("OPENAI_API_KEY")
        if api_key:
            ACTIVE_BACKEND = "openai"
        elif is_ollama_available():
            ACTIVE_BACKEND = "ollama"
        else:
            ACTIVE_BACKEND = "openai"
    else:
        ACTIVE_BACKEND = backend
    print(f"Using backend: {ACTIVE_BACKEND}")
    return ACTIVE_BACKEND


def ask_model(prompt: str) -> str:
    # Add instruction for concise responses
    enhanced_prompt = (
        f"Please give a brief, concise answer in 1-2 sentences maximum. "
        f"Be direct and to the point. Question: {prompt}"
    )
    
    backend = ACTIVE_BACKEND or "auto"
    if backend == "auto":
        backend = init_backend()
    if backend == "ollama":
        return ask_ollama(enhanced_prompt)
    resp = ask_openai(enhanced_prompt)
    if (
        isinstance(resp, str)
        and "OpenAI API key is not set" in resp
        and is_ollama_available()
    ):
        return ask_ollama(enhanced_prompt)
    return resp

# -------------------- Commands --------------------


def open_website(command: str) -> Optional[str]:
    url = None
    m = re.search(r"(https?://\S+|\S+\.\w{2,})", command)
    if m:
        candidate = m.group(1)
        url = (
            candidate if candidate.startswith("http") else f"https://{candidate}"
        )
    else:
        sites = {
            "youtube": "https://www.youtube.com",
            "google": "https://www.google.com",
            "gmail": "https://mail.google.com",
            "github": "https://github.com",
            "reddit": "https://www.reddit.com",
            "news": "https://news.google.com",
        }
        for key, val in sites.items():
            if key in command:
                url = val
                break
    if url:
        try:
            # Use threading to prevent blocking
            import threading
            def open_url():
                webbrowser.open(url)
            
            thread = threading.Thread(target=open_url, daemon=True)
            thread.start()
            return f"Opening {url}"
        except Exception as e:
            return f"Couldn't open website: {e}"
    return None


def normalize_app_name(target: str) -> str:
    """Normalize app names to handle speech recognition variations"""
    # Remove common filler words and normalize spacing
    target = target.strip().lower()
    
    # Common speech recognition corrections
    corrections = {
        # YouTube variations
        "you tube": "youtube",
        "u tube": "youtube",
        "you two": "youtube",
        "youtube": "youtube",
        
        # Roblox variations
        "road blocks": "roblox",
        "roadblocks": "roblox",
        "row blocks": "roblox",
        "ro blocks": "roblox",
        "roblox": "roblox",
        
        # Discord variations
        "this cord": "discord",
        "discord": "discord",
        
        # Spotify variations
        "spot if i": "spotify",
        "spot a phi": "spotify",
        "spotify": "spotify",
        
        # Chrome variations
        "google chrome": "chrome",
        "chrome": "chrome",
        
        # VS Code variations
        "visual studio code": "vscode",
        "vs code": "vscode",
        "v s code": "vscode",
        "vscode": "vscode",
        
        # Common app variations
        "face book": "facebook",
        "instagram": "instagram",
        "what's app": "whatsapp",
        "whatsapp": "whatsapp",
        "steam": "steam",
        "minecraft": "minecraft",
        "mine craft": "minecraft",
    }
    
    # Direct match first
    if target in corrections:
        return corrections[target]
    
    # Try partial matches for multi-word variations
    for variation, canonical in corrections.items():
        if variation in target or target in variation:
            return canonical
    
    # Remove spaces and try again (e.g., "you tube" -> "youtube")
    no_spaces = target.replace(" ", "")
    if no_spaces in corrections:
        return corrections[no_spaces]
    
    return target


def open_application(target: str) -> str:
    system = platform.system()
    
    # Normalize the target name to handle speech recognition issues
    normalized_target = normalize_app_name(target)
    t = normalized_target.strip().lower()
    
    # Comprehensive app mappings for different platforms
    mac_map = {
        # Browsers
        "chrome": "Google Chrome",
        "google chrome": "Google Chrome",
        "safari": "Safari",
        "firefox": "Firefox",
        "edge": "Microsoft Edge",
        
        # Communication
        "discord": "Discord",
        "slack": "Slack",
        "zoom": "zoom.us",
        "teams": "Microsoft Teams",
        "skype": "Skype",
        "whatsapp": "WhatsApp",
        "telegram": "Telegram",
        
        # Media & Entertainment
        "spotify": "Spotify",
        "youtube": "YouTube",
        "netflix": "Netflix",
        "twitch": "Twitch",
        "vlc": "VLC",
        "itunes": "iTunes",
        "music": "Music",
        "tv": "TV",
        
        # Gaming
        "roblox": "Roblox",
        "steam": "Steam",
        "minecraft": "Minecraft",
        "epic games": "Epic Games Launcher",
        "epic": "Epic Games Launcher",
        
        # Development
        "vscode": "Visual Studio Code",
        "visual studio code": "Visual Studio Code",
        "xcode": "Xcode",
        "terminal": "Terminal",
        "iterm": "iTerm",
        
        # Productivity
        "textedit": "TextEdit",
        "notes": "Notes",
        "finder": "Finder",
        "calculator": "Calculator",
        "calendar": "Calendar",
        "mail": "Mail",
        "pages": "Pages",
        "numbers": "Numbers",
        "keynote": "Keynote",
        
        # Adobe & Design
        "photoshop": "Adobe Photoshop 2024",
        "illustrator": "Adobe Illustrator 2024",
        "premiere": "Adobe Premiere Pro 2024",
        "after effects": "Adobe After Effects 2024",
        "figma": "Figma",
    }
    
    win_map = {
        # Browsers
        "chrome": "chrome",
        "google chrome": "chrome",
        "edge": "msedge",
        "firefox": "firefox",
        
        # Communication
        "discord": "Discord",
        "slack": "slack",
        "zoom": "Zoom",
        "teams": "msteams",
        "skype": "skype",
        "whatsapp": "WhatsApp",
        "telegram": "Telegram",
        
        # Media & Entertainment
        "spotify": "spotify",
        "youtube": "youtube",
        "netflix": "netflix",
        "twitch": "twitch",
        "vlc": "vlc",
        
        # Gaming
        "roblox": "RobloxPlayerLauncher",
        "steam": "steam",
        "minecraft": "Minecraft",
        "epic games": "EpicGamesLauncher",
        "epic": "EpicGamesLauncher",
        
        # Development
        "vscode": "code",
        "visual studio code": "code",
        "notepad": "notepad",
        
        # System
        "explorer": "explorer",
        "calculator": "calc",
        "cmd": "cmd",
        "powershell": "powershell",
    }
    
    linux_map = {
        # Browsers
        "chrome": "google-chrome",
        "google chrome": "google-chrome",
        "firefox": "firefox",
        
        # Communication
        "discord": "discord",
        "slack": "slack",
        "zoom": "zoom",
        "telegram": "telegram",
        
        # Media & Entertainment
        "spotify": "spotify",
        "vlc": "vlc",
        
        # Gaming
        "steam": "steam",
        
        # Development
        "vscode": "code",
        "visual studio code": "code",
        "gedit": "gedit",
        
        # System
        "nautilus": "nautilus",
        "terminal": "gnome-terminal",
    }
    
    try:
        if system == "Darwin":
            app = mac_map.get(t, normalized_target)
            
            def open_mac_app():
                subprocess.Popen(["open", "-a", app])
            
            # Use threading for faster response
            thread = threading.Thread(target=open_mac_app, daemon=True)
            thread.start()
            return f"Opening {app}"
            
        elif system == "Windows":
            app = win_map.get(t, normalized_target)
            
            def open_win_app():
                subprocess.Popen([app], shell=True)
            
            # Use threading for faster response
            thread = threading.Thread(target=open_win_app, daemon=True)
            thread.start()
            return f"Opening {app}"
            
        else:
            app = linux_map.get(t, normalized_target)
            
            def open_linux_app():
                subprocess.Popen([app])
            
            # Use threading for faster response
            thread = threading.Thread(target=open_linux_app, daemon=True)
            thread.start()
            return f"Opening {app}"
            
    except Exception as e:
        return f"Couldn't open {normalized_target}: {e}"


def find_files(name_fragment: str, max_results: int = 5) -> List[str]:
    """Fast file search with threading for responsiveness"""
    name_fragment = name_fragment.lower()
    home = os.path.expanduser("~")
    
    # Prioritize common locations for faster results
    search_roots = [
        os.path.join(home, "Desktop"),
        os.path.join(home, "Downloads"),
        os.path.join(home, "Documents"),
        os.path.join(home, "Pictures"),
        # Home directory last as it's largest
        home,
    ]
    
    results: List[str] = []
    
    def search_directory(root_path: str) -> List[str]:
        """Search a single directory"""
        local_results = []
        try:
            if not os.path.exists(root_path):
                return local_results
                
            # Limit search depth for speed (max 3 levels deep)
            for dirpath, dirnames, filenames in os.walk(root_path):
                # Skip deep nested directories for speed
                level = dirpath.replace(root_path, '').count(os.sep)
                if level >= 3:
                    dirnames[:] = []  # Don't recurse deeper
                    continue
                    
                for fn in filenames:
                    if name_fragment in fn.lower():
                        local_results.append(os.path.join(dirpath, fn))
                        if len(local_results) >= max_results:
                            return local_results
        except Exception:
            pass  # Skip directories we can't access
        return local_results
    
    # Search directories in priority order, stop when we have enough results
    for root in search_roots:
        if len(results) >= max_results:
            break
        new_results = search_directory(root)
        results.extend(new_results)
        if len(results) >= max_results:
            results = results[:max_results]
            break
            
    return results


def change_volume(direction: str) -> str:
    system = platform.system()
    try:
        if system == "Darwin":
            if direction == "up":
                script = (
                    'set volume output volume (output volume of (get volume '
                    'settings) + 10) --100%'
                )
            elif direction == "down":
                script = (
                    'set volume output volume (output volume of (get volume '
                    'settings) - 10) --100%'
                )
            elif direction == "mute":
                script = 'set volume with output muted'
            else:
                return "Unsupported volume operation."
            subprocess.Popen(["osascript", "-e", script])
            return "Adjusted volume."
        elif system == "Windows":
            nircmd = os.path.join(os.getenv("SystemRoot", "C:\\Windows"), "nircmd.exe")
            if os.path.exists(nircmd):
                if direction == "up":
                    subprocess.Popen([nircmd, "changesysvolume", "2000"])
                elif direction == "down":
                    subprocess.Popen([nircmd, "changesysvolume", "-2000"])
                elif direction == "mute":
                    subprocess.Popen([nircmd, "mutesysvolume", "1"])
                return "Adjusted volume."
            return "Volume control not configured on Windows (install nircmd or pycaw)."
        else:
            if direction == "up":
                subprocess.Popen([
                    "amixer", "-D", "pulse", "sset", "Master", "10%+"
                ])
            elif direction == "down":
                subprocess.Popen([
                    "amixer", "-D", "pulse", "sset", "Master", "10%-"
                ])
            elif direction == "mute":
                subprocess.Popen([
                    "amixer", "-D", "pulse", "sset", "Master", "mute"
                ])
            return "Adjusted volume."
    except Exception as e:
        return f"Failed to change volume: {e}"


def system_command(action: str) -> str:
    """Fast system commands with threading for immediate response"""
    a = action.lower()
    
    def execute_system_cmd(cmd_list: List[str], shell: bool = False) -> None:
        """Execute system command in background"""
        try:
            subprocess.Popen(cmd_list, shell=shell)
        except Exception as e:
            print(f"System command error: {e}")
    
    if "shutdown" in a:
        if platform.system() == "Darwin":
            cmd = ["osascript", "-e",
                   'tell application "System Events" to shut down']
        elif platform.system() == "Windows":
            cmd = ["shutdown", "/s", "/t", "0"]
        else:
            cmd = ["shutdown", "-h", "now"]
        
        # Execute in background for immediate response
        thread = threading.Thread(
            target=execute_system_cmd, 
            args=(cmd, platform.system() == "Windows"), 
            daemon=True
        )
        thread.start()
        return "Shutting down."
        
    if "restart" in a or "reboot" in a:
        if platform.system() == "Darwin":
            cmd = ["osascript", "-e",
                   'tell application "System Events" to restart']
        elif platform.system() == "Windows":
            cmd = ["shutdown", "/r", "/t", "0"]
        else:
            cmd = ["shutdown", "-r", "now"]
        
        # Execute in background for immediate response
        thread = threading.Thread(
            target=execute_system_cmd,
            args=(cmd, platform.system() == "Windows"),
            daemon=True
        )
        thread.start()
        return "Restarting."
        
    if "sleep" in a:
        if platform.system() == "Darwin":
            cmd = ["pmset", "sleepnow"]
        elif platform.system() == "Windows":
            cmd = ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]
        else:
            cmd = ["systemctl", "suspend"]
        
        # Execute in background for immediate response
        thread = threading.Thread(
            target=execute_system_cmd,
            args=(cmd, platform.system() == "Windows"),
            daemon=True
        )
        thread.start()
        return "Going to sleep."
        
    # Volume commands (already fast, keep existing logic)
    if any(x in a for x in ["increase volume", "volume up", "raise volume"]):
        return change_volume("up")
    if any(x in a for x in ["decrease volume", "volume down", "lower volume"]):
        return change_volume("down")
    if "mute" in a:
        return change_volume("mute")
        
    return "Unknown system command."


def type_text(text: str) -> str:
    if pyautogui is None:
        return "Typing requires pyautogui and accessibility permissions."
    try:
        pyautogui.write(text, interval=0.02)
        return f"Typed '{text}'"
    except Exception as e:
        return f"Failed to type: {e}"


def press_key(name: str) -> str:
    if pyautogui is None:
        return "Key press requires pyautogui."
    try:
        key = name.strip().lower()
        if key in {"enter", "return"}:
            pyautogui.press("enter")
        elif key in {"tab"}:
            pyautogui.press("tab")
        elif key in {"esc", "escape"}:
            pyautogui.press("esc")
        else:
            pyautogui.press(key)
        return f"Pressed {key}"
    except Exception as e:
        return f"Failed to press key: {e}"


def handle_automation(command: str) -> Optional[str]:
    m = re.search(r"\btype\b\s+(.*)", command)
    if m:
        return type_text(m.group(1))
    m = re.search(r"press\s+([a-zA-Z0-9]+)", command)
    if m:
        return press_key(m.group(1))
    if pyautogui is not None:
        try:
            if "double click" in command:
                pyautogui.doubleClick()
                return "Double clicked"
            if "click" in command:
                pyautogui.click()
                return "Clicked"
            if "scroll up" in command:
                pyautogui.scroll(500)
                return "Scrolled up"
            if "scroll down" in command:
                pyautogui.scroll(-500)
                return "Scrolled down"
        except Exception as e:
            return f"Automation error: {e}"
    return None


def parse_and_execute(command: str) -> None:
    cmd = command.strip().lower()
    if not cmd:
        speaker.speak("Please say a command.")
        return
    
    # Fast exit - immediate response
    if any(x in cmd for x in ["quit", "exit", "stop assistant", "goodbye"]):
        speaker.speak("Goodbye!")
        # Small delay to let TTS complete, then exit
        time.sleep(0.5)
        sys.exit(0)

    # Handle application opening first (more specific than web)
    m = re.search(r"\b(open|launch|start)\b\s+(.+)", cmd)
    if m:
        target = m.group(2).strip()
        
        # Special handling for apps that could be confused with websites
        app_priority_keywords = [
            "youtube", "discord", "roblox", "spotify", "netflix",
            "twitch", "steam", "chrome", "firefox", "safari"
        ]
        
        # If it's an app priority keyword, try app first
        if any(keyword in target for keyword in app_priority_keywords):
            result = open_application(target)
            speaker.speak(result)
            return
        
        # For other "open" commands, try app first, then website fallback
        try:
            result = open_application(target)
            # If app opening failed and it looks like a website, try website
            if ("Couldn't open" in result and
                    ("." in target or "http" in target)):
                web_msg = open_website(cmd)
                if web_msg:
                    speaker.speak(web_msg)
                    return
            speaker.speak(result)
            return
        except Exception:
            # Fallback to website if app fails
            web_msg = open_website(cmd)
            if web_msg:
                speaker.speak(web_msg)
                return

    # Explicit website opening keywords
    web_keywords = [
        "go to", "open website", "open site", "visit", "browse",
        "open http", "open https"
    ]
    if any(x in cmd for x in web_keywords):
        msg = open_website(cmd)
        if msg:
            speaker.speak(msg)
            return

    if any(x in cmd for x in ["find", "search for", "locate"]):
        m = re.search(r"(find|search for|locate)\s+(.+)", cmd)
        if m:
            query = m.group(2)
            matches = find_files(query)
            if matches:
                speaker.speak(f"I found {len(matches)} match(es). Top result: {matches[0]}")
            else:
                speaker.speak("I couldn't find that file.")
            return

    system_keywords = [
        "shutdown", "restart", "reboot", "sleep", "volume", "mute"
    ]
    if any(x in cmd for x in system_keywords):
        speaker.speak(system_command(cmd))
        return

    auto_msg = handle_automation(cmd)
    if auto_msg:
        speaker.speak(auto_msg)
        return

    # AI query (last resort - make it faster)
    def handle_ai_query():
        speaker.speak("Thinking...")
        answer = ask_model(command)
        speaker.speak(answer)
        # Add significant delay after AI response to prevent echo
        time.sleep(2.0)  # Wait for TTS to fully complete
    
    # Use threading for AI queries to avoid blocking
    thread = threading.Thread(target=handle_ai_query, daemon=True)
    thread.start()
    # Wait for the AI response to complete before returning
    thread.join()


# -------------------- Hybrid input (type anytime) --------------------
STDIN_QUEUE: "queue.Queue[str]" = queue.Queue()
_STDIN_THREAD_STARTED = False


def _stdin_worker() -> None:
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            text = line.strip()
            if text:
                STDIN_QUEUE.put(text)
        except Exception:
            break


def start_stdin_listener() -> None:
    global _STDIN_THREAD_STARTED
    if _STDIN_THREAD_STARTED:
        return
    t = threading.Thread(target=_stdin_worker, daemon=True)
    t.start()
    _STDIN_THREAD_STARTED = True


def mic_loop(recognizer: sr.Recognizer, microphone: sr.Microphone) -> None:
    speaker.speak(
        (
            f"Assistant ready. Say '{WAKE_WORD}' to activate. "
            "You can also type commands anytime."
        )
    )
    consecutive_errors = 0
    max_consecutive_errors = 5
    
    while True:
        # Handle any typed commands waiting in the queue
        while not STDIN_QUEUE.empty():
            typed_cmd = STDIN_QUEUE.get()
            print(f"You (typed): {typed_cmd}")
            parse_and_execute(typed_cmd)
            
        print("Listening for wake word...")
        heard = recognize_speech(
            recognizer,
            microphone,
            timeout=WAKE_TIMEOUT,
            phrase_time_limit=WAKE_PHRASE_LIMIT,
            speak_on_fail=False,
            log_on_fail=False,  # Reduce logging noise
        )
        
        if not heard:
            consecutive_errors += 1
            if consecutive_errors >= max_consecutive_errors:
                error_msg = (
                    f"Too many consecutive audio errors "
                    f"({consecutive_errors}). Trying to recover..."
                )
                print(error_msg)
                speaker.speak(
                    "Audio issues detected. Trying to reset microphone..."
                )
                # Try to reinitialize the microphone
                try:
                    time.sleep(1)  # Brief pause
                    # Reset recognizer settings
                    recognizer.energy_threshold = 50
                    recognizer.dynamic_energy_threshold = False
                    consecutive_errors = 0
                    speaker.speak("Audio reset complete. Please try again.")
                except Exception as e:
                    print(f"Audio recovery failed: {e}")
                    speaker.speak(
                        "Audio recovery failed. Switching to chat mode."
                    )
                    typed_loop("fallback")
                    return
            continue
            
        consecutive_errors = 0  # Reset error counter on successful recognition
        if matches_wake_word(heard):
            # If wake word plus command in one utterance, execute directly
            pattern = re.compile(
                rf"(?:^|\b){re.escape(WAKE_WORD)}[\s,:-]*(.*)"
            )
            m = pattern.search(heard)
            if m:
                inline_cmd = m.group(1).strip()
                if inline_cmd:
                    print(f"Inline command after wake word: {inline_cmd}")
                    parse_and_execute(inline_cmd)
                    continue

            # Otherwise, prompt for the command as a second utterance
            speaker.speak("I'm listening. What's your command?")
            # Reduced delay to make system more responsive
            time.sleep(0.5)
            
            # Enter continuous conversation mode
            conversation_mode(recognizer, microphone)


def conversation_mode(
    recognizer: sr.Recognizer, microphone: sr.Microphone
) -> None:
    """Continuous conversation mode - no wake word needed after activation"""
    speaker.speak(
        "I'm now in conversation mode. Just speak your commands. "
        "Say 'sleep' to go back to wake word mode, or 'exit' to quit."
    )
    
    while True:
        try:
            print("Listening for command...")
            command = recognize_speech(
                recognizer,
                microphone,
                timeout=COMMAND_TIMEOUT,
                phrase_time_limit=COMMAND_PHRASE_LIMIT,
                speak_on_fail=False,  # Don't speak on failure to avoid spam
            )
            
            if command:
                # More precise filter for TTS echo - avoid blocking legitimate questions
                cmd_lower = command.lower()
                
                # Only filter very specific TTS phrases, not general words
                tts_phrases = [
                    "what's your command", "whats your command",
                    "i'm listening", "im listening", "i am listening",
                    "thinking", "please try again",
                    "conversation mode", "speak your commands",
                    "going back to wake word mode", "say hi to activate"
                ]
                
                # Only filter if command matches complete response patterns
                response_patterns = [
                    "has been serving as the prime minister",
                    "since may 2014",
                    "does not have a capital it is a city itself",
                    "the capital of france where paris is located",
                    "holds supreme power and authority over a kingdom",
                    "typically a king is a male ruler"
                ]
                
                # Skip only very specific TTS echo phrases
                if any(phrase in cmd_lower for phrase in tts_phrases):
                    print(f"Ignoring TTS echo: {command}")
                    continue
                
                # Skip only if command exactly matches full response patterns
                if any(pattern in cmd_lower for pattern in response_patterns):
                    print(f"Ignoring AI response echo: {command}")
                    continue
                
                # Only skip extremely long commands (likely full AI responses)
                if len(command.split()) > 12:
                    print(f"Ignoring long response echo: {command}")
                    continue
                
                # Check for sleep command to exit conversation mode
                sleep_commands = ["sleep", "go to sleep", "wake word mode"]
                exit_commands = ["quit", "exit", "stop assistant", "goodbye"]
                
                if any(x in cmd_lower for x in sleep_commands):
                    speaker.speak("Going back to wake word mode. Say 'hi' to activate.")
                    return
                
                # Handle exit commands in conversation mode
                if any(x in cmd_lower for x in exit_commands):
                    speaker.speak("Goodbye!")
                    time.sleep(0.5)
                    sys.exit(0)
                    
                print(f"Command: {command}")
                
                # Execute command with error protection
                try:
                    parse_and_execute(command)
                except Exception as e:
                    print(f"Command execution error: {e}")
                    speaker.speak("Sorry, there was an error processing that command.")
                
                # Wait longer after any response to ensure TTS completes
                print("Waiting for response to complete...")
                time.sleep(2.5)  # Longer delay to prevent echo pickup
            # If no command detected, just continue listening without timeout
                
        except KeyboardInterrupt:
            speaker.speak("Conversation mode interrupted. Going back to wake word mode.")
            return
        except Exception as e:
            print(f"Conversation mode error: {e}")
            # Don't exit on errors, just continue trying
            speaker.speak("Sorry, I had an issue. Let me try again.")
            # Brief recovery pause
            time.sleep(1.0)
            continue


def typed_loop(mode: str = "fallback") -> None:
    if mode == "chat":
        speaker.speak("Chat mode. Type commands. Type 'exit' to quit.")
    else:
        speaker.speak(
            "Microphone unavailable. Type your commands here. "
            "Type 'exit' to quit."
        )
    while True:
        try:
            command = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            command = "exit"
        if not command:
            continue
        parse_and_execute(command)


def choose_microphone(
    preferred_index: Optional[int] = None,
    non_interactive: bool = False,
) -> Optional[sr.Microphone]:
    """Choose a microphone device.

    If preferred_index is provided, attempt to use it. If non_interactive is True,
    avoid prompting and default to index 0 when not provided.
    Returns None to indicate fallback to chat mode when user selects 'c'.
    """
    # If a specific device index is requested, try it first
    if preferred_index is not None:
        try:
            names = sr.Microphone.list_microphone_names()
            choice_name = (
                names[preferred_index]
                if 0 <= preferred_index < len(names)
                else "?"
            )
            print(f"Using microphone index {preferred_index}: {choice_name}")
        except Exception:
            print(f"Using microphone index {preferred_index}")
        try:
            # Try to create microphone with Core Audio workarounds
            mic = sr.Microphone(device_index=preferred_index)
            # Test the microphone briefly to catch early errors
            recognizer_test = sr.Recognizer()
            recognizer_test.energy_threshold = 50
            recognizer_test.dynamic_energy_threshold = False
            try:
                with mic as source:
                    recognizer_test.adjust_for_ambient_noise(source, duration=0.2)
                print("Microphone test successful")
                return mic
            except Exception as test_error:
                print(f"Microphone test failed: {test_error}")
                if "what" in str(test_error).lower() or "auhal" in str(test_error).lower():
                    print("Core Audio error detected. Trying fallback approach...")
                    # Try with different settings or fallback to default device
                    try:
                        mic_fallback = sr.Microphone(device_index=0)  # Default device
                        print("Falling back to default microphone (index 0)")
                        return mic_fallback
                    except Exception:
                        pass
                if non_interactive:
                    return None
                # fall through to interactive chooser
        except Exception as e:
            print(f"Failed to open device {preferred_index}: {e}")
            if non_interactive:
                return None
            # fall through to interactive chooser
    try:
        names = sr.Microphone.list_microphone_names()
        if non_interactive:
            # Default to first device in non-interactive mode
            idx = 0
            try:
                name = names[idx]
            except Exception:
                name = "?"
            print(f"Using default microphone index {idx}: {name}")
            return sr.Microphone(device_index=idx)
        print("Available microphones:")
        for i, mic_name in enumerate(names):
            print(f"[{i}] {mic_name}")
        print(
            "Options: Enter a device number to use voice, press Enter for "
            "default, or type 'c' to chat mode, 'q' to quit."
        )
        selection = input(
            "Your choice (index | Enter | c | q): "
        ).strip().lower()
        if selection in {"c", "chat", "t"}:  # 't' for backward compatibility
            return None  # Switch to typed chat mode
        if selection in {"q", "quit", "exit"}:
            speaker.speak("Exiting assistant. Bye!")
            sys.exit(0)
        idx = int(selection) if selection else 0
        return sr.Microphone(device_index=idx)
    except Exception as e:
        print(f"Microphone initialization error: {e}")
        return None


def list_mics() -> None:
    try:
        names = sr.Microphone.list_microphone_names()
        print("SpeechRecognition devices:")
        for i, mic_name in enumerate(names):
            print(f"[{i}] {mic_name}")
    except Exception as e:
        print(f"Microphone list error: {e}")
    # Detailed PyAudio view
    list_input_devices_detailed()


def list_input_devices_detailed() -> None:
    print("Input devices (detailed):")
    if pyaudio_lib is None:
        print("(PyAudio not available for detailed listing)")
        return
    try:
        pa = pyaudio_lib.PyAudio()
        count = pa.get_device_count()
        for i in range(count):
            try:
                info = pa.get_device_info_by_index(i)
                if info.get("maxInputChannels", 0) > 0:
                    name = info.get("name", "?")
                    rate = info.get("defaultSampleRate", "?")
                    print(f"[{i}] {name}  | inputs={int(info['maxInputChannels'])}  | rate={rate}")
            except Exception:
                continue
        pa.terminate()
    except Exception as e:
        print(f"Device listing error: {e}")


def _rms_level_from_raw(raw: bytes, sample_width: int) -> float:
    if sample_width == 2:
        try:
            arr = array.array('h', raw)
            if sys.byteorder == 'big':
                arr.byteswap()
            # RMS
            if not arr:
                return 0.0
            s = sum(int(x) * int(x) for x in arr)
            return (s / float(len(arr))) ** 0.5
        except Exception:
            pass
    # Fallback: average absolute byte value
    if not raw:
        return 0.0
    return sum(abs(b - 128) for b in raw) / float(len(raw))


def mic_monitor(
    recognizer: sr.Recognizer,
    microphone: sr.Microphone,
    seconds: float = 6.0,
    chunk: float = 0.5
) -> None:
    try:
        with microphone as source:
            print("Calibrating mic (1s)...")
            recognizer.adjust_for_ambient_noise(source, duration=1.0)
            sw = 2
            try:
                sw = source.SAMPLE_WIDTH  # type: ignore[attr-defined]
            except Exception:
                sw = 2
            print("Monitoring levels (speak now)...")
            n = int(max(1, seconds / max(0.1, chunk)))
            for i in range(n):
                try:
                    audio = recognizer.record(source, duration=chunk)
                except Exception as e:
                    print(f"record() error: {e}")
                    break
                raw = b""
                try:
                    raw = audio.get_raw_data()
                except Exception:
                    pass
                level = _rms_level_from_raw(raw, sw)
                print(f"[{i+1}/{n}] level={level:.1f} size={len(raw)} bytes")
                if AUDIO_DEBUG:
                    try:
                        import wave
                        ts = int(time.time() * 1000)
                        path = f"/tmp/assistant_monitor_{ts}.wav"
                        wav_data = audio.get_wav_data(
                            convert_rate=16000, convert_width=2
                        )
                        with wave.open(path, "wb") as wf:
                            wf.setnchannels(1)
                            wf.setsampwidth(2)
                            wf.setframerate(16000)
                            wf.writeframes(wav_data)
                        print(f"[AUDIO_DEBUG] Saved: {path}")
                    except Exception as e:
                        print(f"[AUDIO_DEBUG] Save failed: {e}")
    except Exception as e:
        print(f"Mic monitor error: {e}")


def mic_quick_test(
    recognizer: sr.Recognizer,
    microphone: sr.Microphone,
    trials: int = 5,
) -> None:
    """Capture a few utterances and print results for audio debugging."""
    try:
        with microphone as source:
            print("Calibrating mic (1s)...")
            recognizer.adjust_for_ambient_noise(source, duration=1.0)
            print("Calibrated.")
            thr = getattr(recognizer, "energy_threshold", "n/a")
            print(f"Energy threshold: {thr}")
    except Exception as e:
        print(f"Calibration error: {e}")
    for i in range(1, trials + 1):
        print(f"\nTrial {i}/{trials} — say something (e.g., '{WAKE_WORD}')...")
        heard = recognize_speech(
            recognizer,
            microphone,
            timeout=WAKE_TIMEOUT,
            phrase_time_limit=WAKE_PHRASE_LIMIT,
            speak_on_fail=False,
        )
        if heard:
            print(f"Heard: {heard}")
            matched = matches_wake_word(heard)
            print(f"Wake match: {'YES' if matched else 'no'}")
        else:
            print("(No speech detected or not understood)")


def main() -> None:
    global WAKE_WORD
    parser = argparse.ArgumentParser(description="Voice/Text Assistant")
    parser.add_argument(
        "--mode",
        choices=["voice", "chat"],
        default=os.getenv("ASSISTANT_MODE", "voice"),
        help="Run in voice (default) or chat (text) mode.",
    )
    parser.add_argument(
        "--wake-word",
        dest="wake_word",
        default=os.getenv("ASSISTANT_WAKE_WORD", WAKE_WORD),
        help="Override the wake word in voice mode.",
    )
    parser.add_argument(
        "--test-mic",
        action="store_true",
        help="Run a quick microphone test and exit.",
    )
    parser.add_argument(
        "--list-mics",
        action="store_true",
        help="List available microphone devices and exit.",
    )
    parser.add_argument(
        "--device-index",
        type=int,
        default=None,
        help="Use this microphone device index (non-interactive).",
    )
    parser.add_argument(
        "--monitor-mic",
        action="store_true",
        help="Show a live audio-level meter for the selected mic and exit.",
    )
    args = parser.parse_args()

    WAKE_WORD = args.wake_word.lower()
    # Decide model backend automatically:
    # OpenAI if key present, otherwise Ollama if available
    init_backend()

    if args.list_mics:
        list_mics()
        return

    if args.test_mic:
        # Mic test mode
        recognizer = sr.Recognizer()
        microphone = choose_microphone(
            preferred_index=args.device_index,
            non_interactive=args.device_index is not None
        )
        if microphone is None:
            print("Mic test: switched to chat mode or no mic chosen.")
            return
        try:
            recognizer.dynamic_energy_threshold = True
            recognizer.pause_threshold = 0.6
            recognizer.non_speaking_duration = 0.3
            mic_quick_test(recognizer, microphone, trials=5)
        except Exception as e:
            print(f"Mic test error: {e}")
        return

    if args.monitor_mic:
        recognizer = sr.Recognizer()
        microphone = choose_microphone(
            preferred_index=args.device_index,
            non_interactive=args.device_index is not None
        )
        if microphone is None:
            print("Mic monitor: no mic selected.")
            return
        try:
            recognizer.dynamic_energy_threshold = True
            recognizer.pause_threshold = 0.6
            recognizer.non_speaking_duration = 0.3
            mic_monitor(recognizer, microphone, seconds=8.0, chunk=0.5)
        except Exception as e:
            print(f"Mic monitor error: {e}")
        return

    if args.mode == "chat":
        typed_loop(mode="chat")
        return

    recognizer = sr.Recognizer()
    microphone = choose_microphone(
        preferred_index=args.device_index,
        non_interactive=args.device_index is not None
    )
    if microphone is None:
        typed_loop()
        return
    try:
        # Start typed input listener so user can type anytime during voice mode
        start_stdin_listener()
        # Tune recognizer for better wake word detection
        # Use fixed threshold for consistency
        recognizer.dynamic_energy_threshold = False
        recognizer.pause_threshold = 0.8
        recognizer.non_speaking_duration = 0.5
        # Set a low initial energy threshold for quiet environments
        recognizer.energy_threshold = 50
        # Do an initial longer calibration once
        try:
            with microphone as source:
                print("Calibrating for ambient noise...")
                recognizer.adjust_for_ambient_noise(source, duration=1.0)
                print("Calibrated.")
                thr = getattr(recognizer, "energy_threshold", "n/a")
                print(f"Energy threshold: {thr}")
                # Keep threshold reasonable for wake word detection
                has_threshold = hasattr(recognizer, 'energy_threshold')
                if has_threshold and recognizer.energy_threshold > 200:
                    recognizer.energy_threshold = 100
                    print(f"Capped energy threshold to: "
                          f"{recognizer.energy_threshold}")
                elif has_threshold and recognizer.energy_threshold < 30:
                    recognizer.energy_threshold = 50
                    print(f"Raised energy threshold to: "
                          f"{recognizer.energy_threshold}")
        except Exception as e:
            print(f"Calibration skipped: {e}")
        mic_loop(recognizer, microphone)
    except KeyboardInterrupt:
        speaker.speak("Exiting. Goodbye!")
    except Exception as e:
        print(f"Fatal error: {e}")
        speaker.speak("An unexpected error occurred. Switching to typed mode.")
        typed_loop()


if __name__ == "__main__":
    main()
