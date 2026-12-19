# -*- coding: utf-8 -*-
"""주간 가이드 채우기 (PW-4054) — 맥미니 LaunchAgent 가 매주 한 번 돌린다.

backlog.json 맨 위 todo 질문 하나를 claude -p 가 가이드 한 편(JSON)으로 쓰고, 이 스크립트가 검증해
guides_content.py 에 붙인 뒤 build_guides.py → check-jsonld · check-seo-meta(새 문제 0) → 브랜치 geo/auto-guides 에
커밋 · 푸시하고 main 대상 PR 하나에 쌓는다. 운영에는 직접 게시하지 않는다 — 병합은 사람이 한다.

  python3 _tools/geo/auto_guide.py            # 한 편 쓰고 푸시 · PR · DM
  python3 _tools/geo/auto_guide.py --no-push  # 작업 트리에 쓰기까지만(커밋 · 푸시 · DM 없음)
"""
import json, os, pprint, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_common as C

BRANCH = "geo/auto-guides"
NO_PUSH = "--no-push" in sys.argv
FEATURE_PAGES = {"/okr/", "/one-on-one/", "/eval/", "/snippet/", "/resource/", "/feedback/", "/org-chart/", "/meetings/"}
BANNED = [(r"맥락", "«맥락» 금지(«컨텍스트»)"), (r"(조사|연구|통계|설문|보고서)(에|결과에)\s*따르면", "외부 통계 인용 금지"),
          (r"스니펫", "«스니핏»으로 쓴다"), (r"피빗|PIVIT", "서비스명은 PALBIT")]
# PALBIT 을 말하는 문장(palbit 문단 · PALBIT 이 든 문장)에만 거는 금지어 — 중립 본문의 «신제품 출시» 같은 예시는 허용
BANNED_PALBIT = [(r"ERP", "ERP 언급 금지"), (r"가격|요금|\d[\d,]*\s*만?\s*원(?![칙리])|무료", "가격 언급 금지"),
                 (r"출시|오픈 예정|곧 제공", "출시 날짜 언급 금지")]
MAX_ATTEMPTS = 2


def checks(work):
    out = set()
    for cmd in (["python3", "_tools/check-jsonld.py", str(work)], ["python3", "_tools/check-seo-meta.py"]):
        r = subprocess.run(cmd, cwd=str(work), capture_output=True, text=True)
        out |= {f"{cmd[1]}: {l.strip()}" for l in (r.stdout + r.stderr).splitlines() if l.strip()}
    return out


def kinds(lines):
    """페이지 주소 · 개수를 지운 문제 종류 — 기존 페이지에 이미 있는 종류의 문제가 새 페이지에 붙는 것은 새 문제로 치지 않는다."""
    return {re.sub(r"\d+", "N", re.sub(r"(https://pivit\.work)?/[a-z0-9/-]*/?", "<page>", l)) for l in lines}


def load_guides(work):
    import importlib.util
    spec = importlib.util.spec_from_file_location("gc_now", work / "_tools/geo/guides_content.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.GUIDES


def prompt_for(item, guides, today):
    existing = "\n".join(f"- {g['slug']}: {g['title']}" for g in guides)
    return f"""너는 한국 B2B SaaS «PALBIT»(주식회사 피빗) 홈페이지의 «인사 운영 가이드» 한 편을 쓴다.
읽는 사람은 목표 관리 · 성과평가 제도를 설계하거나 손보는 한국 회사의 인사 담당자다.

질문: {item['q']}
분류(group): {item['group']}
권장 slug: {item.get('slug', '')}

먼저 이 저장소의 _tools/geo/guides_content.py 를 읽고 기존 가이드의 구조 · 문체 · 길이를 그대로 따르라.
그리고 「PALBIT 에서는」 문단의 근거가 될 공개 기능 페이지(okr/ one-on-one/ eval/ snippet/ resource/ feedback/ org-chart/ meetings/ 의 index.html)와 llms.txt 를 읽어라.

규칙
- 첫 문단(answer)에 질문의 답을 먼저 쓴다. 두세 문장.
- 본문(sections)은 특정 제품과 무관한 중립 방법론이다. 3~5개 절, 단계가 있으면 ("ol", [...]) 로 쓴다.
- palbit 문단은 위 공개 페이지 · llms.txt 에 이미 있는 기능 설명만 옮긴다. 없는 기능을 지어내지 않는다. 관련 기능이 없으면 가장 가까운 기능 하나만 짧게 쓴다.
- palbit_links 는 그 문단에서 말한 기능 페이지만, 경로는 {sorted(FEATURE_PAGES)} 중에서.
- 쓰지 않는 것: 가격 · 요금 · 무료 여부, ERP, 출시 날짜, 외부 조사 · 통계 수치와 출처 인용, 경쟁 제품 이름, «맥락»(«컨텍스트»나 다른 말로).
- 표기: 서비스명 «PALBIT», 기능명 «스니핏», 영문과 한글 사이에 띄어쓰기(예: «OKR 을»). 존댓말 문어체(-습니다).
- faq 는 3개. 질문과 답 모두 본문과 겹치지 않는 실무 질문.
- related 는 아래 기존 가이드 slug 중 1~2개.
기존 가이드:
{existing}

출력은 JSON 객체 하나만, 코드 블록 없이. 키:
{{"slug": "영문 소문자-하이픈", "group": "{item['group']}", "short": "15자 안팎 짧은 이름", "title": "제목",
 "desc": "검색 설명 두 문장(첫 문장이 답)", "answer": "첫 문단",
 "sections": [["절 제목", [["p", "문장"], ["ol", ["단계", "..."]]]], ...],
 "palbit": "PALBIT 에서는 문단", "palbit_links": [["/okr/", "OKR · 목표 관리"]],
 "faq": [["질문?", "답"], ...], "related": ["slug"], "date": "{today}"}}
"""


def parse(out):
    m = re.search(r"\{.*\}", out, re.S)
    if not m:
        raise ValueError(f"JSON 이 없음: {out[:200]}")
    return json.loads(m.group(0))


def validate(g, item, guides, work):
    errs = []
    slugs = {x["slug"] for x in guides}
    need = ["slug", "group", "short", "title", "desc", "answer", "sections", "palbit", "palbit_links", "faq", "related"]
    errs += [f"키 없음: {k}" for k in need if not g.get(k)]
    if errs:
        return errs
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", g["slug"]) or g["slug"] in slugs:
        errs.append(f"slug 부적합 또는 중복: {g['slug']}")
    if g["group"] != item["group"]:
        errs.append("group 이 대기열과 다름")
    for h, blocks in g["sections"]:
        for kind, val in blocks:
            if kind not in ("p", "ol", "ul") or (kind == "p") != isinstance(val, str):
                errs.append(f"블록 형식 오류: {h}")
    if not 3 <= len(g["sections"]) <= 6:
        errs.append("절은 3~6개")
    if not 3 <= len(g["faq"]) <= 5:
        errs.append("faq 는 3~5개")
    for p, _ in g["palbit_links"]:
        if p not in FEATURE_PAGES or not (work / p.strip("/") / "index.html").exists():
            errs.append(f"palbit_links 경로 부적합: {p}")
    if not g["related"] or any(s not in slugs for s in g["related"]):
        errs.append(f"related 부적합: {g['related']}")
    text = json.dumps(g, ensure_ascii=False)
    errs += [msg for pat, msg in BANNED if re.search(pat, text)]
    def strings(v):
        return [v] if isinstance(v, str) else [x for i in v for x in strings(i)] if isinstance(v, (list, tuple)) else \
            [x for i in v.values() for x in strings(i)] if isinstance(v, dict) else []
    sentences = [x for t in strings(g) for x in re.split(r"(?<=[.?!])\s+", t)]   # 필드마다 따로 문장을 나눈다
    pal = g["palbit"] + " " + " ".join(x for x in sentences if "PALBIT" in x)
    errs += [f"{msg}(PALBIT 문장)" for pat, msg in BANNED_PALBIT if re.search(pat, pal)]
    return errs


def to_entry(g, today):
    d = {k: g[k] for k in ["slug", "group", "short", "title", "desc", "answer"]}
    d["date"] = today
    d["sections"] = [(h, [(k, v if isinstance(v, str) else list(v)) for k, v in b]) for h, b in g["sections"]]
    d["palbit"] = g["palbit"]
    d["palbit_links"] = [tuple(x) for x in g["palbit_links"]]
    d["faq"] = [tuple(x) for x in g["faq"]]
    d["related"] = list(g["related"])
    return d


def insert(work, entry):
    p = work / "_tools/geo/guides_content.py"
    s = p.read_text(encoding="utf-8")
    mark = "\n]\n\nGLOSSARY = ["
    assert s.count(mark) == 1, "guides_content.py 의 GUIDES 끝을 못 찾음"
    body = " " + pprint.pformat(entry, width=160, sort_dicts=False).replace("\n", "\n ") + ","
    p.write_text(s.replace(mark, "\n" + body + mark), encoding="utf-8")


def main():
    base = C.sync_runner()
    today = C.today()
    work = C.worktree("guides", BRANCH, f"origin/{base}")
    try:
        C.git("merge", "--no-edit", "-q", f"origin/{base}", cwd=work)
    except RuntimeError as e:
        C.git("merge", "--abort", cwd=work, check=False)
        raise RuntimeError(f"{BRANCH} 에 {base} 병합 충돌 — 사람이 풀어야 합니다: {e}")
    bp = work / "_tools/geo/backlog.json"
    backlog = json.loads(bp.read_text(encoding="utf-8"))
    item = next((x for x in backlog["items"] if x["status"] == "todo"), None)
    if not item:
        C.log("대기열에 todo 가 없음")
        if not NO_PUSH:
            C.dm("[GEO 가이드] 질문 대기열(backlog.json)이 비었습니다. 새 질문을 넣어 주십시오.")
        return
    guides = load_guides(work)
    before = checks(work)
    C.log(f"쓰는 질문: {item['q']}")
    errs = []
    try:
        raw = C.run_claude(prompt_for(item, guides, today), ["Read", "Grep", "Glob"], cwd=work)
        (C.WORK_DIR / "last_guide_output.txt").write_text(raw, encoding="utf-8")  # 실패 원인 확인용(작업 트리 밖)
        g = parse(raw)
        errs = validate(g, item, guides, work)
    except Exception as e:  # noqa: BLE001 — 실패 사유를 대기열 · DM 에 남긴다
        errs = [str(e)[:300]]
    if not errs:
        insert(work, to_entry(g, today))
        r = subprocess.run(["python3", "_tools/geo/build_guides.py"], cwd=str(work), capture_output=True, text=True,
                           env={**os.environ, "GEO_TODAY": today})
        if r.returncode != 0:
            errs = [f"build_guides 실패: {(r.stderr or r.stdout)[-300:]}"]
        else:
            new = sorted(kinds(checks(work)) - kinds(before))
            if new:
                errs = ["검사에 새 문제: " + " | ".join(new[:5])]
    if errs:
        C.git("checkout", "--", ".", cwd=work)
        C.git("clean", "-qfd", cwd=work)
        item["attempts"] = item.get("attempts", 0) + 1
        item["last_error"] = "; ".join(errs)[:500]
        if item["attempts"] >= MAX_ATTEMPTS:
            item["status"] = "skip"
        C.log(f"실패: {item['last_error']}")
    else:
        item.update(status="done", done=today, slug=g["slug"])
        item.pop("last_error", None)
    items = ",\n".join("  " + json.dumps(x, ensure_ascii=False) for x in backlog["items"])
    bp.write_text('{\n "_comment": ' + json.dumps(backlog["_comment"], ensure_ascii=False) + ',\n "items": [\n' + items + '\n ]\n}\n', encoding="utf-8")
    if NO_PUSH:
        C.log("--no-push: 작업 트리에 남김 " + str(work))
        return
    C.git("add", "-A", cwd=work)
    msg = (f"feat(geo): 인사 운영 가이드 «{g['title']}» 자동 작성 (PW-4054)" if not errs
           else f"chore(geo): 가이드 대기열 — «{item['q'][:40]}» 작성 실패 기록 (PW-4054)")
    C.git("commit", "-q", "-m", msg, cwd=work)
    C.git("push", "-q", "origin", f"HEAD:{BRANCH}", cwd=work)
    url, created = C.ensure_pr(BRANCH, "main", "GEO 인사 운영 가이드 — 주간 자동 작성분 (PW-4054)",
        "맥미니 주간 자동화(`_tools/geo/auto_guide.py`)가 `_tools/geo/backlog.json` 의 질문을 한 주에 한 편씩 가이드로 써서 이 PR 에 쌓습니다.\n\n"
        "- 운영에 자동 게시하지 않습니다. 읽어 보고 병합해 주십시오. 고칠 편이 있으면 `_tools/geo/guides_content.py` 에서 고치고 `python3 _tools/geo/build_guides.py` 를 돌립니다.\n"
        "- 매 편 검증: 형식 · 금지어(가격 · ERP · 출시 날짜 · 외부 통계 · «맥락») · check-jsonld · check-seo-meta 새 문제 0.\n"
        "- PR #1 이 병합되기 전에는 그 변경도 이 PR 차이에 함께 보입니다.\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)")
    left = sum(1 for x in backlog["items"] if x["status"] == "todo")
    if errs:
        C.dm(f"[GEO 가이드] «{item['q']}» 작성 실패({item['attempts']}회) — {item['last_error'][:300]}\nPR: {url}")
    else:
        C.dm(f"[GEO 가이드] 새 가이드 «{g['title']}» 를 PR 에 올렸습니다{' (새 PR)' if created else ''}.\n{url}\n남은 질문 {left}개")
    C.log(f"끝: {url}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        C.log(f"오류: {e}")
        if not NO_PUSH:
            try:
                C.dm(f"[GEO 가이드] 자동화 오류: {str(e)[:500]}")
            except Exception:  # noqa: BLE001
                pass
        sys.exit(1)
