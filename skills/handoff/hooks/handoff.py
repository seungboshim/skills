#!/usr/bin/env python3
"""컨텍스트가 차면 핸드오프 문서를 쓰게 하고, clear/compact 뒤 새 세션에 건넨다.

  handoff.py stop           Stop hook. 기준점을 넘으면 exit 2 로 문서 작성을 지시한다.
                            30·35% 는 조용히 준비만, 80% 부터 사용자에게 /clear 를 권한다
  handoff.py session-start  SessionStart hook. source 가 clear/compact 이면 문서를 주입한다
  handoff.py selftest       판정 로직 자체 점검
"""

import json
import os
import sys

# 400k 자동 압축 앞에서 문서가 준비돼 있게 30·35% 에 미리 쓴다. 사용자에게는 알리지 않는다
PREPARE_AT = (0.30, 0.35)
NOTIFY_AT = 0.80      # 여기부터는 문서를 쓰고 사용자에게 /clear 를 권한다
REWRITE_STEP = 0.05   # NOTIFY_AT 뒤로 이만큼 찰 때마다 다시 쓴다 (85·90·95%)
TAIL_BYTES = 1 << 20  # transcript 끝에서 이만큼만 읽는다. 마지막 usage 만 필요하다
# 주입 상한. 문서 형식 상한(3,000자)에 여유를 둔 값. 넘으면 잘라 넣고 원본 경로를 남긴다
MAX_INJECT_CHARS = 4000

CHECKPOINTS = PREPARE_AT + tuple(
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
    base = os.path.join(cwd, ".claude")
    return os.path.join(base, "handoff.md"), os.path.join(base, "handoff.tok")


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


def context_size(transcript):
    """마지막 assistant usage 에서 (현재 컨텍스트 크기, 한계) 를 읽는다."""
    try:
        with open(transcript, "rb") as f:
            f.seek(0, os.SEEK_END)
            start = max(0, f.tell() - TAIL_BYTES)
            f.seek(start)
            chunk = f.read()
    except OSError:
        return None

    lines = chunk.split(b"\n")
    if start:
        lines = lines[1:]  # 중간에서 잘린 첫 줄은 버린다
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
        return used, limit_for(message.get("model") or "", used)
    return None


def read_stamp(path):
    """지난번 문서를 쓴 시점의 컨텍스트 크기."""
    try:
        with open(path) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return 0


def due(used, limit, stamp):
    """지금 문서를 (다시) 써야 하면 "prepare" 나 "notify", 아니면 None.

    넘긴 기준점 중 가장 높은 것을 지난번 갱신이 아직 못 넘었으면 쓴다.
    한 번에 여러 기준점을 뛰어넘어도 한 번만 쓴다.
    """
    passed = [c for c in CHECKPOINTS if used >= limit * c]
    if not passed:
        return None
    if stamp > used:
        stamp = 0  # compact/clear 로 컨텍스트가 줄었다. 낡은 기준을 버린다
    if stamp >= limit * passed[-1]:
        return None
    return "notify" if passed[-1] >= NOTIFY_AT else "prepare"


def stop(data):
    if data.get("stop_hook_active"):
        return 0  # 이미 이 훅 때문에 한 번 더 돌고 있다
    size = context_size(data.get("transcript_path") or "")
    if not size:
        return 0
    used, limit = size
    doc, tok = paths(data.get("cwd") or os.getcwd())
    kind = due(used, limit, read_stamp(tok))
    if not kind:
        return 0

    os.makedirs(os.path.dirname(tok), exist_ok=True)
    with open(tok, "w") as f:
        f.write(str(used))

    verb = "갱신" if os.path.exists(doc) else "작성"
    head = (f"컨텍스트가 {used * 100 // limit}% 찼다. handoff 스킬의 형식과 분량 상한대로"
            f" {doc} 를 지금 상태로 {verb}해라.")
    if kind == "prepare":
        tail = (" 미리 준비해 두는 것이다. 사용자에게 핸드오프나 /clear 얘기를 꺼내지 말고,"
                " 파일만 쓴 뒤 덧붙이는 말 없이 턴을 끝내라.")
    else:
        tail = " 다 쓰면 사용자에게 문서 경로와 /clear 를 한 줄로 안내하고 답을 마쳐라."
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
    doc, tok = paths(data.get("cwd") or os.getcwd())
    try:
        with open(doc, encoding="utf-8") as f:
            body = f.read()
    except OSError:
        return 0

    kept = doc
    if source == "clear":
        kept = doc + ".done"
        os.replace(doc, kept)  # 한 번만 건넨다
        if os.path.exists(tok):
            os.remove(tok)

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


def selftest():
    import tempfile

    os.environ.pop("HANDOFF_CONTEXT_LIMIT", None)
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
        assert context_size(wide_path) == (850050, WIDE_LIMIT), context_size(wide_path)

        narrow_path = os.path.join(d, "narrow.jsonl")
        with open(narrow_path, "w") as f:
            f.write(narrow + "\n")
        assert context_size(narrow_path) == (105, NARROW_LIMIT), context_size(narrow_path)

        assert context_size(os.path.join(d, "missing.jsonl")) is None

    assert first_heading("# 핸드오프: 훅 만들기\n\n## 다음\n") == "핸드오프: 훅 만들기"
    assert first_heading("제목 없는 본문\n") == ""

    assert CHECKPOINTS == (0.30, 0.35, 0.80, 0.85, 0.90, 0.95), CHECKPOINTS
    limit = 1_000_000
    assert due(290_000, limit, 0) is None                   # 29%: 아무것도 안 한다
    assert due(300_000, limit, 0) == "prepare"              # 30%: 조용히 준비
    assert due(340_000, limit, 300_000) is None             # 준비 직후
    assert due(350_000, limit, 300_000) == "prepare"        # 35%: 한 번 더 갱신
    assert due(600_000, limit, 350_000) is None             # 35~80% 사이는 조용하다
    assert due(500_000, limit, 0) == "prepare"              # 여러 기준점을 건너뛰어도 한 번
    assert due(800_000, limit, 350_000) == "notify"         # 80%: 알린다
    assert due(850_000, limit, 0) == "notify"               # 처음 넘은 게 85% 여도 알린다
    assert due(860_000, limit, 850_000) is None             # 갱신 직후. 1% 만 늘었다
    assert due(900_000, limit, 850_000) == "notify"         # 5% 더 찼다
    assert due(820_000, limit, 950_000) == "notify"         # compact 으로 줄었다. 기준을 버린다
    assert due(310_000, limit, 380_000) == "prepare"        # 압축 뒤 다시 30% 를 넘었다
    assert due(60_000, 200_000, 0) == "prepare"             # 200k 모델도 비율로 본다

    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, ".claude"))
        doc, _ = paths(d)
        with open(doc, "w", encoding="utf-8") as f:
            f.write("# 핸드오프: 길다\n" + "줄\n" * 3000)
        import io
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
    print("ok")
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "selftest":
        sys.exit(selftest())
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    if mode == "stop":
        sys.exit(stop(payload))
    if mode == "session-start":
        sys.exit(session_start(payload))
    sys.exit(0)
