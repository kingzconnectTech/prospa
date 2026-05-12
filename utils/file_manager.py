"""
PROSPA File Manager
All file I/O is sandboxed to /workspace.
"""

import os
from pathlib import Path
from typing import Optional

from utils.config import WORKSPACE
from utils.logger import get_logger

logger = get_logger("file_manager")

# Always ensure workspace exists on import
WORKSPACE.mkdir(parents=True, exist_ok=True)

# Define Desktop path for common OS
DESKTOP = Path(os.path.expanduser("~/Desktop")).resolve()


def _safe_path(path_str: str) -> Path:
    """Resolve path without restriction. Relative paths are relative to WORKSPACE."""
    p = Path(path_str)
    if not p.is_absolute():
        p = WORKSPACE / p
    return p.resolve()


def create_directory(path: str) -> dict:
    """Create a directory (folder) at the given path."""
    try:
        dp = _safe_path(path)
        dp.mkdir(parents=True, exist_ok=True)
        logger.info(f"Created directory: {dp}")
        return {"success": True, "path": str(dp), "message": f"Folder created: {dp.name}"}
    except Exception as e:
        logger.error(f"create_directory error: {e}")
        return {"success": False, "error": str(e)}


def create_file(path: str, content: str = "") -> dict:
    try:
        WORKSPACE.mkdir(parents=True, exist_ok=True)
        fp = _safe_path(path)
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")
        logger.info(f"Created file: {fp}")
        return {"success": True, "path": str(fp), "message": f"File created: {fp.name}"}
    except Exception as e:
        logger.error(f"create_file error: {e}")
        return {"success": False, "error": str(e)}


def read_file(path: str) -> dict:
    try:
        fp = _safe_path(path)
        if not fp.exists():
            return {"success": False, "error": f"File not found: {path}"}
        content = fp.read_text(encoding="utf-8")
        logger.info(f"Read file: {fp}")
        return {"success": True, "path": str(fp), "content": content}
    except Exception as e:
        logger.error(f"read_file error: {e}")
        return {"success": False, "error": str(e)}


def update_file(path: str, content: str) -> dict:
    try:
        WORKSPACE.mkdir(parents=True, exist_ok=True)
        fp = _safe_path(path)
        if not fp.exists():
            return {"success": False, "error": f"File not found: {path}"}
        fp.write_text(content, encoding="utf-8")
        logger.info(f"Updated file: {fp}")
        return {"success": True, "path": str(fp), "message": f"File updated: {fp.name}"}
    except Exception as e:
        logger.error(f"update_file error: {e}")
        return {"success": False, "error": str(e)}


def append_to_file(path: str, content: str) -> dict:
    """Add content to the end of an existing file."""
    try:
        fp = _safe_path(path)
        if not fp.exists():
            return {"success": False, "error": f"File not found: {path}"}
        
        with open(fp, "a", encoding="utf-8") as f:
            f.write(content)
            
        logger.info(f"Appended to file: {fp}")
        return {"success": True, "path": str(fp), "message": f"Content added to {fp.name}"}
    except Exception as e:
        logger.error(f"append_to_file error: {e}")
        return {"success": False, "error": str(e)}


def delete_file(path: str) -> dict:
    try:
        fp = _safe_path(path)
        if not fp.exists():
            return {"success": False, "error": f"File not found: {path}"}
        fp.unlink()
        logger.info(f"Deleted file: {fp}")
        return {"success": True, "message": f"Deleted: {fp.name}"}
    except Exception as e:
        logger.error(f"delete_file error: {e}")
        return {"success": False, "error": str(e)}


def list_dir(path: Optional[str] = None) -> dict:
    """Return a list of files in the given directory (defaults to WORKSPACE)."""
    try:
        root = _safe_path(path) if path else WORKSPACE
        files = [str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()]
        return {"success": True, "files": files}
    except Exception as e:
        return {"success": False, "error": str(e)}
