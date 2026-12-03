#!/usr/bin/env python3
"""Create the v2 labels, milestones and issues on GitHub from docs/issues/*.md.

Standard library only, so there is nothing to install. It needs a token:

    export GH_TOKEN=ghp_xxxxxxxx
    python3 scripts/create_issues.py --dry-run
    python3 scripts/create_issues.py

Get a token at https://github.com/settings/tokens -> "Generate new token
(classic)" -> tick the `repo` scope. Or, if you have the gh CLI installed and
logged in, this picks the token up from `gh auth token` automatically.

Issues are created in filename order, so 01-*.md becomes #1 and so on, which is
what makes the "depends on #3" references inside the bodies resolve. The script
refuses to run if the repo already has any issue or PR, because that shifts the
numbering; pass --force only if you have decided to live with the offset.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.request

REPO = "Jagath-P/Four-in-a-Row"
API = "https://api.github.com"
ISSUE_DIR = pathlib.Path(__file__).resolve().parent.parent / "docs" / "issues"

# ---------------------------------------------------------------------------
# Fill in the GitHub usernames. An empty value creates the issue unassigned.
# Assignees must be collaborators on the repo; the script checks each one and
# warns rather than failing if somebody has not been added yet.
# ---------------------------------------------------------------------------
PEOPLE = {
    "VIDIT": "Vidit-lab",
    "KAMALESH": "",          # TODO: ask him, then run --assign-only
    "SARTHAK": "sarthak0707git",
    "JAGATH": "Jagath-P",
    "PRASHANT": "Prashant-SG14",
}

LABELS = [
    ("area:engine",      "1d76db", "Core game engine"),
    ("area:agents",      "0e8a16", "Search and AI agents"),
    ("area:experiments", "5319e7", "Experiments and results tables"),
    ("area:ui",          "d93f0b", "Flask app and frontend"),
    ("area:docs",        "fbca04", "Docs, report and deck"),
    ("area:infra",       "c5def5", "Scaffolding, tests, CI"),
    ("prio:P0",          "b60205", "Must have for submission"),
    ("prio:P1",          "e99695", "Should have"),
    ("prio:P2",          "f9d0c4", "Nice to have, first to cut"),
    ("needs-decision",   "006b75", "Blocked on a group decision"),
]

MILESTONES = [
    ("v2-engine",      "2026-12-03T23:59:59Z", "Rules, stubs, core engine, referee, tests"),
    ("v2-bots",        "2026-12-04T23:59:59Z", "Eval, minimax, alpha-beta, MCTS"),
    ("v2-experiments", "2026-12-05T23:59:59Z", "Tables A-D and the figures"),
    ("v2.0",           "2026-12-05T23:59:59Z", "Frontend, report, deck, submission"),
]


def token() -> str:
    for var in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(var):
            return os.environ[var].strip()
    try:
        out = subprocess.run(["gh", "auth", "token"], capture_output=True,
                             text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (FileNotFoundError, subprocess.SubprocessError):
        pass
    sys.exit("No token. Run:  export GH_TOKEN=ghp_...   (needs the `repo` scope)\n"
             "Create one at https://github.com/settings/tokens")


def call(method: str, path: str, tok: str, body: dict | None = None):
    """Returns (status, parsed json or None)."""
    url = path if path.startswith("http") else f"{API}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "four-in-a-row-issue-setup",
    })
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"message": raw.decode(errors="replace")}


def parse_issue(path: pathlib.Path) -> dict:
    text = path.read_text()
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        sys.exit(f"{path.name}: no front matter")
    front, body = m.groups()
    meta = {}
    for line in front.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return {
        "file": path.name,
        "title": meta["title"],
        "labels": [x for x in re.split(r",\s*", meta.get("labels", "")) if x],
        "milestone": meta.get("milestone", ""),
        "who": meta.get("assignee", ""),
        "body": body.strip(),
    }


def check_assignable(repo: str, tok: str) -> dict[str, bool]:
    """Which of PEOPLE can actually be assigned on this repo."""
    out: dict[str, bool] = {}
    for who, login in PEOPLE.items():
        if not login:
            continue
        st, _ = call("GET", f"/repos/{repo}/assignees/{login}", tok)
        out[login] = (st == 204)
        if not out[login]:
            print(f"\nwarning: {login} ({who}) cannot be assigned on {repo} yet.\n"
                  f"         They need to be a collaborator AND to have accepted\n"
                  f"         the invite. Settings > Collaborators > Add people,\n"
                  f"         then re-run with --assign-only.")
    return out


def assign_only(repo: str, tok: str, issues: list[dict]) -> int:
    """Set assignees on issues that already exist, matching by exact title."""
    by_title: dict[str, int] = {}
    page = 1
    while True:
        st, batch = call(
            "GET", f"/repos/{repo}/issues?state=all&per_page=100&page={page}", tok)
        if st != 200 or not batch:
            break
        for it in batch:
            if "pull_request" not in it:
                by_title[it["title"]] = it["number"]
        page += 1
    print(f"{len(by_title)} existing issues on {repo}")

    assignable = check_assignable(repo, tok)
    missing = sorted(k for k, v in PEOPLE.items() if not v)
    if missing:
        print(f"\nNo username for: {', '.join(missing)} - their issues stay unassigned.")

    print("\nassigning")
    changed = skipped = 0
    for it in issues:
        num = by_title.get(it["title"])
        if num is None:
            print(f"  ?   no issue titled {it['title'][:50]!r}")
            continue
        login = PEOPLE.get(it["who"], "")
        if not login or not assignable.get(login):
            skipped += 1
            continue
        st, r = call("PATCH", f"/repos/{repo}/issues/{num}", tok,
                     {"assignees": [login]})
        if st == 200:
            print(f"  #{num:<3} -> {login}")
            changed += 1
        else:
            print(f"  #{num:<3} FAILED {st} {r.get('message')}")
    print(f"\n{changed} assigned, {skipped} left alone. "
          f"https://github.com/{repo}/issues")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="create issues even if the repo already has some")
    ap.add_argument("--assign-only", action="store_true",
                    help="assign existing issues from PEOPLE; creates nothing. "
                         "Use after a teammate accepts their collaborator invite, "
                         "or after filling in a missing username.")
    ap.add_argument("--repo", default=REPO)
    args = ap.parse_args()

    issues = [parse_issue(p) for p in sorted(ISSUE_DIR.glob("*.md"))]
    print(f"{len(issues)} issue specs in {ISSUE_DIR}")

    if args.dry_run:
        for i, it in enumerate(issues, 1):
            who = PEOPLE.get(it["who"], "") or "unassigned"
            print(f"  #{i:<3} {it['file']:<26} {who:<16} "
                  f"{it['milestone']:<15} {it['title']}")
        missing = sorted(k for k, v in PEOPLE.items() if not v)
        if missing:
            print(f"\nNo username yet for: {', '.join(missing)} "
                  f"(edit PEOPLE at the top of this script)")
        return 0

    tok = token()
    st, me = call("GET", "/user", tok)
    if st != 200:
        print(f"auth failed ({st}): {me.get('message')}")
        return 1
    print(f"authenticated as {me['login']}")

    if args.assign_only:
        return assign_only(args.repo, tok, issues)

    st, existing = call("GET", f"/repos/{args.repo}/issues?state=all&per_page=1", tok)
    if st != 200:
        print(f"cannot read {args.repo} ({st}): {existing.get('message')}")
        return 1
    if existing and not args.force:
        print(f"\n{args.repo} already has issues or PRs. Creating more now would\n"
              f"shift the numbering, so the #N references in the bodies would point\n"
              f"at the wrong issues. Re-run with --force if that is acceptable.")
        return 1

    print("\nlabels")
    for name, colour, desc in LABELS:
        st, _ = call("POST", f"/repos/{args.repo}/labels", tok,
                     {"name": name, "color": colour, "description": desc})
        if st == 422:
            st, _ = call("PATCH", f"/repos/{args.repo}/labels/{name}", tok,
                         {"color": colour, "description": desc})
        print(f"  {'ok ' if st in (200, 201) else st} {name}")

    print("\nmilestones")
    numbers: dict[str, int] = {}
    st, have = call("GET", f"/repos/{args.repo}/milestones?state=all&per_page=100", tok)
    for m in have or []:
        numbers[m["title"]] = m["number"]
    for title, due, desc in MILESTONES:
        if title in numbers:
            print(f"  ok  {title} (exists)")
            continue
        st, m = call("POST", f"/repos/{args.repo}/milestones", tok,
                     {"title": title, "due_on": due, "description": desc})
        if st == 201:
            numbers[title] = m["number"]
            print(f"  ok  {title}")
        else:
            print(f"  {st} {title}: {m.get('message')}")

    assignable = check_assignable(args.repo, tok)

    print("\nissues")
    for it in issues:
        payload = {"title": it["title"], "body": it["body"], "labels": it["labels"]}
        if it["milestone"] in numbers:
            payload["milestone"] = numbers[it["milestone"]]
        login = PEOPLE.get(it["who"], "")
        if login and assignable.get(login):
            payload["assignees"] = [login]
        st, r = call("POST", f"/repos/{args.repo}/issues", tok, payload)
        if st == 201:
            print(f"  #{r['number']:<3} {it['file']:<26} {r['html_url']}")
        else:
            print(f"  FAILED {it['file']}: {st} {r.get('message')} "
                  f"{r.get('errors', '')}")
            return 1

    unassigned = [it["who"] for it in issues
                  if not assignable.get(PEOPLE.get(it["who"], ""))]
    if unassigned:
        print(f"\n{len(unassigned)} issue(s) created unassigned. Once the people "
              f"below\ncan be assigned, run:  python3 scripts/create_issues.py "
              f"--assign-only\n  " + ", ".join(sorted(set(unassigned))))
    print(f"\nDone. https://github.com/{args.repo}/issues")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
