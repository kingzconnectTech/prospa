"""
PROSPA — Production AI System Assistant
Main entry point. Ties together voice, brain, and router.

Run:
    python main.py                  # voice mode with GUI panel (default)
    python main.py --no-gui         # voice mode without panel (headless)
    python main.py --text           # text-only mode (no microphone)
    python main.py --text --once    # single command then exit
"""

import sys
import os
import signal
import threading
import argparse

# Make sure imports resolve from project root
sys.path.insert(0, os.path.dirname(__file__))

from core.brain import Brain
from core.router import route
from core.text_to_speech import Speaker
from utils.logger import get_logger
from utils.config import WAKE_WORD

logger = get_logger("prospa.main")

# ── Global state (headless / text mode) ────────────────────────────────────
_brain = Brain()
_speaker = Speaker(engine="pyttsx3")
_stop_event = threading.Event()


# ── Core pipeline ──────────────────────────────────────────────────────────

def process_command(text: str):
    """Full pipeline: text → brain → router → speak."""
    logger.info(f"Command: {text}")
    _speaker.stop()

    action_data = _brain.process(text)
    if not action_data:
        _speaker.speak("Something went wrong. Please try again.")
        return

    response = route(action_data)
    logger.info(f"Response: {response}")
    _speaker.speak(response)


def on_wake():
    _speaker.speak("Yes, I'm listening.")


def on_command(text: str):
    process_command(text)


# ── Voice mode ─────────────────────────────────────────────────────────────

def run_voice_mode_headless():
    """Voice without tkinter (no panel)."""
    from core.speech_to_text import Transcriber
    from core.listener import Listener

    logger.info("Initialising voice subsystem (headless)…")
    transcriber = Transcriber()
    listener = Listener(transcriber, on_command=on_command, on_wake=on_wake)

    _speaker.speak(
        f"PROSPA online. Say '{WAKE_WORD}' to give me a command."
    )
    listener.start()

    try:
        _stop_event.wait()
    except KeyboardInterrupt:
        _stop_event.set()
    finally:
        listener.stop()
        _speaker.stop()
        logger.info("PROSPA shut down cleanly.")


def run_voice_mode():
    from ui.panel import run_voice_gui

    run_voice_gui()


# ── Text mode ──────────────────────────────────────────────────────────────

def run_text_mode(once: bool = False):
    print("\n" + "=" * 60)
    print("  PROSPA — Text Mode")
    print("  Type your command and press Enter.")
    print("  Commands: 'quit' | 'clear' (reset context) | 'exit'")
    print("=" * 60 + "\n")

    while not _stop_event.is_set():
        try:
            text = input("You › ").strip()
        except (EOFError, KeyboardInterrupt):
            _stop_event.set()
            break

        if not text:
            continue
        if text.lower() in ("quit", "exit"):
            _stop_event.set()
            break
        if text.lower() == "clear":
            _brain.clear_context()
            print("Context cleared.\n")
            continue

        action_data = _brain.process(text)
        if action_data:
            response = route(action_data)
            print(f"\nPROSPA › {response}\n")
        else:
            print("\nPROSPA › Error processing command.\n")

        if once:
            break

    logger.info("PROSPA text mode exit.")


# ── Signal handling ────────────────────────────────────────────────────────

def _shutdown(sig, frame):
    logger.info(f"Signal {sig} received — shutting down.")
    _stop_event.set()
    sys.exit(0)


signal.signal(signal.SIGINT, _shutdown)
signal.signal(signal.SIGTERM, _shutdown)


# ── Entry point ────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="PROSPA AI System Assistant")
    parser.add_argument("--text", action="store_true", help="Run in text-only mode")
    parser.add_argument("--once", action="store_true", help="Process a single command then exit (text mode)")
    parser.add_argument(
        "--no-gui",
        action="store_true",
        help="Voice mode without the control panel (headless / console only)",
    )
    args = parser.parse_args()

    logger.info("=" * 50)
    logger.info("  PROSPA  v1.0  —  Starting up")
    logger.info("=" * 50)

    if args.text:
        run_text_mode(once=args.once)
    elif args.no_gui:
        run_voice_mode_headless()
    else:
        run_voice_mode()


if __name__ == "__main__":
    main()
