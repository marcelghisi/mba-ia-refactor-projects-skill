#!/usr/bin/env bash
# Copy the canonical skill into every project, and prove the copies are identical.
#
# The skill lives in code-smells-project/ because the challenge requires it there.
# The other projects get a copy so each one is self-contained — the point of the
# exercise is that the skill travels.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/code-smells-project/.claude/skills/refactor-arch"
TARGETS="code-smells-project ecommerce-api-legacy task-manager-api"

if [ ! -f "$SRC/SKILL.md" ]; then
    echo "canonical skill not found at $SRC" >&2
    exit 1
fi

for project in $TARGETS; do
    dest="$ROOT/$project/.claude/skills/refactor-arch"
    if [ "$project" != "code-smells-project" ]; then
        mkdir -p "$(dirname "$dest")"
        rm -rf "$dest"
        cp -R "$SRC" "$dest"
    fi
    echo "synced -> $project"
done

echo
echo "verifying the three copies are identical:"
fail=0
for project in $TARGETS; do
    dest="$ROOT/$project/.claude/skills/refactor-arch"
    a=$(cd "$SRC" && find . -type f -name '*.md' -o -type f -name '*.py' | sort | xargs shasum | shasum)
    b=$(cd "$dest" && find . -type f -name '*.md' -o -type f -name '*.py' | sort | xargs shasum | shasum)
    if [ "$a" = "$b" ]; then
        echo "  ok    $project"
    else
        echo "  DIFF  $project"
        fail=1
    fi
done

exit $fail
