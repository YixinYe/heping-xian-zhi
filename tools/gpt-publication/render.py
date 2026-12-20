"""Reflow approved chapter Markdown as searchable PDFs, preserving every linked plate."""
from pathlib import Path
import argparse, hashlib, html, io, re, subprocess, sys, tempfile
from urllib.parse import unquote, urlsplit
import fitz
from fontTools import subset
from fontTools.ttLib import TTCollection

ROOT=Path.cwd().resolve()
MD=ROOT/"GPT/md"
PDF=ROOT/"GPT/pdf/分章"
W,H=499,709
PAPER=(1,1,1)
INK=(.141,.133,.122)
ACCENT=(.471,.290,.212)
FULL=fitz.Rect(0,0,W,H)
TEXT=fitz.Rect(55.5,47,W-55.5,H-45)
PLATE=fitz.Rect(47,124,W-47,H-111)
FONTDIR=Path("/usr/share/fonts/opentype/noto")
IMAGE=re.compile(r'^\s*!\[([^\]]*)\]\((\S+)\)\s*$',re.M)
DISPLAY=re.compile(r'^##\s+(?:原书影像|底本书影|底本原图)\s*$',re.M)
sys.path.insert(0,str(ROOT/"scripts"))
from build_site import parse_index

CSS="""
@font-face{font-family:Book;src:url(book.otf)}
@font-face{font-family:Heading;src:url(heading.otf)}
body{font-family:Book;font-size:10.5pt;line-height:1.40;color:#24221f}
h1,h2,h3,h4,strong,b,th{font-family:Heading;font-weight:normal}
h1{font-size:25pt;line-height:1.25;color:#713d2c}
h2{font-size:16pt;color:#1c4c42;margin:12pt 0 6pt}
h3{font-size:12pt;color:#685248;margin:8pt 0 5pt}
p{margin:0 0 6pt}
ol,ul{margin:3pt 0 7pt;padding-left:17pt}
li{margin:0 0 3pt}
blockquote{border-left:1pt solid #c2c8b5;padding-left:7pt;color:#435046}
table{border-collapse:collapse;margin:5pt 0 9pt;font-size:9.3pt;line-height:1.35}
td,th{border:.55pt solid #b7c1af;padding:3.2pt}
th{background-color:#e8eee3}
h1,h2,h3,h4{page-break-after:avoid}
a{color:#256255;text-decoration:none}
"""
def make_fonts(folder,chars):
    for name,kind in (("book","NotoSerifCJK-Regular.ttc"),("heading","NotoSerifCJK-Bold.ttc")):
        with TTCollection(FONTDIR/kind,lazy=True) as c:
            face=next(f for f in c.fonts if any(n.nameID==1 and "CJK SC" in n.toUnicode() for n in f["name"].names))
            pick=subset.Subsetter(options=subset.Options(retain_gids=True))
            pick.populate(text=chars+"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789：；。，、（）《》｜□ ·")
            pick.subset(face); face.save(folder/(name+".otf"))
def convert(md):
    if "![" in md: raise ValueError("a facsimile reference was not handled")
    cmd=["pandoc","--from=gfm-raw_html","--to=html5","--wrap=none"]
    r=subprocess.run(cmd,input=md,encoding="utf-8",capture_output=True,check=True)
    if "<img" in r.stdout: raise ValueError("unsafe unmanaged image URL in Heping Markdown")
    return r.stdout
def make_story(text,archive,rect=TEXT):
    buf=io.BytesIO(); writer=fitz.DocumentWriter(buf)
    story=fitz.Story(text,user_css=CSS,archive=archive)
    more=True; headings=[]
    def record(pos):
        if pos.heading==2 and pos.open_close & 1 and pos.text:
            headings.append((pos.text,pos.page))
    for i in range(400):
        device=writer.begin_page(FULL); more,filled=story.place(rect)
        story.element_positions(record,{"page":i+1})
        story.draw(device); writer.end_page()
        if not more: break
    writer.close()
    if more: raise ValueError("PDF pagination did not terminate")
    return fitz.open(stream=buf.getvalue(),filetype="pdf"),headings
def page_shell(doc,label,sequence,fonts):
    p=doc.new_page(width=W,height=H); p.draw_rect(FULL,color=None,fill=PAPER)
    p.draw_line((39,41),(W-39,41),color=ACCENT,width=.45)
    p.draw_line((39,H-35),(W-39,H-35),color=ACCENT,width=.45)
    p.insert_font(fontname="label",fontfile=str(fonts/"book.otf"))
    p.insert_text((40,34),label,fontname="label",fontsize=9,color=ACCENT)
    p.insert_text((W/2-4,H-21),str(sequence),fontname="label",fontsize=9,color=INK)
    return p
def safe_image(source, link):
    u=urlsplit(link)
    if u.scheme or u.netloc or u.query or u.fragment: raise ValueError(link)
    path=(source.parent/unquote(u.path)).resolve()
    if not path.is_relative_to(MD/"原书影像") or path.suffix.lower() not in (".png",".jpg",".jpeg") or not path.is_file():
        raise ValueError(f"invalid original image: {source} {link}")
    return path
def assemble(text,source,label,fonts,archive):
    d=fitz.open(); cursor=0; placements=[]; bookmarks=[]
    matches=list(IMAGE.finditer(text))
    assert matches,source
    tail=text[matches[-1].end():].strip()
    if tail:
        assert tail.startswith("[底本原始影印]"),(source,tail)
        text=text[:matches[0].start()]+"\n"+tail+"\n\n"+text[matches[0].start():matches[-1].end()]
    def prose(block):
        block=DISPLAY.sub("",block)
        if not block.strip(): return
        html_body=convert(block)
        if not html_body.strip(): return
        story,heads=make_story(html_body,archive)
        start=len(d)
        try:
            bookmarks.extend((h,start+i) for h,i in heads)
            for i in range(len(story)):
                p=page_shell(d,label,len(d)+1,fonts)
                p.show_pdf_page(FULL,story,i)
        finally:
            story.close()
    for match in IMAGE.finditer(text):
        prose(text[cursor:match.start()])
        file=safe_image(source,match[2]); img=fitz.Pixmap(str(file))
        p=page_shell(d,label,len(d)+1,fonts)
        p.insert_image(PLATE,filename=str(file),keep_proportion=True)
        p.insert_text((40,H-40),match[1] or file.stem,fontname="label",fontsize=9,color=ACCENT)
        placements.append((p.number,file,img.width,img.height)); cursor=match.end()
    prose(text[cursor:])
    return d,placements,bookmarks
def save(doc,output):
    if output.exists(): output.unlink()
    doc.save(output, garbage=4, deflate=True, no_new_id=True, use_objstms=1)
def check(output,placements,title):
    with fitz.open(output) as d:
        assert len(d)>=len(placements) and any(p.get_text().strip() for p in d)
        assert title in "".join("".join(p.get_text().split()) for p in d),title
        for i,file,w,h in placements:
            matches=[item for item in d[i].get_images(full=True) if item[2:4]==(w,h)]
            assert len(matches)==1,(output,file,i)
            published=fitz.Pixmap(d,matches[0][0]); source=fitz.Pixmap(str(file))
            if published.alpha: published=fitz.Pixmap(published,0)
            if source.alpha: source=fitz.Pixmap(source,0)
            assert published.samples==source.samples,(output,file,i,"image pixels differ")
def fill_contents(book,toc):
    contents=book[1]
    chapters=[(title,target,vol) for level,title,target,vol in toc if level==2]
    assert len(chapters)==26
    for idx,(title,target,vol) in enumerate(chapters):
        y=68+20*idx
        area=fitz.Rect(43,y-12,W-42,y+4)
        assert fitz.Rect(40,45,W-40,H-42).contains(area)
        contents.insert_text((45,y),vol+"　"+title,fontname="label",fontsize=11,color=INK)
        contents.insert_text((W-61,y),str(target),fontname="label",fontsize=10,color=ACCENT)
        contents.insert_link({"kind":fitz.LINK_GOTO,"from":area,"page":target-1})
def verify_navigation(book):
    expected=sorted(r[2]-1 for r in book.get_toc() if r[0]==2)
    links=book[1].get_links()
    assert len(expected)==len(links)==26,(len(expected),len(links))
    assert sorted(link["page"] for link in links)==expected
    assert all(fitz.Rect(40,45,W-40,H-42).contains(link["from"]) for link in links)
def main():
    args=argparse.ArgumentParser()
    args.add_argument("output",type=Path)
    args.add_argument("--sample",help="build a selected chapter only, leaving tracked PDFs untouched")
    a=args.parse_args()
    entries=parse_index(MD)
    if a.sample: entries=[row for row in entries if row[3]==a.sample]
    assert entries
    chars=set("乾隆和平县志八卷译注目录原书影像点校录文白话今注广东河源和平县中华书局")
    for vol,title,p,_ in entries:
        t=p.read_text()
        chars.update(t+vol+title)
        assert len(IMAGE.findall(t))==t.count("!["),(p,"nonstandard image layout")
    with tempfile.TemporaryDirectory() as f:
        fonts=Path(f); make_fonts(fonts,''.join(sorted(chars))); ar=fitz.Archive(str(fonts))
        book=fitz.open();toc=[];total=0
        if not a.sample:
            cover=page_shell(book,"乾隆和平县志",1,fonts)
            cover.insert_font(fontname="heading",fontfile=str(fonts/"heading.otf"))
            cover.insert_text((57,220),"乾隆和平县志",fontname="heading",fontsize=35,color=ACCENT)
            for y,line in ((259,"乾隆二十八年刊本　·　八卷译注"),(298,"原书影像、点校录文、白话译文与今注")):
                cover.insert_text((58,y),line,fontname="label",fontsize=12,color=INK)
            contents=page_shell(book,"乾隆和平县志 · 目录",2,fonts)
        for vol,title,source,slug in entries:
            d,placements,heads=assemble(source.read_text(),source,vol+" · "+title,fonts,ar)
            nav=[[1,title,1]]+[[2,h,i] for h,i in heads]+[[2,"原书影像",placements[0][0]+1]]
            d.set_toc(nav)
            output=a.output if a.sample else PDF/source.relative_to(MD/"分章").with_suffix(".pdf")
            output.parent.mkdir(parents=True,exist_ok=True)
            save(d,output)
            check(output,placements,title)
            if not a.sample:
                total+=len(placements)
                if not toc or toc[-1][3]!=vol: toc.append((1,vol,len(book)+1,vol))
                start=len(book)
                toc.append((2,title,start+1,vol))
                toc.extend((3,h,start+i,vol) for level,h,i in nav if level==2)
                with fitz.open(output) as completed: book.insert_pdf(completed)
            print(f"{vol} {title}: {len(d)} pages, {len(placements)} unchanged original images",flush=True)
            d.close()
        if not a.sample:
            assert total==414,total
            fill_contents(book,toc)
            book.set_toc([list(row[:3]) for row in toc])
            a.output.parent.mkdir(parents=True,exist_ok=True)
            save(book,a.output)
            with fitz.open(a.output) as b:
                assert len(b.get_toc())>=61 and len(b)>414
                assert sum(len(p.get_images()) for p in b)==414
                verify_navigation(b)
                print(f"Consolidated copy {len(b)} pages, {len(b.get_toc())} bookmarks, {total} original images")
        book.close()
if __name__=="__main__":
    main()

