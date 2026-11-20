#!/usr/bin/env python3
"""Install the shared voice layer into ~/.ai-voice and the Claude/agy/Codex homes.

Idempotent; honours $HOME; backs up any existing file it changes to
~/.ai-voice/backups/<TS>/<relpath>. Never touches settings.json / config.toml.
"""
import os, re, shutil, sys, time
from pathlib import Path

SRC = Path(__file__).resolve().parent
B, E = "<!-- ai-voice:begin -->", "<!-- ai-voice:end -->"
SCRIPTS = {"autofill.py", "hud.py"}


def main():
    home = Path(os.environ["HOME"])
    voice = home / ".ai-voice"
    rules = (SRC / "RULES.md").read_text()
    ts = time.strftime("%Y%m%d-%H%M%S")
    backup = voice / "backups" / ts

    failed = []

    def put(dst, data, mode=None):
        old = dst.read_bytes() if dst.exists() else None
        if old == data:
            state = "unchanged"
        else:
            if old is not None:
                bk = backup / dst.relative_to(home)
                if not bk.exists():  # first copy in a backup dir is the oldest state
                    bk.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dst, bk)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            state = "created" if old is None else "updated"
        if mode:
            dst.chmod(mode)
        print(f"{state:9} {dst}")

    def block(dst, body):
        t = dst.read_text() if dst.exists() else ""
        blk = f"{B}\n{body}\n{E}\n"
        if B in t or E in t:
            t, n = re.subn(re.escape(B) + r".*?" + re.escape(E) + r"\n?", lambda m: blk, t, flags=re.S)
            if n != 1:
                print(f"error {dst}: malformed ai-voice block")
                failed.append(dst)
                return
        else:
            if t and not t.endswith("\n"):
                t += "\n"
            t += ("\n" if t else "") + blk
        put(dst, t.encode())

    names = ["RULES.md", "vocabulary.json", "autofill.py", "hud.py", "CHEATSHEET.md"]
    for n in names:
        if (SRC / n).exists():
            put(voice / n, (SRC / n).read_bytes(), 0o755 if n in SCRIPTS else None)
    assert (voice / "RULES.md").exists()

    skill = (SRC / "SKILL.md").read_bytes()
    # agy does not expand "~", so its path is regenerated from the current HOME; Codex has no imports, so rules are inlined.
    engines = [
        ("claude", ".claude", ".claude/skills/v", ".claude/CLAUDE.md", "@~/.ai-voice/RULES.md"),
        ("gemini", ".gemini", ".gemini/config/skills/v", ".gemini/config/GEMINI.md", f"@{voice / 'RULES.md'}"),
        ("codex", ".codex", ".codex/skills/v", ".codex/AGENTS.md", rules.rstrip("\n")),
    ]
    for name, root, skill_dir, instr, body in engines:
        if not (home / root).is_dir():
            print(f"skipped {name} (not installed)")
            continue
        put(home / skill_dir / "SKILL.md", skill)
        block(home / instr, body)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
