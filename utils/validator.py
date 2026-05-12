"""
PROSPA Validator
Validates AI responses and sanitises parameters before execution.
"""

import json
import re
from typing import Any, Optional

from utils.config import ALLOWED_ACTIONS
from utils.logger import get_logger

logger = get_logger("validator")

# Characters that are dangerous in shell contexts (excluding path separators for Windows)
_SHELL_DANGEROUS = re.compile(r"[;&|`$<>{}]")


def parse_ai_response(raw: str) -> Optional[dict]:
    """
    Extract and validate JSON from the AI response.
    Returns None if parsing fails.
    """
    # Strip markdown fences if present
    cleaned = re.sub(r"```(?:json)?", "", raw).strip()

    # Try to find JSON object in the string
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        logger.warning(f"No JSON object found in AI response: {raw[:200]}")
        return None

    try:
        data = json.loads(match.group())
    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error: {e} — raw: {raw[:300]}")
        return None

    return data


def validate_action(data: dict) -> tuple[bool, str]:
    """
    Ensure the action field exists and is whitelisted.
    Returns (is_valid, reason).
    """
    action = data.get("action", "")
    if not action:
        return False, "Missing 'action' field."
    if action not in ALLOWED_ACTIONS:
        return False, f"Action '{action}' is not in the whitelist."
    return True, "OK"


def sanitise_param(value: Any) -> Any:
    """Remove shell-dangerous characters from string parameters."""
    if isinstance(value, str):
        return _SHELL_DANGEROUS.sub("", value)
    if isinstance(value, dict):
        return {k: sanitise_param(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitise_param(v) for v in value]
    return value


def validate_and_sanitise(data: dict) -> tuple[bool, dict, str]:
    """
    Full pipeline: validate action, sanitise params.
    Returns (is_valid, sanitised_data, reason).
    """
    ok, reason = validate_action(data)
    if not ok:
        return False, data, reason

    data["parameters"] = sanitise_param(data.get("parameters", {}))
    return True, data, "OK"
