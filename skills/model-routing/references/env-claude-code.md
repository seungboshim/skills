# 환경: Claude Code (+ OpenAI Codex 플러그인)

알아보는 법: 도구에 `Agent`(서브에이전트)가 있고 omp의 `task` 도구는 없다. `CLAUDECODE=1`은 Claude Code가 띄운 모든 하위 프로세스에 붙으므로 이것만으로는 판단하지 않는다. Orca 터미널 안이면 `env-orca.md`도 함께 본다. 근거: `evidence-2026-11/env-claude-code.md` (v2.1.319), 변경분 `evidence-2026-11-19/env-changes.md` §2 (v2.1.328).

## Claude 쪽 등급 배정: 서브에이전트 파일

`~/.claude/agents/<name>.md` (개인) 또는 `.claude/agents/<name>.md` (프로젝트):

```markdown
---
name: impl-deep
description: Judgment-heavy implementation — open design, unknown root cause, cross-module contracts, algorithms, security/data integrity. Use proactively for such work.
model: opus          # alias(opus/sonnet/haiku/fable) 또는 풀 id(claude-opus-5-5). fable = Fable 5.2 (2.1.321+)
effort: high         # low|medium|high|xhigh|max
---
(본문 = 시스템 프롬프트)
```

```markdown
---
name: impl-light
description: Routine implementation whose approach is already decided — apply a given design, follow an existing pattern, copy/style tweaks, renames, tests for specified behaviour, small fixes with a known cause. Use proactively; stop and report if a design decision appears.
model: sonnet
effort: high
---
```

- 모델 결정 순서: Agent 호출의 `model`(alias만) → frontmatter → `CLAUDE_CODE_SUBAGENT_MODEL` → 메인 모델. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`이면 env가 전부 덮는다.
- effort 결정 순서: `CLAUDE_CODE_EFFORT_LEVEL` → Agent 호출의 `effort` → frontmatter `effort` → (메인과 같은 모델일 때만) 세션 effort. **다른 모델 서브에이전트는 세션 effort를 받지 않고 그 모델 기본값(Opus·Sonnet·Haiku 5.5, Fable 5.2 모두 Claude Code에선 medium)** 이 된다. 그래서 frontmatter에 effort를 꼭 쓴다.
- alias 변화(2.1.321): `fable`은 Fable 5.2, `best`는 이제 `opus`와 같다(예전엔 Fable). 최고 모델 리뷰를 `best`로 지정하지 않는다. Mythos는 alias가 없고 검증 프로그램 승인이 있어야 쓴다.
- 메인 세션: `/model`, `/effort`, `--model`, `--effort`, settings `modelSettings.<id>.effortLevel`. Opus 5.5에는 top-level `effortLevel`이 적용되지 않는다.
- 메인은 `description`을 보고 위임한다. 설명은 짧게(합계 15k 토큰 넘으면 경고), "use proactively"를 넣으면 더 자주 쓴다.
- 확인: `/tasks`에 서브에이전트별 모델·effort가 보인다.
- **에이전트 파일이 아직 없으면** Agent 호출에 `model`(alias)과 `effort`를 직접 넣는다(v2.1.292+). 같은 배정을 자주 쓰게 되면 위 파일을 만든다.
- **Fable 판 고정:** `fable` 별칭은 가리키는 판(5.1·5.2)을 고를 수 없다. `fable-5-2` 를 못박아야 하면 `claude -p --model claude-fable-5-2 --permission-mode <모드>` 로 띄우고 `timeout` 을 주고 결과를 파일로 받는다. 헤드리스라 질문 채널이 없으니 보고의 `## 질문` 절로 받는다.
- 일상 등급 서브에이전트가 "설계 판단 필요"로 멈추면 같은 지시를 `model: opus, effort: high`로 다시 맡긴다.

## Codex 쪽으로 넘기기: Codex 플러그인 (`codex@openai-codex`)

**Orca 터미널 안이면 이 플러그인보다 Orca 워커(`env-orca.md`)를 쓴다.** 결과가 메일로 오고, workspace를 나눌 수 있고, 두 구독 사용량을 한 번에 본다. 플러그인은 Orca 밖에서 쓴다.

| 하고 싶은 것 | 명령 | 메모 |
|---|---|---|
| 구현을 Codex에 맡기기 | `/codex:rescue --model gpt-6.1-sol --effort high "<작업>"` (일상 작업은 `--model gpt-6.1-terra --effort high`) | `--background`로 돌리고 `/codex:status`, `/codex:result <id>`로 받는다. 지정하지 않으면 `~/.codex/config.toml` 기본값 |
| 교차 리뷰 | `/codex:review --base <ref>` 또는 `/codex:adversarial-review "<초점>"` | 리뷰는 `--effort`를 받지 않는다(effort는 config.toml로) |
| 세션 통째로 넘기기 | `/codex:transfer` → `codex resume <id>` | |

- 플러그인은 로컬 `codex app-server`를 써서 **Codex(Plus) 한도**를 쓴다. 전달하는 rescue 서브에이전트(Sonnet)만 Claude 한도를 조금 쓴다.
- rescue 에이전트 설명에 "proactively"가 있어 Claude가 스스로 넘길 수도 있다. 의도한 등급에만 쓰게 하려면 지시에서 명시한다.
- 병렬로 반씩 나누기: Claude 서브에이전트(impl-deep/impl-light) 몇 개 + `/codex:rescue --background` 몇 개를 같은 배치에서 띄운다. 같은 파일을 동시에 고치지 않게 나눈다.

## 사용량 확인

| 방법 | 읽을 수 있나 | 메모 |
|---|---|---|
| `/usage` | 화면 전용 | 사용자에게 값을 물어본다 |
| statusline 입력의 `rate_limits` | 스크립트가 파일로 남기면 읽기 가능 | 문서상 Pro/Max/Ultra만. Team 수신 여부 미확인 |
| `~/.claude.json`의 `cachedUsageUtilization` | `jq`로 읽기 가능 | 비공식 캐시. `fetchedAtMs`가 1시간 넘으면 믿지 않는다 |
| Codex 쪽 | `env-codex.md`의 app-server 조회 | 모델 호출 없이 5시간·주간 % |
| Orca 안이면 | `orca account list --json` | 두 구독 모두 실시간. 가장 낫다 |

## 주의

- Fable: Team Premium 좌석이면 주간 한도 안 50% 상한(5.2·5.1·5 합산)으로 포함된다. 쓸 수 있는지는 사용량 화면에 Fable 주간 미터가 있는지로 본다(Orca `.claude.fableWeekly`, omp `Claude 7 Day (Fable)`). 미터가 없거나 `/model`에 "Requires usage credits"로 나오면 Fable 대신 Opus xhigh를 쓴다.
- Fable 5.2는 침투 테스트·익스플로잇 같은 고위험 보안 작업을 막고 구형 모델로 넘긴다. 코드 보안 리뷰·알려진 이슈 패치는 막히지 않는다.
- Fable 5.2 → 다른 모델로 바꾸면 5.2의 thinking이 이어지지 않는다(반대 방향은 이어짐). 막힌 일만 잠깐 Fable로 올렸다 내리는 건 첫 턴 비용이 다시 든다.
- **saved reset**: Anthropic이 가끔 5시간·주간·Fable 리셋을 준다(Team Premium은 Fable 5.2 출시 리셋 1~3개, 2027-03-08 만료). Claude Code에는 사용 버튼이 없고 claude.ai `Settings > Usage > Limit resets`에서 쓴다. 쓰면 취소할 수 없으니 사용자에게 묻는다.
- Fast 모드는 구독 한도가 아니라 usage credits로만 과금된다(Opus 5.5 $8/$40, Fable 5.2 $16/$80 — 표준 단가의 2배, 속도는 최대 2.5배). 기본으로 켜지 않는다.
