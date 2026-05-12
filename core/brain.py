"""
PROSPA Brain
Orchestrates communication between the voice layer and the Ollama LLM.
Maintains short conversation context (last N turns).
"""

from typing import Optional
from collections import deque

import json
from services.ollama_client import OllamaClient
from utils.validator import parse_ai_response, validate_and_sanitise
from utils.logger import get_logger
from utils.config import MEMORY_FILE

logger = get_logger("brain")

MAX_CONTEXT_TURNS = 3   # keep last 3 exchanges (6 messages total)


class Brain:
    def __init__(self):
        self._llm     = OllamaClient()
        self._history = deque(maxlen=6)  # Keep last 6 messages (3 turns) in memory for context
        self._load_history()

    def _load_history(self):
        """Load conversation history from file if it exists."""
        if MEMORY_FILE.exists():
            try:
                with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                    history = json.load(f)
                    # Extend deque with loaded history, up to its maxlen
                    self._history.extend(history)
                logger.info(f"Loaded {len(self._history)} turns from memory.")
            except Exception as e:
                logger.error(f"Failed to load memory: {e}")

    def _save_history(self):
        """Save current conversation history to file."""
        try:
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(list(self._history), f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save memory: {e}")

    # ──────────────────────────────────────────────────────────────
    def process(self, user_input: str) -> Optional[dict]:
        """
        Send user_input to Ollama, parse & validate the response.
        Returns the sanitised action dict, or None on failure.
        """
        logger.info(f"Processing: {user_input}")

        # Build context list
        context = list(self._history)

        raw_response = self._llm.query(user_input, context=context)

        # Store turn in history and persist
        self._history.append({"role": "user",      "content": user_input})
        self._history.append({"role": "assistant",  "content": raw_response})
        self._save_history()

        # Parse JSON
        data = parse_ai_response(raw_response)
        if not data:
            logger.warning("Could not parse AI response as JSON.")
            return {
                "action": "chat",
                "parameters": {},
                "response": "I had trouble parsing my own response. Please try again.",
                "code": "",
            }

        # Validate & sanitise
        ok, data, reason = validate_and_sanitise(data)
        if not ok:
            logger.warning(f"Validation failed: {reason}")
            data["action"]   = "chat"
            data["response"] = f"I tried to do something I'm not allowed to: {reason}"

        return data

    # ──────────────────────────────────────────────────────────────
    def clear_context(self):
        self._history.clear()
        if MEMORY_FILE.exists():
            MEMORY_FILE.unlink()
        logger.info("Conversation context and memory file cleared.")
