#!/usr/bin/env python3
"""PTY Wrapper attaching Voice & Vocabulary Coach directly to coding agents.

Wraps any interactive CLI agent (agy, claude, codex, bash, hc) in a PTY.
Compatible with all terminal UI engines:
  - Ink / React-ink (Claude Code)
  - Bubble Tea (Antigravity CLI / agy)
  - Ratatui / Crossterm (OpenAI Codex CLI)

Features:
  1. True POSIX ioctl window geometry propagation (solves 0x0 empty window in Ratatui/Codex).
  2. Non-intrusive title-bar animated status (preserves screen buffer in Bubble Tea/agy).
  3. Seamless Hold-and-Release on Ctrl+Space.
  4. Dynamic Herdr terminal labels (`hc label <t> voice="..."`).
  5. Desktop toast notifications (`notify-send`).
  6. Safe inline terminal HUD with backspace erasure.
  7. Thread-safe stdout writes & bracketed paste injection.

Usage:
  voice-wrap agy
  voice-wrap claude
  voice-wrap codex
  voice-wrap hc
"""

from __future__ import annotations

import fcntl
import json
import os
import pty
import select
import shutil
import signal
import struct
import subprocess
import sys
import termios
import threading
import time
import tty
from pathlib import Path

# Import elevation engine from voice_prompt in the same directory
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    import voice_prompt
except ImportError:
    voice_prompt = None

TEMP_WAV = "/tmp/fcm_voice_snippet.wav"
REPEAT_TIMEOUT = 0.40       # seconds without repeat before considered "released"
INITIAL_GRACE_PERIOD = 0.75 # seconds to wait before checking repeat timeout (covers OS repeat delay)
RECORDING_BADGE = "[🎙️ recording...]"

STDOUT_LOCK = threading.Lock()


def safe_stdout_write(data: bytes):
    """Thread-safe stdout write protecting TUI ANSI sequences."""
    with STDOUT_LOCK:
        try:
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        except Exception:
            pass


class HerdrContext:
    def __init__(self, address: str | None, orig_where: str | None = None):
        self.address = address
        self.orig_where = orig_where


def detect_herdr_terminal() -> HerdrContext:
    """Auto-detect the active Herdr terminal ID and initial 'where' label."""
    for var in ("HERDR_TERMINAL", "HC_TERMINAL", "HERDR_TERM"):
        val = os.environ.get(var)
        if val:
            return HerdrContext(val.strip(), None)

    if not shutil.which("hc"):
        return HerdrContext(None, None)

    try:
        my_pids: set[int] = set()
        curr_pid = os.getpid()
        while curr_pid > 1 and len(my_pids) < 15:
            my_pids.add(curr_pid)
            stat_path = f"/proc/{curr_pid}/stat"
            if not os.path.exists(stat_path):
                break
            try:
                with open(stat_path, "r", encoding="utf-8") as f:
                    parts = f.read().split()
                    ppid = int(parts[3])
                    if ppid == curr_pid or ppid <= 1:
                        break
                    curr_pid = ppid
            except Exception:
                break

        res = subprocess.run(["hc", "ls", "--json"], capture_output=True, text=True, timeout=2.0)
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            terminals = data.get("terminals", [])
            for t in terminals:
                addr = t.get("address")
                if not addr:
                    continue
                g = subprocess.run(["hc", "get", addr, "--json"], capture_output=True, text=True, timeout=1.0)
                if g.returncode == 0 and g.stdout.strip():
                    info = json.loads(g.stdout)
                    t_pid = info.get("pid")
                    fg_pid = (info.get("foreground") or {}).get("pid")
                    if (t_pid and t_pid in my_pids) or (fg_pid and fg_pid in my_pids):
                        return HerdrContext(addr, t.get("where"))
    except Exception:
        pass
    return HerdrContext(None, None)


def set_herdr_label(status_text: str | None, terminal: HerdrContext | str | None = None):
    """Sets or clears Herdr terminal label and 'where' status for live GUI feedback."""
    if not shutil.which("hc"):
        return

    term_addr: str | None = None
    orig_where: str | None = None

    if isinstance(terminal, HerdrContext):
        term_addr = terminal.address
        orig_where = terminal.orig_where
    elif isinstance(terminal, str):
        term_addr = terminal

    if not term_addr:
        return

    try:
        if status_text:
            display_where = f"{status_text} · {orig_where}" if orig_where else status_text
            cmd = ["hc", "label", term_addr, f"voice={status_text}", f"where={display_where}"]
        else:
            cmd = ["hc", "label", term_addr, "voice="]
            if orig_where:
                cmd.append(f"where={orig_where}")
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def send_desktop_notification(title: str, body: str, expire_ms: int = 1500):
    """Fires non-blocking desktop toast via notify-send if installed."""
    if not shutil.which("notify-send"):
        return
    try:
        cmd = [
            "notify-send",
            "-t", str(expire_ms),
            "-a", "Herdr Voice Coach",
            "-h", "string:synchronous:voice-coach",
            title,
            body,
        ]
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def wrap_bracketed_paste(text: str) -> bytes:
    """Wraps text in ANSI bracketed paste mode sequences for atomic insertion."""
    return b"\x1b[200~" + text.encode("utf-8") + b"\x1b[201~"


def inject_prompt_to_pty(master_fd: int, text: str):
    """Injects prompt text into PTY using Bracketed Paste mode for TUI stability."""
    payload = wrap_bracketed_paste(text)
    os.write(master_fd, payload)


def get_erase_sequence(badge: str = RECORDING_BADGE) -> bytes:
    """Returns backspace sequence to cleanly erase the badge from the input line."""
    return b"\x08 \x08" * len(badge)


def copy_terminal_winsize(src_fd: int, dst_fd: int):
    """Copies terminal row/col dimensions using standard POSIX ioctl."""
    try:
        buf = fcntl.ioctl(src_fd, termios.TIOCGWINSZ, b"\x00" * 8)
        fcntl.ioctl(dst_fd, termios.TIOCSWINSZ, buf)
    except Exception:
        pass


def set_terminal_title(title: str):
    """Sets terminal / tab title via standard ANSI OSC sequence."""
    safe_stdout_write(f"\x1b]0;{title}\x07".encode("utf-8"))


def restore_terminal_title(cmd_name: str = "agent"):
    """Restores default title."""
    set_terminal_title(cmd_name)


class TitleStatusSpinner:
    """Animated title-bar spinner that transitions through processing stages without touching screen buffer."""
    def __init__(self, agent_name: str = "agent"):
        self.agent_name = agent_name
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._animate, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.3)
        restore_terminal_title(self.agent_name)

    def _animate(self):
        frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
        phases = [
            ("Transcribing audio...", 0.8),
            ("Analyzing intent...", 0.8),
            ("Polishing vocabulary...", 0.8),
            ("Structuring prompt...", 0.8),
            ("Applying context...", 0.8),
            ("Almost ready...", 2.0),
        ]
        i = 0
        start_time = time.time()

        while not self._stop.is_set():
            frame = frames[i % len(frames)]
            elapsed = time.time() - start_time

            accumulated = 0.0
            current_text = phases[-1][0]
            for text, dur in phases:
                accumulated += dur
                if elapsed < accumulated:
                    current_text = text
                    break

            set_terminal_title(f"{frame} {current_text} | {self.agent_name}")
            i += 1
            time.sleep(0.08)


class HoldToTalkState:
    def __init__(self):
        self.is_recording = False
        self.start_time = 0.0
        self.last_key_time = 0.0
        self.record_proc: subprocess.Popen | None = None
        self.badge_shown: bool = False


def start_recording() -> subprocess.Popen | None:
    """Spawns arecord in background to capture 16kHz WAV."""
    if os.path.exists(TEMP_WAV):
        try:
            os.remove(TEMP_WAV)
        except OSError:
            pass

    cmd = [
        "arecord",
        "-D", "default",
        "-f", "S16_LE",
        "-r", "16000",
        "-c", "1",
        "-t", "wav",
        TEMP_WAV,
    ]
    try:
        return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        return None


def stop_recording(proc: subprocess.Popen | None):
    """Terminates arecord cleanly."""
    if proc:
        try:
            proc.terminate()
            proc.wait(timeout=0.6)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


def run_agent_wrapped(cmd: list[str]):
    """Runs the target agent command wrapped inside a transparent PTY."""
    if not cmd:
        cmd = ["agy"]

    agent_name = Path(cmd[0]).name
    herdr_term = detect_herdr_terminal()
    old_stdin_attr = termios.tcgetattr(sys.stdin)
    master_fd, slave_fd = pty.openpty()

    # Copy real terminal dimensions to slave PTY BEFORE spawning child process
    copy_terminal_winsize(sys.stdin.fileno(), master_fd)

    def handle_sigwinch(signum, frame):
        copy_terminal_winsize(sys.stdin.fileno(), master_fd)

    signal.signal(signal.SIGWINCH, handle_sigwinch)

    proc = subprocess.Popen(
        cmd,
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        close_fds=True,
        preexec_fn=os.setsid,
    )
    os.close(slave_fd)

    state = HoldToTalkState()
    spinner = TitleStatusSpinner(agent_name=agent_name)

    try:
        tty.setraw(sys.stdin.fileno())

        while proc.poll() is None:
            r, _, _ = select.select([sys.stdin.fileno(), master_fd], [], [], 0.04)
            now = time.time()

            # Check if key was released (repeat stopped after initial grace period)
            if state.is_recording:
                elapsed_since_start = now - state.start_time
                elapsed_since_last_key = now - state.last_key_time

                if elapsed_since_start > INITIAL_GRACE_PERIOD and elapsed_since_last_key > REPEAT_TIMEOUT:
                    # KEY RELEASED!
                    state.is_recording = False
                    stop_recording(state.record_proc)
                    state.record_proc = None

                    # Update Herdr terminal status
                    set_herdr_label("✨ Polishing prompt...", terminal=herdr_term)

                    # Start title bar animated spinner
                    spinner.start()

                    # Transcribe the ACTUAL audio recording from disk
                    spoken = ""
                    if voice_prompt and os.path.exists(TEMP_WAV):
                        spoken = voice_prompt.transcribe_audio(TEMP_WAV)

                    if not spoken:
                        spinner.stop()
                        if state.badge_shown:
                            try:
                                os.write(master_fd, get_erase_sequence(RECORDING_BADGE))
                            except Exception:
                                pass
                            state.badge_shown = False
                        set_herdr_label(None, terminal=herdr_term)
                        set_terminal_title(f"[No speech detected] | {agent_name}")
                        continue

                    # Process real spoken text with the vocabulary coach
                    try:
                        res = voice_prompt.elevate_text(spoken)
                        elevated = res.get("elevated_prompt", spoken)

                        # Stop animated spinner and restore title
                        spinner.stop()

                        # Erase the transient inline badge before writing the polished prompt
                        if state.badge_shown:
                            try:
                                os.write(master_fd, get_erase_sequence(RECORDING_BADGE))
                            except Exception:
                                pass
                            state.badge_shown = False

                        # Inject elevated prompt atomically using Bracketed Paste mode
                        inject_prompt_to_pty(master_fd, elevated)

                        # Clear Herdr label and trigger completion toast
                        set_herdr_label(None, terminal=herdr_term)
                        send_desktop_notification("✨ Prompt Polished", "Injected into terminal buffer", expire_ms=2000)

                    except Exception as e:
                        spinner.stop()
                        if state.badge_shown:
                            try:
                                os.write(master_fd, get_erase_sequence(RECORDING_BADGE))
                            except Exception:
                                pass
                            state.badge_shown = False
                        set_herdr_label(None, terminal=herdr_term)
                        set_terminal_title(f"Error elevating: {e}")

            # Output from child agent to terminal
            if master_fd in r:
                try:
                    data = os.read(master_fd, 4096)
                    if data:
                        safe_stdout_write(data)
                except OSError:
                    break

            # Input from user keyboard to agent
            if sys.stdin.fileno() in r:
                try:
                    user_bytes = os.read(sys.stdin.fileno(), 1024)
                except OSError:
                    break

                if not user_bytes:
                    break

                # Intercept Ctrl+Space (byte \x00)
                if b"\x00" in user_bytes:
                    now = time.time()
                    state.last_key_time = now

                    if not state.is_recording:
                        # KEY PRESSED: Update title, label, desktop alert, and inline badge
                        state.is_recording = True
                        state.start_time = now
                        state.record_proc = start_recording()

                        set_terminal_title(f"🎙️ Recording... (Hold Ctrl+Space and speak) | {agent_name}")
                        set_herdr_label("🎙️ Recording...", terminal=herdr_term)
                        send_desktop_notification(
                            "🎙️ Voice Recording...",
                            "Listening... release Ctrl+Space to polish",
                            expire_ms=1200,
                        )

                        # Render safe inline badge into input buffer
                        try:
                            os.write(master_fd, RECORDING_BADGE.encode("utf-8"))
                            state.badge_shown = True
                        except Exception:
                            pass
                    continue

                # Forward all other normal typing directly to the agent
                os.write(master_fd, user_bytes)

    finally:
        spinner.stop()
        set_herdr_label(None, terminal=herdr_term)
        try:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_stdin_attr)
        except Exception:
            pass
        stop_recording(state.record_proc)


def main():
    cmd = sys.argv[1:] if len(sys.argv) > 1 else ["agy"]
    run_agent_wrapped(cmd)


if __name__ == "__main__":
    main()
