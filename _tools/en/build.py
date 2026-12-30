"""한국어 쪽을 원본으로 /en/ 아래 영어 쪽을 찍어 낸다 (PW-4446).

  python3 -I _tools/en/build.py        # 저장소 뿌리에서. 영어 쪽 13개를 쓰고, 한국어 쪽 13개에 언어 전환 · hreflang 을 넣는다

- 번역은 ko.json(번호 → 원문)과 en_*.txt(번호|영어), en_pieces.txt(글자 조각|영어)에서 찾는다. 원문이 바뀌어 번역이 없으면 멈추고 그 문장을 적는다.
  ko.json 은 번역을 붙인 때의 원문이다. units.py 를 다시 돌리면 번호가 밀리므로, 문장이 바뀌면 ko.json 에 새 번호로 더한다.
- 그림 · 영상은 assets/en/ 에 같은 이름이 있으면 그것을 쓴다. 영어 영상이 없으면 영상 자리를 뺀다.
"""
import glob, json, os, re, sys
D = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(D, "..", ".."))
SLUGS = "resource okr one-on-one feedback snippet approval eval meetings org-chart philosophy compare pricing".split()
PAGES = [""] + [s + "/" for s in SLUGS]
INLINE = {"br","strong","b","em","span","a","code","i","small","sup","mark","u","wbr","sub"}
HAN = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]"); SITE = "https://pivit.work/"
VIDEO = "palbit-home-1080p.mp4"
norm = lambda x: re.sub(r"\s+", " ", x).strip()
strip = lambda x: norm(re.sub(r"<[^>]+>", "", x))
ko = {i: t for i, _, _, t in json.load(open(D + "/ko.json"))}
E = {}
for f in sorted(glob.glob(D + "/en_*.txt")):
    if f.endswith("pieces.txt"): continue
    for l in open(f).read().splitlines():
        if l: i, e = l.split("|", 1); E[int(i)] = e
P = dict(l.rsplit("|", 1) for l in open(D + "/en_pieces.txt").read().splitlines() if l)
K = {t: E[i] for i, t in ko.items() if i in E}
T = {**{strip(t): strip(e) for t, e in K.items()}, **P}
missing = []

def comp(s, memo):   # 본문 토막을 이어 붙인 글(FAQ 구조화 데이터)
    if s in T: return T[s]
    if s in memo: return memo[s]
    memo[s] = None
    for j in range(len(s) - 1, 0, -1):
        if s[j] == " " and s[:j] in T:
            rest = comp(s[j + 1:], memo)
            if rest is not None: memo[s] = T[s[:j]] + " " + rest; break
    return memo[s]

def tr(s, page):
    lead, body, tail = re.match(r"(\s*)(.*?)(\s*)\Z", s, re.S).groups(); k = norm(body)
    if k in K: return lead + K[k] + tail
    if k in P: return lead + P[k] + tail
    if "<" in body:
        out = []
        for x in re.split(r"(<[^>]+>)", body):
            if x.startswith("<") or not HAN.search(x): out.append(x); continue
            a, b, c = re.match(r"(\s*)(.*?)(\s*)\Z", x, re.S).groups()
            if norm(b) not in P: break
            out.append(a + P[norm(b)] + c)
        else: return lead + "".join(out) + tail
    c = comp(strip(body), {})
    if c is None: missing.append((page, k)); return s
    return lead + c + tail

def en_url(u):
    """우리 쪽 주소를 영어 쪽 주소로. 회사 · 제품 식별자와 파일 주소는 그대로 둔다."""
    if u in (SITE + "#org", SITE + "#product") or not u.startswith(SITE): return u
    path, _, frag = u[len(SITE):].partition("#")
    return SITE + "en/" + path + ("#" + frag if frag else "") if path in PAGES else u

def ld(o, page):
    if isinstance(o, str):
        return "en" if o == "ko-KR" else en_url(o) if o.startswith(SITE) else tr(o, page) if HAN.search(o) else o
    if isinstance(o, list): return [ld(x, page) for x in o]
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k == "alternateName" and isinstance(v, list): v = [x for x in v if not HAN.search(x)]
            out[k] = ld(v, page)
        return out
    return o

def alternates(p):
    return "".join('<link rel="alternate" hreflang="%s" href="%s">\n' % (h, u) for h, u in
                   (("ko", SITE + p), ("en", SITE + "en/" + p), ("x-default", SITE + "en/" + p)))

def clean(s):   # 이 스크립트가 넣은 것을 걷는다
    s = re.sub(r'[ \t]*<a [^>]*data-lang-switch[^>]*>[^<]*</a>\n', "", s)
    return re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">\n', "", s)

def switch(s, p, to_en):
    href, lang, short, full = ("/en/" + p, "en", "EN", "English") if to_en else ("/" + p, "ko", "KO", "한국어")
    a = lambda t: '<a href="%s" hreflang="%s" lang="%s" data-lang-switch%s>%s</a>\n' % (href, lang, lang, "" if t == full else ' aria-label="%s"' % full, t)
    s, n = re.subn(r'(<link rel="canonical"[^>]*>\n)', lambda m: m[1] + alternates(p), s, count=1); assert n == 1, p
    s, n = re.subn(r'(<nav class="gnb(?:__nav|-links)".*?\n)([ \t]*)(</nav>)', lambda m: m[1] + m[2] + "  " + a(short) + m[2] + m[3], s, count=1, flags=re.S); assert n == 1, p
    s, n = re.subn(r'([ \t]*)(<a href="mailto:cs@pivit\.work">[^<]*</a>\n)', lambda m: m[0] + m[1] + a(full), s, count=1); assert n == 1, p
    return s

def build(p):
    s = clean(open(os.path.join(R, p, "index.html")).read())
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    keep = []
    def hold(m):
        t = m[0]
        if "ld+json" in t:
            t = '<script type="application/ld+json">\n' + json.dumps(ld(json.loads(re.search(r">(.*)</script>", t, re.S)[1]), p), ensure_ascii=False, indent=1) + "\n</script>"
        else:
            t = re.sub(r"/\*.*?\*/", lambda c: "" if HAN.search(c[0]) else c[0], t, flags=re.S)
            t = re.sub(r"^[ \t]*//[^\n]*\n", lambda c: "" if HAN.search(c[0]) else c[0], t, flags=re.M)
        keep.append(t); return "\x00%d\x00" % (len(keep) - 1)
    s = re.sub(r"<(script|style)\b.*?</\1>", hold, s, flags=re.S)
    has_video = os.path.exists(os.path.join(R, "assets/en", VIDEO))
    if not has_video:
        s = re.sub(r'<section class="video".*?</section>\n?', "", s, flags=re.S).replace('href="#video"', 'href="#s1"')
    s = re.sub(r'[ \t]*<a href="/guides/">[^<]*</a>\n', "", s)
    s = re.sub(r'[ \t]*<meta name="naver-site-verification"[^>]*>\n', "", s)
    out, cur = [], ""
    for tok in re.split(r"(<[^>]+>|\x00\d+\x00)", s):
        m = re.match(r"</?([a-zA-Z0-9]+)", tok)
        if tok.startswith("\x00") or tok.startswith("<!") or (m and m[1].lower() not in INLINE):
            out += [tr(cur, p) if HAN.search(re.sub(r"<[^>]+>", "", cur)) else cur, tok]; cur = ""
        else: cur += tok
    s = "".join(out) + cur
    s = re.sub(r'(\s(?:alt|aria-label|content|title|placeholder|data-[a-z-]+|value|label)=")([^"]*)"', lambda m: m[1] + (tr(m[2], p) if HAN.search(m[2]) else m[2]) + '"', s)
    # 주소
    s = re.sub(r'href="/(#[^"]*)?"', lambda m: 'href="/en/%s"' % (m[1] or ""), s)
    s = re.sub(r'href="/(%s)/"' % "|".join(SLUGS), r'href="/en/\1/"', s)
    s = re.sub(r'href="/privacy/?"', 'href="/privacy/en/"', s)
    s = re.sub(r'(<link rel="canonical" href=|<meta property="og:url" content=)"([^"]*)"', lambda m: '%s"%s"' % (m[1], en_url(m[2])), s)
    s = s.replace('content="ko_KR"', 'content="en_US"').replace('<html lang="ko"', '<html lang="en"')
    if not p: s = re.sub(r'((?:src|href|data-poster|data-poster-end)="|url\(\')(?=(?:assets/|style\.css|main\.js|glass\.js|tokens))', r"\1/", s)
    s = re.sub(r"/assets/([^\"')?]+)", lambda m: "/assets/en/" + m[1] if os.path.exists(os.path.join(R, "assets/en", m[1])) else m[0], s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m[1])], s)
    s = s.replace("</head>", '<link rel="stylesheet" href="/en/en.css?v=1">\n</head>', 1)
    s = re.sub(r"\n(?:[ \t]*\n)+", "\n", s)
    s = switch(s, p, False)
    left = [l.strip()[:120] for l in s.replace("한국어", "").splitlines() if HAN.search(l)]
    return s, left, has_video

if __name__ == "__main__":
    pages, bad = {}, []
    for p in PAGES:
        s, left, v = build(p); pages[p] = s; bad += [(p, l) for l in left]
    if missing or bad:
        for p, k in missing: print("번역 없음", p or "첫 화면", "|", k[:160])
        for p, l in bad: print("한글 남음", p or "첫 화면", "|", l)
        sys.exit(1)
    for p, s in pages.items():
        os.makedirs(os.path.join(R, "en", p), exist_ok=True)
        open(os.path.join(R, "en", p, "index.html"), "w").write(s)
        f = os.path.join(R, p, "index.html"); a = open(f).read(); b = switch(clean(a), p, True)
        if a != b: open(f, "w").write(b)
    print("영어 쪽", len(pages), "개 · 영어 영상", "있음" if v else "없음(영상 자리를 뺐다)")
