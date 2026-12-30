# 출처 3층

역할이 다르다. **커뮤니티가 급상승 주제를 발굴하고**(스크립트로 넓게 수집 후 `trend.py`), 공식·보도 층이 그 주제를 확인하고 등급을 정한다. 공식 층은 커뮤니티가 아직 말하지 않은 큰 발표를 훑는 데도 쓴다. URL 은 바뀔 수 있으니 404 면 검색으로 현재 주소를 찾고, 이 파일을 고친다.

## 1. 공식 (등급: 확인)

| 출처 | 어디 | 볼 것 |
|---|---|---|
| Anthropic | https://www.anthropic.com/news | 모델 출시, 요금·한도 공지 |
| Claude Code changelog | https://code.claude.com/docs/en/changelog (안 열리면 https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md) | 신기능, 훅·스킬·서브에이전트 변경 |
| Claude 모델 문서 | https://docs.claude.com/en/docs/about-claude/models/overview | 모델 ID, 가격, 컨텍스트, 폐기 일정 |
| OpenAI | https://openai.com/news , https://help.openai.com/en/articles/6825453-chatgpt-release-notes | 모델 출시, 플랜 변경 |
| Codex changelog | https://developers.openai.com/codex/changelog (안 열리면 https://github.com/openai/codex/releases) | CLI 버전, 신기능, 모델 지원, 사용량 정책 |
| Google Gemini | https://blog.google/technology/ai/ , https://ai.google.dev/gemini-api/docs/changelog | 모델 출시, API 변경 |
| Antigravity | https://antigravity.google/docs/models/ , https://antigravity.google/changelog | 모델 목록, Orchestrator 설정, 한도 |

검색어 예: `Claude Code changelog 2026-12`, `Codex CLI release notes December 2026`, `Antigravity models orchestrator`.

## 2. 보도 (등급: 보도)

| 출처 | 어디 | 강점 |
|---|---|---|
| TestingCatalog | https://www.testingcatalog.com | 출시 전 기능·스텔스 모델 포착 |
| 9to5Mac / 9to5Google | https://9to5mac.com , https://9to5google.com | 공식 발표 정리, Apple·Google 쪽 |
| Latent Space AINews | https://news.smol.ai | 하루치 AI 뉴스 요약(X·Reddit·Discord 포함). 커뮤니티 동향을 빨리 훑기 좋다 |
| The Rundown AI | https://www.therundown.ai | 일간 요약 |
| XDA 등 | 검색으로 | 조합·사용 후기류 기사 |

검색어 예: `testingcatalog Claude`, `testingcatalog Codex`, `AINews smol.ai December 2026`, `new model stealth LMArena`.

## 3. 커뮤니티 (등급: 소문. 급상승 발굴의 출발점)

여기서 본 것은 공식이나 보도로 확인되기 전까지 소문이다.

| 출처 | 어디 | 방법 |
|---|---|---|
| 디시 AI 활용 마이너갤 | https://gall.dcinside.com/mgallery/board/lists/?id=ai_utilize (개념글 `&exception_mode=recommend`, 페이지 `&page=N`) | `scripts/fetch_community.py`. 일반 최대 10페이지(약 500건, 최근 몇 시간)와 개념글 최대 3페이지. 막히면 브라우저로 대체하지 않고 "수집 못 함" |
| Hacker News | Algolia API `https://hn.algolia.com/api/v1/search_by_date?query=...&tags=story&numericFilters=created_at_i>TS` | 같은 스크립트가 AI 키워드 여러 개로 받는다 |
| Reddit | r/ClaudeAI, r/ClaudeCode, r/codex, r/OpenAI, r/LocalLLaMA | **비로그인 `.json` 은 403, RSS 는 404 로 막혔다(2026-12-14 실측).** 검색 도구로 `site:reddit.com/r/ClaudeAI` 등을 쓴다 |
| X | 검색 도구로 | 새 모델 이름, `Claude Code tips`, `Codex CLI`, `stealth model`. 로그인 없이는 직접 못 읽는다 |

디시는 한국 사용자의 한도 체감, 스텔스 모델 의심, 가격 반응이 빨리 올라온다. 제목에서 주제를 잡으면 그 주제를 공식·보도 층에서 다시 검색해 등급을 올릴 수 있는지 본다. 광고·잡담이 많으니 `trend.py` 가 뽑은 대표 글(추천·조회·댓글 순)의 본문을 열어 확인한다. 디시 본문은 개수·간격·중단 한도를 지킨다(SKILL.md 4단계).

## 수집 팁

- fmkorea.com 에는 스크립트·브라우저·웹 검색 도구 어느 것으로도 접속하지 않는다(자동화 차단으로 소유자가 2026-12-30 에 끔).
- 검색 결과 날짜를 확인한다. 옛 글이 새 글처럼 나온다.
- 같은 사건이 여러 출처에 있으면 가장 공식에 가까운 하나를 대표로 쓰고 나머지는 보조 링크로 둔다.
- 로그인·유료 벽·차단으로 못 읽은 출처는 읽은 척하지 말고 "수집 못 함"으로 기록한다.
