#!/usr/bin/env python3
"""컨텍스트가 차면 핸드오프 문서를 쓰게 하고, clear/compact 뒤 새 세션에 건넨다.

  handoff.py stop           Stop hook. 기준점을 넘으면 exit 2 로 문서 작성을 지시한다.
                            100k 부터 50k 간격·idle 압축 임계·압축 창 -10/-5%p 는 조용히 준비만,
                            80% 부터 사용자에게 /clear 를 권한다
  handoff.py session-start  SessionStart hook. source 가 clear/compact 이면 문서를 주입한다
  handoff.py idle-return    UserPromptSubmit hook. 1시간 넘게 쉬다 큰 컨텍스트로 돌아오면
                            한 번만 막고 /clear 를 권한다 (캐시가 만료돼 통째로 다시 읽힌다)
  handoff.py audit [일수]   훅 기록(HANDOFF_LOG)을 읽어 지난 N일(기본 30)의 동작을 표로 보여준다
  handoff.py selftest       판정 로직 자체 점검
"""

import json
import os
import sys
import time
from datetime import datetime, timezone

# 조용한 준비 지점. 사용자에게는 알리지 않는다. 세 가지를 합친다
#  1) PREPARE_FROM 부터 PREPARE_STEP 간격 (100·150·200·250k…)
#  2) idle 압축 임계 (Claude Code 가 쉬는 세션을 압축하는 크기)
#  3) 자동 압축 창보다 이만큼(한계 대비 비율) 앞 (1M 모델에 창 400k 면 30·35%)
# 모두 알림 지점(80%)과 압축 창 아래인 것만 쓴다
PREPARE_FROM = 100_000
PREPARE_STEP = 50_000
DEFAULT_IDLE_COMPACT = 200_000
PREPARE_BEFORE = (0.10, 0.05)
# 오래 쉬다 돌아왔을 때 막는 기준. 1시간 캐시가 이 시간이면 만료된다
IDLE_BLOCK_SECONDS = 3600
# 핸드오프 문서 분량 상한(자). 넘은 문서는 지시문에 현재 글자 수를 박아 줄이게 한다
MAX_DOC_CHARS = 3000
# 창 크기를 설정에서 못 읽으면 이 값으로 본다. "auto" 창은 서버가 정해 파일에 안 남는다
DEFAULT_COMPACT_WINDOW = 400_000
NOTIFY_AT = 0.80      # 여기부터는 문서를 쓰고 사용자에게 /clear 를 권한다
REWRITE_STEP = 0.05   # NOTIFY_AT 뒤로 이만큼 찰 때마다 다시 쓴다 (85·90·95%)
TAIL_BYTES = 1 << 20  # transcript 끝에서 이만큼만 읽는다. 마지막 usage 만 필요하다
# 주입 상한. 문서 형식 상한(3,000자)에 여유를 둔 값. 넘으면 잘라 넣고 원본 경로를 남긴다
MAX_INJECT_CHARS = 4000

NOTIFY_POINTS = tuple(
    round(NOTIFY_AT + i * REWRITE_STEP, 4)
    for i in range(int(round((1 - NOTIFY_AT) / REWRITE_STEP)))
)

# 요즘 모델은 대부분 1M 이다. Fable 5, Mythos 5, Opus 5, Opus 4.6~4.8,
# Sonnet 5, Sonnet 4.6 이 전부 1M 이라 이쪽을 기본으로 잡는다
WIDE_LIMIT = 1_000_000
NARROW_LIMIT = 200_000
# 200k 인 모델. Haiku 와 4.5 세대 이하가 여기 해당한다
NARROW_MARKERS = ("haiku", "-4-5", "-4-1", "-4-0", "claude-3", "claude-2")

INTRO = {
    "clear": "# 이전 세션 핸드오프\n\n앞 세션을 /clear 로 비우기 직전에 정리한 내용이다."
             " 여기서 이어서 작업한다.\n",
    "compact": "# 압축 전 핸드오프\n\n자동 요약이 놓친 부분은 아래 문서로 보강한다.\n",
}

# 주입은 화면에 보이지 않는다. 무엇을 이어받았는지 사용자에게 알려준다
NOTICE = {
    "clear": "이전 세션 핸드오프를 이어받았어요.",
    "compact": "압축 전 핸드오프를 다시 넣었어요.",
}


def paths(cwd):
    """문서, 스탬프, 오래 쉼 상태 파일. rescoop 의 session-handover 가 쓰는 handoff.md 와 겹치지 않게
    handoff.local.* 로 둔다 (전역 gitignore 도 이 패턴)."""
    base = os.path.join(cwd, ".claude")
    return (os.path.join(base, "handoff.local.md"),
            os.path.join(base, "handoff.local.tok"),
            os.path.join(base, "handoff.local.idle"))


LOG_MAX_BYTES = 2 << 20  # 기록 파일이 이보다 커지면 뒤쪽 절반만 남긴다


def log_path():
    return os.environ.get("HANDOFF_LOG") or os.path.expanduser("~/.claude/handoff-events.jsonl")


def log_event(event, **fields):
    """훅이 한 일을 한 줄씩 남긴다. audit 이 읽는다. 기록 실패가 훅을 깨면 안 된다."""
    try:
        path = log_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path) and os.path.getsize(path) > LOG_MAX_BYTES:
            with open(path, "rb") as f:
                f.seek(-(LOG_MAX_BYTES // 2), os.SEEK_END)
                rest = f.read().split(b"\n", 1)[-1]
            with open(path, "wb") as f:
                f.write(rest)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": round(time.time(), 3), "event": event, **fields},
                               ensure_ascii=False) + "\n")
    except OSError:
        pass


def doc_chars(doc):
    try:
        with open(doc, encoding="utf-8") as f:
            return len(f.read())
    except OSError:
        return 0


def settle(cwd, session=""):
    """지난 지시가 남아 있으면 문서를 실제로 썼는지 판정해 기록하고 지운다."""
    doc, _, _ = paths(cwd)
    pending = doc[:-len(".md")] + ".pending"
    try:
        with open(pending, encoding="utf-8") as f:
            info = json.load(f)
        os.remove(pending)
    except (OSError, ValueError):
        return
    wrote = os.path.exists(doc) and os.path.getmtime(doc) >= info.get("ts", 0)
    log_event("result", session=session or info.get("session", ""), cwd=cwd,
              kind=info.get("kind"), used=info.get("used"), wrote=wrote,
              chars=doc_chars(doc) if wrote else None)


def limit_for(model, used):
    """컨텍스트 한계.

    env 로 받은 값이 가장 세다. 그 다음은 실측이다. 이미 200k 를 넘겼다면 모델 이름을
    어떻게 읽었든 1M 세션이다. 마지막으로 모델 이름을 본다. 이름을 모르면 넓게 본다.
    """
    try:
        override = int(os.environ.get("HANDOFF_CONTEXT_LIMIT", "0"))
    except ValueError:
        override = 0
    if override > 0:
        return override
    if used > NARROW_LIMIT:
        return WIDE_LIMIT
    if any(marker in model for marker in NARROW_MARKERS):
        return NARROW_LIMIT
    return WIDE_LIMIT


def parse_window(value):
    """400000, "400000", "400k" 를 토큰 수로. "auto" 나 못 읽는 값은 None."""
    text = str(value).strip().lower()
    scale = 1000 if text.endswith("k") else 1
    try:
        return int(float(text.rstrip("k")) * scale) or None
    except ValueError:
        return None


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def settings_files(cwd, home=None):
    """settings 우선순위 순(local > project > user > ~/.claude.json)으로 읽은 dict 목록."""
    home = home or os.path.expanduser("~")
    return [read_json(os.path.join(cwd, ".claude", "settings.local.json")),
            read_json(os.path.join(cwd, ".claude", "settings.json")),
            read_json(os.path.join(home, ".claude", "settings.json")),
            read_json(os.path.join(home, ".claude.json"))]  # /config 토글이 쓰는 곳


def idle_compact_tokens(cwd, home=None):
    """idle 압축 임계. 꺼져 있으면 None. env CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS 가 기본 200k 를 이긴다."""
    for data in settings_files(cwd, home):
        if "idleCompaction" in data:
            if data["idleCompaction"] is False:
                return None
            break
    env = os.environ.get("CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS")
    return (parse_window(env) if env else None) or DEFAULT_IDLE_COMPACT


def compact_window(model, cwd, home=None):
    """자동 압축 창 크기. 꺼져 있으면 None, 켜져 있는데 크기를 모르면 DEFAULT_COMPACT_WINDOW.

    env 가 가장 세고, 그 다음은 settings 우선순위(local > project > user) 순이다.
    한 파일 안에서는 modelSettings.<모델>.autoCompactWindow 가 최상위 값을 이긴다.
    """
    env = os.environ
    if env.get("DISABLE_AUTO_COMPACT") or env.get("DISABLE_COMPACT"):
        return None
    files = settings_files(cwd, home)
    for data in files:
        if "autoCompactEnabled" in data:
            if data["autoCompactEnabled"] is False:
                return None
            break

    if "CLAUDE_CODE_AUTO_COMPACT_WINDOW" in env:
        return parse_window(env["CLAUDE_CODE_AUTO_COMPACT_WINDOW"]) or DEFAULT_COMPACT_WINDOW
    for data in files:
        per_model = data.get("modelSettings")
        values = [v.get("autoCompactWindow") for k, v in per_model.items()
                  if isinstance(v, dict) and model.startswith(k)] if isinstance(per_model, dict) else []
        values.append(data.get("autoCompactWindow"))
        for value in values:
            if value is not None:
                return parse_window(value) or DEFAULT_COMPACT_WINDOW
    return DEFAULT_COMPACT_WINDOW


def checkpoints(limit, window, idle=None):
    """문서를 쓸 기준점(토큰 수). 조용한 준비 지점 + 80% 부터의 알림 지점.

    준비 지점은 PREPARE_FROM 부터 PREPARE_STEP 간격, idle 임계(idle 이 None 이면 뺀다),
    압축 창 -10·-5%p 를 합친다. 알림 지점과 압축 창 위는 버린다.
    """
    notify = tuple(round(limit * c) for c in NOTIFY_POINTS)
    ceiling = min(notify[0], window) if window else notify[0]  # 둘 다 "미만"만 남긴다
    found = set(range(PREPARE_FROM, ceiling, PREPARE_STEP))
    if idle and idle < limit:
        found.add(idle)
    if window:
        edge = min(window, limit)
        found.update(round(edge - b * limit) for b in PREPARE_BEFORE)
    prepare = tuple(sorted(t for t in found if 0 < t < ceiling))
    return prepare + notify


def tail_lines(transcript):
    """transcript 끝에서 TAIL_BYTES 만 읽은 줄들(bytes). 못 읽으면 None."""
    try:
        with open(transcript, "rb") as f:
            f.seek(0, os.SEEK_END)
            start = max(0, f.tell() - TAIL_BYTES)
            f.seek(start)
            chunk = f.read()
    except OSError:
        return None
    lines = chunk.split(b"\n")
    return lines[1:] if start else lines  # 중간에서 잘린 첫 줄은 버린다


def context_size(transcript):
    """마지막 assistant usage 에서 (현재 컨텍스트 크기, 한계, 모델) 을 읽는다."""
    lines = tail_lines(transcript)
    if lines is None:
        return None
    for line in reversed(lines):
        try:
            message = json.loads(line).get("message") or {}
            usage = message.get("usage")
        except (ValueError, AttributeError):
            continue
        if not usage:
            continue
        used = (usage.get("input_tokens", 0)
                + usage.get("cache_creation_input_tokens", 0)
                + usage.get("cache_read_input_tokens", 0))
        model = message.get("model") or ""
        return used, limit_for(model, used), model
    return None


def read_stamp(path):
    """지난번 문서를 쓴 시점의 컨텍스트 크기."""
    try:
        with open(path) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0


def due(used, limit, stamp, points):
    """지금 문서를 (다시) 써야 하면 "prepare" 나 "notify", 아니면 None. points 는 토큰 수.

    넘긴 기준점 중 가장 높은 것을 지난번 갱신이 아직 못 넘었으면 쓴다.
    한 번에 여러 기준점을 뛰어넘어도 한 번만 쓴다.
    """
    passed = [c for c in points if used >= c]
    if not passed:
        return None
    if stamp > used:
        stamp = 0  # compact/clear 로 컨텍스트가 줄었다. 낡은 기준을 버린다
    if stamp >= passed[-1]:
        return None
    return "notify" if passed[-1] >= limit * NOTIFY_AT else "prepare"


def stop(data):
    cwd = data.get("cwd") or os.getcwd()
    session = data.get("session_id") or ""
    settle(cwd, session)  # 지시 뒤 한 번 더 돈 턴이 끝났다. 문서를 썼는지 기록한다
    if data.get("stop_hook_active"):
        return 0  # 이미 이 훅 때문에 한 번 더 돌고 있다
    size = context_size(data.get("transcript_path") or "")
    if not size:
        return 0
    used, limit, model = size
    doc, tok, _ = paths(cwd)
    points = checkpoints(limit, compact_window(model, cwd), idle_compact_tokens(cwd))
    kind = due(used, limit, read_stamp(tok), points)
    if not kind:
        return 0

    os.makedirs(os.path.dirname(tok), exist_ok=True)
    with open(tok, "w") as f:
        f.write(str(used))
    now = time.time()
    with open(doc[:-len(".md")] + ".pending", "w", encoding="utf-8") as f:
        json.dump({"ts": now, "kind": kind, "used": used, "session": session}, f)
    log_event(kind, session=session, cwd=cwd, used=used, limit=limit,
              before=doc_chars(doc))

    verb = "갱신" if os.path.exists(doc) else "작성"
    head = (f"컨텍스트가 {used * 100 // limit}% 찼다. handoff 스킬의 형식과 분량 상한대로"
            f" {doc} 를 지금 상태로 {verb}해라.")
    try:
        with open(doc, encoding="utf-8") as f:
            size = len(f.read())
    except OSError:
        size = 0
    if size > MAX_DOC_CHARS:
        head += f" 지금 문서가 {size}자다. {MAX_DOC_CHARS:,}자 이하로 줄여 다시 써라."
    if kind == "prepare":
        tail = (" 미리 준비해 두는 것이다. 사용자에게 핸드오프나 /clear 얘기를 꺼내지 말고,"
                " 이 문서 외에 추적되는 다른 파일은 고치지 마라. 파일만 쓴 뒤 덧붙이는 말 없이"
                " 턴을 끝내라.")
    else:
        tail = (" 다 쓰면 사용자에게 문서 경로와 /clear 를 한 줄로 안내하고 답을 마쳐라."
                " CLAUDE.md·메모리·작업서로 옮겨야 할 오래 남을 결정이나 학습이 있으면 그것도 한 줄로 말해라.")
    print(head + tail, file=sys.stderr)
    return 2


def first_heading(body):
    """문서의 첫 제목. 무엇을 이어받는지 사용자에게 보여주는 데 쓴다."""
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def session_start(data):
    source = data.get("source")
    intro = INTRO.get(source)
    if not intro:
        return 0  # startup, resume, fork 는 넘길 게 없다
    cwd = data.get("cwd") or os.getcwd()
    doc, tok, idle = paths(cwd)
    settle(cwd, data.get("session_id") or "")
    try:
        with open(doc, encoding="utf-8") as f:
            body = f.read()
    except OSError:
        return 0
    log_event("inject", session=data.get("session_id") or "", cwd=cwd, source=source,
              chars=len(body), truncated=len(body) > MAX_INJECT_CHARS)

    kept = doc
    if source == "clear":
        kept = doc + ".done"
        os.replace(doc, kept)  # 한 번만 건넨다
        for stale in (tok, idle):
            if os.path.exists(stale):
                os.remove(stale)

    if len(body) > MAX_INJECT_CHARS:
        cut = body[:MAX_INJECT_CHARS]
        body = cut[:cut.rfind("\n") + 1] or cut  # 줄 중간에서 끊지 않는다
        body += f"\n(주입 상한 {MAX_INJECT_CHARS}자를 넘어 잘랐다. 전문: {kept})\n"

    notice = NOTICE[source]
    title = first_heading(body)
    if title:
        notice += f"\n{title}"
    json.dump(
        {
            "systemMessage": f"{notice}\n원본: {kept}",
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": intro + "\n" + body,
            },
        },
        sys.stdout,
        ensure_ascii=False,
    )
    return 0


def last_timestamp(transcript, prompt=""):
    """transcript 마지막 항목의 timestamp(epoch 초)와 원문. 지금 막 제출한 prompt 와 같은 user
    항목이 끝에 이미 적혀 있으면 건너뛴다. 못 읽으면 None."""
    lines = tail_lines(transcript)
    if lines is None:
        return None
    for line in reversed(lines):
        try:
            entry = json.loads(line)
            raw = entry["timestamp"]
            when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        content = (entry.get("message") or {}).get("content")
        if prompt and entry.get("type") == "user" and content == prompt:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return when.timestamp(), raw
    return None


def compacted_since_usage(transcript):
    """마지막 assistant usage 뒤에 compact_boundary 가 있으면 True. usage 는 압축 전 크기라 믿을 수 없다."""
    for line in reversed(tail_lines(transcript) or []):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict):
            continue
        if entry.get("subtype") == "compact_boundary":
            return True
        if (entry.get("message") or {}).get("usage"):
            return False
    return False


def idle_return(data, now=None):
    """오래 쉬다 큰 컨텍스트로 돌아왔고 핸드오프 문서가 있으면 같은 공백에 한 번만 막는다."""
    if os.environ.get("HANDOFF_IDLE_BLOCK") == "0":
        return 0
    cwd = data.get("cwd") or os.getcwd()
    doc, _, state = paths(cwd)
    if not os.path.exists(doc):
        return 0
    transcript = data.get("transcript_path") or ""
    if compacted_since_usage(transcript):
        return 0  # 쉬는 사이 idle 압축이 이미 돌았다. 컨텍스트는 이미 작다
    size = context_size(transcript)
    if not size or size[0] < PREPARE_FROM:
        return 0
    last = last_timestamp(transcript, data.get("prompt") or "")
    if not last:
        return 0
    when, raw = last
    gap = (now if now is not None else time.time()) - when
    if gap < IDLE_BLOCK_SECONDS:
        return 0
    try:
        with open(state, encoding="utf-8") as f:
            if f.read().strip() == raw:
                return 0  # 이 공백에는 이미 한 번 막았다. 이번엔 그대로 이어간다
    except OSError:
        pass
    os.makedirs(os.path.dirname(state), exist_ok=True)
    with open(state, "w", encoding="utf-8") as f:
        f.write(raw)

    minutes = int(gap // 60)
    hours = f"{minutes // 60}시간 {minutes % 60}분" if minutes >= 60 else f"{minutes}분"
    reason = (f"{hours} 쉬다 돌아왔고 컨텍스트가 {size[0] // 1000}k 토큰이다. 1시간 캐시가 만료돼"
              f" 그대로 이어가면 이 큰 컨텍스트를 캐시 없이 다시 읽는다. /clear 를 하면"
              f" 핸드오프 문서({doc})로 작게 다시 시작한다. 그대로 이어가려면 같은 메시지를"
              f" 다시 보내라 (이번 한 번만 막는다).")
    log_event("idle_block", session=data.get("session_id") or "", cwd=cwd, used=size[0],
              gap_min=minutes)
    json.dump({"decision": "block", "reason": reason}, sys.stdout, ensure_ascii=False)
    return 0


def audit(days=30, path=None, out=None):
    """기록을 읽어 지시·실제 작성·주입·막기를 센다."""
    out = out or sys.stdout
    since = time.time() - days * 86400
    events = []
    try:
        with open(path or log_path(), encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if e.get("ts", 0) >= since:
                    events.append(e)
    except OSError:
        pass
    p = lambda *a: print(*a, file=out)
    p(f"handoff audit · 최근 {days}일 · 기록 {path or log_path()}")
    if not events:
        p("기록이 없다. 새 버전 훅이 아직 한 번도 돌지 않았거나 기록 경로가 다르다.")
        return 0
    by = lambda name: [e for e in events if e.get("event") == name]
    results = by("result")
    p("")
    p("지시와 실제 작성")
    for kind, label in (("prepare", "조용한 준비"), ("notify", "80% 알림")):
        n = len(by(kind))
        done = [r for r in results if r.get("kind") == kind]
        wrote = sum(1 for r in done if r.get("wrote"))
        rate = f"{wrote * 100 // len(done)}%" if done else "-"
        p(f"  {label:<8} 지시 {n:>4}회 · 판정 {len(done):>4}회 · 작성 {wrote:>4}회 ({rate})")
    sizes = sorted(r["chars"] for r in results if r.get("wrote") and r.get("chars"))
    if sizes:
        over = sum(1 for c in sizes if c > MAX_DOC_CHARS)
        p(f"  문서 크기 중앙값 {sizes[len(sizes) // 2]}자 · 최대 {sizes[-1]}자 · "
          f"{MAX_DOC_CHARS:,}자 초과 {over}회")
    buckets = {}
    for e in by("prepare") + by("notify"):
        k = (e.get("used") or 0) // PREPARE_STEP * PREPARE_STEP // 1000
        buckets[k] = buckets.get(k, 0) + 1
    if buckets:
        p("  지시 시점 분포 " + " · ".join(f"{k}k+ {v}" for k, v in sorted(buckets.items())))
    injects = by("inject")
    p("")
    p("새 세션에 건넨 것")
    for source in ("clear", "compact"):
        xs = [e for e in injects if e.get("source") == source]
        cut = sum(1 for e in xs if e.get("truncated"))
        p(f"  {source:<8} {len(xs):>4}회 · 잘림 {cut}회")
    blocks = by("idle_block")
    p("")
    p(f"오래 쉬다 돌아와 막은 것 {len(blocks)}회"
      + (f" · 공백 중앙값 {sorted(b.get('gap_min', 0) for b in blocks)[len(blocks) // 2]}분"
         if blocks else ""))
    misses = [r for r in results if not r.get("wrote")][-5:]
    if misses:
        p("")
        p("지시했는데 안 쓴 최근 사례")
        for r in misses:
            when = datetime.fromtimestamp(r["ts"]).strftime("%m-%d %H:%M")
            p(f"  {when} {r.get('kind')} {(r.get('used') or 0) // 1000}k {r.get('cwd', '')}")
    return 0


def selftest():
    import tempfile

    for key in ("HANDOFF_CONTEXT_LIMIT", "CLAUDE_CODE_AUTO_COMPACT_WINDOW",
                "DISABLE_AUTO_COMPACT", "DISABLE_COMPACT",
                "CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS", "HANDOFF_IDLE_BLOCK"):
        os.environ.pop(key, None)
    log_dir = tempfile.mkdtemp()
    os.environ["HANDOFF_LOG"] = os.path.join(log_dir, "events.jsonl")  # 실제 기록을 더럽히지 않는다
    assert limit_for("claude-opus-5", 120_000) == WIDE_LIMIT
    assert limit_for("claude-sonnet-5", 120_000) == WIDE_LIMIT
    assert limit_for("claude-opus-4-6", 120_000) == WIDE_LIMIT
    assert limit_for("", 120_000) == WIDE_LIMIT                    # 이름을 모르면 넓게
    assert limit_for("claude-haiku-4-5-20251001", 120_000) == NARROW_LIMIT
    assert limit_for("claude-sonnet-4-5", 120_000) == NARROW_LIMIT
    assert limit_for("claude-haiku-4-5", 300_000) == WIDE_LIMIT    # 실측이 이름을 이긴다
    os.environ["HANDOFF_CONTEXT_LIMIT"] = "500000"
    assert limit_for("claude-haiku-4-5", 120_000) == 500_000       # env 가 가장 세다
    os.environ.pop("HANDOFF_CONTEXT_LIMIT")

    wide = ('{"message":{"model":"claude-opus-5","usage":{"input_tokens":10,'
            '"cache_creation_input_tokens":40,"cache_read_input_tokens":850000}}}')
    narrow = ('{"message":{"model":"claude-haiku-4-5-20251001",'
              '"usage":{"input_tokens":5,"cache_read_input_tokens":100}}}')

    with tempfile.TemporaryDirectory() as d:
        wide_path = os.path.join(d, "wide.jsonl")
        with open(wide_path, "w") as f:
            f.write('{"type":"user"}\n' + wide + "\n")
        assert context_size(wide_path) == (850050, WIDE_LIMIT, "claude-opus-5"), context_size(wide_path)

        narrow_path = os.path.join(d, "narrow.jsonl")
        with open(narrow_path, "w") as f:
            f.write(narrow + "\n")
        assert context_size(narrow_path) == (105, NARROW_LIMIT, "claude-haiku-4-5-20251001")

        assert context_size(os.path.join(d, "missing.jsonl")) is None

    assert first_heading("# 핸드오프: 훅 만들기\n\n## 다음\n") == "핸드오프: 훅 만들기"
    assert first_heading("제목 없는 본문\n") == ""

    assert parse_window(400000) == 400_000
    assert parse_window("400k") == 400_000
    assert parse_window("auto") is None and parse_window("abc") is None

    limit = 1_000_000
    k = 1000
    notify = tuple(round(limit * c) for c in NOTIFY_POINTS)
    assert notify == (800*k, 850*k, 900*k, 950*k)
    p400 = checkpoints(limit, 400*k, 200*k)
    assert p400 == (100*k, 150*k, 200*k, 250*k, 300*k, 350*k) + notify, p400   # 창 400k 아래만
    assert checkpoints(limit, 400*k, None)[:6] == p400[:6]                     # 격자는 idle 과 무관
    assert 230*k in checkpoints(limit, 400*k, 230*k)                           # idle 임계가 격자 밖이면 추가
    assert 230*k not in checkpoints(limit, 400*k, None)                        # idleCompaction false
    assert 450*k not in checkpoints(limit, 400*k, 450*k)                       # 창 위는 버린다
    p600 = checkpoints(limit, 600*k, 200*k)
    assert 500*k in p600 and 550*k in p600 and 570*k not in p600, p600         # 창-10%p=500k, -5%p=550k
    assert checkpoints(limit, None, 200*k)[:3] == (100*k, 150*k, 200*k)        # 자동 압축 꺼짐: 격자는 유지
    assert checkpoints(limit, None, None)[-5] == 750*k and checkpoints(limit, None, None)[0] == 100*k
    assert checkpoints(limit, limit, 200*k)[-5] == 750*k                       # 알림 앞까지만
    p200 = checkpoints(200*k, 400*k, 200*k)
    assert p200 == (100*k, 150*k) + tuple(round(200*k * c) for c in NOTIFY_POINTS), p200  # 200k 모델
    assert checkpoints(200*k, 160*k, 200*k)[:3] == (100*k, 140*k, 150*k)       # 창 160k: -10%p, -5%p 가 140·150k
    assert checkpoints(200*k, 160*k, 200*k)[3] == 160*k                        # 알림 80% 지점 (창과 같다)

    assert due(99_000, limit, 0, p400) is None                    # 아무것도 안 한다
    assert due(100_000, limit, 0, p400) == "prepare"              # 100k: 조용히 준비
    assert due(140_000, limit, 100_000, p400) is None             # 준비 직후
    assert due(150_000, limit, 100_000, p400) == "prepare"        # 150k: 한 번 더 갱신
    assert due(600_000, limit, 350_000, p400) is None             # 창 위·80% 아래는 조용하다
    assert due(500_000, limit, 0, p400) == "prepare"              # 여러 기준점을 건너뛰어도 한 번
    assert due(800_000, limit, 350_000, p400) == "notify"         # 80%: 알린다
    assert due(850_000, limit, 0, p400) == "notify"               # 처음 넘은 게 85% 여도 알린다
    assert due(860_000, limit, 850_000, p400) is None             # 갱신 직후. 1% 만 늘었다
    assert due(900_000, limit, 850_000, p400) == "notify"         # 5% 더 찼다
    assert due(820_000, limit, 950_000, p400) == "notify"         # compact 으로 줄었다. 기준을 버린다
    assert due(110_000, limit, 380_000, p400) == "prepare"        # 압축 뒤 다시 100k 를 넘었다
    assert due(99_000, 200_000, 0, p200) is None                  # 200k 모델
    assert due(120_000, 200_000, 0, p200) == "prepare"
    assert due(160_000, 200_000, 150_000, p200) == "notify"       # 200k 모델의 80%

    # 시각 읽기와 오래 쉼 판정
    import io
    import tempfile as _tf
    now = time.time()
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    def entry(kind, t, **extra):
        return json.dumps({"type": kind, "timestamp": iso(t), **extra})
    usage = {"model": "claude-opus-5", "usage": {"input_tokens": 1, "cache_read_input_tokens": 149_999}}
    with _tf.TemporaryDirectory() as d:
        tp = os.path.join(d, "t.jsonl")
        with open(tp, "w") as f:
            f.write(entry("assistant", now - 7200, message=usage) + "\n"
                    + '{"type":"summary"}\n')                       # timestamp 없는 줄은 건너뛴다
        got = last_timestamp(tp)
        assert got and abs(got[0] - (now - 7200)) < 1, got
        with open(tp, "a") as f:
            f.write(entry("user", now - 1, message={"role": "user", "content": "또 왔다"}) + "\n")
        assert abs(last_timestamp(tp)[0] - (now - 1)) < 1
        assert abs(last_timestamp(tp, "또 왔다")[0] - (now - 7200)) < 1  # 방금 제출한 항목은 건너뛴다
        assert last_timestamp(os.path.join(d, "none.jsonl")) is None

        os.makedirs(os.path.join(d, ".claude"))
        doc, _, state = paths(d)
        with open(tp, "w") as f:
            f.write(entry("assistant", now - 7200, message=usage) + "\n")
        payload = {"cwd": d, "transcript_path": tp, "prompt": "계속"}

        def run(**kw):
            real, sys.stdout = sys.stdout, io.StringIO()
            try:
                idle_return(payload, **kw)
                return sys.stdout.getvalue()
            finally:
                sys.stdout = real
        assert run(now=now) == ""                                   # 문서가 없다
        with open(doc, "w", encoding="utf-8") as f:
            f.write("# 핸드오프\n")
        out = json.loads(run(now=now))
        assert out["decision"] == "block" and "같은 메시지를 다시 보내라" in out["reason"], out
        assert run(now=now) == ""                                   # 같은 공백의 두 번째 제출은 통과
        with open(tp, "w") as f:
            f.write(entry("assistant", now - 7100, message=usage) + "\n")
        assert json.loads(run(now=now))["decision"] == "block"       # 새 공백이면 다시 막는다
        with open(tp, "w") as f:
            f.write(entry("assistant", now - 1800, message=usage) + "\n")
        assert run(now=now) == ""                                   # 30분 공백
        with open(tp, "w") as f:
            f.write(entry("assistant", now - 9000, message=dict(usage, usage={"input_tokens": 80_000})) + "\n")
        assert run(now=now) == ""                                   # 80k 는 PREPARE_FROM 미만
        with open(tp, "w") as f:
            f.write(entry("assistant", now - 9100, message=usage) + "\n")
        os.environ["HANDOFF_IDLE_BLOCK"] = "0"
        assert run(now=now) == ""                                   # env 로 끈다
        os.environ.pop("HANDOFF_IDLE_BLOCK")

    # 설정 읽기: idleCompaction
    with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as cwd:
        os.makedirs(os.path.join(home, ".claude"))
        os.makedirs(os.path.join(cwd, ".claude"))
        assert idle_compact_tokens(cwd, home) == 200_000
        os.environ["CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS"] = "230000"
        assert idle_compact_tokens(cwd, home) == 230_000
        os.environ.pop("CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS")
        with open(os.path.join(home, ".claude", "settings.json"), "w") as f:
            json.dump({"idleCompaction": False}, f)
        assert idle_compact_tokens(cwd, home) is None                 # user 설정으로 꺼짐
        with open(os.path.join(cwd, ".claude", "settings.local.json"), "w") as f:
            json.dump({"idleCompaction": True}, f)
        assert idle_compact_tokens(cwd, home) == 200_000              # local 이 user 를 이긴다

    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, ".claude"))
        doc, _, _ = paths(d)
        with open(doc, "w", encoding="utf-8") as f:
            f.write("# 핸드오프: 길다\n" + "줄\n" * 3000)
        real, sys.stdout = sys.stdout, io.StringIO()
        try:
            session_start({"source": "compact", "cwd": d})
            out = json.loads(sys.stdout.getvalue())
        finally:
            sys.stdout = real
        injected = out["hookSpecificOutput"]["additionalContext"]
        assert len(injected) < MAX_INJECT_CHARS + 300, len(injected)
        assert "주입 상한" in injected and doc in injected
        assert os.path.exists(doc)                          # compact 는 원본을 남긴다
        assert doc.endswith("handoff.local.md")
        legacy = os.path.join(d, ".claude", "handoff.md")           # 동료의 session-handover 문서
        with open(legacy, "w", encoding="utf-8") as f:
            f.write("동료 문서\n")
        real, sys.stdout = sys.stdout, io.StringIO()
        try:
            session_start({"source": "clear", "cwd": d})
        finally:
            sys.stdout = real
        assert os.path.exists(doc + ".done") and not os.path.exists(doc)
        with open(legacy, encoding="utf-8") as f:
            assert f.read() == "동료 문서\n"                         # 건드리지 않는다

    with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as cwd:
        user = os.path.join(home, ".claude", "settings.json")
        proj = os.path.join(cwd, ".claude", "settings.json")
        os.makedirs(os.path.dirname(user))
        os.makedirs(os.path.dirname(proj))
        assert compact_window("claude-opus-5", cwd, home) == DEFAULT_COMPACT_WINDOW
        with open(user, "w") as f:
            json.dump({"autoCompactWindow": "auto",
                       "modelSettings": {"claude-opus-5": {"autoCompactWindow": 600000}}}, f)
        assert compact_window("claude-opus-5-20261201", cwd, home) == 600_000  # 모델별 값이 이긴다
        assert compact_window("claude-sonnet-5", cwd, home) == DEFAULT_COMPACT_WINDOW  # auto
        with open(proj, "w") as f:
            json.dump({"autoCompactWindow": 500000}, f)
        assert compact_window("claude-opus-5", cwd, home) == 500_000      # project 가 user 를 이긴다
        os.environ["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] = "300k"
        assert compact_window("claude-opus-5", cwd, home) == 300_000      # env 가 가장 세다
        os.environ["DISABLE_AUTO_COMPACT"] = "1"
        assert compact_window("claude-opus-5", cwd, home) is None
        os.environ.pop("DISABLE_AUTO_COMPACT")
        os.environ.pop("CLAUDE_CODE_AUTO_COMPACT_WINDOW")
        with open(proj, "w") as f:
            json.dump({"autoCompactEnabled": False}, f)
        assert compact_window("claude-opus-5", cwd, home) is None
    # 기록과 판정: 지시 → (문서 씀) → 다음 Stop 에서 result 기록 → audit 이 센다
    import io
    log = os.environ["HANDOFF_LOG"]
    open(log, "w").close()
    with tempfile.TemporaryDirectory() as cwd:
        tp = os.path.join(cwd, "t.jsonl")
        def at(used):
            with open(tp, "w") as f:
                f.write(json.dumps({"type": "assistant", "message": {"model": "claude-opus-5",
                        "usage": {"input_tokens": used}}}) + "\n")
        doc, _, _ = paths(cwd)
        pending = doc[:-len(".md")] + ".pending"
        saved, sys.stderr = sys.stderr, io.StringIO()
        try:
            at(120_000)
            assert stop({"cwd": cwd, "transcript_path": tp, "session_id": "s1"}) == 2
            assert os.path.exists(pending)
            with open(doc, "w", encoding="utf-8") as f:
                f.write("# 핸드오프: x\n" + "가" * 3200)
            assert stop({"cwd": cwd, "transcript_path": tp, "session_id": "s1",
                         "stop_hook_active": True}) == 0
            assert not os.path.exists(pending)                         # 판정하고 지운다
            os.utime(doc, (0, 0))                                      # 이번엔 안 쓴 것처럼
            at(160_000)
            assert stop({"cwd": cwd, "transcript_path": tp, "session_id": "s1"}) == 2
            at(160_000)
            stop({"cwd": cwd, "transcript_path": tp, "session_id": "s1", "stop_hook_active": True})
        finally:
            sys.stderr = saved
    kinds = [json.loads(l)["event"] for l in open(log)]
    assert kinds == ["prepare", "result", "prepare", "result"], kinds
    results = [json.loads(l) for l in open(log) if '"result"' in l]
    assert [r["wrote"] for r in results] == [True, False]
    buf = io.StringIO()
    audit(30, log, buf)
    report = buf.getvalue()
    assert "지시    2회" in report and "작성    1회 (50%)" in report, report
    assert "3,000자 초과 1회" in report and "안 쓴 최근 사례" in report, report
    buf = io.StringIO()
    audit(30, os.path.join(log_dir, "none.jsonl"), buf)
    assert "기록이 없다" in buf.getvalue()

    print("ok")
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "selftest":
        sys.exit(selftest())
    if mode == "audit":
        sys.exit(audit(int(sys.argv[2]) if len(sys.argv) > 2 else 30))
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    if mode == "stop":
        sys.exit(stop(payload))
    if mode == "session-start":
        sys.exit(session_start(payload))
    if mode == "idle-return":
        sys.exit(idle_return(payload))
    sys.exit(0)
