"""
PROSPA Router
Dispatches validated action dicts to the correct handler functions.
Returns a human-readable result string.
"""

from commands.system_commands import SYSTEM_DISPATCH
from commands.coding_commands  import CODING_DISPATCH, FILE_ACTIONS, handle_file_action
from commands.custom_commands  import CUSTOM_DISPATCH
from utils.logger import get_logger

logger = get_logger("router")

# ── Master dispatch table ──────────────────────────────────────────────────
_DISPATCH = {
    **SYSTEM_DISPATCH,
    **CODING_DISPATCH,
    **CUSTOM_DISPATCH,
}


def route(action_data: dict) -> str:
    """
    Given a validated action dict, call the right handler.
    Returns the response string to be spoken.
    """
    action     = action_data.get("action", "chat")
    params     = action_data.get("parameters", {})
    ai_resp    = action_data.get("response", "")
    ai_code    = action_data.get("code", "")

    logger.info(f"Routing action: {action}")

    # ── Chat / unknown ─────────────────────────────────────────────────────
    if action in ("chat", "unknown"):
        return ai_resp or "I'm not sure how to help with that."

    # ── File actions ───────────────────────────────────────────────────────
    if action in FILE_ACTIONS or action == "create_folder":
        result = handle_file_action(action, params)
        return f"{ai_resp} {result}".strip() if ai_resp else result

    # ── Coding actions (need ai_code passed through) ───────────────────────
    if action in CODING_DISPATCH:
        handler = CODING_DISPATCH[action]
        try:
            # coding handlers accept (params, ai_code)
            result = handler(params, ai_code)
            return f"{ai_resp} {result}".strip() if ai_resp else result
        except TypeError:
            result = handler(params)
            return f"{ai_resp} {result}".strip() if ai_resp else result

    # ── System actions ─────────────────────────────────────────────────────
    if action in SYSTEM_DISPATCH:
        result = SYSTEM_DISPATCH[action](params)
        return result

    # ── Custom actions ─────────────────────────────────────────────────────
    if action in CUSTOM_DISPATCH:
        result = CUSTOM_DISPATCH[action](params)
        return result

    logger.warning(f"No handler for action: {action}")
    return ai_resp or f"I don't know how to handle '{action}' yet."
