"""
PROSPA Coding Commands
Code generation, project scaffolding, refactoring, debugging, execution.
All file I/O is sandboxed to /workspace.
"""

import subprocess
import sys
from pathlib import Path

from utils.file_manager import create_file, read_file, update_file, append_to_file, delete_file, list_dir, create_directory, _safe_path
from utils.logger import get_logger

logger = get_logger("coding_commands")


def _get_path(params: dict) -> str:
    """
    Normalise path param — the LLM sends inconsistent keys:
    'path', 'filename', 'file_name', 'file_path', 'name'
    Fall back to a sensible default.
    """
    for key in ("path", "filename", "file_name", "file_path", "name"):
        val = params.get(key, "")
        if val:
            return val
    return "output.py"


def _get_content(params: dict, ai_code: str = "") -> str:
    """
    Get file content from params or ai_code field.
    LLM sends it as 'content', 'code', 'html', 'template', etc.
    """
    for key in ("content", "code", "html", "template", "text", "body"):
        val = params.get(key, "")
        if val:
            return val
    return ai_code or ""


# ── Code generation ────────────────────────────────────────────────────────

def generate_code(params: dict, ai_code: str = "") -> str:
    filename = _get_path(params)
    # Infer extension from content_type if filename has none
    if "." not in Path(filename).suffix:
        ctype = params.get("content_type", "python").lower()
        ext_map = {"html": ".html", "python": ".py", "javascript": ".js",
                   "css": ".css", "json": ".json", "bash": ".sh"}
        filename = filename + ext_map.get(ctype, ".py")

    code = _get_content(params, ai_code)
    if not code:
        return "No code was generated."

    result = create_file(filename, code)
    if result["success"]:
        return f"Code saved to workspace\\{filename}. Ready to review at: {result['path']}"
    return f"Failed to save code: {result.get('error')}"


def create_project(params: dict, ai_code: str = "") -> str:
    files = params.get("files", {})
    name  = params.get("project_name", params.get("name", "new_project"))

    if not files:
        if ai_code:
            result = create_file(f"{name}/main.py", ai_code)
            return f"Project '{name}' created." if result["success"] else result.get("error", "")
        return "No project files were provided."

    created, errors = [], []
    for rel_path, content in files.items():
        r = create_file(f"{name}/{rel_path}", content)
        (created if r["success"] else errors).append(rel_path)

    msg = f"Project '{name}' created: {len(created)} file(s)."
    if errors:
        msg += f" Errors: {'; '.join(errors)}"
    return msg


def refactor_code(params: dict, ai_code: str = "") -> str:
    filename = _get_path(params)
    code     = _get_content(params, ai_code)
    if not code:
        return "No refactored code provided."
    result = update_file(filename, code)
    return f"Refactored workspace\\{filename}." if result["success"] else result.get("error", "")


def debug_code(params: dict, ai_code: str = "") -> str:
    return refactor_code(params, ai_code)


def explain_code(params: dict, ai_response: str = "") -> str:
    filename = _get_path(params)
    result   = read_file(filename)
    if result["success"]:
        return f"Here's {filename}:\n\n{result['content']}\n\n{ai_response}"
    return ai_response or f"Could not read file: {result.get('error')}"


def run_script(params: dict, **_) -> str:
    filename    = _get_path(params)
    script_path = _safe_path(filename)
    if not script_path.exists():
        return f"Script not found: {filename}"

    logger.info(f"Running script: {script_path}")
    try:
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True, text=True, timeout=30, cwd=str(WORKSPACE),
        )
        output = result.stdout or result.stderr or "(no output)"
        status = "completed" if result.returncode == 0 else f"exited with code {result.returncode}"
        return f"Script {status}.\n\nOutput:\n{output[:2000]}"
    except subprocess.TimeoutExpired:
        return "Script timed out after 30 seconds."
    except Exception as e:
        return f"Failed to run script: {e}"


def handle_file_action(action: str, params: dict) -> str:
    path    = _get_path(params)
    content = _get_content(params)

    if action == "create_file":
        # Check if we should create a folder (some models send create_file with empty content)
        if not content and not path.endswith((".py", ".txt", ".md", ".json", ".js", ".css", ".html")):
             result = create_directory(path)
             return result.get("message") or result.get("error", "")
        
        result = create_file(path, content)
        return result.get("message") or result.get("error", "")
    elif action == "create_folder":
        result = create_directory(path)
        return result.get("message") or result.get("error", "")
    elif action == "read_file":
        result = read_file(path)
        if result["success"]:
            return f"Contents of {path}:\n\n{result['content']}"
        return result.get("error", "")
    elif action == "update_file":
        result = update_file(path, content)
        return result.get("message") or result.get("error", "")
    elif action == "append_to_file":
        result = append_to_file(path, content)
        return result.get("message") or result.get("error", "")
    elif action == "delete_file":
        result = delete_file(path)
        return result.get("message") or result.get("error", "")
    elif action == "list_dir":
        result = list_dir(path)
        if result["success"]:
            files_str = "\n".join(result["files"])
            return f"Files in {path or 'workspace'}:\n\n{files_str}"
        return result.get("error", "")
    return f"Unknown file action: {action}"


# ── Dispatch table ─────────────────────────────────────────────────────────

CODING_DISPATCH = {
    "generate_code":  generate_code,
    "create_project": create_project,
    "refactor_code":  refactor_code,
    "debug_code":     debug_code,
    "explain_code":   explain_code,
    "run_script":     run_script,
}

FILE_ACTIONS = {"create_file", "read_file", "update_file", "append_to_file", "delete_file", "create_folder", "list_dir"}
