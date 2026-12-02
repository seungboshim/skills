# 글자·숫자

한국어 줄바꿈 규칙의 세부, 폰트 스택, 랜딩용 큰 크기 단계는 `korean-landing` 의
`references/korean-type.md`. 여기는 조작 화면의 단계와 숫자 표시만 정한다.

## 서체

- 조작 화면은 한 가족만 쓴다. 한국어면 Pretendard Variable.
- 숫자와 한글이 한 줄에 섞이는 자리에 다른 서체를 두지 않는다. 서체가 갈리면 같은 줄 안에서
  어긋나 보인다.
- 웹폰트는 버전을 고정한다(`pretendard@1.3.9`). 폴백은 Apple SD Gothic Neo → Noto Sans KR.
- Next.js 의 `next/font/google` 에는 Pretendard 가 없다. `pretendard` 패키지의
  `dist/web/variable/woff2/PretendardVariable.woff2` 를 `next/font/local` 로 받거나 jsDelivr
  CSS 를 `<link>` 로 건다. `next/font` 사용법은 `next-best-practices` 의 `font.md`.

### 브랜드 서체 (손글씨, 로고 서체)

앱의 인상이 서체에서 오면(치이카와 앱의 Jua 손글씨) 지우지 않는다. 자리를 좁혀 남긴다.

| 허용 | 금지 |
|---|---|
| 화면 첫 제목(h1) 한 자리, 로고, 장면 속 짧은 대사·간판 | 숫자가 들어가는 곳(보수, 날짜, 개수), 본문, 버튼, 입력, 라벨, 표 |

- 크기는 title(22px) 이상. 작으면 손글씨가 뭉갠다.
- 한 화면에 한 자리. 제목마다 쓰면 다시 조작 화면 전체가 브랜드 서체가 된다.
- 브랜드 서체 자리에도 `keep-all`, `balance` 는 그대로 건다.

## 단계 7개

임의 px 를 컴포넌트에 직접 쓰지 않는다. fc-market 은 13, 13.5, 14, 14.5 … 가 섞여서 나중에
정리해야 했다. 아래 일곱 단계에 숫자 강조 하나만 더한다.

| 토큰 | 크기 / 줄 | 굵기 | 자간 | 쓰임 |
|---|---|---|---|---|
| display | 30 / 38 | 800 | -0.03em | 화면 첫 제목 하나 |
| title | 22 / 30 | 700 | -0.02em | 카드 이름, 시트 제목 |
| heading | 17 / 24 | 700 | -0.01em | 섹션 제목, 빈 상태 제목 |
| body | 15 / 22 | 500 | 0 | 본문 |
| label | 14 / 20 | 600 | 0 | 버튼, 입력 라벨, 보조 본문 |
| sub | 13 / 18 | 500 | 0 | 보조 줄, 캡션 |
| micro | 11 / 14 | 600 | +0.01em | 눈금, 배지 |
| num-hero | 40 / 1 | 700 | -0.02em | 화면의 주인공 숫자(현재가 같은) 하나 |

- 본문 굵기는 500 이다(바르셀로나). 유리 위에 놓이는 한국어 본문이 400 보다 단단하게 읽힌다.
- 굵기 차이로 위계를 만들고, 색은 먹색 단계로만 낮춘다.
- 입력칸은 16px 아래로 내리지 않는다. iOS Safari 가 초점이 갈 때 화면을 확대한다.
  `@media (pointer: coarse) { input, select, textarea { font-size: max(16px, 1em) } }`

## 한국어 마감

```css
body {
  word-break: keep-all;
  overflow-wrap: break-word;
  font-variant-numeric: tabular-nums;
  -webkit-font-smoothing: antialiased;
  line-height: 1.5; /* 긴 글이 많으면 1.6 */
}
h1, h2, h3 { text-wrap: balance; }
p { text-wrap: pretty; }
```

- 칩이나 각주를 문장 끝에 붙일 때는 마지막 낱말과 칩을 `white-space: nowrap` 으로 묶어
  칩만 홀로 줄을 넘지 않게 한다.

## 숫자와 단위

- 숫자는 모두 tabular-nums. 전역에 걸거나 `.num` 클래스로 붙인다.
- 큰 숫자는 700, 자간 -0.02em. 단위는 숫자보다 작고 한 단계 옅게(`4.17억` 옆에 `417,000,000원`
  을 sub 크기 ink-600 으로).
- 큰 금액은 한국식 단위로 줄인다: 1억 이상 `4.17억`(소수 둘째 자리), 1만 이상 `11.3만`, 그 아래 `9,800원`.
- 변동률은 부호를 붙이고 소수 한 자리. 마이너스는 하이픈 말고 유니코드 `−`(U+2212).
- 범위는 en dash: `€10–30`, `06–24시`. 하이픈을 쓰지 않는다.
- 시간 길이는 `1시간 15분`, 시각은 `HH:MM`. 상대 시각은 `3시간 전`.
- 가운뎃점 `·` 으로 한 줄 메타를 잇는다: `카페 · ★4.6 · 1인 €10–30`. 같은 종류의 목록은 어디서나
  같은 순서로 쓴다.
- 입력 단위(`억`, `건`)는 입력칸 안 오른쪽에 ink-500 으로 둔다.
