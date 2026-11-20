#!/usr/bin/env python3
"""Routing evaluator: which skill description best matches a prompt?

Deterministic lexical ranker (BM25-lite over name + description), no LLM, so it is
a proxy for routing, not a measurement of a real model. Candidate pool = every
core/skills/*/SKILL.md at --ref (default: working tree) + evals/distractors.json
(plugin skills). Cases: evals/cases/<skill>.json = {"skill", "positive": [...], "negative": [...]}.
  positive: rank-1 must be <skill>.   negative: rank-1 must NOT be <skill>.
Collision = a positive whose rank-1 is another surviving original skill.

Run: python3 scripts/run_skill_evals.py [--ref 49933f5] [--verbose]
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOP = set("a an the and or of to in on for with is it this that my me i we you be do does at by as from into your our its are can".split())


def toks(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


def terms(text: str) -> list[str]:
    """Unigrams + adjacent bigrams, so a verbatim trigger phrase ("set up jira") earns credit."""
    t = toks(text)
    return t + [f"{a}_{b}" for a, b in zip(t, t[1:])]


def parse_fm(text: str) -> tuple[str, str] | None:
    """Frontmatter name/description; handles CRLF and `>`/`|` block scalars. Raises on an empty description."""
    m = re.match(r"---\n(.*?)\n---", text.replace("\r\n", "\n"), re.S)
    if not m:
        return None
    lines, name, desc, i = m.group(1).split("\n"), None, None, 0
    while i < len(lines):
        k = re.match(r"(name|description):\s*(.*)$", lines[i])
        i += 1
        if not k:
            continue
        val = k.group(2).strip()
        if k.group(1) == "description" and re.fullmatch(r"[>|][+-]?", val):
            block = []
            while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            val = " ".join(b for b in block if b)
        if k.group(1) == "name":
            name = val
        else:
            desc = val
    if name and not desc:
        raise ValueError(f"skill {name!r}: empty description in frontmatter")
    return (name, desc) if name else None


def load_pool(ref: str | None) -> dict[str, str]:
    """name -> searchable text (name repeated for weight + description)."""
    docs: dict[str, str] = {}
    if ref:
        files = subprocess.run(["git", "ls-tree", "-r", "--name-only", ref, "core/skills"],
                               cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
        read = lambda f: subprocess.run(["git", "show", f"{ref}:{f}"], cwd=ROOT,
                                        capture_output=True, text=True, check=True).stdout
        files = [f for f in files if f.endswith("/SKILL.md")]
    else:
        files = [str(p.relative_to(ROOT)) for p in sorted((ROOT / "core/skills").glob("*/SKILL.md"))]
        read = lambda f: (ROOT / f).read_text()
    for f in files:
        fm = parse_fm(read(f))
        if fm:
            docs[fm[0]] = f"{fm[0]} {fm[0]} {fm[1]}"
    for d in json.loads((ROOT / "evals/distractors.json").read_text()):
        docs.setdefault(d["name"], f"{d['name']} {d['name']} {d['description']}")
    return docs


class Ranker:
    def __init__(self, docs: dict[str, str]):
        self.tf = {n: Counter(terms(t)) for n, t in docs.items()}
        self.len = {n: sum(c.values()) for n, c in self.tf.items()}
        self.avg = sum(self.len.values()) / len(docs)
        df = Counter(t for c in self.tf.values() for t in c)
        self.idf = {t: math.log(1 + (len(docs) - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def rank(self, prompt: str) -> list[tuple[str, float]]:
        q = set(terms(prompt))
        scores = []
        for n, c in self.tf.items():
            s = 0.0
            for t in q & c.keys():
                f = c[t]
                s += self.idf[t] * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * self.len[n] / self.avg))
            scores.append((n, s))
        return sorted(scores, key=lambda x: (-x[1], x[0]))


def load_cases() -> list[dict]:
    cases = []
    for p in sorted((ROOT / "evals/cases").glob("*.json")):
        c = json.loads(p.read_text())
        if (not isinstance(c, dict) or set(c) != {"skill", "positive", "negative"} or c["skill"] != p.stem
                or not all(isinstance(c[k], list) and all(isinstance(x, str) for x in c[k]) for k in ("positive", "negative"))):
            raise ValueError(f"{p.name}: must be {{skill == filename, positive: [str], negative: [str]}}")
        cases.append(c)
    return cases


NEAR_TIE = 0.05  # top score within 5% of the competitor = lexical noise, not a real collision


def evaluate(ref: str | None, only: set[str] | None = None) -> dict:
    docs = load_pool(ref)
    ranker = Ranker(docs)
    cases = load_cases()
    originals = {c["skill"] for c in cases}
    res = {"pool": len(docs), "absent": [], "pos": 0, "pos_ok": 0, "neg": 0, "neg_ok": 0,
           "collisions": [], "ambiguous": [], "misses": []}

    def miss(skill, label, prompt, top, ranked):
        res["misses"].append((skill, label + prompt, top[0]))
        score = dict(ranked)
        rival = top[0] if top[0] != skill else ranked[1][0]
        if abs(score[top[0]] - score[rival if top[0] == skill else skill]) <= NEAR_TIE * top[1]:
            res["ambiguous"].append((skill, rival, label + prompt))
        elif not label and top[0] in originals:
            res["collisions"].append((skill, top[0], prompt))

    for c in cases:
        if only is not None and c["skill"] not in only:
            continue
        if c["skill"] not in docs:
            res["absent"].append(c["skill"])
            continue
        for p in c["positive"]:
            ranked = ranker.rank(p)
            res["pos"] += 1
            if ranked[0][0] == c["skill"]:
                res["pos_ok"] += 1
            else:
                miss(c["skill"], "", p, ranked[0], ranked)
        for p in c["negative"]:
            ranked = ranker.rank(p)
            res["neg"] += 1
            if ranked[0][0] != c["skill"]:
                res["neg_ok"] += 1
            else:
                miss(c["skill"], "NEG: ", p, ranked[0], ranked)
    return res


def report(label: str, r: dict, verbose: bool) -> None:
    pct = lambda a, b: f"{100 * a / b:.1f}%" if b else "n/a"
    print(f"== {label}: pool={r['pool']} skills ==")
    print(f"rank-1 positives : {r['pos_ok']}/{r['pos']} ({pct(r['pos_ok'], r['pos'])})")
    print(f"negatives held   : {r['neg_ok']}/{r['neg']} ({pct(r['neg_ok'], r['neg'])})")
    print(f"collisions (original vs original): {len(r['collisions'])}   ambiguous near-ties (<5%): {len(r['ambiguous'])}")
    if r["absent"]:
        print(f"skills absent at this ref (excluded): {', '.join(r['absent'])}")
    if verbose:
        for s, p, top in r["misses"]:
            print(f"  MISS [{s}] -> {top}: {p}")
        for s, o, p in r["collisions"]:
            print(f"  COLLISION {s} <-> {o}: {p}")
        for s, o, p in r["ambiguous"]:
            print(f"  AMBIGUOUS {s} ~ {o} (margin <5%): {p}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", help="git ref to read the skill pool from (e.g. 49933f5); default working tree")
    ap.add_argument("--verbose", "-v", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any miss or collision")
    a = ap.parse_args()
    r = evaluate(a.ref)
    report(a.ref or "working tree", r, a.verbose)
    if a.ref:  # like-for-like: HEAD restricted to skills that exist at the ref
        report("working tree, common skills only", evaluate(None, {c["skill"] for c in load_cases()} - set(r["absent"])), a.verbose)
    return 1 if a.strict and (r["misses"] or r["collisions"]) else 0


if __name__ == "__main__":
    sys.exit(main())
