#!/usr/bin/env python3
"""Tiny Figma REST CLI (personal access token). Stdlib only.
  figma.py setup                      save token (hidden input) to ~/.config/figma/credentials
  figma.py check                      test the token
  figma.py node  <frame-link>         short text summary of the frame (layout, texts, colours)
  figma.py image <frame-link> <out.png>   export the frame as PNG (2x)
"""
import getpass, json, os, re, sys, urllib.error, urllib.parse, urllib.request

CRED = os.path.expanduser("~/.config/figma/credentials")
API = "https://api.figma.com/v1"


def token():
    t = os.environ.get("FIGMA_TOKEN")
    if not t and os.path.exists(CRED):
        t = open(CRED).read().strip()
    if not t:
        sys.exit("Missing: Figma token. Run: python3 .claude/skills/figma-setup/scripts/figma.py setup")
    return t


def get(path):
    req = urllib.request.Request(API + path, headers={"X-Figma-Token": token()})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Figma error {e.code}: {e.read().decode()[:200]}")
    except urllib.error.URLError as e:
        sys.exit(f"Cannot reach Figma: {e.reason}")


def parse(link):
    """Figma link -> (file_key, node_id). node-id in links uses '-', the API uses ':'."""
    m = re.search(r"figma\.com/(?:design|file|proto)/([A-Za-z0-9]+)", link)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(link).query)
    if not m or "node-id" not in q:
        sys.exit("Need a frame link with node-id= (select frame > right-click > Copy link to selection)")
    return m.group(1), q["node-id"][0].replace("-", ":")


def hexc(c):
    return "#%02x%02x%02x" % tuple(round(c[k] * 255) for k in "rgb")


def walk(n, depth, out, maxdepth=8):
    if depth > maxdepth or n.get("visible") is False:
        return
    bits = [f'{"  " * depth}{n["type"].lower()} "{n.get("name", "")}"']
    b = n.get("absoluteBoundingBox")
    if b:
        bits.append(f'{round(b["width"])}x{round(b["height"])}')
    if n.get("layoutMode") and n["layoutMode"] != "NONE":
        bits.append(f'{n["layoutMode"].lower()} gap {n.get("itemSpacing", 0)} pad {n.get("paddingTop", 0)}/{n.get("paddingRight", 0)}/{n.get("paddingBottom", 0)}/{n.get("paddingLeft", 0)}')
    fills = [f for f in n.get("fills", []) if f.get("type") == "SOLID" and f.get("visible", True)]
    if fills:
        bits.append("fill " + hexc(fills[0]["color"]))
    if n.get("cornerRadius"):
        bits.append(f'radius {n["cornerRadius"]}')
    if n["type"] == "TEXT":
        s = n.get("style", {})
        bits.append(f'{s.get("fontFamily", "")} {s.get("fontSize", "")}/{s.get("fontWeight", "")}: "{n.get("characters", "")[:120]}"')
    out.append(" · ".join(bits))
    for c in n.get("children", []):
        walk(c, depth + 1, out, maxdepth)


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else ""
    if cmd == "setup":
        t = getpass.getpass("Figma personal access token (hidden): ").strip()
        os.makedirs(os.path.dirname(CRED), exist_ok=True)
        with open(os.open(CRED, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(t)
        print(f"Saved to {CRED}")
    elif cmd == "check":
        me = get("/me")
        print(f'OK user {me.get("handle")} ({me.get("email")})')
    elif cmd == "node" and len(a) == 2:
        key, nid = parse(a[1])
        doc = get(f"/files/{key}/nodes?ids={urllib.parse.quote(nid)}")["nodes"][nid]["document"]
        out = []
        walk(doc, 0, out)
        print("\n".join(out))
    elif cmd == "image" and len(a) == 3:
        key, nid = parse(a[1])
        url = get(f"/images/{key}?ids={urllib.parse.quote(nid)}&format=png&scale=2")["images"].get(nid)
        if not url:
            sys.exit("Figma returned no image for that node")
        os.makedirs(os.path.dirname(os.path.abspath(a[2])), exist_ok=True)
        urllib.request.urlretrieve(url, a[2])
        print(f"Saved {a[2]}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
