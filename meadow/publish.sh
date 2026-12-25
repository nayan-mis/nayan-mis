#!/usr/bin/env bash
# Sends the pictures in dist/ to the `output` branch as a single commit with no parent, replacing the
# last one, so redrawing four times a day never makes the repository bigger. README.md is committed
# to main only when its text changed.
set -euo pipefail
who=(-c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com')
top=$(git rev-parse --show-toplevel)

idx=$(mktemp -u)
(cd "$top/dist" && GIT_INDEX_FILE=$idx git --git-dir="$top/.git" --work-tree=. add --all .)
tree=$(GIT_INDEX_FILE=$idx git write-tree)
rm -f "$idx"
pics=$(git "${who[@]}" commit-tree "$tree" -m 'Draw the meadow')
git push --quiet --force origin "$pics:refs/heads/output"

if ! git diff --quiet -- README.md; then
  git add README.md
  git "${who[@]}" commit --quiet -m 'Redraw the README around the meadow [skip ci]'
  git "${who[@]}" pull --quiet --rebase origin "${GITHUB_REF_NAME:-main}"
  git push --quiet origin "HEAD:${GITHUB_REF_NAME:-main}"
fi
