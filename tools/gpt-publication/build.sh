#!/usr/bin/env bash
set -euo pipefail
version="$(jq -er .version tools/gpt-publication/request.json)"
work="$(mktemp -d "$RUNNER_TEMP/hp-gpt.XXXXXXXX")"
printf 'HEPING_BUILD=%s\n' "$work" >> "$GITHUB_ENV"
mkdir -p "$work/release"
export SOURCE_DATE_EPOCH="$(git log -1 --pretty=%ct "$GITHUB_SHA")"
python3 - "$version" <<'PY'
from pathlib import Path
import re,sys
a=r"(https://github\.com/YixinYe/heping-xian-zhi/releases/tag/)v[0-9]+\.[0-9]+\.[0-9]+"
for rel in ("README.md","GPT/md/目录.md","GPT/pdf/README.md"):
 p=Path(rel)
 s,n=re.subn(a,lambda m:m[1]+sys.argv[1],p.read_text())
 assert n==1,(rel,n)
 p.write_text(s)
PY
python3 tools/gpt-publication/merge_book.py --check
python3 tools/gpt-publication/render.py "$work/release/heping-xian-zhi-annotated.pdf"
curl -fLsS --retry 2 --max-time 180 'https://github.com/YixinYe/heping-xian-zhi/releases/download/v1.0.0/heping-xian-zhi-facsimile.pdf' -o "$work/release/heping-xian-zhi-facsimile.pdf"
( cd "$work/release"; printf '%s  %s\n' 0012db02b30d2563f87f682d5d4a0c00e92dd66aebf1307a08d0928841b4e1bf heping-xian-zhi-facsimile.pdf | sha256sum -c - )
python3 tools/gpt-publication/package.py "$work" "$version"
python3 scripts/build_site.py --site-url https://yixinye.github.io/heping-xian-zhi/ --repo-url https://github.com/YixinYe/heping-xian-zhi --release-tag "$version"
python3 scripts/check_package.py
python3 scripts/check_site.py
( cd "$work/release"
  sha256sum heping-xian-zhi-annotated.pdf heping-xian-zhi-markdown-with-images.zip heping-xian-zhi-facsimile.pdf > SHA256SUMS
  sha256sum -c SHA256SUMS
)

