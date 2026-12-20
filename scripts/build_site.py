#!/usr/bin/env python3
"""Build the portable GitHub Pages reader for 乾隆和平县志 (Python 3.10+, Pandoc 3)."""
from __future__ import annotations

import argparse
import hashlib
from html import escape, unescape
from pathlib import Path
import json
import re
import shutil
import subprocess
from collections import OrderedDict
from urllib.parse import quote, unquote, urlparse
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parents[1]
BOOK = "乾隆和平县志"
DESCRIPTION = "清乾隆二十八年刊本《和平县志》八卷译注，含古文录文、白话译注、校勘说明和原书影像。"
SLUGS = [
    "old-preface", "revised-preface", "editorial-rules", "contents", "maps",
    "map-notes", "supplement-preface", "astronomy", "geography", "chronicle",
    "institutions", "schools", "rites", "officials", "official-records",
    "examinations", "biographies", "customs", "products", "taxation", "defence",
    "literature", "poetry", "miscellany", "temples", "supplement-postface",
]
VOLUME_IDS = dict(zip(("卷首", "卷一", "卷二", "卷三", "卷四", "卷五", "卷六", "卷七", "卷八"),
                      ("front", *(f"vol-{i}" for i in range(1, 9)))))
IMAGE = re.compile(r'<img\b(?P<attrs>[^>]+?)/?>', re.S)
FIGURE_PAR = re.compile(r'<p>\s*(?P<images>(?:<img\b[^>]+?/?>\s*)+)\s*</p>', re.S)
SECTION = re.compile(r'<h([2-3]) id="([^"]+)">(.*?)</h\1>', re.S)
FIRST_H1 = re.compile(r'^\s*<h1\b[^>]*>.*?</h1>\s*', re.S)
BOOK_INDEX = re.compile(r'^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*\[Markdown\]\(([^)]+)\)', re.M)
FILE_NAME = re.compile(r'^[0-9A-Za-z_.-]+$')


def parse_index(source: Path):
    chapters = [(volume.strip(), title.strip(), (source / unquote(ref)).resolve())
                for volume, title, ref in BOOK_INDEX.findall((source / "目录.md").read_text(encoding="utf-8"))]
    if len(chapters) != 26 or {v for v, _, _ in chapters} != set(VOLUME_IDS):
        raise ValueError(f"目录必须由卷首、八卷及 26 个分章组成，当前读到 {len(chapters)} 章")
    for volume, title, path in chapters:
        if not path.is_relative_to(source) or not path.is_file() or path.suffix.lower() != ".md":
            raise ValueError(f"分章链接无效：{volume} · {title} · {path}")
    return [(vol, title, path, slug) for (vol, title, path), slug in zip(chapters, SLUGS)]


def pandoc(text, *, to, source, filename):
    try:
        return subprocess.run(["pandoc", "--from", source, "--to", to, "--wrap=none"], input=text,
                              check=True, capture_output=True, text=True, encoding="utf-8").stdout
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"Pandoc 无法转换 {filename}: {exc.stderr.strip()}") from exc


def plain(html):
    return unescape(re.sub(r"<[^>]*>", "", html)).strip()


class Reader:
    def __init__(self, source, destination, site_url, repo_url, branch, release_tag):
        self.source = source
        self.destination = destination
        self.site_url = site_url.rstrip("/") if site_url else ""
        self.repo_url = repo_url.rstrip("/") if repo_url else ""
        self.branch = branch
        self.release_tag = release_tag
        self.media = {}
        self.pages = []
        self.image_refs = 0

    def copy_image(self, path):
        if path not in self.media:
            if not path.is_relative_to(self.source) or not path.is_file() or path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
                raise ValueError(f"影像链接不存在或不安全：{path}")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
            name = path.name if FILE_NAME.fullmatch(path.name) else f"image{path.suffix.lower()}"
            relative = f"media/{digest}-{name}"
            out = self.destination / relative
            out.parent.mkdir(parents=True, exist_ok=True)
            if not out.exists():
                shutil.copyfile(path, out)
            self.media[path] = relative
        return self.media[path]

    def render_markdown(self, path, prefix, chapter=False):
        text = path.read_text(encoding="utf-8")
        raw = json.loads(pandoc(text, to="json", source="gfm-raw_html", filename=path.name))

        def visit(obj):
            if isinstance(obj, dict):
                typ, data = obj.get("t"), obj.get("c")
                if typ == "Image":
                    target, _ = data[2]
                    url = urlparse(target)
                    if url.scheme or url.netloc or url.path.startswith("/") or url.query or url.fragment:
                        raise ValueError(f"图片应为项目内文件：{path.name}: {target}")
                    name = (path.parent / unquote(url.path)).resolve()
                    data[2][0] = prefix + self.copy_image(name)
                    self.image_refs += 1
                if typ == "Link":
                    target, _ = data[2]
                    url = urlparse(target)
                    if url.scheme and url.scheme not in ("https", "http"):
                        raise ValueError(f"链接协议未获准：{path.name}: {target}")
                    if not url.scheme and not target.startswith("#"):
                        raise ValueError(f"未映射相对链接：{path.name}: {target}")
                for child in obj.values():
                    visit(child)
            elif isinstance(obj, list):
                for child in obj:
                    visit(child)

        visit(raw)
        body = pandoc(json.dumps(raw, ensure_ascii=False), to="html5", source="json", filename=path.name)
        if chapter:
            body = FIRST_H1.sub("", body, count=1)
        body = re.sub(r"<table\b", '<div class="table-wrap" tabindex="0" role="region" aria-label="可横向浏览的表格"><table', body)
        body = body.replace("</table>", "</table></div>")

        def wrap_image(m):
            raw = m.group(0)
            src = re.search(r'\bsrc="([^"]+)"', raw)
            alt = re.search(r'\balt="([^"]*)"', raw)
            if not src:
                return raw
            desc = alt.group(1) if alt and alt.group(1) else "原书影像"
            lazy = raw.replace("<img ", '<img loading="lazy" decoding="async" ', 1)
            return (f'<figure class="scan"><a href="{src.group(1)}" title="查看原尺寸影像">'
                    f'{lazy}'
                    f'</a><figcaption>{desc}</figcaption></figure>')

        body = FIGURE_PAR.sub(lambda m: IMAGE.sub(wrap_image, m.group("images")), body)
        body = re.sub(r'<img (?!loading=)', '<img loading="lazy" decoding="async" ', body)
        outline = [(level, slug, plain(title)) for level, slug, title in SECTION.findall(body)]
        intro = re.search(r'<p>(.*?)</p>', body, re.S)
        desc = plain(intro.group(1)) if intro else ""
        return body, outline, desc

    def github_file(self, path):
        return escape(f"{self.repo_url}/blob/{quote(self.branch, safe='')}/{quote(path)}")

    def downloads(self):
        if not self.repo_url:
            return """<p>项目仓库的 <code>GPT/md/目录.md</code> 列出分章 Markdown、分章 PDF 和合订 Markdown。合订 Markdown 应与相应原书影像目录一并下载。合订 PDF 和独立原书影像 PDF 计划作为 GitHub Release 附件发布，发布前本站不提供下载直链。</p>"""
        release = self.repo_url + "/releases"
        release_name = "GitHub Releases"
        if self.release_tag:
            release += "/tag/" + quote(self.release_tag, safe="")
            release_name = "合订 PDF 与原书影像"
        return (f'<ul><li><a href="{self.github_file("GPT/md/目录.md")}">分章 Markdown 和 PDF 目录</a></li>'
                f'<li><a href="{self.github_file("GPT/md/乾隆和平县志.md")}">合订 Markdown</a>（离线阅读时请保留相应原书影像目录）</li>'
                f'<li><a href="{escape(release)}">{release_name}</a></li></ul>')

    def page(self, relative, title, description, content):
        self.pages.append(relative)
        prefix = "../" if "/" in relative else "./"
        logo = prefix + "assets/logo.svg"
        favicon = prefix + "assets/favicon.svg"
        style = prefix + "assets/reader.css"
        canonical = "" if not self.site_url else f'<link rel="canonical" href="{escape(self.absolute(relative))}">\n<meta property="og:url" content="{escape(self.absolute(relative))}">'
        site = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:locale" content="zh_CN">
{canonical}
<link rel="stylesheet" href="{style}">
<link rel="icon" href="{favicon}" type="image/svg+xml">
</head>
<body>
<a class="skip" href="#main">跳至正文</a>
<header class="masthead"><div class="frame mast-inner">
<a class="brand" href="{prefix}index.html"><img src="{logo}" width="40" height="40" alt=""><span>{BOOK}</span></a>
<nav class="mainnav" aria-label="主导航"><a href="{prefix}index.html#catalog">目录</a><a href="{prefix}edition.html">版本与下载</a></nav>
</div></header>
{content}
<footer class="site-footer"><div class="frame"><p>{BOOK}数字化整理 · GPT 译注</p><p>非官方读本。引用宜注明篇名、底本和原书叶码。</p></div></footer>
</body>
</html>
"""
        output = self.destination / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(site, encoding="utf-8")

    def absolute(self, relative):
        return self.site_url + "/" + ("" if relative == "index.html" else relative)

    def sitemap(self):
        path = self.destination / "sitemap.xml"
        if not self.site_url:
            if path.exists():
                path.unlink()
            return
        nodes = "\n".join(f"  <url><loc>{xml_escape(self.absolute(p))}</loc></url>" for p in self.pages)
        path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                        + nodes + '\n</urlset>\n', encoding="utf-8")

    def make_index(self, chapters):
        groups = OrderedDict()
        for vol, title, _, slug in chapters:
            groups.setdefault(vol, []).append((title, slug))
        jump = "".join(f'<a href="#{VOLUME_IDS[vol]}">{escape(vol)}</a>' for vol in groups)
        cards = []
        for vol, items in groups.items():
            links = "".join(f'<li class="chapter-item" data-key="{escape(vol + " " + title + " " + slug)}">'
                            f'<a href="chapter/{slug}.html">{escape(title)}<span aria-hidden="true">›</span></a></li>'
                            for title, slug in items)
            cards.append(f'<section class="volume" id="{VOLUME_IDS[vol]}"><h3>{escape(vol)}</h3><ol>{links}</ol></section>')
        return f"""<main id="main" tabindex="-1" class="frame">
<section class="hero" aria-labelledby="title">
<p class="eyebrow">广东河源 · 清乾隆二十八年刊本</p>
<h1 id="title">{BOOK}</h1>
<p class="lede">八卷二十六章，收录原文、白话译注及相应原书影像。缺叶、疑字与节录均在文中标明。</p>
<div class="actions"><a class="action primary" href="#catalog">浏览八卷目录</a><a class="action" href="edition.html">查看底本与校勘</a></div>
</section>
<section class="contents" id="catalog" aria-labelledby="catalog-title">
<p class="eyebrow">在线阅读 · GPT 译注</p><h2 id="catalog-title">分卷目录</h2>
<nav class="volume-jump" aria-label="跳至各卷">{jump}</nav>
<div class="filter" data-chapter-filter hidden><label for="chapter-search">查找篇名</label><input type="search" id="chapter-search" placeholder="例如：舆地、人物、卷八"><output aria-live="polite"></output></div>
<div class="volumes">{"".join(cards)}</div></section>
</main>
<script src="assets/reader.js" defer></script>"""

    def make_chapter(self, chapters, i):
        vol, title, path, slug = chapters[i]
        relative = f"chapter/{slug}.html"
        body, outline, first_text = self.render_markdown(path, "../", chapter=True)
        heading_links = "".join(f'<li class="l{level}"><a href="#{hid}">{escape(name)}</a></li>'
                                for level, hid, name in outline if level == "2")
        toc = f'<ul>{heading_links}</ul>' if heading_links else "<p>本篇无分节。</p>"
        buttons = []
        for neighbor, rel, label, pointer in ((i-1, "prev", "上一篇", "←"), (i+1, "next", "下一篇", "→")):
            if 0 <= neighbor < len(chapters):
                _, name, _, target = chapters[neighbor]
                direction = f'{pointer} {label}' if rel == "prev" else f'{label} {pointer}'
                buttons.append(f'<a rel="{rel}" href="{target}.html"><small>{direction}</small>{escape(name)}</a>')
            else:
                buttons.append("<span></span>")
        desc = (f'《和平县志》{vol}《{title}》：' + first_text)[:145] if first_text else f'《和平县志》{vol}《{title}》白话译注及原书影像。'
        downloads = ""
        if self.repo_url:
            md = path.relative_to(self.source)
            pdf = md.with_suffix(".pdf")
            downloads = (f'<nav class="chapter-downloads" aria-label="本篇下载"><a href="{self.github_file("GPT/md/" + md.as_posix())}">Markdown</a>'
                         f'<a href="{self.github_file("GPT/pdf/" + pdf.as_posix())}">PDF</a></nav>')
        return self.page(relative, f"{title} · {vol} | {BOOK}", desc, f"""<main id="main" tabindex="-1" class="frame chapter-shell">
<nav class="outline" aria-label="篇内目录"><strong>篇内目录</strong>{toc}<a class="contentsback" href="../index.html#{VOLUME_IDS[vol]}">← 返回{escape(vol)}目录</a></nav>
<article class="reading">
<p class="breadcrumb"><a href="../index.html#catalog">分卷目录</a> / <a href="../index.html#{VOLUME_IDS[vol]}">{escape(vol)}</a></p>
<header><p class="eyebrow">{escape(vol)}</p><h1>{escape(title)}</h1><p class="context">清乾隆二十八年刊本 · GPT 译注</p>{downloads}</header>
<details class="mobile-outline"><summary>篇内目录</summary>{toc}</details>
<div class="prose">{body}</div>
<nav class="prevnext" aria-label="相邻章节">{"".join(buttons)}</nav>
</article></main>""")

    def build(self):
        chapters = parse_index(self.source)
        self.page("index.html", f"{BOOK} | 广东河源和平县地方志原文与译注", DESCRIPTION, self.make_index(chapters))
        notes, _, _ = self.render_markdown(self.source / "底本与校勘.md", "./", chapter=True)
        self.page("edition.html", f"底本与校勘 | {BOOK}", "《和平县志》乾隆刊本影印来源、四处缺叶、参校资料和下载说明。", f"""<main id="main" tabindex="-1" class="frame info reading">
<header><p class="eyebrow">版本说明</p><h1>底本与校勘</h1></header>
<div class="prose">{notes}
<h2 id="downloads">分章与合订版</h2>
{self.downloads()}
<h2 id="versions">译注版本</h2>
<p>本阅读页目前收录 GPT 译注；其他模型译本如另行收录，应单独列出，不与本版正文混排。</p>
</div></main>""")
        for i in range(len(chapters)):
            self.make_chapter(chapters, i)
        self.sitemap()
        print(f"已生成 {len(self.pages)} 个页面（{len(chapters)} 章）；{self.image_refs} 处图片引用，{len(self.media)} 个不同的源文件。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "GPT/md")
    parser.add_argument("--output", type=Path, default=ROOT / "docs")
    parser.add_argument("--site-url", default="", help="实际 Pages 网址；指定后同时生成 canonical 和 sitemap.xml")
    parser.add_argument("--repo-url", default="", help="已建立的 GitHub 仓库 HTTPS 地址，如 https://github.com/OWNER/REPO")
    parser.add_argument("--branch", default="main", help="用于下载链接的分支名，默认为 main")
    parser.add_argument("--release-tag", default="", help="已发布的合订本 Release 标签；未指定时只链接 Releases 列表")
    args = parser.parse_args()
    if shutil.which("pandoc") is None:
        parser.error("需要安装 Pandoc 3")
    if args.site_url:
        parsed = urlparse(args.site_url)
        if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
            parser.error("--site-url 应为公开 HTTPS URL，且不含查询参数或片段")
    if args.repo_url and not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?", args.repo_url):
        parser.error("--repo-url 应为 GitHub 仓库首页，不能包含分支路径、查询参数或 .git 后缀")
    if args.repo_url.rstrip("/").endswith(".git"):
        parser.error("--repo-url 应使用 GitHub 网页地址，而非 .git 地址")
    if args.release_tag and not args.repo_url:
        parser.error("--release-tag 必须配合 --repo-url")
    Reader(args.source.resolve(), args.output.resolve(), args.site_url, args.repo_url, args.branch, args.release_tag).build()


if __name__ == "__main__":
    main()
