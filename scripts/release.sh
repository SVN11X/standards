#!/usr/bin/env bash
# Releases the standard in one step: selftest, commit, version tag from base/base.yml, major tag, push,
# then publishes the skills and the templates.
# Usage: scripts/release.sh [-m "feat: short description"] [-f]
set -euo pipefail

message=""
force=0
while getopts "m:f" option; do
  case "$option" in
    m) message="$OPTARG" ;;
    f) force=1 ;;
    *) echo "Usage: scripts/release.sh [-m message] [-f]" >&2; exit 2 ;;
  esac
done

cd "$(dirname "$0")/.."
version="$(python -c "import yaml; print(yaml.safe_load(open('base/base.yml', encoding='utf-8'))['version'])")"
tag="v$version"
major="v${version%%.*}"

python scripts/standard.py selftest

git add -A
if [ -n "$(git status --porcelain)" ]; then
  git commit -q -m "${message:-chore: release $tag}"
fi
git push -q

head="$(git rev-parse HEAD)"
if git rev-parse -q --verify "refs/tags/$tag" >/dev/null; then
  tagged="$(git rev-parse "$tag^{commit}")"
  if [ "$tagged" != "$head" ]; then
    if [ "$force" -ne 1 ]; then
      echo "Tag $tag already points to $tagged, not to HEAD $head. Raise the version in base/base.yml, or run with -f." >&2
      exit 1
    fi
    git tag -f "$tag" >/dev/null
  fi
else
  git tag "$tag"
fi
git tag -f "$major" >/dev/null
git push -q -f origin "$tag" "$major"

slug="$(git remote get-url origin | sed -E 's#^.*github\.com[:/]##; s#\.git$##')"
gh repo edit "$slug" --description "Reglas para que todos mis proyectos tengan el mismo orden, y un programa que revisa si se cumplen." \
  --enable-wiki=false --enable-projects=false --add-topic repository-standard --add-topic agents-md --add-topic github-templates --add-topic ai-agents
notes="$(mktemp)"
python scripts/standard.py notes . "$version" --output "$notes"
gh release view "$tag" --repo "$slug" >/dev/null 2>&1 || gh release create "$tag" --repo "$slug" --title "$tag" --notes-file "$notes" --verify-tag

scripts/publish-skills.sh
scripts/publish-templates.sh
# The owner's Claude Code keeps the plugin of the last release it fetched. Refresh it, so the hooks every new
# session loads match what was just published. A failure only warns, because the release itself is done.
if command -v claude >/dev/null 2>&1; then
  market="$(printf '%s' "${slug%%/*}" | tr '[:upper:]' '[:lower:]')"
  { claude plugin marketplace update "$market" && (claude plugin update "standards@$market" --scope user || claude plugin install "standards@$market" --scope user); } \
    || echo "warning: the standards plugin was not updated. Run: claude plugin update standards@$market --scope user" >&2
fi
if command -v agy >/dev/null 2>&1; then
  scripts/install-antigravity.sh || echo "warning: the Antigravity plugin was not updated. Run: scripts/install-antigravity.sh" >&2
fi
python scripts/sync_repos.py run --merge || echo "warning: some repositories were not updated. Run: python scripts/sync_repos.py run" >&2
echo "released $tag ($major now points to $head)"
