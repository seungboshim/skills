---
name: session-move
description: repo 폴더를 옮기거나 이름을 바꿨을 때, 또는 같은 repo 를 새 폴더 구조로 다시 clone 했을 때 옛 경로에 쌓인 Claude·Codex·opencode 대화를 새 경로에서 이어 쓰게 옮긴다. "폴더 옮겼어", "디렉토리 이름 바꿨어", "새 폴더로 clone 했어", "예전 세션 가져와", "resume 목록에 옛 대화가 안 보여" 등.
---

# 세션 옮기기

세 도구 모두 대화를 폴더 경로로 묶는다. 폴더가 바뀌면 `claude --continue`, `codex resume`, `opencode --continue` 가 옛 대화를 못 찾는다(2026-10-12 sandbox 실측). 실제로 고치는 일은 `session-move.py` 가 하고, 이 스킬은 옛 경로와 새 경로의 짝을 정한다.

```
S="<이 스킬의 base directory>/session-move.py"
$S scan <새 루트>... [--all]            # 짝 후보만 보여 준다. 임시·숨김 폴더(워크트리 등)는 --all 일 때만
$S move <옛 경로> <새 경로> --dry-run    # 무엇이 바뀌는지
$S move <옛 경로> <새 경로>              # 실제로 옮긴다
```

## 순서

1. **새 루트를 정한다.** 사용자 말에서 새 폴더를 찾는다("iconx 폴더 만들었어" → `~/Projects/iconx`). 이름만 바꿨다면 그 repo 의 새 경로가 루트다.
2. **`scan` 으로 짝을 찾는다.** 같은 repo 인지는 아래 순서로 맞춘다.
   - origin URL: 옛 폴더가 남아 있으면 그 git 에서 읽고, 없으면 Codex 기록에 남은 URL 을 쓴다.
   - 첫 커밋 해시: opencode 기록에서 읽는다.
   - 옛 폴더가 없는 경우에 한해 폴더 이름.
   - 폴더 이름까지 바뀌어 짝이 안 나오면 부모 repo 의 이름 대조표(rescoop `CLAUDE.md` 「repo 이름 대조」, 예: `inboxx-app` ↔ `rescoop-app`)를 보고 사용자에게 확인한다.
3. **짝을 사용자에게 보여 주고 고르게 한다.**
   - `[옛 폴더 남아 있음]` 이면 사용자가 그 폴더를 계속 쓰는지 묻는다.
   - Claude 는 복사라 양쪽에서 다 보인다. Codex·opencode 는 이동이라 옛 폴더에서는 안 보이게 된다.
4. **`--dry-run` 결과를 보여 준 뒤 실제로 돌린다.**
   - Codex·opencode 가 떠 있으면 스크립트가 멈추고 프로세스를 보여 준다.
   - ChatGPT 앱(Codex)은 `~/.codex` 를 쓰고, Orca 터미널의 codex 는 Orca 계정 home 을 쓴다. 고칠 DB 를 쓰는 앱이 떠 있으면 끄게 하고, 무관하면 사용자 동의를 받아 `--force` 로 돌린다.
5. **확인한다.** 같은 `move --dry-run` 을 다시 돌려 `claude 파일 0개 복사 · codex 대화 0개 · opencode 대화 0개` 가 나오면 끝이다. 실제 이어받기 확인은 사용자가 새 폴더에서 `claude --continue` 등을 열어 본다.

## 하는 일과 안 하는 일

- **Claude:** `~/.claude/projects/<경로 인코딩>/` 를 새 경로 폴더로 복사한다. 대화, 하위 폴더, `memory/` 가 대상이다. 같은 이름의 메모리 파일이 새 쪽에 있으면 두고 알린다. jsonl 안의 `cwd` 는 안 고쳐도 이어받기가 된다(실측).
- **Codex:** `~/.codex`, `$CODEX_HOME`, Orca 계정 home 마다 다음을 새 경로로 바꾼다.
  - `state_*.sqlite` 의 `threads.cwd` 와 `project_roots.path`
  - rollout jsonl 안의 경로
  - `config.toml` 의 신뢰 항목
- **opencode:** `opencode.db` 의 `session.directory`, `project.worktree`, `project_directory.directory` 를 바꾼다.
- 하위 경로(`.claude/worktrees/*` 등)도 같이 옮긴다.
- 상위 폴더와 그 안의 자식 폴더 이름을 같이 바꿨으면 **자식을 먼저**, 상위를 나중에 옮긴다(예: `unboxx/inboxx-app → rescoop/rescoop-app` 다음 `unboxx → rescoop`). 이미 다른 새 폴더로 옮긴 Claude 대화는 다시 복사하지 않는다.
- 고치기 전 원본은 `~/.local/state/session-move/<시각>/` 에 백업한다. 되돌릴 때는 거기서 복사해 온다.
- **안 하는 것:**
  - `~/.claude.json` 의 프로젝트별 설정. 새 폴더에서 신뢰 창이 한 번 더 뜬다.
  - Orca 자체의 창·세션 목록.
  - 인코딩한 경로가 200자를 넘는 Claude 폴더. 알리고 건너뛴다.
- **아직 안 잰 것:** ChatGPT 앱이 떠 있는 채로 `~/.codex` DB 를 고쳤을 때 앱 목록에 바로 반영되는지. 앱을 재시작해 확인한다.

스크립트를 고쳤으면 `test-session-move.sh` 를 돌린다. 가짜 HOME 에서 세 도구 저장소를 흉내 내 확인하며, LLM 호출은 없다.
