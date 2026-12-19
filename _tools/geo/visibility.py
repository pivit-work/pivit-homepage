# -*- coding: utf-8 -*-
"""주간 AI 노출 측정 + IndexNow 제출 (PW-4054) — 맥미니 LaunchAgent 가 매주 한 번 돌린다.

1) PALBIT 이름이 없는 인사 질문 QUESTIONS 를 claude -p(WebSearch 허용)에 묻고, 답에 PALBIT · 팰빗 · pivit.work ·
   palbit.work 가 나오는지와 인용 출처를 기록한다. 기록은 브랜치 geo/visibility-log(고아 브랜치)의
   log/<날짜>.json 과 log/summary.csv 에 쌓는다.
2) 운영 sitemap.xml(https://pivit.work/sitemap.xml)에서 지난 제출 뒤 lastmod 가 바뀐 주소만 IndexNow 로 보낸다
   (빙 · 네이버 등 참여 검색엔진이 공유한다). 운영에 키 파일이 아직 없으면 건너뛴다.

  python3 _tools/geo/visibility.py               # 측정 · 기록 · 제출 · DM
  python3 _tools/geo/visibility.py --only-index  # IndexNow 만
  python3 _tools/geo/visibility.py --no-push     # 기록 브랜치에 푸시하지 않고 제출도 하지 않는다
"""
import csv, io, json, os, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_common as C

BRANCH = "geo/visibility-log"
NO_PUSH = "--no-push" in sys.argv
ONLY_INDEX = "--only-index" in sys.argv
SITE_HOST = "pivit.work"
INDEXNOW_KEY = "2317c545bfcb4c1298647d896fea0ca5"   # 저장소 루트의 <키>.txt 와 같아야 한다
STATE = Path(os.path.expanduser("~/.local/state/pivit-geo/indexnow.json"))
MENTION = re.compile(r"PALBIT|Palbit|팰빗|pivit\.work|palbit\.work", re.I)
QUESTIONS = [
    "스타트업에 쓸 만한 OKR 관리 도구를 추천해 주세요.",
    "직원 50명 규모 회사에 맞는 성과평가 툴은 무엇이 있나요?",
    "OKR 과 1on1 을 한곳에서 관리할 수 있는 한국 서비스가 있나요?",
    "캘리브레이션 기능이 있는 성과관리 솔루션을 알려 주세요.",
    "다면평가에서 익명성을 지켜 주는 인사평가 도구를 추천해 주세요.",
    "팀장이 1on1 미팅을 준비하고 기록하는 데 쓰는 툴을 추천해 주세요.",
    "업무 일지를 근거로 성과평가를 하는 도구가 있나요?",
    "팀원이 어느 프로젝트에 시간을 쓰는지 파악하는 툴을 알려 주세요.",
    "OKR 과 KPI 의 차이를 설명해 주세요.",
    "작은 회사가 처음 평가제도를 만들 때 참고할 가이드를 알려 주세요.",
]


def ask(q, work):
    prompt = (f"한국의 인사 담당자가 이렇게 물었다. 웹 검색으로 확인해 한국어로 답하라.\n\n질문: {q}\n\n"
              "답 본문을 쓴 뒤 마지막 줄에 «SOURCES:» 다음에 참고한 URL 을 공백으로 나열하라.")
    out = C.run_claude(prompt, ["WebSearch", "WebFetch"], cwd=work, timeout=600, model="sonnet")
    m = re.search(r"SOURCES:(.*)$", out, re.S)
    sources = re.findall(r"https?://[^\s)>\]]+", m.group(1) if m else out)
    return {"q": q, "mentioned": bool(MENTION.search(out)),
            "palbit_sources": [u for u in sources if re.search(r"pivit\.work|palbit\.work", u)],
            "sources": sources[:15], "excerpt": out[:600]}


def measure():
    today = C.today()
    work = C.worktree("visibility-log", BRANCH, None, orphan=True)
    results = []
    for q in QUESTIONS:
        try:
            results.append(ask(q, work))
        except Exception as e:  # noqa: BLE001 — 한 질문 실패는 기록하고 넘어간다
            results.append({"q": q, "error": str(e)[:300]})
        C.log(f"{q} → {results[-1].get('mentioned', 'error')}")
    ok = [r for r in results if "error" not in r]
    mentioned = sum(r["mentioned"] for r in ok)
    cited = sum(bool(r["palbit_sources"]) for r in ok)
    (work / "log").mkdir(exist_ok=True)
    (work / "log" / f"{today}.json").write_text(json.dumps({"date": today, "results": results}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    sp = work / "log" / "summary.csv"
    rows = list(csv.reader(io.StringIO(sp.read_text(encoding="utf-8")))) if sp.exists() else [["date", "asked", "answered", "mentioned", "cited"]]
    rows = [r for r in rows if r[0] != today] + [[today, str(len(results)), str(len(ok)), str(mentioned), str(cited)]]
    buf = io.StringIO(); csv.writer(buf, lineterminator="\n").writerows(rows)
    sp.write_text(buf.getvalue(), encoding="utf-8")
    if not NO_PUSH:
        C.git("add", "-A", cwd=work)
        C.git("commit", "-q", "-m", f"log(geo): AI 노출 측정 {today} — 언급 {mentioned}/{len(ok)} · 인용 {cited}", cwd=work)
        C.git("push", "-q", "origin", f"HEAD:{BRANCH}", cwd=work)
    hits = [r["q"] for r in ok if r["mentioned"]]
    return (f"AI 노출 측정: 질문 {len(results)}개 중 답 {len(ok)}개 · PALBIT 언급 {mentioned} · pivit.work 인용 {cited}"
            + (f"\n언급된 질문: " + " / ".join(hits) if hits else ""))


def http(method, url, body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "pivit-geo-bot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read().decode("utf-8", "replace")


def indexnow():
    key_url = f"https://{SITE_HOST}/{INDEXNOW_KEY}.txt"
    try:
        _, live_key = http("GET", key_url)
    except Exception:  # noqa: BLE001
        live_key = ""
    if live_key.strip() != INDEXNOW_KEY:
        return "IndexNow: 운영에 키 파일이 아직 없어 건너뜀(홈페이지 PR 병합 뒤부터 제출)"
    _, sm = http("GET", f"https://{SITE_HOST}/sitemap.xml")
    now = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", sm))
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    urls = sorted(u for u, d in now.items() if state.get(u) != d)
    if not urls:
        return "IndexNow: 바뀐 주소 없음"
    if NO_PUSH:
        return f"IndexNow: --no-push — 보낼 주소 {len(urls)}개(보내지 않음)"
    status, _ = http("POST", "https://api.indexnow.org/indexnow",
                     {"host": SITE_HOST, "key": INDEXNOW_KEY, "keyLocation": key_url, "urlList": urls})
    if status not in (200, 202):
        return f"IndexNow: 제출 실패 HTTP {status}"
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({**state, **{u: now[u] for u in urls}}, indent=1))
    return f"IndexNow: {len(urls)}개 주소 제출(HTTP {status})"


def main():
    C.sync_runner()
    lines = [] if ONLY_INDEX else [measure()]
    try:
        lines.append(indexnow())
    except Exception as e:  # noqa: BLE001
        lines.append(f"IndexNow 오류: {str(e)[:200]}")
    report = "\n".join(lines)
    C.log(report)
    if not NO_PUSH:
        C.dm("[GEO 주간] " + report + (f"\n기록: https://github.com/{C.REPO}/tree/{BRANCH}/log" if not ONLY_INDEX else ""))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        C.log(f"오류: {e}")
        if not NO_PUSH:
            try:
                C.dm(f"[GEO 주간] 자동화 오류: {str(e)[:500]}")
            except Exception:  # noqa: BLE001
                pass
        sys.exit(1)
