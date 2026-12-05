#!/usr/bin/env bash
# Install the product-audit skill for one or more AI coding tools.
#
#   ./install.sh <tool> [--project DIR] [--link]
#
# tool:      claude | codex | cursor | copilot | gemini | windsurf | agents | all
# --project: install into a project (default: your user-level folder)
# --link:    symlink instead of copy (keeps it updated with `git pull`)
#
# Examples:
#   ./install.sh claude                    # ~/.claude/skills/product-audit
#   ./install.sh codex                     # ~/.agents/skills/product-audit
#   ./install.sh cursor --project ~/code/app
#   ./install.sh all --project . --link
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$HERE/skills/product-audit"
NAME="product-audit"

tool="${1:-}"; shift || true
project=""; link=0
while [ $# -gt 0 ]; do
  case "$1" in
    --project) project="$(cd "$2" && pwd)"; shift 2 ;;
    --link) link=1; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

place() { # $1 = destination skills folder
  local dest="$1/$NAME"
  mkdir -p "$1"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    echo "  exists, replacing: $dest"; rm -rf "$dest"
  fi
  if [ "$link" = 1 ]; then ln -s "$SRC" "$dest"; else cp -R "$SRC" "$dest"; fi
  echo "  installed → $dest"
}

pointer_rule() { # $1 = rule file, $2 = skill path written in the rule, $3 = header (optional)
  mkdir -p "$(dirname "$1")"
  { [ -n "${3:-}" ] && printf '%s\n' "$3"
    sed "s#{{SKILL_DIR}}#$2#g" "$HERE/adapters/pointer-rule.md"; } > "$1"
  echo "  rule → $1"
}

base() { if [ -n "$project" ]; then echo "$project/$1"; else echo "$HOME/$1"; fi; }

do_claude()  { echo "Claude Code";    place "$(base .claude/skills)"; }
do_codex()   { echo "OpenAI Codex";   place "$(base .agents/skills)"; }
do_agents()  { echo "Generic (.agents/skills)"; place "$(base .agents/skills)"; }
do_cursor()  { echo "Cursor";         place "$(base .cursor/skills)"; }
do_copilot() {
  echo "GitHub Copilot"
  if [ -n "$project" ]; then place "$project/.github/skills"; else place "$HOME/.copilot/skills"; fi
}
do_gemini()  {
  echo "Gemini CLI"
  place "$(base .gemini/skills)"
  if [ -n "$project" ]; then
    local f="$project/GEMINI.md"
    if ! grep -q "product-audit" "$f" 2>/dev/null; then
      printf '\n' >> "$f"; sed "s#{{SKILL_DIR}}#.gemini/skills/$NAME#g" "$HERE/adapters/pointer-rule.md" >> "$f"
      echo "  appended pointer → $f"
    fi
  fi
}
do_windsurf() {
  echo "Windsurf"
  if [ -z "$project" ]; then echo "  Windsurf rules are per project: rerun with --project DIR" >&2; return 1; fi
  place "$project/.windsurf/skills"
  pointer_rule "$project/.windsurf/rules/$NAME.md" ".windsurf/skills/$NAME" \
"---
trigger: model_decision
description: Use when asked to audit, QA or review a product or feature and produce an audit report with annotated screenshots.
---"
}

case "$tool" in
  claude) do_claude ;; codex) do_codex ;; cursor) do_cursor ;; copilot) do_copilot ;;
  gemini) do_gemini ;; windsurf) do_windsurf ;; agents) do_agents ;;
  all) do_claude; do_codex; do_cursor; do_copilot; do_gemini; [ -n "$project" ] && do_windsurf || true ;;
  *) sed -n '2,15p' "$0"; exit 2 ;;
esac

echo
echo "Done. Ask your agent: \"Audit <url> and give me the PDF report\"."
echo "PDF output needs Google Chrome, Chromium or Microsoft Edge installed."
