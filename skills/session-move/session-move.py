#!/usr/bin/env python3
"""폴더를 옮기거나 이름을 바꾼 repo 의 Claude·Codex·opencode 세션을 새 경로로 잇는다.

  session-move.py scan [ROOT ...] [--all]    새 ROOT 아래 repo 와 같은 repo 로 보이는 옛 세션 경로를 보여 준다 (바꾸지 않는다)
                                             임시 폴더·숨김 폴더(워크트리·테스트 사본)는 --all 일 때만 보인다
  session-move.py move OLD NEW [--dry-run] [--force]
                                             OLD 와 그 아래 경로의 세션을 NEW 로 잇는다

도구마다 하는 일 (2026-10-12 실측: Claude 2.1.296, Codex 0.159.2, opencode 1.18.33)
  Claude   ~/.claude/projects/<인코딩한 경로>/ 를 새 경로 폴더로 복사한다(합친다). 옛 폴더는 남긴다
  Codex    모든 CODEX_HOME(~/.codex, $CODEX_HOME, Orca 계정 home)의 state_*.sqlite threads.cwd·project_roots.path,
           rollout jsonl 안의 경로, config.toml 신뢰 항목을 새 경로로 바꾼다 (이동)
  opencode opencode.db 의 session.directory, project.worktree, project_directory.directory 를 바꾼다 (이동)
고치기 전에 sqlite·config.toml·rollout 원본을 ~/.local/state/session-move/<시각>/ 에 백업한다.
"""
import glob, json, os, re, shutil, sqlite3, subprocess, sys, time

HOME = os.path.expanduser("~")
CLAUDE_PROJECTS = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude"), "projects")
OPENCODE_DB = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share"), "opencode/opencode.db")
BACKUP = os.path.join(HOME, ".local/state/session-move", time.strftime("%Y%m%d-%H%M%S"))


def codex_homes():
    hs = [os.path.join(HOME, ".codex"), os.environ.get("CODEX_HOME", "")]
    hs += glob.glob(os.path.join(HOME, "Library/Application Support/orca/codex-accounts/*/home"))
    seen, out = set(), []
    for h in hs:
        if h and os.path.isdir(h) and os.path.realpath(h) not in seen:
            seen.add(os.path.realpath(h)); out.append(h)
    return out


def codex_dbs(home):
    for db in glob.glob(os.path.join(home, "state_*.sqlite")) + glob.glob(os.path.join(home, "sqlite/state_*.sqlite")):
        con = sqlite3.connect(db)
        if con.execute("select 1 from sqlite_master where name='threads'").fetchone():
            yield db, con
        else:
            con.close()


def under(p, old):
    return p == old or p.startswith(old + "/")


def swap(p, old, new):
    return new + p[len(old):]


def claude_encode(p):
    # ponytail: Claude 는 200자가 넘는 경로를 잘라 해시를 붙인다. 그런 경로는 건너뛴다
    return re.sub(r"[^A-Za-z0-9]", "-", p)


def claude_cwd(d):
    # 옮겨 온 대화는 jsonl 안 cwd 가 옛 경로 그대로다. 폴더 이름과 맞는 cwd 를 고르고, 없으면 처음 본 것을 쓴다
    first = None
    for f in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.search(r'"cwd":"((?:[^"\\]|\\.)*)"', line)
                if m:
                    cwd = json.loads('"' + m.group(1) + '"')
                    if claude_encode(cwd) == os.path.basename(d):
                        return cwd
                    first = first or cwd
                    break
    return first


def claude_projects():
    for d in sorted(glob.glob(os.path.join(CLAUDE_PROJECTS, "*"))):
        cwd = claude_cwd(d)
        if cwd:
            yield d, cwd, len(glob.glob(os.path.join(d, "*.jsonl")))


def git(path, *args):
    r = subprocess.run(["git", "-C", path, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def norm_url(u):
    u = re.sub(r"^(https?://|ssh://)?([^@/]*@)?", "", u or "")
    return re.sub(r"^[^/:]+[:/]", "", u).removesuffix(".git").rstrip("/").lower()


# ---------------------------------------------------------------- scan

def known_paths():
    """{경로: {"claude": n, "codex": n, "opencode": n, "origin": url, "root": 첫 커밋}}"""
    k = {}
    get = lambda p: k.setdefault(p, {"claude": 0, "codex": 0, "opencode": 0, "origin": "", "root": ""})
    for _, cwd, n in claude_projects():
        get(cwd)["claude"] += n
    for h in codex_homes():
        for _, con in codex_dbs(h):
            for cwd, n, url in con.execute("select cwd, count(*), max(git_origin_url) from threads group by cwd"):
                if cwd:
                    e = get(cwd); e["codex"] += n; e["origin"] = e["origin"] or norm_url(url)
            con.close()
    if os.path.exists(OPENCODE_DB):
        con = sqlite3.connect(f"file:{OPENCODE_DB}?mode=ro", uri=True)
        for d, n, pid in con.execute("select directory, count(*), max(project_id) from session group by directory"):
            if d:
                e = get(d); e["opencode"] += n; e["root"] = e["root"] or (pid if re.fullmatch(r"[0-9a-f]{40}", pid or "") else "")
        con.close()
    for p, e in k.items():
        if os.path.isdir(p):
            e["origin"] = norm_url(git(p, "remote", "get-url", "origin")) or e["origin"]
    return k


def repos_under(roots):
    out = []
    for r in roots:
        for dirpath, dirs, _ in os.walk(os.path.abspath(r)):
            if dirpath.count(os.sep) - os.path.abspath(r).count(os.sep) >= 4:
                dirs[:] = []
            if os.path.isdir(os.path.join(dirpath, ".git")):
                out.append((dirpath, norm_url(git(dirpath, "remote", "get-url", "origin")),
                            git(dirpath, "rev-list", "--max-parents=0", "HEAD").split("\n")[-1]))
            dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
    return out


def disposable(p):
    # 임시 폴더, 그리고 숨김 폴더 아래 경로(.codex/worktrees, .worktrees, .claude/worktrees, 테스트 사본)
    rest = p[len(HOME) + 1:] if p.startswith(HOME + "/") else p
    return p.startswith(("/tmp/", "/private/", "/var/folders/")) or any(x.startswith(".") for x in rest.split("/"))


def scan(roots, show_all=False):
    roots = roots or ["."]
    repos = repos_under(roots)
    k = known_paths()
    pairs = []
    for p, e in k.items():
        if not show_all and disposable(p):
            continue
        for new, origin, root in repos:
            if under(p, new):
                continue  # 이미 새 경로 쪽 세션
            why = ("origin" if e["origin"] and e["origin"] == origin else
                   "첫 커밋" if e["root"] and e["root"] == root else
                   "폴더 이름" if not os.path.isdir(p) and os.path.basename(p) == os.path.basename(new) else "")
            if why:
                pairs.append((p, new, why, e))
    # 하위 경로(.claude/worktrees/* 등)는 상위 경로를 옮길 때 같이 옮겨진다
    tops = [x for x in pairs if not any(y[0] != x[0] and under(x[0], y[0]) and y[1] == x[1] for y in pairs)]
    if not tops:
        print("옮길 만한 옛 경로가 없다."); return
    for p, new, why, e in sorted(tops):
        sub = sum(1 for x in pairs if x[1] == new and under(x[0], p))
        state = "옛 폴더 남아 있음" if os.path.isdir(p) else "옛 폴더 없음"
        print(f"{p}\n  -> {new}   [{why}, {state}] claude {e['claude']} · codex {e['codex']} · opencode {e['opencode']}"
              + (f" · 하위 경로 {sub - 1}개" if sub > 1 else ""))


# ---------------------------------------------------------------- move

def backup(path):
    dst = os.path.join(BACKUP, path.lstrip("/"))
    if os.path.exists(dst):  # 같은 초에 여러 번 돌면 BACKUP 폴더가 같다. 처음 상태만 남긴다
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if path.endswith(".sqlite") or path.endswith(".db"):
        src = sqlite3.connect(path); out = sqlite3.connect(dst); src.backup(out); out.close(); src.close()
    else:
        shutil.copy2(path, dst)


def running():
    r = subprocess.run(["pgrep", "-lf", r"(^|/)(codex|opencode)( |$)|codex.*app-server"], capture_output=True, text=True)
    return [l for l in r.stdout.splitlines() if "session-move" not in l]


def move_claude(old, new, dry):
    n = 0
    homes = {}  # 대화 파일 이름(세션 id) → 그 파일이 있는 폴더들
    for p in glob.glob(os.path.join(CLAUDE_PROJECTS, "*", "*.jsonl")):
        homes.setdefault(os.path.basename(p), set()).add(os.path.dirname(p))
    for d, cwd, _ in claude_projects():
        if not under(cwd, old):
            continue
        if claude_encode(cwd) != os.path.basename(d) and os.path.isdir(os.path.join(CLAUDE_PROJECTS, claude_encode(cwd))):
            continue  # 옮겨 온 사본만 든 폴더다. 원본 폴더가 따로 있어 그쪽을 옮긴다
        tp = swap(cwd, old, new)
        if len(claude_encode(tp)) > 200:
            print(f"  claude  건너뜀(경로가 너무 길다): {tp}"); continue
        t = os.path.join(CLAUDE_PROJECTS, claude_encode(tp))
        # 부모·자식 폴더를 같이 바꿔 자식을 먼저 옮겼으면, 그 대화는 이미 다른 새 폴더에 있다. 또 복사하지 않는다
        names = [x for x in os.listdir(d) if x.endswith(".jsonl")]
        ne = claude_encode(new)
        moved = lambda x: any(os.path.basename(o) == ne or os.path.basename(o).startswith(ne + "-")
                              for o in homes.get(x, set()) - {d, t})
        if names and all(moved(x) for x in names):
            print(f"  claude  건너뜀(이미 다른 곳으로 옮겼다): {cwd}"); continue
        for name in os.listdir(d):
            s, dst = os.path.join(d, name), os.path.join(t, name)
            if name == "memory" and os.path.isdir(s):
                for f in os.listdir(s):
                    if os.path.exists(os.path.join(dst, f)):
                        print(f"  claude  메모리 {f} 가 새 쪽에도 있어 두었다: {dst}")
                    elif not dry:
                        os.makedirs(dst, exist_ok=True); shutil.copy2(os.path.join(s, f), dst)
                continue
            if os.path.exists(dst):
                continue
            n += 1
            if not dry:
                os.makedirs(t, exist_ok=True)
                (shutil.copytree if os.path.isdir(s) else shutil.copy2)(s, dst)
        print(f"  claude  {cwd} -> {tp}")
    return n


def rewrite_text(path, old, new, dry):
    pat = re.compile(re.escape(old) + r'(?=[/"\\<\s]|$)')
    with open(path, encoding="utf-8") as fh:
        txt = fh.read()
    out, k = pat.subn(new, txt)
    if k and not dry:
        backup(path)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(out)
    return k


def move_codex(old, new, dry):
    n = 0
    for h in codex_homes():
        for db, con in codex_dbs(h):
            rows = [(i, c, rp) for i, c, rp in con.execute("select id, cwd, rollout_path from threads") if c and under(c, old)]
            has_roots = con.execute("select 1 from sqlite_master where name='project_roots'").fetchone()
            roots = [p for (p,) in con.execute("select path from project_roots")] if has_roots else []
            roots = [p for p in roots if under(p, old)]
            if rows or roots:
                print(f"  codex   {db}: 대화 {len(rows)}개, project_roots {len(roots)}개")
                if not dry:
                    backup(db)
                    for i, c, rp in rows:
                        con.execute("update threads set cwd=? where id=?", (swap(c, old, new), i))
                        if rp and os.path.exists(rp):
                            rewrite_text(rp, old, new, dry)
                    for p in roots:
                        con.execute("update project_roots set path=? where path=?", (swap(p, old, new), p))
                    con.commit()
                n += len(rows)
            con.close()
        cfg = os.path.join(h, "config.toml")
        if os.path.exists(cfg):
            txt = open(cfg, encoding="utf-8").read()
            add = []
            for m in re.finditer(r'^\[projects\."([^"]+)"\]\n((?:(?!\[).*\n?)*)', txt, re.M):
                p, body = m.group(1), m.group(2)
                q = swap(p, old, new) if under(p, old) else None
                if q and f'[projects."{q}"]' not in txt:
                    add.append(f'\n[projects."{q}"]\n{body.rstrip()}\n')
            if add:
                print(f"  codex   {cfg}: 신뢰 항목 {len(add)}개 추가")
                if not dry:
                    backup(cfg)
                    with open(cfg, "a", encoding="utf-8") as fh:
                        fh.write("".join(add))
    return n


def move_opencode(old, new, dry):
    if not os.path.exists(OPENCODE_DB):
        return 0
    con = sqlite3.connect(OPENCODE_DB)
    # LIKE 는 경로의 _ 를 와일드카드로 읽으니 앞부분을 잘라 비교한다
    cond = lambda c: f"({c}=? or substr({c},1,?)=?)"
    arg = (old, len(old) + 1, old + "/")
    plan = {t: con.execute(f"select count(*) from {t} where {cond(c)}", arg).fetchone()[0]
            for t, c in (("session", "directory"), ("project", "worktree"), ("project_directory", "directory"))}
    if any(plan.values()):
        print(f"  opencode {OPENCODE_DB}: " + ", ".join(f"{k} {v}" for k, v in plan.items()))
        if not dry:
            backup(OPENCODE_DB)
            n = len(old)
            for t, c in (("session", "directory"), ("project", "worktree"), ("project_directory", "directory")):
                con.execute(f"update {t} set {c}=?||substr({c},?) where {cond(c)}", (new, n + 1, *arg))
            con.commit()
    con.close()
    return plan["session"]


def move(old, new, dry, force):
    old, new = os.path.abspath(old).rstrip("/"), os.path.abspath(new).rstrip("/")
    if old == new:
        sys.exit("OLD 와 NEW 가 같다")
    if not dry and not force and (procs := running()):
        print("Codex·opencode 가 떠 있다. 끄고 다시 돌리거나, 그대로 진행하려면 --force:")
        print("\n".join("  " + p[:120] for p in procs)); sys.exit(1)
    print(("[미리보기] " if dry else "") + f"{old} -> {new}")
    c, x, o = move_claude(old, new, dry), move_codex(old, new, dry), move_opencode(old, new, dry)
    print(f"claude 파일 {c}개 복사 · codex 대화 {x}개 · opencode 대화 {o}개")
    if os.path.isdir(BACKUP):
        print(f"백업: {BACKUP}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); sys.exit(0)
    if a[0] == "scan":
        scan([x for x in a[1:] if x != "--all"], "--all" in a)
    elif a[0] == "move" and len([x for x in a[1:] if not x.startswith("--")]) == 2:
        o, n = [x for x in a[1:] if not x.startswith("--")]
        move(o, n, "--dry-run" in a, "--force" in a)
    else:
        sys.exit(__doc__)
