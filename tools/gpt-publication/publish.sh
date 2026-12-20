#!/usr/bin/env bash
set -euo pipefail
repo=YixinYe/heping-xian-zhi
dir=tools/gpt-publication
cfg=$dir/request.json
tag=$(jq -er .version "$cfg")
base=$(jq -er .base "$cfg")
test "$GITHUB_REPOSITORY" = "$repo"
[[ "$tag" =~ ^v[1-9][0-9]*\.[0-9]+\.[0-9]+$ && "$tag" != v1.0.0 ]]
test "$GITHUB_REF" = "refs/heads/publish/gpt-$tag"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
assets="$HEPING_BUILD/release"
(cd "$assets"; sha256sum -c SHA256SUMS)
export GH_PROMPT_DISABLED=1 GIT_TERMINAL_PROMPT=0
g() { git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"; }
remote="https://github.com/$repo.git"
ready="refs/heads/release-ready/gpt-$tag"
ref_sha() { g ls-remote "$remote" "$1" | awk '{print $1}'; }
test "$(ref_sha refs/heads/main)" = "$base"
test -z "$(ref_sha "refs/tags/$tag")"
git add -- GPT/pdf/分章 GPT/pdf/README.md GPT/md/目录.md docs README.md
git -c core.whitespace=-blank-at-eol diff --cached --check
test -z "$(git diff --name-only)"
git reset --soft "$base"
git diff --cached --name-only -z > "$HEPING_BUILD/changed"
python3 - "$HEPING_BUILD/changed" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]).read_bytes().rstrip(b'\0').decode().split('\0')
allowed=('README.md','DEPLOY.md','GPT/pdf/README.md','sources/README.md','.github/workflows/heping-publication.yml')
for name in p:
    assert name in allowed or name.startswith(('GPT/md/','GPT/pdf/分章/','docs/','tools/gpt-publication/')),name
    assert not name.startswith(('GPT/md/原书影像/','docs/media/')),name
assert sum(n.startswith('GPT/pdf/分章/') and n.endswith('.pdf') for n in p)==26
PY
tree=$(git write-tree)
commit=$(ref_sha "$ready")
if [[ -z "$commit" ]]; then
  git -c user.name=YixinYe -c user.email=5714847+YixinYe@users.noreply.github.com commit -m "Build verified Heping GPT edition $tag"
  commit=$(git rev-parse HEAD)
  g push "$remote" "HEAD:$ready"
  test "$(ref_sha "$ready")" = "$commit"
else
  g fetch "$remote" "$ready"
  test "$(git rev-parse FETCH_HEAD)" = "$commit"
  test "$(git rev-parse FETCH_HEAD^)" = "$base"
  test "$(git rev-parse 'FETCH_HEAD^{tree}')" = "$tree"
fi
draft=$(jq -r '.resume_draft_id // empty' "$cfg")
if [[ -z "$draft" ]]; then
  draft=$(gh api --paginate "repos/$repo/releases" --jq ".[]|select(.tag_name==\"$tag\" and .draft==true and .target_commitish==\"$commit\")|.id")
fi
if [[ -z "$draft" ]]; then
  jq -n --arg tag "$tag" --arg target "$commit" --arg name "《乾隆和平县志》GPT 版逐字校订 $tag" --rawfile body "$dir/release-notes.md" '{tag_name:$tag,target_commitish:$target,name:$name,body:$body,draft:true}' > "$HEPING_BUILD/create.json"
  draft=$(gh api --method POST "repos/$repo/releases" --input "$HEPING_BUILD/create.json" --jq .id)
fi
[[ "$draft" =~ ^[0-9]+$ ]]
gh api "repos/$repo/releases/$draft" |
 jq -e --arg tag "$tag" --arg commit "$commit" '.draft==true and .tag_name==$tag and .target_commitish==$commit' >/dev/null
files=(heping-xian-zhi-annotated.pdf heping-xian-zhi-markdown-with-images.zip heping-xian-zhi-facsimile.pdf SHA256SUMS)
for file in "${files[@]}"; do
  path="$assets/$file"
  sha="$(sha256sum "$path" | awk '{print $1}')"
  bytes="$(stat -c %s "$path")"
  filter=".assets[]|select(.name==\"$file\")|[.digest,.size,.state]|@tsv"
  expected="$(printf 'sha256:%s\t%s\tuploaded' "$sha" "$bytes")"
  actual="$(gh api "repos/$repo/releases/$draft" --jq "$filter")"
  if [[ -z "$actual" ]]; then
    case "$file" in *.pdf) mime=application/pdf;; *.zip) mime=application/zip;; *) mime=text/plain;; esac
    curl --fail-with-body -sS --max-time 240 -H "Authorization: Bearer $GH_TOKEN" \
      -H "Content-Type: $mime" -H 'Accept: application/vnd.github+json' \
      -H 'X-GitHub-Api-Version: 2022-11-28' --data-binary "@$path" \
      "https://uploads.github.com/repos/$repo/releases/$draft/assets?name=$file" |
      jq -e --arg name "$file" '.name==$name and .state=="uploaded"' >/dev/null
    for attempt in 1 2 3 4 5; do
      actual="$(gh api "repos/$repo/releases/$draft" --jq "$filter")"
      [[ "$actual" == "$expected" ]] && break
      sleep 2
    done
  fi
  test "$actual" = "$expected"
  printf 'Verified %s: %s bytes, SHA-256 %s\n' "$file" "$bytes" "$sha"
done
test "$(gh api "repos/$repo/releases/$draft" --jq '.assets|length')" -eq 4
test "$(ref_sha refs/heads/main)" = "$base"
gh api --method PATCH "repos/$repo/releases/$draft" -F draft=false --jq .html_url
for attempt in 1 2 3 4 5; do
  [[ "$(ref_sha "refs/tags/$tag")" == "$commit" ]] && break
  sleep 2
done
test "$(ref_sha "refs/tags/$tag")" = "$commit"
printf 'Reviewed edition: %s\n\nReady branch: %s\n\nVerified commit: %s\n' "$tag" "$ready" "$commit" >> "$GITHUB_STEP_SUMMARY"

