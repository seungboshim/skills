---
name: harness-audit
description: >
  Claude Code 하네스에 깔린 스킬·플러그인·마켓플레이스를 전수조사해서 끊어진 링크,
  중복 설치, 죽은 번들을 찾아낸다. `~/.claude/skills`, `~/.claude/plugins`,
  마켓플레이스 레포, `~/Projects/**/.claude` 네 범위를 스캔 스크립트로 훑고,
  스크립트가 못 하는 것만 에이전트에 나눠 맡긴 뒤 장부와 고칠 제안을 낸다.
  수치는 항상 findings.json 이 정본이고 에이전트 보고보다 우선한다.
  트리거: "/harness-audit", "스킬 전수조사", "내 스킬 정리", "플러그인 점검",
  "뭐가 깨졌나", "하네스 점검", "스킬 몇 개 있나", "안 쓰는 스킬 정리",
  "harness audit", "audit my skills".
license: MIT
metadata:
  author: seungboshim
  locale: ko
  version: "1.0.0"
---

# 하네스 감사 (harness-audit)

지금 이 컴퓨터에 스킬과 플러그인이 몇 개 깔려 있고 그중 몇 개가 실제로 켜져서
도는지는 사람 기억으로 못 맞힌다. 이 스킬은 그걸 스크립트로 세고, 스크립트가
못 보는 부분만 에이전트에 나눠 맡겨 장부를 만든다. 고치는 건 마지막 단계에서
사용자가 고른 다음에만 한다.

## 무엇을 보는가

- `~/.claude/skills`: 사용자 스킬 디렉터리. 실디렉터리·심볼릭 링크·`SKILL.md`
  만 링크된 창(window) 이 섞여 있다
- `~/.claude/plugins`: 설치된 플러그인, 마켓플레이스 캐시, 버전 디렉터리
- 마켓플레이스 레포(이 저장소를 포함해 스킬을 등재해 두는 레포들): 등재된
  항목이 실제 경로를 가리키는지, git 이 그 파일을 추적하는지
- `~/Projects/**/.claude`: 프로젝트마다 따로 깐 스킬·에이전트·훅·설정

## 도는 순서

1. `scripts/scan.sh` 를 돌려 `findings.json` 을 만든다. 네 범위를 전부 훑어
   한 번에 스냅샷을 뜬다
2. 직전 결과가 있으면 `scripts/diff.sh` 로 이번에 달라진 것만 뽑는다. 매번
   전체를 다시 읽지 않아도 되게 한다
3. `findings.json` 만으로 못 끝내는 조사(예: 특정 플러그인이 실제로 왜
   죽었는지, 프로젝트 하나의 내막)만 에이전트에 나눠 던진다. 방법은
   `references/delegation.md` 를 따른다
4. 장부 아티팩트를 낸다. 구조는 `references/report.md` 를 따른다
5. 보고서 끝에 제안 절을 붙인다. 찾은 것마다 고칠 방법과 그 방법의 대가를
   한 줄로 적고, 사용자가 그중 고를 때만 실행한다

## 핵심 규칙

세 개 다 참조 문서로 미루지 않고 여기 직접 적는다. 매번 다시 읽혀야 하는
규칙이라서다.

### 1. 수치와 상태 주장은 findings.json 이 정본이다

에이전트 보고와 findings.json 이 어긋나면 findings.json 이 이긴다. 실제로 한
조사에서 `gstack` 창 53개가 전부 꺼져 있다는 보고가 올라왔다. 되짚어보니
6개가 켜져 있었고, 그 6개 때문에 "본체를 지워도 된다"는 결론이 뒤집혔다.
에이전트가 낸 요약 수치는 항상 findings.json 을 열어 다시 대조한다.

### 2. 조사는 읽기만 한다

3단계까지는 아무것도 지우거나 고치지 않는다. `scan.sh`, `diff.sh`, 위임받은
에이전트 모두 읽기 전용으로만 움직인다.

### 3. 지우거나 고치는 일은 5단계에서 사용자가 고른 뒤에만 한다

제안 절에서 사용자가 항목을 고르기 전에는 아무 파일도 건드리지 않는다.
되돌리기 어려운 삭제(디렉터리 통째 삭제, 마켓플레이스 등록 해제 같은 것)
앞에서는 실행하기 전에 백업부터 만든다.

## 스크립트 사용법

```
scripts/scan.sh [--home <경로>] [--repo <경로>] [--projects <경로>] [--out <경로>] [--no-projects] [--quiet]
scripts/diff.sh [<이전.json> <이후.json>] [--json]
```

- `--home`: `~/.claude/skills` 와 `~/.claude/plugins` 를 찾을 기준 디렉터리.
  기본값 `~/.claude`
- `--repo`: 마켓플레이스 레포 경로. 기본값은 이 스킬을 부른 저장소
- `--projects`: 프로젝트별 `.claude` 를 찾을 상위 디렉터리. 기본값 `~/Projects`
- `--out`: findings 를 쓸 경로. 기본값
  `~/.claude/harness-audit/findings-YYYY-MM-DD.json`
- `--no-projects`: 네 번째 범위(`~/Projects/**/.claude`) 를 건너뛴다. 큰
  머신에서 빠르게만 보고 싶을 때 쓴다
- `--quiet`: 진행 로그를 줄인다

`diff.sh` 는 인자 없이 부르면 findings 디렉터리에서 가장 최근 두 스냅샷을
스스로 골라 비교한다. `<이전.json> <이후.json>` 을 직접 주면 그 둘을 비교한다.
`--json` 은 사람이 읽는 요약 대신 diff 결과를 JSON 그대로 낸다.

## 참조 문서 안내

- `references/detect-rules.md`: 탐지 룰 8개와 각각 고치는 법, 오탐 주의할
  점. findings 를 해석하거나 5단계 제안을 쓸 때 읽는다
- `references/delegation.md`: 병렬로 나눌 때의 분업 기준과 원문 대조 규칙.
  3단계에서 에이전트를 띄우기 전에 읽는다
- `references/report.md`: 장부 아티팩트의 절 구성. 4단계에서 보고서를 쓰기
  전에 읽는다
