"""Verify required reading and release files without a network connection."""
from pathlib import Path
from hashlib import sha256
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
import csv
import re
ROOT = Path(__file__).resolve().parent.parent
def check_links(p, links):
    for value in links:
        u = urlsplit(value)
        if u.scheme or u.netloc or not u.path:
            continue
        assert not u.path.startswith('/'), f'{p}: nonportable link {value}'
        target = (p.parent / unquote(u.path)).resolve()
        assert target.is_relative_to(ROOT) and target.exists(), f'{p}: missing {value}'
class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.targets = []; self.images = 0
    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            self.images += 1
        self.targets += [v for k, v in attrs if k in ('src','href') and v]
def main():
    for rel in ('README.md','DEPLOY.md','VERSION-STRUCTURE.md','docs/index.html',
                'docs/assets/logo.svg','docs/assets/favicon.svg','GPT/md/目录.md'):
        assert (ROOT / rel).is_file(), rel
    md = sorted((ROOT/'GPT/md/分章').rglob('*.md'))
    pdf = sorted((ROOT/'GPT/pdf/分章').rglob('*.pdf'))
    assert len(md) == len(pdf) == 26
    assert {p.relative_to(ROOT/'GPT/md/分章') for p in md} == {
        p.relative_to(ROOT/'GPT/pdf/分章').with_suffix('.md') for p in pdf}
    images = 0
    for path in list(ROOT.glob('*.md')) + list((ROOT/'GPT').rglob('*.md')) + [ROOT/'sources/README.md']:
        data = path.read_text()
        check_links(path, re.findall(r'\[[^\]]*\]\(([^\s()]+)\)', data))
        if path in md:
            images += len(re.findall(r'!\[[^\]]*\]\(', data))
    assert images == 414, images
    pages = sorted((ROOT/'docs').rglob('*.html'))
    assert len(pages) >= 28, len(pages)
    web_images = 0
    for p in pages:
        parser = Links(); parser.feed(p.read_text()); check_links(p, parser.targets)
        web_images += parser.images
    assert web_images >= 414, web_images
    manifest = ROOT/'sources/MANIFEST.tsv'
    with manifest.open(encoding='utf-8') as f:
        for row in csv.DictReader(f, delimiter='\t'):
            p = ROOT/'release-assets'/row['file']
            if not (ROOT/'release-assets').exists():
                print('Skipping separately stored Release binaries'); break
            assert p.stat().st_size == int(row['bytes']), p
            with p.open('rb') as data:
                h = sha256()
                for block in iter(lambda: data.read(1024*1024), b''):
                    h.update(block)
                assert h.hexdigest() == row['sha256'], p
    print(f'{len(md)} chapters x Markdown/PDF, {images} Markdown figures, {len(pages)} web pages and {web_images} web image placements.')
if __name__ == '__main__':
    main()
