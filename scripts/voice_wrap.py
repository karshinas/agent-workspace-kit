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

Usage:
  voice-wrap agy
  voice-wrap claude
  voice-wrap codex
  voice-wrap hc
"""

from __future__ import annotations

import fcntl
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


def copy_terminal_winsize(src_fd: int, dst_fd: int):
    """Copies terminal row/col dimensions using standard POSIX ioctl."""
    try:
        buf = fcntl.ioctl(src_fd, termios.TIOCGWINSZ, b"\x00" * 8)
        fcntl.ioctl(dst_fd, termios.TIOCSWINSZ, buf)
    except Exception:
        pass


def set_terminal_title(title: str):
    """Sets terminal / tab title via standard ANSI OSC sequence."""
    try:
        sys.stdout.buffer.write(f"\x1b]0;{title}\x07".encode("utf-8"))
        sys.stdout.buffer.flush()
    except Exception:
        pass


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
        self.record_proc = None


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
    old_stdin_attr = termios.tcgetattr(sys.stdin)
    master_fd, slave_fd = pty.openpty()

    # CRITICAL: Copy real terminal dimensions to slave PTY BEFORE spawning child process
    # Without this, Ratatui (used by Codex CLI) gets 0x0 size and renders an empty window!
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

                    # Start title bar animated spinner
                    spinner.start()

                    # Transcribe the ACTUAL audio recording from disk
                    spoken = ""
                    if voice_prompt and os.path.exists(TEMP_WAV):
                        spoken = voice_prompt.transcribe_audio(TEMP_WAV)

                    if not spoken:
                        spinner.stop()
                        set_terminal_title(f"[No speech detected] | {agent_name}")
                        continue

                    # Process real spoken text with the vocabulary coach
                    try:
                        res = voice_prompt.elevate_text(spoken)
                        elevated = res.get("elevated_prompt", spoken)

                        # Stop animated spinner and restore title
                        spinner.stop()

                        # Write elevated prompt directly to agent master PTY (WITHOUT Enter)
                        # Screen buffer remains 100% pristine so Codex/agy/Claude render naturally!
                        os.write(master_fd, elevated.encode("utf-8"))
                    except Exception as e:
                        spinner.stop()
                        set_terminal_title(f"Error elevating: {e}")

            # Output from child agent to terminal
            if master_fd in r:
                try:
                    data = os.read(master_fd, 4096)
                    if data:
                        sys.stdout.buffer.write(data)
                        sys.stdout.buffer.flush()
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
                        # KEY PRESSED: Update title bar without touching screen buffer
                        state.is_recording = True
                        state.start_time = now
                        state.record_proc = start_recording()
                        set_terminal_title(f"🎙️ Recording... (Hold Ctrl+Space and speak) | {agent_name}")
                    continue

                # Forward all other normal typing directly to the agent
                os.write(master_fd, user_bytes)

    finally:
        spinner.stop()
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_stdin_attr)
        stop_recording(state.record_proc)


def main():
    cmd = sys.argv[1:] if len(sys.argv) > 1 else ["agy"]
    run_agent_wrapped(cmd)


if __name__ == "__main__":
    main()
