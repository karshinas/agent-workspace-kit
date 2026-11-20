#!/usr/bin/env python3
"""Voice autofill: clean dictated text with vocabulary.json and resolve file names.

Usage: autofill.py <text...>   or   echo text | autofill.py [-]
Never fails: on any vocabulary problem the text is passed through unchanged.
"""

import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MAX_DEPTH, MAX_FILES, TOP_N, MIN_SCORE = 4, 5000, 5, 0.75
SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__"}
TICKS = re.compile(r"(`[^`]*`)")
TOKEN = re.compile(r"[a-z0-9]+")


def load_vocab():
    path = Path(os.environ.get("AI_VOICE_DIR") or Path(__file__).resolve().parent) / "vocabulary.json"
    try:
        vocab = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(vocab, dict):
            raise ValueError("top level must be an object")
        return vocab
    except (OSError, ValueError) as exc:
        print(f"autofill: cannot use {path}: {exc}", file=sys.stderr)
        return None


def _word_re(phrase):
    # Path/URL guard: never match when glued to . / ~ : @ \ (a trailing "." before space/end is fine).
    body = r"\s+".join(re.escape(w) for w in phrase.split())
    return re.compile(r"(?<![\w./~:@\\-])" + body + r"(?!\w)(?![./~:@\\-]\S)", re.I)


def _outside_ticks(text, fn):
    return "".join(p if i % 2 else fn(p) for i, p in enumerate(TICKS.split(text)))


def clean(text, vocab):
    def run(seg):
        # Phonetic fixes run before fillers so "dock er" is fixed before "er" is stripped.
        for key in sorted(vocab.get("phonetic_fixes", {}), key=len, reverse=True):
            seg = _word_re(key).sub(lambda _m, v=vocab["phonetic_fixes"][key]: v, seg)
        for filler in vocab.get("fillers", []):
            seg = _word_re(filler).sub("", seg)
        for key in sorted(vocab.get("acronyms_and_names", {}), key=len, reverse=True):
            seg = _word_re(key).sub(lambda _m, v=vocab["acronyms_and_names"][key]: v, seg)
        return re.sub(r",\s*(?=,)", "", re.sub(r" {2,}", " ", seg))  # spaces/orphan commas from fillers

    text = _outside_ticks(text, run).strip()
    whole = text.rstrip(".!?, ").lower()
    for key, value in vocab.get("prompt_shorthands", {}).items():
        if whole == key.lower():
            return value, True
    return text, False


def candidate_files():
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True, timeout=1)
        if top.returncode == 0:
            out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, timeout=1)
            files = [f for f in out.stdout.splitlines() if f.count("/") < MAX_DEPTH]
            return files[:MAX_FILES]
    except (OSError, subprocess.SubprocessError):
        pass
    files = []
    for root, dirs, names in os.walk("."):
        rel = os.path.relpath(root, ".")
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        dirs[:] = [] if depth >= MAX_DEPTH - 1 else [d for d in dirs if d not in SKIP_DIRS]
        files += [os.path.normpath(os.path.join(rel, n)) for n in names]
        if len(files) >= MAX_FILES:
            break
    return files[:MAX_FILES]


def resolve(text, files):
    # Spoken prose only: drop backticks and any word that looks like a path/URL/email.
    prose = "".join(TICKS.split(text)[::2]).split()
    words = [w for x in prose if not re.search(r"[./~:@\\]", x.strip(".,!?;")) for w in TOKEN.findall(x.lower())]
    grams = {tuple(words[i:i + n]) for n in (1, 2, 3) for i in range(len(words) - n + 1)}
    # Each gram: forms to compare as-is, plus a token-sorted form ("bootstrap test" ~ test_bootstrap).
    forms = []
    for g in grams:
        if sum(map(len, g)) < 3:
            continue
        forms += [("".join(g), "", g), ("_".join(g), "", g), ("-".join(g), "", g), (" ".join(sorted(g)), "s", g)]
    best = {}
    stems = {}
    for f in files:
        stems.setdefault(Path(f).stem.lower(), []).append(f)
    for stem, paths in stems.items():
        sorted_stem = " ".join(sorted(TOKEN.findall(stem)))
        score, hit = 0.0, ()
        for form, kind, g in forms:
            sm = difflib.SequenceMatcher(None, form, sorted_stem if kind else stem)
            if sm.real_quick_ratio() > score and sm.quick_ratio() > score:
                r = sm.ratio()
                if r > score:
                    score, hit = r, g
        if score >= MIN_SCORE:
            for p in paths:
                best[p] = (score, " ".join(hit))
    top = sorted(best.items(), key=lambda kv: (-kv[1][0], kv[0]))[:TOP_N]
    return "\n".join(f'- {p} ({s:.2f} · "{w}")' for p, (s, w) in top)


def main(argv):
    args = argv[1:]
    text = (sys.stdin.read() if not args or args == ["-"] else " ".join(args)).strip()
    vocab = load_vocab()
    if vocab is None:
        print(text)
        return 0
    try:
        out, shorthand = clean(text, vocab)
        block = "" if shorthand else resolve(out, candidate_files())
    except Exception as exc:  # user-edited vocabulary may have a bad schema; never fail
        print(f"autofill: {exc!r}; passing text through", file=sys.stderr)
        print(text)
        return 0
    print(out + ("\n\n[Resolved Context]\n" + block if block else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
