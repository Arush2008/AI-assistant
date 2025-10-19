# AI Assistant (Cross-Platform)

Voice-activated AI assistant that listens for a wake word, executes local
automation (apps, websites, files, system controls), and answers questions via
OpenAI GPT. Runs on macOS, Windows, and Linux.

## Features
- Wake word detection (always listening)
- Speech-to-Text with `speech_recognition`
- Text-to-Speech with `pyttsx3` (local, offline)
- Open websites and applications
- File search in common folders
- System commands (shutdown, restart, sleep, volume)
- UI automation via `pyautogui` (typing, pressing keys, clicking)
- GPT fallback for Q&A (speaks the answer)
- Typed-input fallback if mic is unavailable

## Requirements
- Python 3.9+
- Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
- Set your OpenAI API key (optional for GPT Q&A):
   ```bash
   export OPENAI_API_KEY="sk-..."   # macOS/Linux (zsh/bash)
   setx OPENAI_API_KEY "sk-..."     # Windows PowerShell
   ```

   Or create a `.env` file (copy from `.env.example`) and add:
   ```env
   OPENAI_API_KEY=sk-...
   ASSISTANT_GPT_MODEL=gpt-4o-mini
   ASSISTANT_MODEL_BACKEND=openai
   ```

### Use a local LLM instead of APIs (Ollama)
Run fully local with Ollama:
1. Install Ollama: https://ollama.com
2. Start the Ollama server (it usually runs automatically after install)
3. Pull a model (examples):
   ```bash
   ollama pull llama3.1:8b
   # or
   ollama pull mistral
   ```
4. Configure the assistant to use Ollama:
   ```bash
   export ASSISTANT_MODEL_BACKEND=ollama
   export ASSISTANT_OLLAMA_MODEL="llama3.1:8b"  # or your chosen model
   export OLLAMA_HOST="http://localhost:11434"  # default
   ```
5. Run `python main.py` as usual. GPT API is not required in this mode.

### macOS permissions
- Microphone: System Settings → Privacy & Security → Microphone → allow your
   terminal/IDE (e.g., Terminal, iTerm, VS Code).
- Accessibility (for automation): System Settings → Privacy & Security →
   Accessibility → allow your terminal/IDE.

### Windows notes
- Some system commands (volume) may require extra tools like `nircmd` or
   libraries like `pycaw`.

### Linux notes
- Volume control uses `amixer` (PulseAudio). Ensure it is installed and
   working. File paths and package names may vary by distro.

## Run
```bash
python main.py
```

You’ll be prompted to select a microphone. Enter a number, press Enter for the
default, or type `t` to switch to typed commands.

Default wake word: `hi assistant`

Run in text-only chat mode:
```bash
python main.py --mode chat
```

Tip: If you don't set `OPENAI_API_KEY`, you can still use a local model by setting:
```bash
export ASSISTANT_MODEL_BACKEND=ollama
```
Make sure Ollama is installed and running, and that you've pulled a model like `llama3.1:8b`.

## Example commands
- "hi assistant, open Chrome"
- "hi assistant, go to YouTube"
- "hi assistant, find resume"
- "hi assistant, type hello world"
- "hi assistant, what's 25 times 12?"
- "hi assistant, shutdown the computer" (use with care)

## Extending
The command routing lives in `parse_and_execute()` in `main.py`. Add new
patterns and handlers there. For automation, see `handle_automation()`.

## Troubleshooting
- If voice doesn't work, use typed mode by entering `t` when prompted.
- On macOS, ensure your terminal/IDE has Microphone and Accessibility access.
- If `pyautogui` actions fail, re-check Accessibility permissions.
- If GPT answers don't work, confirm `OPENAI_API_KEY` is set.
- On Windows, for volume commands, install `nircmd` or use other libraries.
