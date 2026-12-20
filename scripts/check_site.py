#!/usr/bin/env python3
"""Verify the reader via HTTP beneath a GitHub Pages-style project subdirectory."""
from collections import Counter
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import urlopen
import mimetypes
import shutil
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PREFIX = "/heping-xian-zhi/"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if not path.startswith(PREFIX):
            self.send_error(404)
            return
        relative = path[len(PREFIX):]
        if relative in ("", "/"):
            relative = "index.html"
        target = (DOCS / relative).resolve()
        if not target.is_relative_to(DOCS) or not target.is_file():
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(target)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(target.stat().st_size))
        self.end_headers()
        with target.open("rb") as file:
            shutil.copyfileobj(file, self.wfile)


class Parser(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.ids, self.refs, self.headings, self.figures, self.images = Counter(), [], 0, 0, 0
        self.canonicals = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids[a["id"]] += 1
        if tag == "link" and a.get("rel") == "canonical":
            self.canonicals.append(a["href"])
        for k in ("href", "src"):
            if k in a and a[k] and a.get("rel") != "canonical":
                self.refs.append(a[k])
        if tag == "h1":
            self.headings += 1
        if tag == "figure" and a.get("class") == "scan":
            self.figures += 1
        if tag == "img" and "/media/" in a.get("src", ""):
            self.images += 1
            assert a.get("alt"), a
            assert a.get("loading") == "lazy", a


def check():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    project = origin + PREFIX
    try:
        pages = {"": None, "index.html": None, "edition.html": None}
        chapters = sorted(x.relative_to(DOCS).as_posix() for x in (DOCS / "chapter").glob("*.html"))
        assert len(chapters) == 26, chapters
        pages.update((p, None) for p in chapters)
        for rel in pages:
            with urlopen(project + rel, timeout=8) as result:
                assert result.status == 200 and result.headers["Content-Type"] == "text/html"
                p = Parser(result.read().decode())
                assert p.headings == 1, (rel, p.headings)
                assert p.ids["main"] == 1
                assert max(p.ids.values()) == 1, (rel, p.ids.most_common(5))
                pages[rel] = p
        home_targets = {p for p in pages["index.html"].refs if p.startswith("chapter/")}
        assert home_targets == set(chapters)
        fetched = set()
        for rel, parsed in pages.items():
            for ref in parsed.refs:
                if urlsplit(ref).scheme:
                    continue
                resolved = urljoin(project + rel, ref)
                url = urlsplit(resolved)
                assert url.path.startswith(PREFIX), (rel, ref)
                target = unquote(url.path[len(PREFIX):])
                if url.fragment:
                    assert target in pages and unquote(url.fragment) in pages[target].ids, (rel, ref)
                if target not in fetched and target not in pages:
                    try:
                        with urlopen(origin + url.path, timeout=8) as result:
                            sig = result.read()[:64]
                            if target.startswith("media/"):
                                assert result.headers["Content-Type"].startswith("image/") and (sig.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")) or sig[8:12] == b"WEBP"), target
                            if target.endswith(".svg"):
                                assert "svg" in result.headers["Content-Type"] and b"svg" in sig, target
                    except HTTPError as exc:
                        raise AssertionError((rel, ref, exc.code)) from exc
                    fetched.add(target)
        assert sum(pages[p].images for p in chapters) == 414
        assert sum(pages[p].figures for p in chapters) == 414
        assert sum(p.startswith("media/") for p in fetched) == 413
        sitemap = DOCS / "sitemap.xml"
        if sitemap.exists():
            url_list = [el.text for el in ET.parse(sitemap).getroot().findall(".//{*}loc")]
            assert len(url_list) == 28 and len(set(url_list)) == 28
            assert all(len(pages[rel].canonicals) == 1 for rel in pages)
        print(f"✓ /heping-xian-zhi/ 下 28 个页面、{len(fetched)} 项静态资源；分章目录、章内锚点、414 个影像位置及 413 张影像均通过。")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    check()
