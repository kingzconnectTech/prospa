"""
PROSPA Configuration Manager
Centralised settings for all modules.
"""

import os
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).resolve().parent.parent
WORKSPACE  = BASE_DIR / "workspace"
LOG_DIR    = BASE_DIR / "logs"
MEMORY_DIR = BASE_DIR / "memory"

WORKSPACE.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)
MEMORY_DIR.mkdir(exist_ok=True)

MEMORY_FILE = MEMORY_DIR / "history.json"

# ── Ollama ─────────────────────────────────────────────────────────────────
OLLAMA_HOST  = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_TIMEOUT = 600  # raise to 10 minutes for slow hardware
# Keep model loaded between requests (avoids cold reload latency).
OLLAMA_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "15m")
# Smaller ctx / shorter max output = faster prefill and decode for JSON commands.
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "2048"))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "400"))

# ── Wake word ──────────────────────────────────────────────────────────────
WAKE_WORD = "hey prospa"
# Wake window: balance speed vs fitting "hey prospa + command" in one clip.
WAKE_WINDOW_SECONDS = float(os.getenv("WAKE_WINDOW_SECONDS", "3.2"))
# Headless: pause after wake TTS starts (non-blocking) before recording follow-up command.
WAKE_RECORD_DELAY_SECONDS = float(os.getenv("WAKE_RECORD_DELAY_SECONDS", "1.35"))
# GUI: no wake TTS (avoids Tk/COM deadlock); short gap only before recording.
GUI_WAKE_RECORD_DELAY_SECONDS = float(os.getenv("GUI_WAKE_RECORD_DELAY_SECONDS", "0.35"))
# Skip Whisper on wake window if average mic level is below this (reduces silence hallucinations / "Prosper" loops).
WAKE_MIN_AVG_RMS = int(os.getenv("WAKE_MIN_AVG_RMS", "120"))

# ── Whisper (faster-whisper) ───────────────────────────────────────────────
WHISPER_MODEL     = os.getenv("WHISPER_MODEL", "base")   # base = faster; small for accuracy
WHISPER_DEVICE    = os.getenv("WHISPER_DEVICE", "cpu")   # cpu | cuda
WHISPER_COMPUTE   = os.getenv("WHISPER_COMPUTE", "int8")  # int8 | float16 | float32
WHISPER_LANGUAGE  = os.getenv("WHISPER_LANGUAGE", "en")
# 3 = faster than 5; 1 = greedy (fastest).
WHISPER_BEAM_SIZE = int(os.getenv("WHISPER_BEAM_SIZE", "3"))
WHISPER_VAD_FILTER = os.getenv("WHISPER_VAD_FILTER", "1").lower() in ("1", "true", "yes", "on")
# Nudges the model toward assistant / PC vocabulary (helps "PROSPA", app names).
WHISPER_INITIAL_PROMPT = os.getenv(
    "WHISPER_INITIAL_PROMPT",
    "Voice commands for assistant PROSPA on Windows. Apps: Notepad, VS Code, Chrome.",
)

# ── Audio recording ────────────────────────────────────────────────────────
SAMPLE_RATE        = 16_000
CHANNELS           = 1
SILENCE_THRESHOLD  = int(os.getenv("SILENCE_THRESHOLD", "400"))   # RMS; lower = less likely to clip quiet speech
SILENCE_DURATION   = float(os.getenv("SILENCE_DURATION", "1.35"))  # shorter pause = snappier end-of-command
MAX_RECORD_SECONDS = int(os.getenv("MAX_RECORD_SECONDS", "30"))

# ── TTS ────────────────────────────────────────────────────────────────────
TTS_RATE   = 175    # words per minute (pyttsx3)
TTS_VOLUME = 1.0

# ── Action whitelist ───────────────────────────────────────────────────────
ALLOWED_ACTIONS = {
    # System
    "open_app", "close_app", "shutdown_pc", "restart_pc",
    "get_time", "get_system_info", "get_battery_info", "open_url",
    # Coding
    "generate_code", "create_project", "refactor_code",
    "debug_code", "explain_code", "run_script",
    # File
    "create_file", "read_file", "update_file", "append_to_file", "delete_file", "create_folder", "list_dir",
    # General
    "chat", "unknown",
}
