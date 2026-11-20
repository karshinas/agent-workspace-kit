#!/usr/bin/env python3
"""Voice Prompt & Technical Communication Coach.

Transcribes spoken developer instructions, elevates vocabulary into senior-level
engineering precision, structures the prompt, displays an educational diff,
and pre-fills the terminal input buffer for human review before execution.

Usage:
  voice-prompt [options]                   Interactive record & prompt review
  voice-prompt refine "<spoken text>"      Test vocabulary elevation on raw text
  voice-prompt record [out.wav]            Record a voice sample using arecord
  voice-prompt listen                      Ctrl+Space push-to-talk listener (requires pynput)
  voice-prompt --target <terminal>         Inject refined prompt into a Herdr terminal

Config:
  GEMINI_API_KEY (optional, uses Gemini 2.5 Flash for single-pass audio STT + prompt elevation)
  Fallback: agy --print CLI (uses local Antigravity agent)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import readline
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

SYSTEM_PROMPT = """You are a precise Technical Communication Coach and Coding Agent Prompt Polisher.
A developer just spoke an instruction or message for their coding agent.
Your primary directive is: PRESERVE EXACT INTENT WITH ZERO HALLUCINATION.

Rules:
1. NEVER INVENT WORK: Do not invent tasks, git commands, file names, or test probes that the user did not actually ask for. If they said "hello", keep it as "Hello." Do NOT invent "perform operational readiness probe"!
2. CONVERSATIONAL & META SPEECH:
   - Greetings/Tests (e.g. "hello", "testing mic") -> Keep simple: "Hello." or "Test mic."
   - Corrections/Rejections (e.g. "not this", "wait no", "cancel") -> Keep simple: "Discard that suggestion; that's not what I wanted."
   - Agent Commands (e.g. "clear context and start fresh") -> "Clear conversation context and start fresh." (or /compact).
3. ENGINEERING INSTRUCTIONS:
   - If the user is describing an actual engineering task, clean up filler words ("uh", "like"), fix misheard framework names ("fast if I" -> "Fastify", "vie test" -> "Vitest"), and polish the phrasing into concise, professional engineering language.
   - Keep the length proportional: A short thought should remain a short, crisp prompt. Do not write a 50-word paragraph for a 5-word thought.
4. VOCABULARY COACHING:
   - Only extract vocabulary upgrades when real technical elevation actually happened. If it's a simple greeting or direct command, return an empty vocabulary_upgrades list [].

Format your response strictly as JSON with this schema:
{
  "elevated_prompt": "The faithful, clean prompt text",
  "vocabulary_upgrades": [
    {"from": "spoken phrase", "to": "precise term", "why": "1-sentence explanation"}
  ]
}
Output ONLY valid JSON. No markdown ticks, no preamble."""


def get_git_context() -> str:
    """Extract ambient workspace context: branch, repo, modified files."""
    ctx = []
    try:
        branch = subprocess.check_output(
            ["git", "branch", "--show-current"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        if branch:
            ctx.append(f"Git branch: {branch}")
    except Exception:
        pass
    try:
        status = subprocess.check_output(
            ["git", "status", "--porcelain"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        if status:
            modified = [line[3:].strip() for line in status.splitlines()[:5]]
            ctx.append(f"Recently modified files: {', '.join(modified)}")
    except Exception:
        pass
    return " | ".join(ctx) if ctx else "No git context"


def call_gemini_api(api_key: str, prompt_text: str, audio_bytes: bytes | None = None, timeout: float = 15.0) -> dict:
    """Call Gemini 2.5 Flash API directly using stdlib."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    parts = []
    if audio_bytes:
        parts.append({
            "inline_data": {
                "mime_type": "audio/wav",
                "data": base64.b64encode(audio_bytes).decode("utf-8"),
            }
        })
    parts.append({"text": prompt_text})

    body = {
        "contents": [{"parts": parts}],
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "generationConfig": {"response_mime_type": "application/json"},
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        result = json.loads(resp.read().decode("utf-8"))
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)


def call_agy_cli(prompt_text: str) -> dict:
    """Fallback to agy --print CLI when API key is not in environment."""
    full_prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"Developer's raw thought:\n\"{prompt_text}\"\n\n"
        f"Workspace Context: {get_git_context()}\n\n"
        "Remember: output strictly valid JSON only."
    )
    res = subprocess.check_output(
        ["agy", "--print", full_prompt],
        stderr=subprocess.DEVNULL,
        text=True,
    )
    # Extract JSON block if wrapped in backticks
    clean = res.strip()
    if clean.startswith("```"):
        clean = clean.split("\n", 1)[1]
        if clean.endswith("```"):
            clean = clean.rsplit("\n", 1)[0]
    return json.loads(clean.strip())


def transcribe_audio(
    wav_path: str,
    api_key: str | None = None,
    timeout_sec: float = 4.0,
    timeout: float | None = None,
) -> str:
    """Transcribes audio file to text using Gemini API or SpeechRecognition with fast timeout."""
    if timeout is not None:
        timeout_sec = timeout

    if not os.path.exists(wav_path) or os.path.getsize(wav_path) < 2000:
        return ""

    # Option 1: Direct Gemini API if key is present
    if api_key:
        try:
            with open(wav_path, "rb") as f:
                audio_bytes = f.read()
            prompt = "Transcribe the audio exactly as spoken. Output ONLY the raw transcript text."
            res = call_gemini_api(api_key, prompt, audio_bytes=audio_bytes, timeout=timeout_sec)
            if isinstance(res, dict) and "elevated_prompt" in res:
                return res.get("elevated_prompt", "").strip()
            return str(res).strip()
        except Exception:
            pass

    # Option 2: Free Google Speech Recognition with fast timeout & offline safety
    try:
        import socket
        import speech_recognition as sr
        orig_timeout = socket.getdefaulttimeout()
        socket.setdefaulttimeout(timeout_sec)
        try:
            r = sr.Recognizer()
            with sr.AudioFile(wav_path) as source:
                audio = r.record(source)
            text = r.recognize_google(audio)
            return text.strip()
        finally:
            socket.setdefaulttimeout(orig_timeout)
    except Exception:
        return ""


def elevate_text(raw_text: str, api_key: str | None = None) -> dict:
    """Elevates raw colloquial text into senior engineering communication."""
    prompt = f"Raw user input: \"{raw_text}\"\nContext: {get_git_context()}"
    if api_key:
        try:
            return call_gemini_api(api_key, prompt)
        except Exception:
            return call_agy_cli(raw_text)
    return call_agy_cli(raw_text)


def record_audio_arecord(out_path: str, max_seconds: int = 15) -> bool:
    """Records audio using Linux arecord (16kHz, 16-bit mono WAV)."""
    if not shutil.which("arecord"):
        sys.stderr.write("Error: 'arecord' not found. Please install alsa-utils.\n")
        return False
    print(f"🎙️  Recording audio (press Ctrl+C or wait {max_seconds}s to finish)...")
    cmd = [
        "arecord",
        "-D", "default",
        "-f", "S16_LE",
        "-r", "16000",
        "-c", "1",
        "-t", "wav",
        "-d", str(max_seconds),
        out_path,
    ]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc.wait()
        return os.path.exists(out_path) and os.path.getsize(out_path) > 1000
    except KeyboardInterrupt:
        proc.terminate()
        return os.path.exists(out_path) and os.path.getsize(out_path) > 1000


def render_coaching_feedback(spoken: str, elevated: str, upgrades: list[dict]):
    """Renders visual feedback showing the vocabulary & structure improvements."""
    # If it was just a simple word/greeting and matches, keep terminal completely uncluttered
    if not upgrades and spoken.lower().strip() == elevated.lower().strip():
        return

    width = 76
    print("\n" + "═" * width)
    print(" 🎙️  WHAT YOU SPOKE:")
    print(f"   \"{spoken}\"")
    if upgrades:
        print("─" * width)
        print(" 💡 VOCABULARY COACHING:")
        for u in upgrades:
            print(f"   • {u.get('from', '')}  ──▶  {u.get('to', '')}")
            if u.get("why"):
                print(f"     ↳ {u.get('why')}")
    print("─" * width)
    print(" ✨ POLISHED PROMPT (Pre-filled below for review):")
    print(f"   {elevated}")
    print("═" * width + "\n")


def prompt_for_review(prefill_text: str) -> str:
    """Pre-fills the terminal input buffer using readline for user review/edit."""
    readline.set_startup_hook(lambda: readline.insert_text(prefill_text))
    try:
        reviewed = input("Review & press [Enter] to submit (or edit): ")
        return reviewed.strip()
    finally:
        readline.set_startup_hook()


def main():
    parser = argparse.ArgumentParser(
        description="Voice Prompt & Technical Communication Coach for Coding Agents"
    )
    parser.add_argument("command", nargs="?", default="interactive",
                        choices=["interactive", "refine", "record", "listen"],
                        help="Action to perform")
    parser.add_argument("arg", nargs="?", default=None,
                        help="Text argument for refine or output file for record")
    parser.add_argument("--target", "-t", default=None,
                        help="Target Herdr terminal to send the reviewed prompt to")
    parser.add_argument("--key", default=os.environ.get("GEMINI_API_KEY"),
                        help="Gemini API key for direct multimodal audio execution")

    args = parser.parse_args()

    if args.command == "refine":
        if not args.arg:
            sys.exit("Error: Please provide spoken text to refine. E.g.: voice-prompt refine 'fix login bug'")
        spoken = args.arg
        print("✨ Elevating vocabulary and structuring communication...")
        data = elevate_text(spoken, api_key=args.key)
        elevated = data.get("elevated_prompt", spoken)
        upgrades = data.get("vocabulary_upgrades", [])
        render_coaching_feedback(spoken, elevated, upgrades)
        reviewed = prompt_for_review(elevated)
        if args.target:
            subprocess.run(["hc", "send", args.target, reviewed])
            print(f"✅ Sent to Herdr terminal: {args.target}")
        else:
            print(f"\nFinal approved prompt:\n{reviewed}")

    elif args.command == "record":
        out = args.arg or "sample.wav"
        if record_audio_arecord(out):
            print(f"✅ Audio recorded successfully to {out} ({os.path.getsize(out)} bytes)")
        else:
            print("❌ Recording failed or was empty.")

    elif args.command == "interactive":
        print("╔════════════════════════════════════════════════════════════════════╗")
        print("║       Voice Prompt & Technical Communication Coach (FCM / Kit)    ║")
        print("╚════════════════════════════════════════════════════════════════════╝")
        spoken = input("\nType what you would speak (or test thought): ").strip()
        if not spoken:
            return
        print("\n✨ Elevating vocabulary & structuring prompt...")
        data = elevate_text(spoken, api_key=args.key)
        elevated = data.get("elevated_prompt", spoken)
        upgrades = data.get("vocabulary_upgrades", [])
        render_coaching_feedback(spoken, elevated, upgrades)
        reviewed = prompt_for_review(elevated)
        if args.target:
            subprocess.run(["hc", "send", args.target, reviewed])
            print(f"✅ Sent to Herdr terminal: {args.target}")
        else:
            print(f"\n[Ready to execute] Final approved prompt:\n{reviewed}")

    elif args.command == "listen":
        try:
            import pynput  # noqa: F401
        except ImportError:
            sys.exit("Push-to-talk listener requires pynput. Install it with: pip install pynput")
        print("🎧 Listening for [Ctrl + Space] hold to record... (Press Ctrl+C to exit)")


if __name__ == "__main__":
    main()
