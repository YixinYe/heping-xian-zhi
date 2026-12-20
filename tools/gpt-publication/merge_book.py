"""Rebuild (or verify) the approved consolidated Markdown from the 26 chapters."""
from pathlib import Path
import argparse, re, sys
from urllib.parse import quote,unquote,urlsplit
ROOT=Path.cwd().resolve()
MD=ROOT/"GPT/md"
BOOK=MD/"乾隆和平县志.md"
sys.path.insert(0,str(ROOT/"scripts"))
from build_site import parse_index
LINK=re.compile(r'(!?\[[^\]\n]+\]\()([^()\s]+)(\))')
HEADER=re.compile(r'^(#{1,4})(\s+\S.*)$',re.M)
def source_block(p):
    text=p.read_text()
    def rebase(m):
        u=urlsplit(m[2])
        if u.scheme or u.netloc or not u.path: return m[0]
        if u.query: raise ValueError((p,"unexpected query",m[2]))
        resolved=(p.parent/unquote(u.path)).resolve()
        if not resolved.is_relative_to(ROOT) or not resolved.exists(): raise ValueError((p,m[2]))
        if resolved==p and u.fragment:
            return m[1]+"#"+u.fragment+m[3]
        if resolved.is_relative_to(MD):
            rel=resolved.relative_to(MD).as_posix()
        else:
            from os.path import relpath
            rel=Path(relpath(resolved,MD)).as_posix()
        return m[1]+quote(rel,safe="/")+("#"+u.fragment if u.fragment else "")+m[3]
    text=LINK.sub(rebase,text)
    return HEADER.sub(lambda m:'#'*(len(m[1])+2)+m[2],text).strip()
def render(old):
    m=re.search(r'^## 卷首[ \t]*$',old,re.M)
    assert m,"consolidated Markdown does not have the approved opening header"
    first=old[:m.start()].strip()
    result=[first]; flags=set()
    for vol,title,p,slug in parse_index(MD):
        if vol not in flags:
            result.append("## "+vol); flags.add(vol)
        t=source_block(p)
        assert t.startswith("### "),p
        result.append(t)
    return "\n\n".join(result)+"\n"
a=argparse.ArgumentParser()
a.add_argument("--check",action="store_true")
args=a.parse_args()
before=BOOK.read_text(); joined=render(before)
if args.check:
    if before!=joined:
        sys.exit("Consolidated Markdown is stale: regenerate it from the approved 26 chapters before sealing the review manifest.")
else:
    BOOK.write_text(joined)
print("Consolidated Markdown matches all 26 ordered chapter files.")

