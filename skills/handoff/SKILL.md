---
name: handoff
description: 컨텍스트가 다 차기 전에 핸드오프 문서를 만들고, /clear 뒤 새 세션에 그 문서를 건넨다. 자동 요약(compact)에 맡기지 않고 직접 정리한 문서로 다음 세션을 시작할 때 쓴다. 트리거는 "/handoff", "핸드오프", "핸드오프 문서 써줘", "컨텍스트 정리하고 clear 할게", "세션 넘길 준비", "지금 상태 정리해줘", "context handoff", "prepare to clear". 핸드오프가 잘 도는지 물을 때("핸드오프 잘 되고 있어?", "핸드오프 점검", "handoff audit", "자동 핸드오프 기록 보여줘")도 이 스킬로 기록을 보여준다. Stop 훅이 조용히 준비하라고 하거나 80%를 넘었다고 알릴 때도 이 스킬을 따른다.
---

# Handoff

컨텍스트가 꽉 차기 전에 대화를 문서 하나로 접고, 비운 세션에서 그 문서로 이어간다.
자동 요약은 형식도 분량도 통제할 수 없다. 이 문서는 네가 정한 형식으로 남는다.

## 언제 돌아가나

- **조용한 준비 (100k 부터 50k 간격)**: Stop 훅이 문서를 쓰거나 갱신하라고 지시한다. 지점은
  100·150·200·250k… 에 idle 압축 임계(기본 200k, env `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS`,
  settings `idleCompaction: false` 면 뺀다)와 압축 창 -10%p·-5%p 를 합친 것이다. 알림 지점(80%)과
  압축 창 아래만 쓴다. 1M 모델에 창 400k 면 100·150·200·250·300·350k, 200k 모델은 100·150k 다.
  사용자에게 알리지 않는다. 문서 파일만 쓰고, 이 문서 외에 추적되는 다른 파일은 고치지 말고,
  답에 핸드오프나 `/clear` 얘기를 덧붙이지 말고 턴을 끝낸다.
- **알림 (80% 이상)**: 문서를 쓰고 사용자에게 `/clear` 를 권한다. 그 뒤로도 85·90·95%를
  넘길 때마다 다시 지시하니, `/clear` 를 미뤄도 문서가 낡지 않는다. 오래 남을 결정·학습을
  옮겨야 하면 이때 사용자에게 한 줄로 말한다.
- **오래 쉬다 돌아왔을 때**: UserPromptSubmit 훅이 마지막 항목에서 1시간(3,600초) 넘게 지났고
  컨텍스트가 100k 이상이며 문서가 있으면, 프롬프트를 한 번 막고 `/clear` 를 권한다. 1시간 캐시가
  만료돼 그대로 이어가면 큰 컨텍스트를 다시 읽기 때문이다. 같은 메시지를 다시 보내면 그대로
  이어간다. env `HANDOFF_IDLE_BLOCK=0` 이면 끈다.
- **수동**: `/handoff` 를 부르면 지금 상태로 바로 쓴다. `/clear` 를 누르기 직전에 이걸 쓰면
  문서가 가장 정확하다.

두 경로 모두 아래 형식을 따른다.

## 어디에 쓰나

`.claude/handoff.local.md` (프로젝트 루트 기준). 이미 있으면 덮어쓴다. 여러 개를 쌓지 않는다.
`.claude/handoff.md` 는 다른 스킬(session-handover)이 쓰니 건드리지 않는다.

`/clear` 하면 SessionStart 훅이 이 파일을 새 세션에 넣고 `.claude/handoff.local.md.done` 으로
밀어둔다. compact 이 돌 때도 넣지만, 같은 세션이 이어지므로 파일은 그대로 남긴다.

주입은 화면에 보이지 않으므로, 훅이 `systemMessage` 로 무엇을 이어받았는지 한 줄 알린다.
문서의 첫 제목을 그대로 보여주니 `# 핸드오프: <한 줄>` 의 한 줄이 곧 알림 문구가 된다.

## 무엇을 담나

이 문서는 compact·`/clear` 뒤 새 세션에 통째로 들어간다. 길면 새 세션이 시작부터 차 있다.
그래서 **가리키기만 하고 풀지 않는다.** 두 구간 모두 같은 형식이다.

```markdown
# 핸드오프: <지금 하는 일 한 줄>

## 다음 한 걸음
<새 세션이 바로 시작할 행동 하나. `path/to/file.ts:120`, 돌릴 명령까지>

## 남은 것
- <최대 5개. 순서가 있으면 순서대로>
- <사용자의 안 끝난 요청은 원문 그대로 짧게. 풀어쓰지 않는다>

## 알아둘 것
- <최대 5줄, 줄마다 한 문장. 결정과 그 이유, 헛다리, 미확인 사항>
- <근거는 본문에 풀지 말고 파일 경로·커밋 해시·문서 경로로 가리킨다>
```

**분량 상한: 40줄, 3,000자.** 한글 3,000자는 대략 2~3천 토큰이다. 1M 세션의 0.3%,
200k 세션의 1.5% 정도라 주입만으로 컨텍스트가 눈에 띄게 차지 않는다. 넘을 것 같으면
항목을 덜어내고 경로로 대신한다. 기존 문서가 3,000자를 넘으면 훅이 지시문에 현재 글자 수를
적어 주니, 그 턴에 줄여서 다시 쓴다.

- 끝난 일은 적지 않는다. 커밋과 파일에 이미 있다. 꼭 필요하면 커밋 해시 한 줄
- 빈 섹션은 통째로 뺀다

SessionStart 훅은 4,000자를 넘는 문서를 줄 단위로 잘라 넣고, 잘렸다는 표시와 원본 경로를
끝에 붙인다. 안전장치일 뿐이니 상한 안에서 쓴다.

## 담지 않는 것

- 코드 전문. 파일 경로와 줄 번호로 충분하다. 새 세션이 직접 열어 읽는다
- 대화 재현. 누가 뭘 물었는지는 필요 없다. 결론과 이유만 남긴다. 단 사용자의 안 끝난 요청 원문은 예외다
- 오래 남을 결정·학습. 이건 핸드오프가 아니라 CLAUDE.md·메모리·작업서의 몫이다
- 내부 작업 용어. `[충돌 A]`, `AC7` 같은 표시는 다음 세션에서 해독이 안 된다
- 추측을 사실처럼. 확인한 것과 확인 안 한 것을 갈라 적고, 검증하지 않았으면 "미확인"이라고 쓴다

## 쓰고 나서

- 조용한 준비 구간: 아무 말도 덧붙이지 않고 턴을 끝낸다. 다른 파일은 고치지 않는다
- 알림 구간과 `/handoff`: 문서 경로와 `/clear` 를 한 줄로 안내하고 답을 마친다

`/clear` 는 사람이 누른다. 훅은 슬래시 명령을 실행할 수 없다.

## 잘 도는지 물으면

문서를 쓰지 말고 기록을 보여준다. 설치된 가장 새 판의 스크립트로 `audit` 을 돌린다.

```bash
python3 "$(ls -d ~/.claude/plugins/cache/*/handoff/*/hooks/handoff.py | sort -V | tail -1)" audit 30 < /dev/null
```

- 기간을 말하면 마지막 숫자(일수)를 바꾼다
- 출력 표를 그대로 보여주고, 눈에 띄는 것만 한두 줄 덧붙인다: 작성 비율이 낮다, 3,000자 초과가 잦다,
  주입이 잘린다, 막기가 잦다
- 아무것도 안 나오면 설치된 판이 `audit` 이 없는 1.2.0 이하다 (`< /dev/null` 이 없으면 입력을 기다리며 멈춘다).
  경로의 버전을 알리고 플러그인 갱신을 권한다. "기록이 없다"가 나오면 새 판이 깔렸지만 아직 훅이 돈 적이 없는 것이다

## 설정

- 기준점: `hooks/handoff.py` 의 `PREPARE_FROM`·`PREPARE_STEP` (준비 시작과 간격, 기본 100k·50k),
  `PREPARE_BEFORE` (압축 창보다 얼마나 앞에서 준비하나, 기본 10·5%p), `NOTIFY_AT` (알림 시작,
  기본 80%), `REWRITE_STEP` (알림 뒤 갱신 간격, 기본 5%). 준비 지점이 80% 이상이거나 압축 창
  이상이면 버린다. 자동 압축이 꺼져 있으면 창 제한 없이 80% 아래만 쓴다
- idle 압축 임계: env `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS` (기본 `DEFAULT_IDLE_COMPACT` 200k).
  settings 의 `idleCompaction: false` 면 이 지점을 뺀다 (읽는 순서는 압축 창과 같다)
- 오래 쉼: `IDLE_BLOCK_SECONDS` (3,600), env `HANDOFF_IDLE_BLOCK=0` 으로 끈다. 같은 공백에 한 번만
  막으려 마지막 항목의 timestamp 를 `.claude/handoff.local.idle` 에 적는다
- 분량 상한: `MAX_DOC_CHARS` (3,000자)
- 기록과 점검: 훅은 한 일(준비·알림 지시, 지시 뒤 실제로 썼는지, 주입, 오래 쉼 막기)을
  `~/.claude/handoff-events.jsonl` 에 한 줄씩 남긴다 (env `HANDOFF_LOG` 로 경로 변경, 2MB 를 넘으면
  뒤쪽 절반만 남긴다). 썼는지는 지시 때 `.claude/handoff.local.pending` 을 두고, 이어진 Stop 에서
  문서 수정 시각과 비교해 정한다. `python3 hooks/handoff.py audit [일수]` 가 지난 N일(기본 30)을
  표로 보여준다
- 압축 창은 Claude Code 와 같은 곳에서 읽는다. 순서대로 env `DISABLE_AUTO_COMPACT`·
  `DISABLE_COMPACT` (꺼짐), `autoCompactEnabled: false` (꺼짐), env
  `CLAUDE_CODE_AUTO_COMPACT_WINDOW`, settings 의 `modelSettings.<모델>.autoCompactWindow`,
  `autoCompactWindow` 다. settings 는 `.claude/settings.local.json` > `.claude/settings.json` >
  `~/.claude/settings.json` 순으로 본다
- 값이 없거나 `"auto"` 면 `DEFAULT_COMPACT_WINDOW` (400k)로 본다. `"auto"` 창은 서버가 모델별로
  정해 내려주는 값이라 훅이 읽을 수 없다. 정확히 맞추려면 settings.json 에
  `"autoCompactWindow": 400000` 처럼 숫자로 적어 둔다
- 주입 상한: `MAX_INJECT_CHARS` (기본 4,000자)
- 자동 요약을 끄고 핸드오프에만 맡기려면 settings.json 에 `"autoCompactEnabled": false`
- 판정 로직 점검: `python3 hooks/handoff.py selftest`

**컨텍스트 한계는 모델 이름으로 가른다.** 요즘 모델은 대부분 1M 이라 (Fable 5, Mythos 5,
Opus 5, Opus 4.6~4.8, Sonnet 5, Sonnet 4.6) 그쪽을 기본으로 잡고, Haiku 와 4.5 세대
이하만 200k 로 본다. 목록은 `hooks/handoff.py` 의 `NARROW_MARKERS` 다. 이름을 못 읽으면
넓게 보고, 관측 크기가 이미 200k 를 넘었으면 이름이 무엇이든 1M 으로 판단한다.

직접 못박으려면 settings.json 의 `env` 에 넣어라. env 가 가장 세다.

```json
{ "env": { "HANDOFF_CONTEXT_LIMIT": "1000000" } }
```

`.claude/handoff.local*` 은 세션마다 바뀌니 `.gitignore` 에 넣어라 (전역 gitignore 에
`**/.claude/handoff.local*` 한 줄이면 된다).
