#!/usr/bin/env bash
# session-move.py 회귀 테스트. 가짜 HOME 에 세 도구의 저장소를 흉내 내 만들고 move 결과를 확인한다 (LLM 호출 없음)
set -euo pipefail
S="$(cd "$(dirname "$0")" && pwd)/session-move.py"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export HOME="$T" CODEX_HOME="" CLAUDE_CONFIG_DIR="" XDG_DATA_HOME=""
O="$T/old/app"; N="$T/new/app2"
fail(){ echo "FAIL: $*"; exit 1; }

# Claude: 옛 경로 폴더에 대화 하나와 메모리 하나, 하위 경로(worktree)에 대화 하나
enc(){ python3 -c 'import re,sys;print(re.sub(r"[^A-Za-z0-9]","-",sys.argv[1]))' "$1"; }
mkdir -p "$HOME/.claude/projects/$(enc "$O")/memory" "$HOME/.claude/projects/$(enc "$O/.claude/worktrees/w1")"
echo "{\"cwd\":\"$O\",\"x\":1}" > "$HOME/.claude/projects/$(enc "$O")/s1.jsonl"
echo note > "$HOME/.claude/projects/$(enc "$O")/memory/a.md"
echo "{\"cwd\":\"$O/.claude/worktrees/w1\"}" > "$HOME/.claude/projects/$(enc "$O/.claude/worktrees/w1")/s2.jsonl"

# Codex: threads·project_roots·rollout·신뢰 항목. 이름이 비슷한 다른 경로(app-old)는 건드리면 안 된다
mkdir -p "$HOME/.codex/sessions"; R="$HOME/.codex/sessions/r1.jsonl"
printf '{"type":"session_meta","payload":{"cwd":"%s"}}\n{"type":"turn_context","payload":{"cwd":"%s","other":"%s-old"}}\n' "$O" "$O" "$O" > "$R"
sqlite3 "$HOME/.codex/state_5.sqlite" "create table threads(id text, cwd text, rollout_path text, git_origin_url text);
  create table project_roots(project_id text, position int, path text);
  insert into threads values('t1','$O','$R',''),('t2','$O-old','',''),('t3','$O/sub','','');
  insert into project_roots values('p',0,'$O');"
printf '[projects."%s"]\ntrust_level = "trusted"\n' "$O" > "$HOME/.codex/config.toml"

# opencode
mkdir -p "$HOME/.local/share/opencode"
sqlite3 "$HOME/.local/share/opencode/opencode.db" "create table session(id text, project_id text, directory text);
  create table project(id text, worktree text); create table project_directory(project_id text, directory text);
  insert into session values('s1','p','$O'),('s2','p','$O-old'); insert into project values('p','$O');"

python3 "$S" move "$O" "$N" --force >/dev/null

[ -f "$HOME/.claude/projects/$(enc "$N")/s1.jsonl" ] || fail "claude 대화 복사"
[ -f "$HOME/.claude/projects/$(enc "$N")/memory/a.md" ] || fail "claude 메모리 복사"
[ -f "$HOME/.claude/projects/$(enc "$N/.claude/worktrees/w1")/s2.jsonl" ] || fail "claude 하위 경로"
[ -f "$HOME/.claude/projects/$(enc "$O")/s1.jsonl" ] || fail "claude 옛 폴더는 남아야 한다"
q(){ sqlite3 "$1" "$2"; }
[ "$(q "$HOME/.codex/state_5.sqlite" "select cwd from threads where id='t1'")" = "$N" ] || fail "codex threads.cwd"
[ "$(q "$HOME/.codex/state_5.sqlite" "select cwd from threads where id='t2'")" = "$O-old" ] || fail "codex 비슷한 이름 경로를 건드렸다"
[ "$(q "$HOME/.codex/state_5.sqlite" "select cwd from threads where id='t3'")" = "$N/sub" ] || fail "codex 하위 경로"
[ "$(q "$HOME/.codex/state_5.sqlite" "select path from project_roots")" = "$N" ] || fail "codex project_roots"
[ "$(grep -c "\"$N\"" "$R")" = 2 ] && grep -q "\"$O-old\"" "$R" || fail "codex rollout 경로"
grep -q "\[projects.\"$N\"\]" "$HOME/.codex/config.toml" || fail "codex 신뢰 항목"
[ "$(q "$HOME/.local/share/opencode/opencode.db" "select directory from session where id='s1'")" = "$N" ] || fail "opencode session"
[ "$(q "$HOME/.local/share/opencode/opencode.db" "select directory from session where id='s2'")" = "$O-old" ] || fail "opencode 비슷한 이름"
[ "$(q "$HOME/.local/share/opencode/opencode.db" "select worktree from project")" = "$N" ] || fail "opencode project"
ls "$HOME/.local/state/session-move/"*/ >/dev/null || fail "백업"

# 두 번 돌려도 같다. 같은 초에 다시 돌아도 백업은 처음 상태(옛 경로)를 지킨다
python3 "$S" move "$O" "$N" --force >/dev/null
B=$(ls -d "$HOME/.local/state/session-move/"*/ | head -1)
[ "$(q "$B$HOME/.codex/state_5.sqlite" "select cwd from threads where id='t1'")" = "$O" ] || fail "백업이 처음 상태가 아니다"
[ "$(grep -c "\[projects.\"$N\"\]" "$HOME/.codex/config.toml")" = 1 ] || fail "신뢰 항목 중복"
# 옮겨 온 대화(cwd 가 옛 경로)가 이름순 첫 파일이어도 폴더는 자기 경로로 잡혀 한 번 더 옮겨진다
N2="$T/newer/app3"
cp "$HOME/.claude/projects/$(enc "$N")/s1.jsonl" "$HOME/.claude/projects/$(enc "$N")/a0.jsonl"
echo "{\"cwd\":\"$N\"}" > "$HOME/.claude/projects/$(enc "$N")/z9.jsonl"
python3 "$S" move "$N" "$N2" --force >/dev/null
[ -f "$HOME/.claude/projects/$(enc "$N2")/z9.jsonl" ] || fail "옮겨 온 대화가 섞인 폴더를 다시 못 옮겼다"
# 부모·자식을 같이 바꾼 경우: 자식(sub)을 먼저 옮기고 부모를 옮겨도 자식 대화가 부모 쪽 옛 이름 자리로 또 복사되지 않는다
P="$T/par"; mkdir -p "$HOME/.claude/projects/$(enc "$P/kid")"
echo "{\"cwd\":\"$P/kid\"}" > "$HOME/.claude/projects/$(enc "$P/kid")/k1.jsonl"
python3 "$S" move "$P/kid" "$T/par2/kid2" --force >/dev/null
python3 "$S" move "$P" "$T/par2" --force >/dev/null
[ -f "$HOME/.claude/projects/$(enc "$T/par2/kid2")/k1.jsonl" ] || fail "자식 대화 옮기기"
[ ! -e "$HOME/.claude/projects/$(enc "$T/par2/kid")" ] || fail "자식 대화가 옛 이름 자리로 또 복사됐다"

# 같은 대화가 새 경로 밖의 다른 폴더에도 복사돼 있을 뿐이면(예: 한 번 옮겼다가 또 옮김) 건너뛰지 않는다
Q="$T/q"; mkdir -p "$HOME/.claude/projects/$(enc "$Q")" "$HOME/.claude/projects/$(enc "$T/elsewhere")"
echo "{\"cwd\":\"$Q\"}" > "$HOME/.claude/projects/$(enc "$Q")/q1.jsonl"
cp "$HOME/.claude/projects/$(enc "$Q")/q1.jsonl" "$HOME/.claude/projects/$(enc "$T/elsewhere")/"
python3 "$S" move "$Q" "$T/q2" --force >/dev/null
[ -f "$HOME/.claude/projects/$(enc "$T/q2")/q1.jsonl" ] || fail "다른 곳에 사본이 있다고 건너뛰었다"
echo "ok"
