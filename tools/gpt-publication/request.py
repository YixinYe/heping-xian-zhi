"""Fail closed unless the complete, byte-specific reviewed edition was approved."""
import hashlib, json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path.cwd()
REPO = "YixinYe/heping-xian-zhi"
DIR = ROOT / "tools/gpt-publication"
def source_digest():
    h=hashlib.sha256()
    roots=[ROOT/"GPT/md", ROOT/"sources/README.md"]
    files=sorted(p for root in roots for p in (root.rglob("*") if root.is_dir() else [root]) if p.is_file())
    for p in files:
        assert not p.is_symlink(), p
        if ".DS_Store" in p.parts or p.name.startswith("."): raise ValueError(p)
        h.update(p.relative_to(ROOT).as_posix().encode()+b'\0'+hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def verify():
    r=json.loads((DIR/"request.json").read_text())
    keys={"version","base","status","source_sha256","coverage_sha256"}
    if set(r)-keys-{"resume_draft_id"} or not keys<=set(r): raise ValueError("unknown or missing request fields")
    assert re.fullmatch(r"v[1-9]\d*\.\d+\.\d+",r["version"]) and r["version"]!="v1.0.0"
    assert re.fullmatch(r"[0-9a-f]{40}",r["base"])
    assert r["status"]=="approved-after-full-proofread"
    assert os.environ["GITHUB_REPOSITORY"]==REPO
    assert os.environ["GITHUB_REF"]==f"refs/heads/publish/gpt-{r['version']}"
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==os.environ["GITHUB_SHA"]
    subprocess.run(["git","merge-base","--is-ancestor",r["base"],"HEAD"],check=True)
    assert sha(DIR/"proofread-coverage.tsv")==r["coverage_sha256"]
    assert source_digest()==r["source_sha256"]
    print("Authorized reviewed source SHA-256:",r["source_sha256"])
if __name__=="__main__":
    if sys.argv[1:]==["--hash"]: print(source_digest())
    else: verify()

