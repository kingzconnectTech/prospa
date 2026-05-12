"""
PROSPA Speech-to-Text
Uses faster-whisper for accurate, local transcription.
"""

import io
import wave
import tempfile
import numpy as np
from pathlib import Path
from typing import Optional

from utils.config import (
    WHISPER_MODEL,
    WHISPER_DEVICE,
    WHISPER_COMPUTE,
    WHISPER_LANGUAGE,
    WHISPER_BEAM_SIZE,
    WHISPER_VAD_FILTER,
    WHISPER_INITIAL_PROMPT,
)
from utils.logger import get_logger

logger = get_logger("speech_to_text")


class Transcriber:
    def __init__(self):
        self._model = None
        self._load_model()

    def _load_model(self):
        try:
            from faster_whisper import WhisperModel
            logger.info(f"Loading Whisper model '{WHISPER_MODEL}' on {WHISPER_DEVICE}…")
            self._model = WhisperModel(
                WHISPER_MODEL,
                device=WHISPER_DEVICE,
                compute_type=WHISPER_COMPUTE,
            )
            logger.info("Whisper model loaded.")
        except ImportError:
            logger.error(
                "faster-whisper not installed. Run: pip install faster-whisper"
            )
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")

    # ──────────────────────────────────────────────────────────────
    def transcribe(self, audio_data: bytes, sample_rate: int = 16_000) -> Optional[str]:
        """
        Transcribe raw PCM bytes to text.
        audio_data: raw 16-bit PCM bytes (mono, 16 kHz).
        """
        if not self._model:
            logger.error("Whisper model not available.")
            return None

        try:
            # Write to a temp WAV file that faster-whisper can open
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = Path(tmp.name)
                with wave.open(tmp.name, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)          # 16-bit
                    wf.setframerate(sample_rate)
                    wf.writeframes(audio_data)

            kw = dict(
                language=WHISPER_LANGUAGE,
                beam_size=WHISPER_BEAM_SIZE,
                vad_filter=WHISPER_VAD_FILTER,
                condition_on_previous_text=False,
            )
            if WHISPER_INITIAL_PROMPT:
                kw["initial_prompt"] = WHISPER_INITIAL_PROMPT
            segments, _ = self._model.transcribe(str(tmp_path), **kw)
            text = " ".join(s.text for s in segments).strip()
            tmp_path.unlink(missing_ok=True)

            logger.info(f"Transcribed: '{text}'")
            return text if text else None

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return None

    # ──────────────────────────────────────────────────────────────
    def transcribe_file(self, wav_path: str) -> Optional[str]:
        if not self._model:
            return None
        try:
            kw = dict(
                language=WHISPER_LANGUAGE,
                beam_size=WHISPER_BEAM_SIZE,
                vad_filter=WHISPER_VAD_FILTER,
                condition_on_previous_text=False,
            )
            if WHISPER_INITIAL_PROMPT:
                kw["initial_prompt"] = WHISPER_INITIAL_PROMPT
            segments, _ = self._model.transcribe(wav_path, **kw)
            return " ".join(s.text for s in segments).strip() or None
        except Exception as e:
            logger.error(f"transcribe_file error: {e}")
            return None
