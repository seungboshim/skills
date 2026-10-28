# 순차 등장과 작은 피드백

- 쓰는 곳: 거의 모든 페이지의 보조. 카드 그리드, 소개 영역, 행사 랜딩의 신청 버튼, 글 끝
- 역할: 설명 / 피드백 (등장, 기울기, 끝 지점 보상, 운영 상태, 호버 폭)
- 비용: 하
- 출처: KIROTHON(https://kirothon.ausg.me/)의 `[data-reveal]`, `[data-tilt]`, 1px 끝 감지 요소, 신청 상태 전환을 소스로 읽었고, 인덱스 행 등장은 합본 프로토타입에서 검증했다. 최소 구현은 브라우저에서 등장 순서, `data-reveal` 제거, 기울기 변수, 끝 보상, 상태 라벨을 확인했다

## 원리

이 레시피는 주인공이 아니다. 대표 장면 옆에서 조용히 "반응하고 있다"는 신호만 준다. 그래서 짧고 조건부로 쓴다.

등장은 같은 배치로 보이는 형제를 순서대로 조금씩 늦춰 띄운다. 등장이 끝난 요소에 `data-reveal`이 남아 있으면 그 요소의 `transform`이 호버 효과와 충돌하므로 끝나면 속성을 지운다. 카드 기울기는 마우스일 때만 한다. 터치에는 호버가 없고, 기울기에 정보를 싣지 않는다.

끝 지점 보상은 문서 끝에 1px 요소를 두고 `IntersectionObserver`로 본다. 운영 상태는 HTML의 `<meta>` 한 곳에 값을 두고 JS가 상태와 클릭 동작을 정한다. 날짜 비교는 KST 날짜 번호(정수)로 한다. 브라우저의 시간대와 무관하게 같은 날이면 같은 값이다.

## 최소 구현

```css
[data-reveal] { opacity: 0; transform: translateY(28px); }
[data-reveal].in {
  opacity: 1; transform: none;
  transition: opacity .7s cubic-bezier(.16,1,.3,1) calc(var(--d, 0) * 80ms),
              transform .7s cubic-bezier(.16,1,.3,1) calc(var(--d, 0) * 80ms);
}
@media (hover: hover) and (pointer: fine) {      /* 마우스일 때만 기울기 */
  .card { transform: perspective(800px) rotateX(var(--rx, 0deg)) rotateY(var(--ry, 0deg)); transition: transform .3s ease-out; }
}
.word { display: inline-block; font-stretch: 100%; transition: font-stretch .5s; }
.word:hover { font-stretch: 125%; }
.end { height: 1px; }                             /* 끝 감지 */
.ghost { transition: transform .5s cubic-bezier(.34,1.56,.64,1), opacity .3s; }
.ghost.is-hidden { opacity: 0; transform: translateY(40px) scale(.6); }
```

```js
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* 1) 순차 등장 */
const items = [...document.querySelectorAll('[data-reveal]')];
if (reduce || !('IntersectionObserver' in window)) {
  items.forEach((el) => { el.classList.add('in'); el.removeAttribute('data-reveal'); });
} else {
  const io = new IntersectionObserver((entries) => {
    let k = 0;
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      e.target.style.setProperty('--d', k++);                  // 같은 배치 안에서 80ms씩
      e.target.classList.add('in');
      io.unobserve(e.target);
      setTimeout(() => e.target.removeAttribute('data-reveal'), 1500);  // 등장 후 제거: 호버 transform과 충돌 방지
    }
  }, { threshold: .08, rootMargin: '0px 0px -8% 0px' });
  items.forEach((el) => io.observe(el));
}

/* 2) 카드 기울기 (CSS 변수만 갱신) */
if (!reduce && matchMedia('(hover: hover) and (pointer: fine)').matches) {
  document.querySelectorAll('[data-tilt]').forEach((el) => {
    el.addEventListener('pointermove', (e) => {
      const r = el.getBoundingClientRect();
      el.style.setProperty('--ry', ((e.clientX - r.left) / r.width - .5) * 12 + 'deg');   // 최대 ±6°
      el.style.setProperty('--rx', (.5 - (e.clientY - r.top) / r.height) * 12 + 'deg');
    });
    el.addEventListener('pointerleave', () => { el.style.setProperty('--rx', '0deg'); el.style.setProperty('--ry', '0deg'); });
  });
}

/* 3) 끝 지점 보상: 1px 감지 요소 */
const ghost = document.getElementById('ghost');
if (reduce) ghost.classList.remove('is-hidden');
else new IntersectionObserver(([e]) => ghost.classList.toggle('is-hidden', !e.isIntersecting))
  .observe(document.getElementById('end'));

/* 4) 운영 상태: meta + 기간, KST 날짜 번호로 비교 */
const kstDay = (t) => Math.floor((t + 9 * 3600e3) / 864e5);
const OPEN_DAY = kstDay(Date.parse('2026-09-01T00:00:00+09:00'));      // 예시 날짜: 실제 값으로 바꾼다
const DEADLINE_DAY = kstDay(Date.parse('2026-09-30T00:00:00+09:00'));
const url = document.querySelector('meta[name="apply-url"]')?.content;  // 비어 있으면 아직 준비 전
const today = kstDay(Date.now());
const state = !url || today < OPEN_DAY ? 'soon' : today > DEADLINE_DAY ? 'closed' : 'open';
const a = document.getElementById('apply');
document.getElementById('state').textContent = { soon: '오픈 예정', open: '접수 중', closed: '마감' }[state];
if (state === 'open') a.href = url; else a.setAttribute('aria-disabled', 'true');
a.addEventListener('click', (e) => { if (state !== 'open') e.preventDefault(); });
```

마크업은 `<div class="card" data-reveal data-tilt>`, `<div id="end" class="end">`, `<div id="ghost" class="ghost is-hidden" aria-hidden="true">`, `<a id="apply" href="#">`로 충분하다.

호버 폭 변화는 이웃을 밀지 않아야 한다. 폭이 변하는 글자는 `inline-block`으로 두고 최대 폭으로 박스를 고정한다. 인덱스에서는 이진 탐색으로 폭이 칸을 넘지 않는 `font-stretch` 최대치를 구해 이웃 행 y 변화를 0px로 만들었다. 가변 폰트 축이 있는 영문 제목에만 쓴다.

## 조절 값

| 값 | 권장 | 이유 |
|---|---|---|
| 형제 간격 | 80ms (KIROTHON) | 인덱스 행은 55ms로 썼다. 항목 수에 따라 조정. 8개 넘으면 줄인다(추정) |
| 이동 거리 | `translateY(28px)`(카드), 16px(행) | 크면 가로 스크롤·점프로 읽힌다 |
| IO 옵션 | `threshold .08`, `rootMargin 0 0 -8% 0` | 화면 아래 끝에서 막 보일 때가 아니라 조금 올라온 뒤 시작 |
| `data-reveal` 제거 | 등장 1.5초 뒤 | KIROTHON 값. 지연 + 지속시간보다 길어야 한다 |
| 기울기 한계 | ±6° | KIROTHON 값 |
| 기울기 `perspective` | 800px | 시작점(추정) |
| 끝 보상 이징 | `cubic-bezier(.34, 1.56, .64, 1)` | KIROTHON 값. 오버슈트라 전체 폭 요소에는 쓰지 않는다(가로 스크롤) |
| 호버 폭 | `font-stretch` 100% → 125%는 시작점, 실제 최대치는 폰트·칸 폭으로 구한다 | KIROTHON은 56% → 80%, 인덱스는 잠금 후 측정 |

## 대체 동작

- 터치: 등장은 그대로 쓰고, 기울기와 호버 폭은 없다. 기울기에 정보가 없으므로 손실이 없다
- 키보드: 등장 전 요소도 Tab 순서에 남기려고 `visibility`가 아니라 `opacity`만 쓴다. 호버 폭은 `:focus-visible`에도 같게 준다
- 움직임 줄이기: 등장 요소는 처음부터 `.in`, 기울기 생략, 끝 보상은 항상 보인다. CSS에서 `[data-reveal]` 규칙을 `no-preference` 안에만 둘 수도 있다
- JS 없음: `[data-reveal]`이 숨김 상태로 남으므로 `.js` 클래스가 있을 때만 숨기도록 규칙을 건다. 상태 라벨은 서버 HTML에 기본 문구를 둔다

## 성능

- 등장 옵저버는 요소마다 `unobserve`한다. 한 번만 일하고 끝난다
- 기울기는 `pointermove`에서 변수 두 개만 쓴다. 레이아웃을 읽는 `getBoundingClientRect`가 걱정되면 `pointerenter`에서 한 번만 읽어 둔다(미측정)
- 끝 감지는 1px 요소 하나다. 스크롤 핸들러를 쓰지 않는다
- 등장이 끝난 요소의 `will-change`는 남기지 않는다

## 자주 생기는 문제

- 등장한 카드가 호버에서 기울지 않는다 → `[data-reveal].in`의 `transform: none`이 카드 transform을 덮는다 → 등장 후 `data-reveal` 제거
- 호버 폭이 이웃 글자를 민다 → 폭을 잠그지 않았다 → `inline-block` + 최대 폭 잠금. 소수 픽셀 반올림(예: 276.6→277px)이 줄바꿈을 만든 사례가 있어 반올림을 끈다(Museum of Motion 사례). 인덱스에서는 이웃 행 y 변화 0px로 측정했다
- 등장 전 요소를 Tab으로 못 간다 → `visibility: hidden` 사용 → `opacity`만 쓴다
- 마감일 경계에서 상태가 하루 어긋난다 → 브라우저 시간대에 따라 같은 시각이 다른 날로 계산된다(추정) → 시각 대신 KST 날짜 번호(정수)로 비교한다. 위 `kstDay`는 `2026-09-01` 00:00 KST와 전날 23:59:59의 차를 1, 같은 날 안의 차를 0으로 확인했다
- 비활성 버튼이 눌러도 아무 말이 없다 → `preventDefault`만 했다 → 상태 라벨을 옆에 보이고(위 `#state`), 필요하면 `aria-live` 영역에 안내를 낸다. 링크가 아닌 `span`에 붙인 `aria-disabled`는 의미가 없다(프로토타입 리뷰에서 지적됨)

## 확인할 것

- 스크롤하면 같은 배치의 카드가 `--d` 0, 1, 2 순으로 등장하고 1.5초 뒤 `data-reveal`이 없다
- 마우스를 카드 위에서 움직이면 `--rx`, `--ry`가 ±6 안에서 바뀌고, 벗어나면 0으로 돌아온다. 터치 에뮬레이션에서는 바뀌지 않는다
- 문서 끝까지 내리면 보상 요소 `is-hidden`이 빠지고 위로 올리면 돌아온다
- 날짜를 바꿔(`Date.now` 덮어쓰기) 세 상태 `soon`, `open`, `closed`가 맞고, 비활성에서 링크가 이동하지 않는다
- 호버 폭 변화에서 같은 줄 이웃의 x, y가 그대로다(`getBoundingClientRect` 전후 비교)
- 움직임 줄이기에서 `[data-reveal]`이 남지 않고 요소가 모두 보인다

## 프레임워크로 옮길 때

- 등장·기울기·끝 감지는 클라이언트 컴포넌트로 나누고, 옵저버는 `useEffect`에서 만들어 정리 함수에서 `disconnect()`한다. 목록이 바뀌면 새로 생긴 요소를 다시 관찰한다
- `data-reveal`은 SSR HTML에 넣지 말고 하이드레이션 뒤 JS가 붙인다. 서버 HTML이 숨김이면 JS가 늦을 때 빈 화면이 된다
- 운영 상태는 서버에서 먼저 계산해 HTML에 넣고, 클라이언트는 같은 계산을 한 번 더 해 어긋나면 갱신한다. 서버와 클라이언트의 `Date.now()` 차이로 생기는 하이드레이션 경고에 주의한다
- 라우트 전환마다 `unobserve`된 요소가 새 페이지에서 다시 등장해야 하므로 페이지 단위로 옵저버를 만든다
