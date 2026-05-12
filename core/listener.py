"""
PROSPA Listener
Continuous microphone capture with wake-word detection and silence detection.
Uses PyAudio for low-level audio access.
"""

import audioop
import re
import threading
import time
import wave
from typing import Callable, Optional

from utils.config import (
    SAMPLE_RATE,
    CHANNELS,
    SILENCE_THRESHOLD,
    SILENCE_DURATION,
    MAX_RECORD_SECONDS,
    WAKE_WORD,
    WAKE_WINDOW_SECONDS,
    WAKE_RECORD_DELAY_SECONDS,
    WAKE_MIN_AVG_RMS,
)
from utils.logger import get_logger

logger = get_logger("listener")

# Strip common wake phrases so "hey prospa, open notepad" → "open notepad"
_WAKE_PREFIX = re.compile(
    r"^\s*(hey|hay|hi|okay|ok|yo)\s*[,!.]?\s*(prospa|prosper|pro\s*spa)\s*[,!.:]?\s*",
    re.IGNORECASE,
)
_WAKE_NAME_ONLY = re.compile(
    r"^\s*(prospa|prosper|pro\s*spa)\s*[,!.:]?\s*",
    re.IGNORECASE,
)


_WAKE_GREETING = re.compile(
    r"\b(hey|hay|hello|hi|yo|okay|ok)\b",
    re.IGNORECASE,
)
_PROSPER_WORD = re.compile(r"\bprosper\b", re.IGNORECASE)
_PROSPA_FLEX = re.compile(r"pro\s*spa", re.IGNORECASE)


def _wake_word_detected(text: Optional[str]) -> bool:
    """
    True if transcript likely contains the wake.
    Tight matching avoids Whisper silence hallucinations ("Prosper…") re-triggering the loop.
    """
    if not text or len(text.strip()) < 2:
        return False
    t = text.strip()
    tl = t.lower()
    compact = re.sub(r"[\s,.!?]+", "", tl)

    # Primary: "prospa" or "pro spa" (spacing errors)
    if "prospa" in compact or _PROSPA_FLEX.search(t):
        return True

    # "prosper" only with a clear greeting word (no loose "hi " / "a " substring matches)
    if _PROSPER_WORD.search(t) and _WAKE_GREETING.search(t):
        return True

    return False


def _command_after_wake(text: str) -> str:
    """Remove wake prefix; return remainder as the user command if any."""
    s = text.strip()
    s = _WAKE_PREFIX.sub("", s)
    if len(s.strip()) < 2:
        s = _WAKE_NAME_ONLY.sub("", text.strip())
    return s.strip()

CHUNK      = 1024          # frames per buffer
FORMAT     = None          # set after pyaudio import (paInt16)

_RMS_CAP = 8000.0


def _rms_to_level(rms: int) -> float:
    return max(0.0, min(1.0, float(rms) / _RMS_CAP))


def _avg_rms_pcm(pcm: bytes, sample_width: int = 2) -> float:
    """Mean RMS across CHUNK-sized slices (matches capture loop)."""
    if not pcm or len(pcm) < sample_width:
        return 0.0
    step = CHUNK * sample_width
    total = 0.0
    n = 0
    for i in range(0, len(pcm), step):
        chunk = pcm[i : i + step]
        if len(chunk) < sample_width:
            break
        total += float(audioop.rms(chunk, sample_width))
        n += 1
    return total / max(1, n)


def _scrub_wake_echo(text: str) -> str:
    """Remove repeated assistant-name chatter Whisper often appends to commands."""
    s = text.strip()
    for _ in range(5):
        prev = s
        s = re.sub(
            r"(?i)^\s*(hey\s+)?(prospa|prosper|pro\s+spa)\s*[,!.?:]*\s*",
            "",
            s,
        ).strip()
        s = re.sub(r"(?i)\s+(prospa|prosper)\s*\.?\s*$", "", s).strip()
        if s == prev:
            break
    return s


class Listener:
    """
    Runs a background thread that:
    1. Captures mic audio continuously.
    2. Transcribes small 3-second windows to detect the wake word.
    3. Once activated, records until silence → fires on_command(audio_bytes).
    """

    def __init__(
        self,
        transcriber,
        on_command: Callable[[str], None],
        on_wake: Optional[Callable] = None,
        on_state: Optional[Callable[[str], None]] = None,
        on_level: Optional[Callable[[float], None]] = None,
        command_busy: Optional[threading.Event] = None,
        wake_record_delay: Optional[float] = None,
    ):
        self._transcriber = transcriber
        self._on_command = on_command
        self._on_wake = on_wake
        self._on_state = on_state
        self._on_level = on_level
        self._command_busy = command_busy
        self._wake_delay = (
            wake_record_delay
            if wake_record_delay is not None
            else WAKE_RECORD_DELAY_SECONDS
        )
        self._listening_enabled = threading.Event()
        self._listening_enabled.set()
        self._running = False
        self._thread: Optional[threading.Thread] = None

    # ──────────────────────────────────────────────────────────────
    def start(self):
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info(
            f"Listener started. Say '{WAKE_WORD}' to activate "
            f"(wake window {WAKE_WINDOW_SECONDS}s)."
        )

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=3)
        logger.info("Listener stopped.")

    def pause_listening(self):
        """Stop taking new wake windows until resume_listening (mic loop idles)."""
        self._listening_enabled.clear()
        if self._on_state:
            self._on_state("stopped")

    def resume_listening(self):
        self._listening_enabled.set()
        if self._on_state:
            self._on_state("listening")

    def _emit_level(self, level: float) -> None:
        if self._on_level:
            self._on_level(level)

    def _wait_while_paused_or_busy(self) -> None:
        while self._running:
            if not self._listening_enabled.is_set():
                self._emit_level(0.0)
                time.sleep(0.05)
                continue
            if self._command_busy is not None and self._command_busy.is_set():
                self._emit_level(0.0)
                time.sleep(0.05)
                continue
            break

    # ──────────────────────────────────────────────────────────────
    def _loop(self):
        try:
            import pyaudio
        except ImportError:
            logger.error("PyAudio not installed. Run: pip install pyaudio")
            return

        global FORMAT
        FORMAT = pyaudio.paInt16
        pa = pyaudio.PyAudio()

        stream = pa.open(
            format=FORMAT,
            channels=CHANNELS,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK,
        )
        logger.info("Microphone stream open.")

        while self._running:
            try:
                self._wait_while_paused_or_busy()
                if not self._running:
                    break
                if not self._listening_enabled.is_set():
                    continue

                if self._on_state:
                    self._on_state("listening")

                # ── Phase 1: Passive listening for wake word ──────────────
                audio_window = self._record_window(stream, seconds=WAKE_WINDOW_SECONDS)
                self._emit_level(0.0)

                avg_rms = _avg_rms_pcm(audio_window)
                if avg_rms < float(WAKE_MIN_AVG_RMS):
                    logger.debug(
                        f"Skipping wake transcription (quiet window avg_rms={avg_rms:.0f} "
                        f"< {WAKE_MIN_AVG_RMS})."
                    )
                    continue

                if self._on_state:
                    self._on_state("transcribing")
                text = self._transcriber.transcribe(audio_window, SAMPLE_RATE)

                if not _wake_word_detected(text):
                    continue

                logger.info(f"Wake word detected (heard: {text!r}).")
                remainder = _scrub_wake_echo(_command_after_wake(text or ""))

                # Same-breath commands: "hey prospa, open notepad" often fits one window
                if len(remainder) > 2:
                    logger.info(f"Command from wake window: '{remainder}'")
                    if self._on_state:
                        self._on_state("command_ready")
                    self._on_command(remainder)
                    continue

                # Otherwise prompt and record a follow-up phrase
                if self._on_state:
                    self._on_state("wake_prompt")
                if self._on_wake:
                    self._on_wake()

                delay = max(0.0, float(self._wake_delay))
                if delay > 0:
                    time.sleep(delay)

                if self._on_state:
                    self._on_state("recording")
                command_audio = self._record_command(stream)
                self._emit_level(0.0)

                if self._on_state:
                    self._on_state("transcribing")
                command_text = self._transcriber.transcribe(command_audio, SAMPLE_RATE)
                command_text = _scrub_wake_echo(command_text or "")

                if command_text and len(command_text.strip()) > 2:
                    logger.info(f"Command received: '{command_text}'")
                    if self._on_state:
                        self._on_state("command_ready")
                    self._on_command(command_text)
                else:
                    logger.info(
                        "No usable command after wake (empty/short or only assistant name). "
                        f"Heard: {command_text!r}"
                    )

            except OSError as e:
                logger.error(f"Audio stream error: {e}")
                break
            except Exception as e:
                logger.error(f"Listener loop error: {e}")

        stream.stop_stream()
        stream.close()
        pa.terminate()
        logger.info("Microphone stream closed.")

    # ──────────────────────────────────────────────────────────────
    def _record_window(self, stream, seconds: float) -> bytes:
        """Record a fixed-length window for wake-word detection."""
        frames = []
        n = int(SAMPLE_RATE / CHUNK * seconds)
        for _ in range(n):
            data = stream.read(CHUNK, exception_on_overflow=False)
            self._emit_level(_rms_to_level(audioop.rms(data, 2)))
            frames.append(data)
        self._emit_level(0.0)
        return b"".join(frames)

    def _record_command(self, stream) -> bytes:
        """
        Record until silence detected or max duration reached.
        Returns raw PCM bytes.
        """
        frames          = []
        silent_chunks   = 0
        silence_limit   = int(SAMPLE_RATE / CHUNK * SILENCE_DURATION)
        max_chunks      = int(SAMPLE_RATE / CHUNK * MAX_RECORD_SECONDS)

        logger.debug("Recording command…")
        for _ in range(max_chunks):
            data = stream.read(CHUNK, exception_on_overflow=False)
            frames.append(data)

            rms = audioop.rms(data, 2)
            self._emit_level(_rms_to_level(rms))
            if rms < SILENCE_THRESHOLD:
                silent_chunks += 1
            else:
                silent_chunks = 0

            if silent_chunks >= silence_limit:
                logger.debug("Silence detected — command recording complete.")
                break

        self._emit_level(0.0)
        return b"".join(frames)
