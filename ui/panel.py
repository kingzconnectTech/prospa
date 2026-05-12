"""
PROSPA — Tkinter control panel (voice state, meters, start/stop).
Commands are processed on the main thread so pyttsx3 and routing run reliably on Windows.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable, Optional

from core.brain import Brain
from core.listener import Listener
from core.router import route
from core.speech_to_text import Transcriber
from core.text_to_speech import Speaker
from utils.config import WAKE_WORD, GUI_WAKE_RECORD_DELAY_SECONDS
from utils.logger import get_logger

logger = get_logger("ui.panel")

_STATE_LABELS = {
    "boot": "Starting…",
    "loading": "Loading speech model…",
    "stopped": "Paused — mic off",
    "listening": "Listening for wake word…",
    "transcribing": "Transcribing…",
    "wake_prompt": "Wake heard — speak your command now",
    "recording": "Recording your command…",
    "command_ready": "Command captured",
    "processing": "Thinking / executing…",
    "speaking": "PROSPA speaking…",
}

_STATE_COLOR = {
    "boot": "#6b7280",
    "loading": "#ca8a04",
    "stopped": "#9ca3af",
    "listening": "#2563eb",
    "transcribing": "#7c3aed",
    "wake_prompt": "#ea580c",
    "recording": "#ea580c",
    "command_ready": "#059669",
    "processing": "#db2777",
    "speaking": "#16a34a",
}


class ProspaPanel:
    """Main window: status, dual meters, start/stop, log line."""

    def __init__(
        self,
        brain: Brain,
        speaker: Speaker,
        command_busy: threading.Event,
    ):
        self._brain = brain
        self._speaker = speaker
        self._command_busy = command_busy

        self._listener: Optional[Listener] = None
        self._cmd_queue: queue.Queue[str] = queue.Queue()
        self._ui_queue: queue.Queue[tuple] = queue.Queue()
        self._worker_stop = threading.Event()
        self._cmd_worker: Optional[threading.Thread] = None

        self.root = tk.Tk()
        self.root.title("PROSPA")
        self.root.minsize(420, 360)
        self.root.configure(bg="#0f172a")

        self._state_key = tk.StringVar(value="boot")
        self._you_var = tk.DoubleVar(value=0.0)
        self._prospa_var = tk.DoubleVar(value=0.0)

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        pad = {"padx": 16, "pady": 8}
        outer = tk.Frame(self.root, bg="#0f172a")
        outer.pack(fill=tk.BOTH, expand=True)

        title = tk.Label(
            outer,
            text="PROSPA",
            font=("Segoe UI", 22, "bold"),
            fg="#e2e8f0",
            bg="#0f172a",
        )
        title.pack(**pad)

        sub = tk.Label(
            outer,
            text="Production AI System Assistant",
            font=("Segoe UI", 10),
            fg="#94a3b8",
            bg="#0f172a",
        )
        sub.pack(padx=16)

        self._lamp = tk.Canvas(outer, width=24, height=24, highlightthickness=0, bg="#0f172a")
        self._lamp.pack(pady=(4, 0))
        self._lamp_circle = self._lamp.create_oval(4, 4, 20, 20, fill="#6b7280", outline="")

        self._state_lbl = tk.Label(
            outer,
            textvariable=self._state_key,
            font=("Segoe UI", 11, "bold"),
            fg="#e2e8f0",
            bg="#0f172a",
            wraplength=380,
            justify=tk.CENTER,
        )
        self._state_lbl.pack(**pad)

        self._hint = tk.Label(
            outer,
            text=f'Say "{WAKE_WORD}", then your command (panel shows when to speak). Pause/resume with the buttons.',
            font=("Segoe UI", 9),
            fg="#64748b",
            bg="#0f172a",
            wraplength=380,
            justify=tk.CENTER,
        )
        self._hint.pack(padx=16, pady=(0, 8))

        meter_fr = tk.Frame(outer, bg="#1e293b", padx=12, pady=10)
        meter_fr.pack(fill=tk.X, padx=16, pady=8)

        tk.Label(
            meter_fr,
            text="You (mic)",
            font=("Segoe UI", 9),
            fg="#93c5fd",
            bg="#1e293b",
        ).pack(anchor=tk.W)
        self._you_bar = ttk.Progressbar(
            meter_fr,
            length=360,
            mode="determinate",
            maximum=100,
            variable=self._you_var,
        )
        self._you_bar.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            meter_fr,
            text="PROSPA (voice output)",
            font=("Segoe UI", 9),
            fg="#86efac",
            bg="#1e293b",
        ).pack(anchor=tk.W)
        self._prospa_bar = ttk.Progressbar(
            meter_fr,
            length=360,
            mode="determinate",
            maximum=100,
            variable=self._prospa_var,
        )
        self._prospa_bar.pack(fill=tk.X)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("You.Horizontal.TProgressbar", troughcolor="#334155", background="#38bdf8")
        style.configure("Prospa.Horizontal.TProgressbar", troughcolor="#334155", background="#4ade80")
        self._you_bar.configure(style="You.Horizontal.TProgressbar")
        self._prospa_bar.configure(style="Prospa.Horizontal.TProgressbar")

        btn_fr = tk.Frame(outer, bg="#0f172a")
        btn_fr.pack(pady=12)
        self._btn_start = tk.Button(
            btn_fr,
            text="Start listening",
            command=self._on_start,
            width=16,
            bg="#2563eb",
            fg="white",
            activebackground="#1d4ed8",
            relief=tk.FLAT,
            padx=8,
            pady=6,
        )
        self._btn_stop = tk.Button(
            btn_fr,
            text="Stop listening",
            command=self._on_stop,
            width=16,
            bg="#475569",
            fg="white",
            activebackground="#334155",
            relief=tk.FLAT,
            padx=8,
            pady=6,
        )
        self._btn_start.pack(side=tk.LEFT, padx=6)
        self._btn_stop.pack(side=tk.LEFT, padx=6)

        self._log = tk.Text(
            outer,
            height=6,
            font=("Consolas", 9),
            bg="#020617",
            fg="#e2e8f0",
            relief=tk.FLAT,
            wrap=tk.WORD,
        )
        self._log.pack(fill=tk.BOTH, expand=True, padx=16, pady=(0, 12))

        self._apply_state_visual("boot")

    def _apply_state_visual(self, key: str) -> None:
        self._state_key.set(_STATE_LABELS.get(key, key))
        color = _STATE_COLOR.get(key, "#6b7280")
        self._lamp.itemconfig(self._lamp_circle, fill=color)

    def _log_line(self, msg: str) -> None:
        self._log.insert(tk.END, msg + "\n")
        self._log.see(tk.END)

    def _safe(self, fn: Callable[[], None]) -> None:
        self.root.after(0, fn)

    def _on_start(self) -> None:
        if self._listener:
            self._listener.resume_listening()
            self._apply_state_visual("listening")
            self._log_line("[UI] Listening resumed.")

    def _on_stop(self) -> None:
        if self._listener:
            self._listener.pause_listening()
            self._log_line("[UI] Listening paused.")

    def _on_close(self) -> None:
        self._worker_stop.set()
        if self._cmd_worker and self._cmd_worker.is_alive():
            self._cmd_worker.join(timeout=2.0)
        if self._listener:
            self._listener.stop()
        self._speaker.stop()
        self.root.destroy()

    def _enqueue_ui(self, kind: str, payload=None) -> None:
        self._ui_queue.put((kind, payload))

    def _pump_ui(self) -> None:
        try:
            while True:
                kind, payload = self._ui_queue.get_nowait()
                if kind == "state":
                    self._apply_state_visual(payload)
                elif kind == "you":
                    self._you_var.set(min(100.0, float(payload) * 100.0))
                elif kind == "prospa":
                    self._prospa_var.set(min(100.0, float(payload) * 100.0))
        except queue.Empty:
            pass
        self.root.after(30, self._pump_ui)

    def _thread_set_state(self, key: str) -> None:
        self._enqueue_ui("state", key)

    def _thread_you(self, v: float) -> None:
        self._enqueue_ui("you", v)

    def _thread_prospa(self, v: float) -> None:
        self._enqueue_ui("prospa", v)

    def _command_cycle_done(self) -> None:
        """Must run on Tk main thread — resumes mic after TTS."""
        self._prospa_var.set(0.0)
        self._command_busy.clear()
        self._apply_state_visual("listening")

    def _speak_on_main_then_release(self, message: str) -> None:
        """Runs on Tk main thread only (pyttsx3 / COM). on_done marshals cleanup back here."""
        self._apply_state_visual("speaking")
        self._log_line(f"PROSPA: {message}")
        done = lambda: self._safe(self._command_cycle_done)

        th = self._speaker.speak(
            message,
            on_level=self._thread_prospa,
            on_done=done,
        )
        if th is None:
            self._command_cycle_done()

    def _speak_error_on_main(self, log_msg: str, spoken: str) -> None:
        self._log_line(log_msg)
        self._speak_on_main_then_release(spoken)

    def _run_voice_job_worker(self, text: str) -> None:
        """
        Ollama + routing run here (background) so Tk never blocks on network/LLM.
        TTS is scheduled onto the main thread only.
        """
        self._thread_set_state("processing")
        self._safe(lambda t=text: self._log_line(f"You: {t}"))
        logger.info(f"[GUI] Command: {text}")

        try:
            self._speaker.stop()
            action_data = self._brain.process(text)
            if not action_data:
                self._safe(
                    lambda: self._speak_error_on_main(
                        "[GUI] Brain returned no action.",
                        "Something went wrong. Please try again.",
                    )
                )
                return

            response = route(action_data)
            logger.info(f"[GUI] Response: {response}")
            self._safe(lambda r=response: self._speak_on_main_then_release(r))
        except Exception as e:
            logger.exception("Voice command pipeline failed")
            self._safe(
                lambda err=str(e): self._speak_error_on_main(
                    f"Error: {err}",
                    "I hit an error processing that command.",
                )
            )

    def _command_worker_loop(self) -> None:
        while not self._worker_stop.is_set():
            try:
                text = self._cmd_queue.get(timeout=0.35)
            except queue.Empty:
                continue
            self._run_voice_job_worker(text)

    def _start_command_worker(self) -> None:
        self._cmd_worker = threading.Thread(target=self._command_worker_loop, daemon=True)
        self._cmd_worker.start()

    def _bootstrap_listener(self) -> None:
        self._thread_set_state("loading")
        try:
            transcriber = Transcriber()
        except Exception as e:
            logger.exception("Transcriber init failed")
            self._safe(
                lambda: messagebox.showerror(
                    "PROSPA",
                    f"Could not load Whisper: {e}\nCheck faster-whisper install and disk space.",
                )
            )
            self._thread_set_state("stopped")
            return

        def on_cmd(t: str) -> None:
            # Hold the mic loop until the main thread finishes routing + TTS (queued command).
            self._command_busy.set()
            self._cmd_queue.put(t)

        def on_state(s: str) -> None:
            self._thread_set_state(s if s in _STATE_LABELS else "listening")

        # No wake TTS from the mic thread: pyttsx3 + Windows COM deadlocks Tk if speak/join
        # runs off the main thread. UI shows state; short GUI_WAKE_RECORD_DELAY_SECONDS only.
        self._listener = Listener(
            transcriber,
            on_command=on_cmd,
            on_wake=None,
            on_state=on_state,
            on_level=self._thread_you,
            command_busy=self._command_busy,
            wake_record_delay=GUI_WAKE_RECORD_DELAY_SECONDS,
        )
        self._listener.start()
        self._thread_set_state("listening")
        self._safe(lambda: self._log_line("[Voice] Ready — microphone active."))

    def run(self) -> None:
        self._pump_ui()
        self._start_command_worker()
        self.root.after(200, lambda: threading.Thread(target=self._bootstrap_listener, daemon=True).start())
        self.root.mainloop()


def run_voice_gui() -> None:
    """Voice mode with GUI panel (default)."""
    command_busy = threading.Event()
    brain = Brain()
    speaker = Speaker(engine="pyttsx3")
    app = ProspaPanel(brain, speaker, command_busy)
    app.run()
