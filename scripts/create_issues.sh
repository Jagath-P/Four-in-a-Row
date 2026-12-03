#!/usr/bin/env bash
# Creates the v2 labels, milestones and issues on GitHub from docs/issues/*.md.
#
# Needs the GitHub CLI:  https://cli.github.com   then  gh auth login
# Run once, from the repo root:  bash scripts/create_issues.sh
#
# Issues are created in filename order, so 01-*.md becomes #1 and so on, which
# is what makes the "depends on #5" references inside the bodies resolve. The
# repo had 0 issues and 0 PRs when this was written. If any issue or PR has been
# created since, the numbering shifts and the cross-references will be wrong.
# Check with:  gh issue list --state all --limit 100

set -euo pipefail

# ---------------------------------------------------------------------------
# Fill in the GitHub usernames. Leave a value empty to create the issue
# unassigned. Assignees must be collaborators on the repo or gh returns an
# error, so add everyone under Settings > Collaborators first.
# ---------------------------------------------------------------------------
VIDIT=""
KAMALESH=""
SARTHAK="sarthak0707git"
JAGATH="Jagath-P"
PRASHANT=""

REPO="Jagath-P/Four-in-a-Row"
DRY_RUN="${DRY_RUN:-0}"

command -v gh >/dev/null || { echo "gh not found: https://cli.github.com"; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "run: gh auth login"; exit 1; }

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }

# --- labels ----------------------------------------------------------------
say "Labels"
mklabel() {
  if [ "$DRY_RUN" = 1 ]; then echo "  [dry] label $1"; return; fi
  gh label create "$1" --repo "$REPO" --color "$2" --description "$3" --force >/dev/null \
    && echo "  $1"
}
mklabel "area:engine"      "1d76db" "Core game engine"
mklabel "area:agents"      "0e8a16" "Search and AI agents"
mklabel "area:experiments" "5319e7" "Experiments and results tables"
mklabel "area:ui"          "d93f0b" "Flask app and frontend"
mklabel "area:docs"        "fbca04" "Docs, report and deck"
mklabel "area:infra"       "c5def5" "Scaffolding, tests, CI"
mklabel "prio:P0"          "b60205" "Must have for submission"
mklabel "prio:P1"          "e99695" "Should have"
mklabel "prio:P2"          "f9d0c4" "Nice to have, first to cut"
mklabel "needs-decision"   "006b75" "Blocked on a group decision"

# --- milestones ------------------------------------------------------------
say "Milestones"
mkmilestone() {
  if [ "$DRY_RUN" = 1 ]; then echo "  [dry] milestone $1 (due $2)"; return; fi
  gh api "repos/$REPO/milestones" -f title="$1" -f due_on="$2" -f description="$3" \
    >/dev/null 2>&1 && echo "  $1" || echo "  $1 (exists)"
}
mkmilestone "v2-engine"      "2026-12-03T23:59:59Z" "Rules, stubs, core engine, referee, tests"
mkmilestone "v2-bots"        "2026-12-04T23:59:59Z" "Eval, minimax, alpha-beta, MCTS"
mkmilestone "v2-experiments" "2026-12-05T23:59:59Z" "Tables A-D and the figures"
mkmilestone "v2.0"           "2026-12-05T23:59:59Z" "Frontend, report, deck, submission"

# --- issues ----------------------------------------------------------------
say "Issues"
for f in docs/issues/*.md; do
  # front matter
  title=$(   sed -n 's/^title: *"\(.*\)"$/\1/p'   "$f" | head -1)
  labels=$(  sed -n 's/^labels: *//p'             "$f" | head -1)
  milestone=$(sed -n 's/^milestone: *//p'         "$f" | head -1)
  who=$(     sed -n 's/^assignee: *//p'           "$f" | head -1)
  assignee="${!who:-}"

  # body = everything after the closing ---
  body=$(awk 'f>1{print} /^---$/{f++}' "$f")

  args=(--repo "$REPO" --title "$title" --body "$body" --milestone "$milestone")
  IFS=', ' read -ra ls <<< "$labels"
  for l in "${ls[@]}"; do [ -n "$l" ] && args+=(--label "$l"); done
  [ -n "$assignee" ] && args+=(--assignee "$assignee")

  if [ "$DRY_RUN" = 1 ]; then
    echo "  [dry] $(basename "$f") -> $title  [$labels]  @${assignee:-unassigned}"
  else
    url=$(gh issue create "${args[@]}")
    echo "  $(basename "$f") -> $url"
  fi
done

say "Done. Check: gh issue list --repo $REPO"
