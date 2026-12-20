"""Deterministic source ZIP, with matching source paths and no release credentials."""
from pathlib import Path
import re,sys,zipfile
from urllib.parse import quote
root=Path("GPT/md").resolve()
out=Path(sys.argv[1])/"release"
version=sys.argv[2]
assert re.fullmatch(r"v[1-9]\d*\.\d+\.\d+",version),version
index=root/"目录.md"
def exported(path):
    data=path.read_bytes()
    if path!=index: return data
    return re.sub(r'\]\(\.\./pdf/([^\s()]+)\)',lambda m: '](https://github.com/YixinYe/heping-xian-zhi/blob/'+version+'/GPT/pdf/'+quote(m[1],safe='/')+')', data.decode()).encode()

chapters=list((root/"分章").rglob("*.md"))
assert len(chapters)==26 and (root/"乾隆和平县志.md").is_file()
archive=out/"heping-xian-zhi-markdown-with-images.zip"
src=[]
for path in sorted(root.rglob("*")):
 if path.is_file():
    assert not path.is_symlink() and path.suffix.lower() in (".md",".png",".jpg",".jpeg",".webp"),path
    src.append(path)
with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
 for path in src:
    info=zipfile.ZipInfo(path.relative_to(root).as_posix(), (1980,1,1,0,0,0))
    info.compress_type=zipfile.ZIP_DEFLATED
    info.external_attr=0o100644<<16
    z.writestr(info,exported(path))
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for path in src:
    assert z.read(path.relative_to(root).as_posix())==exported(path)
print(len(chapters),"Markdown chapters and", sum(p.suffix.lower()!=".md" for p in src),"original images archived")

