import re,glob,html
def esc(t): return re.sub(r"\*\*(.+?)\*\*",r"<b>\1</b>",html.escape(t))
parts=[];toc=[]
for i,f in enumerate(sorted(glob.glob("chapters/*.md")),1):
    out=[];lst=None
    def close():
        global lst
        if lst: out.append(f"</{lst}>"); lst=None
    for ln in open(f).read().splitlines():
        ln=ln.rstrip()
        if not ln: continue
        m=re.match(r"\d+\. (.*)",ln)
        if ln.startswith("# "):
            close(); toc.append((i,ln[2:])); out.append(f'<h1 id="c{i}">{esc(ln[2:])}</h1>')
        elif ln.startswith("## "): close(); out.append(f"<h2>{esc(ln[3:])}</h2>")
        elif ln.startswith("> "): close(); out.append(f'<p class="src">{esc(ln[2:])}</p>')
        elif ln.lstrip().startswith("- ") and ln!=ln.lstrip():
            out.append(f'<div class="sub">◦ {esc(ln.lstrip()[2:])}</div>')
        elif ln.startswith("- "):
            if lst!="ul": close(); out.append("<ul>"); lst="ul"
            out.append(f"<li>{esc(ln[2:])}</li>")
        elif m:
            if lst!="ol": close(); out.append("<ol>"); lst="ol"
            out.append(f"<li>{esc(m.group(1))}</li>")
        else: close(); out.append(f"<p>{esc(ln)}</p>")
    close(); parts.append("<section>"+"\n".join(out)+"</section>")
toch="".join(f'<li><a href="#c{i}">{esc(t)}</a></li>' for i,t in toc)
H=f"""<html><head><meta charset=utf-8><style>
@page{{size:A4;margin:20mm;@bottom-center{{content:counter(page);font-size:9pt;color:#888}}}}
@page:first{{@bottom-center{{content:""}}}}
body{{font-family:'Noto Sans CJK SC';font-size:10.5pt;line-height:1.7;color:#222}}
h1{{color:#1f3a5f;font-size:20pt;margin:0 0 6pt}} h2{{color:#2a5d9f;font-size:13.5pt;margin:14pt 0 4pt}}
.src{{color:#888;font-size:9.5pt}} section{{break-before:auto}} li{{margin-bottom:3pt}}
h1{{break-before:auto;margin-top:16pt}} h2{{break-after:avoid}}
p,li{{orphans:3;widows:3}}
.cover{{break-after:page}} div.sub{{margin-left:38pt;text-indent:-10pt;margin-bottom:3pt}}
.cover{{text-align:center;padding-top:60mm}} .cover h1{{font-size:28pt;line-height:1.4}} .cover .sub{{color:#2a5d9f;font-size:14pt;margin:8mm 0 25mm}}
.cover p{{text-align:left;margin:3pt 0}} .toc{{break-before:page;break-after:page}} .toc ol{{list-style:none;padding:0}} .toc li{{font-size:12pt;margin:8pt 0}}
.toc a{{color:#222;text-decoration:none}} .toc a::after{{content:leader('.') target-counter(attr(href),page);}}
</style></head><body>
<div class=cover><h1>AI宠物短片：AI真人短剧制作教程</h1><div class=sub>12讲学习笔记版（根据课程视频整理改写）</div>
<p><b>原课程：</b>【AI宠物短片】全30集，吊打付费！目前B站最全最细的AI真人短剧制作保姆级教程！2026最新版AI视频生成全流程教学！</p>
<p><b>UP主：</b>AI短视频教程教学</p><p><b>来源：</b>https://www.bilibili.com/video/BV1nGbP6QEdW/</p><p><b>整理日期：</b>2026-12-03</p>
<p><b>说明：</b>本册根据已发布的12讲视频整理成教程章节，文字为重新组织的学习笔记，并非逐字讲稿；课程版权归原作者所有，仅供个人学习。画面字幕经OCR识别，个别细节可能与原视频略有出入。</p></div>
<div class=toc><h1>目录</h1><ol>{toch}</ol></div>
{''.join(parts)}</body></html>"""
open("pdf/book.html","w").write(H)
import weasyprint; weasyprint.HTML(string=H).write_pdf("pdf/AI宠物短片_AI真人短剧制作教程.pdf")
