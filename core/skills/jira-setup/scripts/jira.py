#!/usr/bin/env python3
"""Tiny Jira Cloud CLI (stdlib only). Short plain-text output to keep AI token use low.

Credentials: env vars JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN, JIRA_PROJECT
or ~/.config/jira/credentials (KEY=VALUE lines, written by `setup`, chmod 600).
"""
import argparse, base64, csv, getpass, json, os, sys, urllib.error, urllib.request
from pathlib import Path

CRED = Path.home() / ".config" / "jira" / "credentials"
KEYS = ("JIRA_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT")


def load_cfg():
    cfg = {}
    if CRED.exists():
        for line in CRED.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip()
    cfg.update({k: os.environ[k] for k in KEYS if os.environ.get(k)})
    missing = [k for k in KEYS if not cfg.get(k)]
    if missing:
        sys.exit(f"Missing: {', '.join(missing)}. Run: python3 {sys.argv[0]} setup")
    cfg["JIRA_URL"] = cfg["JIRA_URL"].rstrip("/")
    return cfg


def api(cfg, method, path, body=None):
    auth = base64.b64encode(f"{cfg['JIRA_EMAIL']}:{cfg['JIRA_API_TOKEN']}".encode()).decode()
    req = urllib.request.Request(cfg["JIRA_URL"] + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Basic {auth}", "Accept": "application/json",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")[:400]
        hint = {401: "wrong email or API token", 403: "no permission on this project",
                404: "wrong site URL, project key or issue key"}.get(e.code, "")
        raise SystemExit(f"Jira error {e.code}{' (' + hint + ')' if hint else ''}: {msg}")
    except urllib.error.URLError as e:
        raise SystemExit(f"Cannot reach {cfg['JIRA_URL']}: {e.reason}")


# Jira Cloud v3 stores rich text as ADF; we only need plain paragraphs and bullets.
def to_adf(text):
    content, bullets = [], []
    def flush():
        if bullets:
            content.append({"type": "bulletList", "content": [
                {"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": b}]}]}
                for b in bullets]})
            bullets.clear()
    for line in (text or "").splitlines():
        if line.startswith("- "):
            bullets.append(line[2:])
            continue
        flush()
        if line.strip():
            content.append({"type": "paragraph", "content": [{"type": "text", "text": line}]})
    flush()
    return {"type": "doc", "version": 1, "content": content}


def from_adf(node):
    if not node:
        return ""
    if node.get("type") == "text":
        return node.get("text", "")
    parts = [from_adf(c) for c in node.get("content", [])]
    if node.get("type") == "listItem":
        return "- " + "".join(parts).strip() + "\n"
    if node.get("type") in ("paragraph", "heading"):
        return "".join(parts) + "\n"
    return "".join(parts)


def cmd_setup(_):
    print("Jira setup. The token is typed here only and never shown.\n")
    vals = {
        "JIRA_URL": input("Jira site URL (e.g. https://yourcompany.atlassian.net): ").strip().rstrip("/"),
        "JIRA_EMAIL": input("Atlassian login email: ").strip(),
        "JIRA_API_TOKEN": getpass.getpass("API token (input hidden): ").strip(),
        "JIRA_PROJECT": input("Project key (e.g. ACAD): ").strip().upper(),
    }
    if not vals["JIRA_URL"].startswith("https://"):
        sys.exit("URL must start with https://")
    if not all(vals.values()):
        sys.exit("All four values are required.")
    CRED.parent.mkdir(parents=True, exist_ok=True)
    CRED.write_text("".join(f"{k}={v}\n" for k, v in vals.items()))
    CRED.chmod(0o600)
    print(f"Saved to {CRED} (only you can read it). Now run: python3 {sys.argv[0]} check")


def cmd_check(cfg, _):
    me = api(cfg, "GET", "/rest/api/3/myself")
    print(f"OK user: {me.get('displayName')} ({me.get('emailAddress') or 'email hidden'})")
    p = api(cfg, "GET", f"/rest/api/3/project/{cfg['JIRA_PROJECT']}")
    types = ", ".join(t["name"] for t in p.get("issueTypes", []))
    print(f"OK project: {p['key']} · {p['name']} · issue types: {types}")


def cmd_mine(cfg, a):
    jql = f"project={cfg['JIRA_PROJECT']} AND assignee=currentUser() AND statusCategory!=Done ORDER BY priority DESC, created ASC"
    r = api(cfg, "POST", "/rest/api/3/search/jql",
            {"jql": jql, "maxResults": a.limit, "fields": ["summary", "status", "priority"]})
    issues = r.get("issues", [])
    for i in issues:
        f = i["fields"]
        print(f"{i['key']} | {(f.get('priority') or {}).get('name', '-')} | {f['status']['name']} | {f['summary']}")
    if not issues:
        print("No open tickets assigned to you.")


def cmd_get(cfg, a):
    i = api(cfg, "GET", f"/rest/api/3/issue/{a.key}?fields=summary,status,priority,issuetype,parent,description,comment,assignee")
    f = i["fields"]
    print(f"{i['key']} [{f['issuetype']['name']}] {f['summary']}")
    print(f"Status: {f['status']['name']} · Priority: {(f.get('priority') or {}).get('name', '-')}"
          + (f" · Parent: {f['parent']['key']}" if f.get("parent") else "")
          + f" · Assignee: {(f.get('assignee') or {}).get('displayName', 'unassigned')}")
    print("\n" + (from_adf(f.get("description")).strip() or "(no description)"))
    comments = f.get("comment", {}).get("comments", [])[-3:]
    for c in comments:
        print(f"\n# {c['author']['displayName']}: {from_adf(c['body']).strip()}")


def create_issue(cfg, summary, itype, desc="", priority=None, labels=None, parent=None):
    fields = {"project": {"key": cfg["JIRA_PROJECT"]}, "summary": summary, "issuetype": {"name": itype}}
    if desc:
        fields["description"] = to_adf(desc)
    if priority:
        fields["priority"] = {"name": priority}
    if labels:
        fields["labels"] = labels
    if parent:
        fields["parent"] = {"key": parent}
    return api(cfg, "POST", "/rest/api/3/issue", {"fields": fields})["key"]


def cmd_create(cfg, a):
    desc = Path(a.desc_file).read_text(encoding="utf-8") if a.desc_file else (a.desc or "")
    print(create_issue(cfg, a.summary, a.type, desc, a.priority, a.label, a.parent))


def cmd_update(cfg, a):
    fields = {}
    if a.summary: fields["summary"] = a.summary
    if a.desc: fields["description"] = to_adf(a.desc)
    if a.priority: fields["priority"] = {"name": a.priority}
    if not fields:
        sys.exit("Nothing to update.")
    api(cfg, "PUT", f"/rest/api/3/issue/{a.key}", {"fields": fields})
    print(f"Updated {a.key}")


def cmd_comment(cfg, a):
    text = Path(a.file).read_text(encoding="utf-8") if a.file else a.text
    if not text:
        sys.exit("Give the comment text or --file.")
    api(cfg, "POST", f"/rest/api/3/issue/{a.key}/comment", {"body": to_adf(text)})
    print(f"Commented on {a.key}")


def cmd_assign(cfg, a):
    me = api(cfg, "GET", "/rest/api/3/myself")
    api(cfg, "PUT", f"/rest/api/3/issue/{a.key}/assignee", {"accountId": me["accountId"]})
    print(f"{a.key} assigned to {me.get('displayName')}")


def cmd_move(cfg, a):
    current = api(cfg, "GET", f"/rest/api/3/issue/{a.key}?fields=status")["fields"]["status"]["name"]
    if current.lower() == a.status.lower():
        return print(f"{a.key} already {current}")
    ts = api(cfg, "GET", f"/rest/api/3/issue/{a.key}/transitions")["transitions"]
    match = [t for t in ts if a.status.lower() in (t["name"].lower(), t["to"]["name"].lower())]
    if not match:
        sys.exit(f"No transition to '{a.status}'. Available: {', '.join(t['to']['name'] for t in ts)}")
    api(cfg, "POST", f"/rest/api/3/issue/{a.key}/transitions", {"transition": {"id": match[0]["id"]}})
    print(f"{a.key} → {match[0]['to']['name']}")


def cmd_import(cfg, a):
    """CSV columns: Issue Id, Parent Id, Issue Type, Summary, Description, Priority, Labels.
    Created keys are saved next to the CSV, so a re-run skips rows already created."""
    src = Path(a.csv)
    keymap_file = src.with_suffix(".keys.json")
    keys = json.loads(keymap_file.read_text()) if keymap_file.exists() else {}
    rows = list(csv.DictReader(src.open(encoding="utf-8")))
    rows.sort(key=lambda r: r["Issue Type"] != "Epic")  # epics first so stories can link
    if a.only:  # one epic and its children; keys still go to the shared map, so no duplicates later
        rows = [r for r in rows if a.only in (r["Issue Id"], r.get("Parent Id"))]
        if not rows:
            sys.exit(f"No rows for {a.only}")
    if a.ids:  # chosen stories plus their parent epics (skipped if already created)
        want = set(a.ids.split(","))
        parents = {r.get("Parent Id") for r in rows if r["Issue Id"] in want}
        rows = [r for r in rows if r["Issue Id"] in want or r["Issue Id"] in parents]
        missing = want - {r["Issue Id"] for r in rows}
        if missing:
            sys.exit(f"Not in CSV: {', '.join(sorted(missing))}")
    for r in rows:
        rid = r["Issue Id"]
        if rid in keys:
            continue
        parent = keys.get(r.get("Parent Id") or "")
        args = (r["Summary"], r["Issue Type"], r.get("Description", ""))
        labels = [l for l in (r.get("Labels") or "").split() if l]
        try:
            key = create_issue(cfg, *args, r.get("Priority") or None, labels, parent)
        except SystemExit as e:
            if "priority" not in str(e).lower():
                keymap_file.write_text(json.dumps(keys, indent=1))
                raise
            # shortcut: some projects hide Priority on the create screen; retry without it
            key = create_issue(cfg, *args, None, labels, parent)
        keys[rid] = key
        keymap_file.write_text(json.dumps(keys, indent=1))
        print(f"{rid} → {key}")
    print(f"Done. {len(keys)} issues mapped in {keymap_file.name}")


def cmd_selftest(_):
    doc = to_adf("Line one\n- a\n- b\nLine two")
    assert from_adf(doc) == "Line one\n- a\n- b\nLine two\n", from_adf(doc)
    print("selftest OK")


def main():
    p = argparse.ArgumentParser(prog="jira")
    sp = p.add_subparsers(dest="cmd", required=True)
    sp.add_parser("setup"); sp.add_parser("check"); sp.add_parser("selftest")
    m = sp.add_parser("mine"); m.add_argument("--limit", type=int, default=20)
    g = sp.add_parser("get"); g.add_argument("key")
    c = sp.add_parser("create"); c.add_argument("summary"); c.add_argument("--type", default="Task")
    c.add_argument("--desc"); c.add_argument("--desc-file"); c.add_argument("--priority"); c.add_argument("--parent")
    c.add_argument("--label", action="append")
    u = sp.add_parser("update"); u.add_argument("key"); u.add_argument("--summary"); u.add_argument("--desc"); u.add_argument("--priority")
    cm = sp.add_parser("comment"); cm.add_argument("key"); cm.add_argument("text", nargs="?"); cm.add_argument("--file")
    asg = sp.add_parser("assign"); asg.add_argument("key")
    mv = sp.add_parser("move"); mv.add_argument("key"); mv.add_argument("status")
    im = sp.add_parser("import"); im.add_argument("csv"); im.add_argument("--only", help="epic id, e.g. EP-01"); im.add_argument("--ids", help="comma list, e.g. US-010,US-011")
    a = p.parse_args()
    if a.cmd == "setup": return cmd_setup(a)
    if a.cmd == "selftest": return cmd_selftest(a)
    globals()[f"cmd_{a.cmd}"](load_cfg(), a)


if __name__ == "__main__":
    main()
