"""
PROSPA Text-to-Speech
Uses pyttsx3 (offline) with edge-tts as optional upgrade.
"""

import threading
import random
from typing import Callable, Optional

from utils.config import TTS_RATE, TTS_VOLUME
from utils.logger import get_logger

logger = get_logger("text_to_speech")


class Speaker:
    """Thread-safe TTS engine. Supports pyttsx3 and edge-tts."""

    def __init__(self, engine: str = "pyttsx3"):
        self._lock        = threading.Lock()
        self._stop_event  = threading.Event()
        self._engine_name = engine
        self._engine      = None
        self._init_engine()

    # ──────────────────────────────────────────────────────────────
    def _init_engine(self):
        if self._engine_name == "pyttsx3":
            self._init_pyttsx3()
        elif self._engine_name == "edge-tts":
            logger.info("edge-tts selected. Speak calls will be async.")
        else:
            logger.warning(f"Unknown TTS engine '{self._engine_name}'. Falling back to pyttsx3.")
            self._init_pyttsx3()

    def _init_pyttsx3(self):
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
            self._engine.setProperty("rate",   TTS_RATE)
            self._engine.setProperty("volume", TTS_VOLUME)

            # Pick a natural-sounding voice (prefer English)
            voices = self._engine.getProperty("voices")
            for voice in voices:
                if "english" in voice.name.lower() or "en" in voice.id.lower():
                    self._engine.setProperty("voice", voice.id)
                    break

            logger.info("pyttsx3 TTS engine initialised.")
        except ImportError:
            logger.error("pyttsx3 not installed. Run: pip install pyttsx3")
        except Exception as e:
            logger.error(f"pyttsx3 init failed: {e}")

    # ──────────────────────────────────────────────────────────────
    def speak(
        self,
        text: str,
        on_level: Optional[Callable[[float], None]] = None,
        on_done: Optional[Callable[[], None]] = None,
    ) -> Optional[threading.Thread]:
        """
        Speak text. Thread-safe. Interrupts any ongoing speech.
        Optional on_level(0..1) is called from the speak thread for UI meters.
        Optional on_done() is called from the speak thread when playback finishes (or stops).
        Returns the worker thread so callers can join() and wait until playback ends.
        """
        if not text or not text.strip():
            if on_done:
                try:
                    on_done()
                except Exception:
                    logger.exception("on_done failed (empty speak)")
            return None

        logger.info(f"Speaking: {text[:80]}")
        self._stop_event.set()   # interrupt current speech

        def _speak():
            self._stop_event.clear()
            pulse_stop = threading.Event()

            def _pulse():
                while not pulse_stop.wait(timeout=0.09):
                    if self._stop_event.is_set():
                        break
                    if on_level:
                        on_level(min(1.0, 0.35 + random.random() * 0.55))

            pulse = threading.Thread(target=_pulse, daemon=True)
            if on_level:
                on_level(0.2)
                pulse.start()
            try:
                with self._lock:
                    if self._engine_name == "pyttsx3" and self._engine:
                        self._speak_pyttsx3(text)
                    elif self._engine_name == "edge-tts":
                        import asyncio
                        asyncio.run(self._speak_edge(text))
                    else:
                        print(f"[PROSPA]: {text}")   # fallback
            finally:
                pulse_stop.set()
                if on_level:
                    on_level(0.0)
                if on_done:
                    try:
                        on_done()
                    except Exception:
                        logger.exception("on_done failed")

        t = threading.Thread(target=_speak, daemon=True)
        t.start()
        return t

    def _speak_pyttsx3(self, text: str):
        try:
            self._engine.say(text)
            self._engine.runAndWait()
        except Exception as e:
            logger.error(f"pyttsx3 speak error: {e}")

    async def _speak_edge(self, text: str):
        try:
            import edge_tts
            import tempfile, subprocess
            tts = edge_tts.Communicate(text, voice="en-US-GuyNeural")
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                tmp = f.name
            await tts.save(tmp)
            subprocess.run(["ffplay", "-nodisp", "-autoexit", tmp],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            logger.error(f"edge-tts speak error: {e}")

    # ──────────────────────────────────────────────────────────────
    def stop(self):
        """Stop any ongoing speech."""
        self._stop_event.set()
        if self._engine:
            try:
                self._engine.stop()
            except Exception:
                pass
