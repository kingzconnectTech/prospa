"""
PROSPA System Commands
OS-level actions: app control, power, system info, browser, time.
"""

import os
import platform
import subprocess
import sys
import webbrowser
from datetime import datetime

from utils.file_manager import _safe_path
from utils.logger import get_logger

logger = get_logger("system_commands")

_PLATFORM = platform.system().lower()   # "windows" | "linux" | "darwin"


# ── Helpers ────────────────────────────────────────────────────────────────

# Windows common app mappings (name -> executable, shell command, or URI)
_WIN_APP_MAPPING = {
    "chrome": "chrome",
    "edge": "msedge",
    "firefox": "firefox",
    "notepad": "notepad",
    "calc": "calc",
    "calculator": "calc",
    "whatsapp": "whatsapp:",
    "spotify": "spotify:",
    "vscode": "code",
    "code": "code",
    "vs code": "code",
    "visual studio code": "code",
    "discord": "discord:",
    "slack": "slack:",
}

# Web fallbacks for apps if they fail to open locally
_APP_WEB_FALLBACKS = {
    "whatsapp": "https://web.whatsapp.com",
    "spotify": "https://open.spotify.com",
    "discord": "https://discord.com/app",
    "slack": "https://app.slack.com",
    "vscode": "https://vscode.dev",
    "vs code": "https://vscode.dev",
    "visual studio code": "https://vscode.dev",
    "chrome": "https://www.google.com/chrome",
}


def _run(cmd: list, **kwargs) -> dict:
    """Safe subprocess runner. Returns stdout/stderr."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15,
            **kwargs,
        )
        return {"success": True, "stdout": result.stdout, "stderr": result.stderr}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Command timed out."}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ── Commands ───────────────────────────────────────────────────────────────

def open_app(params: dict) -> str:
    app_input = params.get("app_name", "").strip()
    if not app_input:
        return "Please tell me which application to open."

    path_input = params.get("path", "").strip()
    
    logger.info(f"Opening app: {app_input} (path: {path_input})")
    try:
        if _PLATFORM == "windows":
            app_key = app_input.lower()

            if path_input:
                resolved_path = _safe_path(path_input)
                # Folder + bogus app_name (e.g. folder name "hairbrand"): open in Explorer,
                # not `start "" "hairbrand"` (Windows looks for hairbrand.exe).
                if resolved_path.exists() and resolved_path.is_dir():
                    if app_key in _WIN_APP_MAPPING:
                        app = _WIN_APP_MAPPING[app_key]
                        logger.debug(f"Windows open_app (dir): {app_input} -> {app}")
                        subprocess.Popen(
                            f'start "" "{app}" "{resolved_path}"',
                            shell=True,
                        )
                    else:
                        logger.debug(
                            f"Windows open_app: unknown app {app_input!r} with folder — "
                            "using Explorer."
                        )
                        subprocess.Popen(
                            f'explorer "{resolved_path}"',
                            shell=True,
                        )
                    if app_key in _WIN_APP_MAPPING:
                        msg = f"Opening {app_input}"
                        if path_input:
                            msg += f" with {path_input}"
                        return msg + "."
                    return f"Opening folder in File Explorer: {resolved_path}."

            app = _WIN_APP_MAPPING.get(app_key, app_input)
            logger.debug(f"Windows open_app: {app_input} -> {app}")

            if path_input:
                resolved_path = _safe_path(path_input)
                subprocess.Popen(f'start "" "{app}" "{resolved_path}"', shell=True)
            else:
                subprocess.Popen(f'start "" "{app}"', shell=True)
        elif _PLATFORM == "darwin":
            cmd = ["open", "-a", app_input]
            if path_input:
                cmd.append(str(_safe_path(path_input)))
            subprocess.Popen(cmd)
        else:
            cmd = [app_input]
            if path_input:
                cmd.append(str(_safe_path(path_input)))
            subprocess.Popen(cmd)
        
        msg = f"Opening {app_input}"
        if path_input:
            msg += f" with {path_input}"
        return msg + "."
    except Exception as e:
        logger.error(f"Failed to open {app_input}: {e}")
        # Try fallback if available
        fallback_url = _APP_WEB_FALLBACKS.get(app_input.lower())
        if fallback_url:
            logger.info(f"Falling back to URL for {app_input}: {fallback_url}")
            webbrowser.open(fallback_url)
            return f"I couldn't find '{app_input}' on your system, so I'm opening the web version."
        
        return f"I couldn't find '{app_input}'. Make sure it's installed or try opening it by its URL."


def close_app(params: dict) -> str:
    app = params.get("app_name", "").strip()
    if not app:
        return "Please tell me which application to close."

    logger.info(f"Closing app: {app}")
    try:
        import psutil
        killed = 0
        for proc in psutil.process_iter(["name"]):
            if app.lower() in proc.info["name"].lower():
                proc.terminate()
                killed += 1
        if killed:
            return f"Closed {killed} instance(s) of {app}."
        return f"No running process found matching '{app}'."
    except ImportError:
        return "psutil not installed. Run: pip install psutil"
    except Exception as e:
        return f"Failed to close {app}: {e}"


def shutdown_pc(params: dict) -> str:
    logger.warning("Shutdown requested!")
    delay = params.get("delay_seconds", 30)
    if _PLATFORM == "windows":
        _run(["shutdown", "/s", "/t", str(delay)])
    else:
        _run(["shutdown", "-h", f"+{max(1, delay // 60)}"])
    return f"System will shut down in {delay} seconds."


def restart_pc(params: dict) -> str:
    logger.warning("Restart requested!")
    delay = params.get("delay_seconds", 30)
    if _PLATFORM == "windows":
        _run(["shutdown", "/r", "/t", str(delay)])
    else:
        _run(["shutdown", "-r", f"+{max(1, delay // 60)}"])
    return f"System will restart in {delay} seconds."


def get_time(params: dict) -> str:
    now = datetime.now()
    return f"The current time is {now.strftime('%I:%M %p on %A, %B %d, %Y')}."


def get_system_info(params: dict) -> str:
    try:
        import psutil
        cpu   = psutil.cpu_percent(interval=1)
        ram   = psutil.virtual_memory()
        disk  = psutil.disk_usage("/")
        return (
            f"CPU usage: {cpu}%. "
            f"RAM: {ram.percent}% used ({ram.used // 1024**2} MB of {ram.total // 1024**2} MB). "
            f"Disk: {disk.percent}% used ({disk.free // 1024**3} GB free)."
        )
    except ImportError:
        uname = platform.uname()
        return (
            f"System: {uname.system} {uname.release}, "
            f"Machine: {uname.machine}, Node: {uname.node}."
        )


def open_url(params: dict) -> str:
    url = params.get("url", "").strip()
    if not url:
        return "Please provide a URL."
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    logger.info(f"Opening URL: {url}")
    webbrowser.open(url)
    return f"Opening {url} in your browser."


def get_battery_info(params: dict) -> str:
    try:
        import psutil
        battery = psutil.sensors_battery()
        if battery is None:
            return "I couldn't find any battery information on this system."
        
        percent = battery.percent
        plugged = battery.power_plugged
        status  = "Currently plugged in" if plugged else "Not plugged in"
        
        return f"Your battery is at {percent}%. Status: {status}."
    except Exception as e:
        return f"Failed to get battery info: {e}"


# ── Dispatch table ─────────────────────────────────────────────────────────

SYSTEM_DISPATCH = {
    "open_app":        open_app,
    "close_app":       close_app,
    "shutdown_pc":     shutdown_pc,
    "restart_pc":      restart_pc,
    "get_time":        get_time,
    "get_system_info": get_system_info,
    "get_battery_info": get_battery_info,
    "open_url":        open_url,
}
