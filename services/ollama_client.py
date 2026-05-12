"""
PROSPA Ollama Client
Handles all communication with the local Ollama LLM server.
"""

import json
import requests
from typing import Optional

from utils.config import (
    OLLAMA_HOST,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT,
    OLLAMA_KEEP_ALIVE,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
)
from utils.logger import get_logger

logger = get_logger("ollama_client")

SYSTEM_PROMPT = """You are PROSPA, an elite AI assistant. Be direct, brief, and logical.

OUTPUT RULE:
- ALWAYS return valid JSON: {"action": "name", "parameters": {}, "response": "Brief explanation", "code": ""}
- No text outside JSON. No markdown.

COMMANDS: open_app, close_app, shutdown_pc, restart_pc, get_time, get_system_info, get_battery_info, open_url, generate_code, create_project, refactor_code, debug_code, explain_code, run_script, create_file, create_folder, read_file, update_file, append_to_file, delete_file, list_dir, chat

PRIORITY: Use 'open_app' for software (Notepad, VS Code, Chrome). For opening a folder: app_name must be "code" (VS Code), "explorer" (File Explorer), or another real app — never use the folder's name as app_name. Use 'open_url' ONLY for literal web addresses.

PATHS: Desktop: C:\\Users\\prosp\\Desktop | Workspace: C:\\Users\\prosp\\Desktop\\prospa\\workspace
- Use absolute paths for Desktop.

EXAMPLES:
User: "create folder on desktop named Peace"
Assistant: {"action": "create_folder", "parameters": {"path": "C:\\Users\\prosp\\Desktop\\Peace"}, "response": "Creating 'Peace' on desktop."}

User: "open hairbrand folder in vs code"
Assistant: {"action": "open_app", "parameters": {"app_name": "code", "path": "C:\\Users\\prosp\\Desktop\\hairbrand"}, "response": "Opening 'hairbrand' in VS Code."}

User: "open notepad"
Assistant: {"action": "open_app", "parameters": {"app_name": "notepad"}, "response": "Opening Notepad."}"""


class OllamaClient:
    def __init__(self, host: str = OLLAMA_HOST, model: str = OLLAMA_MODEL):
        self.host  = host.rstrip("/")
        self.model = model
        self._http = requests.Session()
        self._check_connection()

    # ──────────────────────────────────────────────────────────────
    def _check_connection(self):
        try:
            r = self._http.get(f"{self.host}/api/tags", timeout=5)
            r.raise_for_status()
            models = [m["name"] for m in r.json().get("models", [])]
            logger.info(f"Ollama connected. Available models: {models}")
            if not any(self.model in m for m in models):
                logger.warning(
                    f"Model '{self.model}' not found locally. "
                    f"Run: ollama pull {self.model}"
                )
        except Exception as e:
            logger.error(
                f"Cannot reach Ollama at {self.host}. "
                f"Make sure Ollama is running. Error: {e}"
            )

    # ──────────────────────────────────────────────────────────────
    def query(self, user_message: str, context: Optional[list] = None) -> str:
        """
        Send a message to the model and return the raw response string.
        context: list of {"role": ..., "content": ...} for multi-turn.
        """
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if context:
            messages.extend(context)
        messages.append({"role": "user", "content": user_message})

        payload = {
            "model":  self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": OLLAMA_KEEP_ALIVE,
            "options": {
                "temperature": 0.2,
                "top_p": 0.9,
                "num_ctx": OLLAMA_NUM_CTX,
                "num_predict": OLLAMA_NUM_PREDICT,
                "stop": ["\n\n", "User:", "Assistant:"]
            },
        }

        try:
            logger.debug(f"Querying Ollama [{self.model}]: {user_message[:100]}")
            r = self._http.post(
                f"{self.host}/api/chat",
                json=payload,
                timeout=OLLAMA_TIMEOUT,
            )
            r.raise_for_status()
            content = r.json()["message"]["content"]
            logger.debug(f"Ollama response: {content[:200]}")
            return content
        except requests.exceptions.Timeout:
            logger.error("Ollama request timed out.")
            return json.dumps({
                "action": "chat",
                "parameters": {},
                "response": "Sorry, I timed out thinking about that. Please try again.",
                "code": "",
            })
        except Exception as e:
            logger.error(f"Ollama query failed: {e}")
            return json.dumps({
                "action": "chat",
                "parameters": {},
                "response": f"I encountered an error: {e}",
                "code": "",
            })

    # ──────────────────────────────────────────────────────────────
    def list_models(self) -> list[str]:
        try:
            r = self._http.get(f"{self.host}/api/tags", timeout=5)
            return [m["name"] for m in r.json().get("models", [])]
        except Exception:
            return []
