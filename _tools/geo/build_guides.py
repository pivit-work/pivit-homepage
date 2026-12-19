# -*- coding: utf-8 -*-
"""/guides/ · /guides/<slug>/ · /glossary/ 를 eval/index.html 셸로 만든다 (PW-4054 GEO 문제 가이드).

본문은 guides_content.py 에 있다. 가이드를 더하거나 고치면 그 파일만 고치고 다시 돌린다.
  python3 _tools/geo/build_guides.py
페이지와 함께 llms.txt 의 «인사 운영 가이드» 절과 sitemap.xml 의 가이드 주소도 다시 쓴다
(이번에 내용이 바뀐 페이지만 lastmod 를 오늘로 — GEO_TODAY 로 날짜를 줄 수 있다).
"""
import json, sys, html, os, importlib.util
root = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
spec = importlib.util.spec_from_file_location("gc", os.path.join(os.path.dirname(__file__), "guides_content.py"))
gc = importlib.util.module_from_spec(spec); spec.loader.exec_module(gc)
GUIDES, GLOSSARY = gc.GUIDES, gc.GLOSSARY
BYSLUG = {g["slug"]: g for g in GUIDES}
SITE = "https://pivit.work"
DATE = "2026-12-19"  # 가이드에 "date" 가 없으면 이 날짜
GROUPS = [("okr", "목표 관리 · OKR"), ("review", "성과평가"), ("feedback", "피드백 · 1on1"), ("org", "조직 운영")]

src = open(os.path.join(root, "eval/index.html"), encoding="utf-8").read()
i_title = src.index("<title>")
i_icon = src.index('<link rel="icon"')
i_cmt = src.index("<!--", i_icon)
i_style = src.index("<style>", i_cmt)
i_style_end = src.index("</style>")
i_main = src.index('<main id="top">') + len('<main id="top">')
i_beta = src.index('<section class="beta"')
PRE, ICON_TO_CMT = src[:i_title], src[i_icon:i_cmt]
STYLE_BODY, STYLE_TO_MAIN, TAIL = src[i_style:i_style_end], src[i_style_end:i_main], src[i_beta:]

EXTRA_CSS = """
/* ── 가이드 · 용어 사전(GEO 문제 가이드) — 새 값 없이 위 토큰만 쓴다 ─────────── */
.crumb{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px;font-size:14px;line-height:20px;color:var(--sub);font-weight:500}
.crumb a:hover{color:var(--strong)}
.guide-meta{margin-top:16px;font-size:14px;line-height:20px;color:var(--sub)}
.doc-q ol{margin-top:12px;padding-left:22px;display:flex;flex-direction:column;gap:8px;font-size:16px;line-height:26px;color:var(--text)}
.palbit-box{max-width:880px;padding:24px 28px;border-radius:var(--r-xl);background:var(--brand-faint);border:1px solid var(--brand-border)}
.palbit-box h2{font-size:20px;line-height:28px;font-weight:700;color:var(--brand-deep)}
.palbit-box p{margin-top:10px;font-size:16px;line-height:27px;color:var(--text)}
.palbit-box .links{margin-top:16px;display:flex;flex-wrap:wrap;gap:8px}
.faq-h{font-size:24px;line-height:32px;font-weight:700;color:var(--strong)}
.doc-q h3{font-size:18px;line-height:26px;font-weight:700;color:var(--strong)}
.term{scroll-margin-top:80px}
.term .see{margin-top:8px;font-size:14px;line-height:20px;color:var(--sub)}
.term .see a{color:var(--brand-text);font-weight:600}
.hub-group{max-width:880px}
.hub-group+.hub-group{margin-top:56px}
.hub-group h2{font-size:24px;line-height:32px;font-weight:700;color:var(--strong);margin-bottom:16px}
.hub-group .rel-list{grid-template-columns:repeat(2,1fr)}
@media (max-width:860px){.hub-group .rel-list{grid-template-columns:1fr}}
"""

def esc(s): return html.escape(s, quote=True)

def head(title, desc, path, ld, comment):
    url = SITE + path
    t, d = esc(title), esc(desc)
    meta = f"""<title>{t}</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="PALBIT">
<meta property="og:locale" content="ko_KR">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:image" content="https://pivit.work/assets/og-image.jpg?v=3">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="푸른 하늘과 초록 언덕을 배경으로 가운데에 PALBIT 로고가 있고, 언덕 위 책상에서 한 사람이 컴퓨터로 일하는 그림입니다.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{d}">
<meta name="twitter:image" content="https://pivit.work/assets/og-image.jpg?v=3">
<meta name="theme-color" content="#2dbd82">
<script type="application/ld+json">
{json.dumps(ld, ensure_ascii=False, indent=1)}
</script>
"""
    return PRE + meta + ICON_TO_CMT + f"<!--\n{comment}\n-->\n" + STYLE_BODY + EXTRA_CSS + STYLE_TO_MAIN

def crumbs(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + p} for i, (n, p) in enumerate(items)]}

def crumb_html(items):
    parts = []
    for i, (n, p) in enumerate(items):
        parts.append(f'<a href="{p}">{esc(n)}</a>' if i < len(items) - 1 else f'<span>{esc(n)}</span>')
    return '<nav class="crumb" aria-label="위치">' + ' <span>›</span> '.join(parts) + '</nav>'

def blocks_html(blocks):
    out = []
    for kind, val in blocks:
        if kind == "p": out.append(f"        <p>{esc(val)}</p>")
        else: out.append(f"        <{kind}>" + "".join(f"<li>{esc(x)}</li>" for x in val) + f"</{kind}>")
    return "\n".join(out)

def blocks_text(blocks):
    return " ".join(v if k == "p" else " ".join(v) for k, v in blocks)

COMMENT_COMMON = (" GEO 카드 PW-4054 · 문제 가이드(2026-12-19 David 결정: 인사 담당자 질문부터 · 기능 4페이지와 함께 반영).\n"
 " 본문은 중립 방법론. 「PALBIT 에서는」 문단은 이미 공개된 /eval/ · /okr/ · /one-on-one/ · /snippet/ · /resource/ 페이지와 llms.txt 의 문장만 옮겼다.\n"
 " 싣지 않은 것: 가격 · ERP · 출시 날짜 · 외부 통계 수치. FAQPage 구조화 데이터는 본문 «자주 묻는 질문»과 같은 문장이다.")

def build_guide(g):
    path = f"/guides/{g['slug']}/"
    bc = [("PALBIT", "/"), ("인사 운영 가이드", "/guides/"), (g["short"], path)]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "@id": SITE + path + "#article", "headline": g["title"], "description": g["desc"],
         "inLanguage": "ko-KR", "datePublished": g.get("date", DATE), "dateModified": g.get("updated", g.get("date", DATE)),
         "mainEntityOfPage": SITE + path, "author": {"@id": SITE + "/#org"}, "publisher": {"@id": SITE + "/#org"},
         "isPartOf": {"@id": SITE + "/#website"}, "breadcrumb": crumbs(bc)},
        {"@type": "FAQPage", "@id": SITE + path + "#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in g["faq"]]}]}
    secs = "\n".join(f'      <div class="doc-q">\n        <h2>{esc(h)}</h2>\n{blocks_html(b)}\n      </div>' for h, b in g["sections"])
    links = "".join(f'<a href="{p}" class="btn btn-md btn-secondary">{esc(n)} 보기</a>' for p, n in g["palbit_links"])
    faq = "\n".join(f'      <div class="doc-q">\n        <h3>{esc(q)}</h3>\n        <p>{esc(a)}</p>\n      </div>' for q, a in g["faq"])
    rel = [(f"/guides/{s}/", BYSLUG[s]["short"], "인사 운영 가이드") for s in g["related"]] + [("/glossary/", "용어 사전", "OKR · KPI · 캘리브레이션 · 다면평가 뜻 풀이")]
    rel_html = "".join(f'<a href="{p}"><strong>{esc(n)}</strong><span>{esc(s)}</span></a>' for p, n, s in rel)
    body = f"""

<section class="page-head">
  <div class="wrap">
    {crumb_html(bc)}
    <span class="eyebrow">인사 운영 가이드</span>
    <h1>{esc(g['title'])}</h1>
    <p class="page-lead">{esc(g['answer'])}</p>
    <p class="guide-meta">인사 담당자를 위한 가이드 · 주식회사 피빗 · {g.get("updated", g.get("date", DATE))}</p>
  </div>
</section>

<section class="doc">
  <div class="wrap">
    <div class="doc-list">
{secs}
      <div class="palbit-box">
        <h2>PALBIT 에서는</h2>
        <p>{esc(g['palbit'])}</p>
        <div class="links">{links}</div>
      </div>
      <h2 class="faq-h">자주 묻는 질문</h2>
{faq}
    </div>
  </div>
</section>

<section class="sec-bg">
  <div class="wrap">
    <div class="sec-head">
      <span class="eyebrow">함께 보기</span>
    </div>
    <div class="rel-list">
      {rel_html}
    </div>
  </div>
</section>

"""
    comment = f" {path} — 인사 운영 가이드 «{g['title']}» (배포 주소 {SITE}{path})\n" + COMMENT_COMMON
    return path, head(f"{g['title']} | PALBIT 인사 운영 가이드", g["desc"], path, ld, comment) + body + TAIL

def build_hub():
    path = "/guides/"
    title = "인사 운영 가이드 — OKR · 성과평가 · 캘리브레이션 · 다면평가 | PALBIT"
    desc = f"인사 담당자가 자주 찾는 질문에 답하는 가이드 {len(GUIDES)}편입니다. " + ", ".join(g["short"] for g in GUIDES[:6]) + " 같은 주제를 다룹니다."
    bc = [("PALBIT", "/"), ("인사 운영 가이드", path)]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": SITE + path, "url": SITE + path, "name": title, "description": desc, "inLanguage": "ko-KR",
         "isPartOf": {"@id": SITE + "/#website"}, "breadcrumb": crumbs(bc),
         "mainEntity": {"@type": "ItemList", "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "url": f"{SITE}/guides/{g['slug']}/", "name": g["title"]} for i, g in enumerate(GUIDES)]}}]}
    card = lambda g: f'<a href="/guides/{g["slug"]}/"><strong>{esc(g["title"])}</strong><span>{esc(g["desc"][:60].rsplit(" ",1)[0])} …</span></a>'
    groups_html = "".join(f'    <div class="hub-group">\n      <h2>{esc(name)}</h2>\n      <div class="rel-list">{"".join(card(g) for g in GUIDES if g["group"] == key)}</div>\n    </div>\n' for key, name in GROUPS if any(g["group"] == key for g in GUIDES))
    body = f"""

<section class="page-head">
  <div class="wrap">
    {crumb_html(bc)}
    <span class="eyebrow">인사 운영 가이드</span>
    <h1>인사 담당자가 자주 묻는 질문에 답합니다</h1>
    <p class="page-lead">목표 관리와 성과평가를 처음 설계하거나 다시 손보는 인사 담당자를 위한 가이드입니다. 가이드마다 첫 문단에 답을 먼저 쓰고, 단계별 방법과 흔한 실수, 자주 묻는 질문을 정리했습니다.</p>
  </div>
</section>

<section class="doc">
  <div class="wrap">
{groups_html}    <div class="hub-group">
      <h2>용어</h2>
      <div class="rel-list"><a href="/glossary/"><strong>용어 사전</strong><span>OKR · KR · KPI · 1on1 · 캘리브레이션 · 다면평가 · SBI 피드백 등 {len(GLOSSARY)}개</span></a></div>
    </div>
  </div>
</section>

"""
    comment = f" /guides/ — 인사 운영 가이드 모음 (배포 주소 {SITE}/guides/)\n" + COMMENT_COMMON
    return path, head(title, desc, path, ld, comment) + body + TAIL

def build_glossary():
    path = "/glossary/"
    title = "인사 · 조직 운영 용어 사전 — OKR · KPI · 캘리브레이션 · 다면평가 · SBI | PALBIT"
    desc = "OKR, KR, KPI, 1on1, 캘리브레이션, 다면평가, 상향 리뷰, SBI 피드백, 투입 비율, 스쿼드의 뜻을 한 문단으로 풀이합니다."
    bc = [("PALBIT", "/"), ("인사 운영 가이드", "/guides/"), ("용어 사전", path)]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "DefinedTermSet", "@id": SITE + path + "#terms", "name": "인사 · 조직 운영 용어 사전", "url": SITE + path, "inLanguage": "ko-KR",
         "hasDefinedTerm": [{"@type": "DefinedTerm", "@id": f"{SITE}{path}#{tid}", "name": name, "description": d, "url": f"{SITE}{path}#{tid}"}
                            for tid, name, d, _, _ in GLOSSARY]},
        {"@type": "WebPage", "@id": SITE + path, "url": SITE + path, "name": title, "description": desc, "inLanguage": "ko-KR",
         "isPartOf": {"@id": SITE + "/#website"}, "breadcrumb": crumbs(bc)}]}
    terms = "\n".join(f'      <div class="doc-q term" id="{tid}">\n        <h2>{esc(name)}</h2>\n        <p>{esc(d)}</p>\n        <p class="see">더 보기: <a href="{lp}">{esc(ln)}</a></p>\n      </div>'
                      for tid, name, d, lp, ln in GLOSSARY)
    body = f"""

<section class="page-head">
  <div class="wrap">
    {crumb_html(bc)}
    <span class="eyebrow">용어 사전</span>
    <h1>인사 · 조직 운영 용어를 한 문단으로 풀이합니다</h1>
    <p class="page-lead">목표 관리와 성과평가에서 자주 쓰는 용어 {len(GLOSSARY)}개의 뜻입니다. 용어마다 더 자세한 가이드나 기능 페이지로 이어집니다.</p>
  </div>
</section>

<section class="doc">
  <div class="wrap">
    <div class="doc-list">
{terms}
    </div>
  </div>
</section>

"""
    comment = f" /glossary/ — 용어 사전 (배포 주소 {SITE}/glossary/)\n" + COMMENT_COMMON
    return path, head(title, desc, path, ld, comment) + body + TAIL

assert all(g.get("group") in dict(GROUPS) for g in GUIDES), "group 값이 GROUPS 에 없다"
assert len({g["slug"] for g in GUIDES}) == len(GUIDES), "slug 중복"
pages = [build_hub(), build_glossary()] + [build_guide(g) for g in GUIDES]
changed = []
for path, doc in pages:
    d = os.path.join(root, path.strip("/"))
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, "index.html")
    before = open(f, encoding="utf-8").read() if os.path.exists(f) else None
    if before != doc:
        open(f, "w", encoding="utf-8").write(doc)
        changed.append(path)
        print("wrote", path)

# ── llms.txt «인사 운영 가이드» 절 — 가이드 목록에서 다시 쓴다 ─────────────────
LLMS_HEAD = "## 인사 운영 가이드\n\n인사 담당자가 자주 묻는 질문에 답하는 중립 가이드입니다. 첫 문단에 답을 먼저 씁니다.\n\n"
def first_sentence(s):
    i = s.find("다. ")
    return s[:i + 2] if i >= 0 else s
llms_lines = [f"- [인사 운영 가이드 모음]({SITE}/guides/)"] + \
    [f"- [{g['title']}]({SITE}/guides/{g['slug']}/): {first_sentence(g['desc'])}" for g in GUIDES] + \
    [f"- [용어 사전]({SITE}/glossary/): " + " · ".join(name.split(" (")[0] for _, name, _, _, _ in GLOSSARY) + "의 뜻."]
lp = os.path.join(root, "llms.txt")
lt = open(lp, encoding="utf-8").read()
a = lt.index("## 인사 운영 가이드\n")
b = lt.index("\n## ", a + 1) + 1
new_lt = lt[:a] + LLMS_HEAD + "\n".join(llms_lines) + "\n\n" + lt[b:]
if new_lt != lt:
    open(lp, "w", encoding="utf-8").write(new_lt)
    print("wrote /llms.txt")

# ── sitemap.xml — 가이드 주소를 등재하고, 이번에 바뀐 페이지의 lastmod 를 오늘로 ─────
import re, datetime
TODAY = os.environ.get("GEO_TODAY") or datetime.date.today().isoformat()
sp = os.path.join(root, "sitemap.xml")
sm = open(sp, encoding="utf-8").read()
row = lambda path, day: f"  <url><loc>{SITE}{path}</loc><lastmod>{day}</lastmod><priority>0.7</priority></url>\n"
for path, _ in pages:
    if f"<loc>{SITE}{path}</loc>" not in sm:
        last = list(re.finditer(r"  <url><loc>https://pivit\.work/(guides|glossary)/[^<]*</loc>.*\n", sm))
        at = last[-1].end() if last else sm.index("</urlset>")
        sm = sm[:at] + row(path, TODAY) + sm[at:]
for path in changed:
    sm = re.sub(rf"(<loc>{re.escape(SITE + path)}</loc><lastmod>)[^<]*(</lastmod>)", rf"\g<1>{TODAY}\g<2>", sm)
if sm != open(sp, encoding="utf-8").read():
    open(sp, "w", encoding="utf-8").write(sm)
    print("wrote /sitemap.xml")
