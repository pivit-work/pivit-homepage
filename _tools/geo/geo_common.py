# -*- coding: utf-8 -*-
"""GEO 주간 자동화(auto_guide.py · visibility.py) 공용 — 맥미니 LaunchAgent 에서 돈다 (PW-4054).

기기별 값은 저장소에 두지 않는다(공개 저장소). 맥미니의 ~/.config/pivit-geo/env 에 둔다:
  GEO_GITHUB_ENV=…            GITHUB_TOKEN 이 든 env 파일 경로(통화 회의록 봇과 같은 토큰)
  GEO_DM_USER_ID=…            결과를 DM 으로 받을 디스코드 사용자 ID(비우면 DM 생략)
  GEO_WORK_DIR=…              작업 트리를 둘 폴더(기본 ~/Projects/pivit-homepage-geo-work)
claude -p 인증은 키체인 claude-oauth-token/snippet-daily 의 setup-token, 디스코드 봇 토큰은 키체인 pivit-discord.
SSH 셸에서는 키체인이 잠겨 있으므로 시험도 launchd 로 돌린다.
"""
import base64, datetime as dt, json, os, re, shutil, subprocess, urllib.request
from pathlib import Path

REPO = "pivit-work/pivit-homepage"
RUNNER = Path(__file__).resolve().parents[2]          # 이 파일이 든 클론(늘 기준 브랜치에 맞춘다)
PR1_BRANCH = "geo/new-pages-eval-meetings-org-philosophy"  # main 에 병합되기 전에는 이 브랜치가 기준
KST = dt.timezone(dt.timedelta(hours=9))
BOT_NAME, BOT_MAIL = "pivit-geo-bot", "geo-bot@pivit.work"


def log(msg):
    print(f"[{dt.datetime.now(KST):%m-%d %H:%M:%S}] {msg}", flush=True)


def today():
    return dt.datetime.now(KST).date().isoformat()


def load_env(path):
    out = {}
    p = Path(os.path.expanduser(path))
    if p.exists():
        for line in p.read_text().splitlines():
            m = re.match(r"\s*(?:export\s+)?([A-Z_][A-Z0-9_]*)=(.*)", line)
            if m:
                out[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return out


CFG = load_env("~/.config/pivit-geo/env")
WORK_DIR = Path(os.path.expanduser(CFG.get("GEO_WORK_DIR", "~/Projects/pivit-homepage-geo-work")))


def github_token():
    tok = os.environ.get("GITHUB_TOKEN")
    if not tok and CFG.get("GEO_GITHUB_ENV"):
        tok = load_env(CFG["GEO_GITHUB_ENV"]).get("GITHUB_TOKEN")
    if not tok:
        raise RuntimeError("GITHUB_TOKEN 없음(~/.config/pivit-geo/env 의 GEO_GITHUB_ENV 확인)")
    return tok


def keychain(service, account=None):
    cmd = ["security", "find-generic-password", "-s", service, "-w"]
    if account:
        cmd[2:2] = ["-a", account]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


# ── git ───────────────────────────────────────────────────────────────────

def git(*args, cwd=RUNNER, check=True):
    auth = base64.b64encode(f"x-access-token:{github_token()}".encode()).decode()
    cmd = ["git", "-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {auth}",
           "-c", f"user.name={BOT_NAME}", "-c", f"user.email={BOT_MAIL}", *args]
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 실패: {(r.stderr or r.stdout)[:400]}")
    return r.stdout.strip()


def base_branch():
    """auto_guide.py 가 main 에 들어갔으면 main, 아니면 PR #1 브랜치."""
    ok = subprocess.run(["git", "cat-file", "-e", "origin/main:_tools/geo/auto_guide.py"], cwd=str(RUNNER),
                        capture_output=True).returncode == 0
    return "main" if ok else PR1_BRANCH


def sync_runner():
    """이 클론을 기준 브랜치 최신으로 맞춘다(전용 클론이라 hard reset 해도 된다). 바뀐 코드는 다음 실행부터 적용된다."""
    git("fetch", "--prune", "origin")
    b = base_branch()
    git("checkout", "-q", "-B", b, f"origin/{b}")
    git("reset", "-q", "--hard", f"origin/{b}")
    return b


def worktree(name, branch, start, orphan=False):
    """WORK_DIR/<name> 에 branch 를 펼친다. 원격에 branch 가 있으면 그것을, 없으면 start(또는 빈 고아 브랜치)에서 시작."""
    path = WORK_DIR / name
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        git("worktree", "prune")
        git("worktree", "add", "-q", "--detach", str(path))
    remote = git("ls-remote", "--heads", "origin", branch)
    git("fetch", "-q", "origin", cwd=path)
    git("reset", "-q", "--hard", cwd=path, check=False)   # 첫 실행이 커밋 전에 끊긴 고아 브랜치면 HEAD 가 없다
    git("clean", "-qfd", cwd=path, check=False)
    if remote:
        git("fetch", "-q", "origin", f"{branch}:refs/remotes/origin/{branch}", cwd=path)
        git("checkout", "-q", "-B", branch, f"origin/{branch}", cwd=path)
    elif orphan:
        git("checkout", "-q", "--orphan", branch, cwd=path)
        git("rm", "-rqf", "--ignore-unmatch", ".", cwd=path)
    else:
        git("checkout", "-q", "-B", branch, start, cwd=path)
    return path


# ── GitHub PR ─────────────────────────────────────────────────────────────

def gh_api(method, path, body=None):
    req = urllib.request.Request(f"https://api.github.com{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {github_token()}", "Accept": "application/vnd.github+json",
                                          "User-Agent": "pivit-geo-bot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def ensure_pr(head, base, title, body):
    owner = REPO.split("/")[0]
    found = gh_api("GET", f"/repos/{REPO}/pulls?state=open&head={owner}:{head}")
    if found:
        return found[0]["html_url"], False
    pr = gh_api("POST", f"/repos/{REPO}/pulls", {"title": title, "head": head, "base": base, "body": body})
    return pr["html_url"], True


# ── claude -p ─────────────────────────────────────────────────────────────

def run_claude(prompt, tools, cwd, timeout=900, model=None):
    exe = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    for p in ("~/.local/bin/claude", "~/.claude/local/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude"):
        if not exe and os.path.exists(os.path.expanduser(p)):
            exe = os.path.expanduser(p)
    if not exe:
        raise RuntimeError("claude CLI 를 못 찾았습니다")
    env = dict(os.environ)
    tok = env.get("CLAUDE_CODE_OAUTH_TOKEN") or keychain("claude-oauth-token", "snippet-daily")
    if tok:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = tok
    cmd = [exe, "-p", prompt, "--output-format", "text"]
    if tools:
        cmd += ["--allowedTools", ",".join(tools)]
    if model:
        cmd += ["--model", model]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(cwd), env=env)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"claude 가 {timeout}초 안에 끝나지 않았습니다")
    if r.returncode != 0:
        raise RuntimeError(f"claude 실패: {(r.stderr or r.stdout)[:400]}")
    return r.stdout.strip()


# ── 디스코드 DM ───────────────────────────────────────────────────────────

def dm(text):
    user_id, token = CFG.get("GEO_DM_USER_ID"), keychain("pivit-discord")
    if not user_id or not token:
        log("DM 생략(GEO_DM_USER_ID 또는 키체인 pivit-discord 없음)")
        return
    hdr = {"Authorization": f"Bot {token}", "Content-Type": "application/json", "User-Agent": "DiscordBot (pivit-geo, 1.0)"}
    req = urllib.request.Request("https://discord.com/api/v10/users/@me/channels",
                                 data=json.dumps({"recipient_id": user_id}).encode(), headers=hdr, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        ch = json.loads(r.read())["id"]
    req = urllib.request.Request(f"https://discord.com/api/v10/channels/{ch}/messages", method="POST", headers=hdr,
                                 data=json.dumps({"content": text[:1900], "allowed_mentions": {"parse": []}, "flags": 4}).encode())
    urllib.request.urlopen(req, timeout=20).read()
