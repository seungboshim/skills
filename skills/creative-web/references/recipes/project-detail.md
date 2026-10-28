# 상세 전환

- 쓰는 곳: 프로젝트·작품 상세. 목록, 벽, 인덱스 어디서 열어도 같은 상세로 들어온다.
- 역할: 탐색 (보조로 설명)
- 비용: 중 (JS 약 60줄. 포스터 이미지와 영문 제목 같은 콘텐츠가 필요하다)
- 출처: [AltoLab](https://altolab.ai/)의 `/slug` 상세와 포커스·격리 처리, 그리고 같은 계약으로 만든 프로토타입. 프로토타입은 직접 진입, Back, Esc, 포커스 복귀, `inert`, 움직임 줄이기, 390·820·1280·1440 폭의 가로 넘침을 헤드리스 Chromium에서 측정했다. 실기기와 스크린리더는 확인하지 않았다.

## 원리

상세는 화면 장식이 아니라 주소가 있는 페이지다. 그래서 `#/p/<id>` 하나가 진실이고, 열기와 닫기는 모두 주소 변화로 끝난다. 그래야 직접 진입, 공유, 뒤로가기가 따로 만들지 않아도 맞는다.

열린 상세는 대화상자처럼 다룬다. 나머지 화면 전체를 `inert`로 잠그면 포커스가 배경으로 새지 않는다. 건너뛰기 링크도 배경이므로 같은 루트 안에 둔다. 밖에 두면 상세 위로 Tab이 빠져나간다(리뷰에서 나온 실제 버그).

포스터는 FLIP으로 날린다. 눌린 타일의 위치를 먼저 재고, 상세의 최종 위치로 가는 `transform`을 Web Animations API로 돌린다. 출발점이 없으면(키보드 직접 진입, 주소로 진입) 아래에서 떠오르는 대체 동작을 쓴다.

바닥의 큰 영문 제목은 글자만 크게 키운 장식이다. 절대 위치로 띄우면 본문과 겹치고 가장자리에서 잘린다. 본문 아래 흐름 안에 두고, 폭에 맞추되 높이에도 상한을 둔다.

## 최소 구현

```html
<div id="app"><!-- 배경 전부: 건너뛰기 링크, 헤더, 목록 -->
  <a href="#list">목록으로 건너뛰기</a>
  <ul id="list"><li><a class="tile" href="#/p/alpha" data-id="alpha"><div class="poster"></div></a></li></ul>
</div>
<div id="detail" class="detail" role="dialog" aria-modal="true" aria-labelledby="d-title" hidden>
  <button id="d-close" type="button">닫기 Esc</button>
  <div class="d-scroll">
    <div id="d-poster" class="poster"></div>
    <h2 id="d-title" tabindex="-1"></h2>
    <nav><a id="d-prev">이전</a> <a id="d-next">다음</a></nav>
    <p id="d-word" class="d-word" aria-hidden="true"></p>
  </div>
</div>
```

```css
.detail { position: fixed; inset: 0; z-index: 60; overflow: hidden; color: #f5f4f0;
  background: color-mix(in oklab, var(--accent) 16%, #14161a); }   /* accent는 16%만 섞는다 */
.detail[hidden] { display: none; }
.d-scroll { position: absolute; inset: 0; overflow: auto; display: flex; flex-direction: column; }
.d-poster { box-shadow: 0 40px 90px -40px var(--accent); }         /* accent는 광채로만 */
.d-word { flex: none; width: max-content; margin: auto 0 0; white-space: pre; line-height: .8;
  font: 900 120px/.8 system-ui; color: color-mix(in oklab, var(--accent) 30%, transparent); }
```

```js
const $ = s => document.querySelector(s), app = $('#app'), D = $('#detail'), poster = $('#d-poster'), word = $('#d-word'), list = $('#list');
// P: [{id, ...}] 프로젝트 배열, fill(p): 상세 내용을 채운다
const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
let open = false, pushed = false, current = null, opener = null, origin = null, anims = [];

function fitWord() {                                   // 폭에 맞추고 높이 상한을 둔다
  word.style.fontSize = '100px';
  const w = word.offsetWidth; if (!w) return;          // 레이아웃 폭이라 진입 scale의 영향이 없다
  const pad = Math.min(72, Math.max(20, innerWidth * .05));
  word.style.fontSize = Math.min(100 * Math.min(innerWidth - pad * 2, 1360) / w, innerHeight * .22 / .8, 360) + 'px';
}
function show(p) {
  if (open) { current = p; fill(p); $('#d-title').focus({ preventScroll: true }); return; }   // 이전/다음
  anims.forEach(a => a.cancel()); anims = []; open = true; current = p;
  opener = opener || (app.contains(document.activeElement) && document.activeElement !== document.body ? document.activeElement : null);
  D.hidden = false; fill(p);                           // fill: 텍스트, 이전/다음 href, --accent, fitWord
  app.inert = true;                                    // 건너뛰기 링크까지 한 번에 잠근다
  $('#d-title').focus({ preventScroll: true });
  if (mqReduce.matches) return;                        // 움직임 줄이기: 완성 상태를 바로 보여 준다
  const to = poster.getBoundingClientRect(), from = origin, ease = 'cubic-bezier(.16,1,.3,1)';
  anims.push(from
    ? poster.animate([{ transformOrigin: '0 0', transform: `translate(${from.left - to.left}px,${from.top - to.top}px) scale(${from.width / to.width},${from.height / to.height})` },
        { transformOrigin: '0 0', transform: 'none' }], { duration: 640, easing: ease })      // FLIP
    : poster.animate([{ opacity: 0, transform: 'translateY(28px)' }, { opacity: 1, transform: 'none' }], { duration: 640, easing: ease }));   // 대체: 떠오름
}
function hide() {
  if (!open) return; open = false; pushed = false;
  const p = current; current = null; app.inert = false;
  // 연 요소가 같은 프로젝트면 거기로, 이전/다음으로 다른 항목을 보다 닫으면 지금 보던 항목으로
  (opener && document.contains(opener) && opener.dataset.id === p.id ? opener : $(`.tile[data-id="${p.id}"]`)).focus();
  opener = null;
  const done = () => { if (!open) { D.hidden = true; anims.forEach(a => a.cancel()); anims = []; } };
  if (mqReduce.matches) return done();
  const a = D.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 240, fill: 'forwards' }); anims.push(a);
  a.finished.then(done, () => {}); setTimeout(done, 320);   // 배경 탭에서는 finished가 오지 않는다
}
function route() { const m = /^#\/p\/([\w-]+)$/.exec(location.hash), p = m && P.find(x => x.id === m[1]); p ? show(p) : hide(); }
function requestClose() {
  if (pushed) history.back();                          // 클릭으로 연 상세는 기록을 되감는다
  else { history.replaceState(null, '', location.pathname + location.search); route(); }   // 직접 진입은 사이트를 떠나지 않는다
}
addEventListener('hashchange', route);
list.addEventListener('click', e => { const a = e.target.closest('.tile'); if (!a || e.metaKey || e.ctrlKey) return;
  origin = a.querySelector('.poster').getBoundingClientRect(); opener = a; pushed = true; });
D.addEventListener('click', e => { const a = e.target.closest('#d-prev,#d-next');
  if (a) { e.preventDefault(); location.replace(a.getAttribute('href')); } });   // 기록을 쌓지 않고 교체
$('#d-close').onclick = requestClose;
addEventListener('keydown', e => { if (e.key === 'Escape' && open) { e.preventDefault(); requestClose(); } });
route();                                               // 직접 진입
```

## 조절 값

| 값 | 권장 | 이유 |
|---|---|---|
| 포스터 비행 | 640ms, `cubic-bezier(.16,1,.3,1)` | 프로토타입 값. 복귀 비행은 560ms |
| 상세 배경 | `accent 16%` + 잉크 | 페이지 전체가 accent 색이 되지 않으면서 프로젝트 색이 남는다 |
| 포스터 광채 | `0 40px 90px -40px var(--accent)` | accent는 광채·띠·보조색에만 쓴다 |
| 하단 큰 글자 높이 상한 | 화면 높이의 22% (모바일 줄바꿈 시 30%) | 1280×720에서 8개 프로젝트 모두 스크롤 없이 들어갔다 |
| 하단 큰 글자 폭 상한 | `min(뷰포트 − 좌우 패딩, 1360px)`, 글자 크기 최대 360px | 1440→1368, 1280→1217, 820→779로 우측 끝이 모두 뷰포트 안이었다 |
| 보조 글자 불투명도 | 본문 .78, 작은 라벨 .7 이상 | .55~.65일 때 대비 미달 지적이 나와 올렸다 |
| 닫기·이전·다음 높이 | 44px 이상 | 390 폭에서 닫기 40px, 이전·다음 23px이던 것을 고쳤다 |

## 대체 동작

- 터치: 비행은 그대로 쓴다. 출발 사각형은 타일 대신 눌린 인라인 패널 이미지를 쓴다. 닫기·이전·다음은 버튼 크기를 키우고 `Esc` 힌트는 숨긴다.
- 키보드: Enter로 링크를 열면 `opener`가 연 요소다. 출발점이 없으면 떠오름으로 연다. 좌우 방향키로 이전·다음을 눌러도 된다(링크 위에서는 제외).
- 움직임 줄이기: 애니메이션 0개, 열자마자 완성 상태, 닫으면 바로 `hidden`. 포커스 이동과 `inert`는 그대로다.
- JS 없음: 목록의 `<a href="#/p/…">`가 보이지만 상세는 열리지 않는다. 정말 읽혀야 하는 프로젝트라면 상세를 프리렌더한 실제 페이지(`/alpha`)로 링크한다.

주소 방식은 둘 중에서 고른다. 해시(`#/p/<id>`)는 서버 설정이 필요 없고 정적 호스팅에 그대로 올라간다. 검색엔진에 상세를 따로 보여 주고 링크 미리보기(OG)를 프로젝트별로 주고 싶으면 `pushState` 경로를 쓴다. [AltoLab](https://altolab.ai/)은 `history.pushState({id}, '', '/'+id)`로 열고, 같은 셸을 `/slug`마다 사전 생성한 HTML로 내려 제목·canonical을 작품별로 준다. 이 경우 직접 진입은 `replaceState`로 열고, 닫을 때 `history.back()` 대신 `/`로 `replaceState`한다. `popstate`로 열기·닫기를 동기화한다.

## 성능

- 비행은 `transform`과 `opacity`만 바꾼다. 클론을 쓸 때는 끝나면 제거한다.
- 상세가 열리면 배경의 rAF 루프(워드마크, 벽 흐름)를 멈추고, 닫을 때 다시 깨운다. 가려진 장면이 계속 돌 이유가 없다.
- 상세 이미지는 열릴 때만 요청한다. 목록에서 포스터를 미리 받지 않아도 되는 설계가 더 빠르다.
- `fitWord`는 열 때, 리사이즈(120ms 디바운스), 폰트 로드 후에만 부른다. 폰트가 늦게 오면 `document.fonts.load`로 한 번 더 맞춘다.

## 자주 생기는 문제

- 상세가 열렸는데 Tab으로 건너뛰기 링크가 보인다 → 링크가 `inert` 루트 밖에 있다 → 링크를 `#app` 안으로 옮긴다.
- 하단 큰 글자가 본문과 겹치거나 우측이 잘린다 → 절대 위치에 폭 기준이 없다 → `.d-scroll` 흐름 안에 두고 `margin-top:auto`, 폭·높이 상한 모두 적용.
- 상세를 닫으면 어두운 막과 목록 시트가 갑자기 열려 있다 → 보이지 않는 요소가 포커스를 받아 Enter가 눌렸다 → 위의 `inert` 처리로 해결.
- 이전/다음을 누를 때마다 뒤로가기를 여러 번 눌러야 한다 → `href` 기본 이동이 기록을 쌓는다 → `location.replace`로 교체.
- 닫으면 포커스가 사라진다 → 연 요소가 사라졌거나 다른 프로젝트를 보고 있었다 → 같은 프로젝트일 때만 `opener`로, 아니면 현재 프로젝트의 타일로 보낸다.
- 직접 진입 후 Esc가 사이트를 떠난다 → 기록이 없는데 `history.back()`을 불렀다 → `pushed` 플래그로 가르고 직접 진입은 `replaceState`.
- 헤드리스에서 닫은 뒤에도 상세가 남는다 → 배경 탭은 문서 타임라인이 멈춰 `finished`가 오지 않는다 → 위 코드처럼 타이머로 `done`을 한 번 더 호출하고, 검증할 때는 탭을 앞에 두거나 스크린샷으로 프레임을 진행시킨다.

## 확인할 것

- `#/p/<id>` 직접 진입 후 `document.activeElement.id`가 제목이고 `app.inert`가 `true`다. 직접 진입 후 닫으면 `location.hash`가 비고 사이트를 떠나지 않는다.
- 클릭으로 열고 Esc와 Back 둘 다 닫힌다. 닫은 뒤 `document.activeElement`가 연 타일이다.
- 이전·다음을 눌러도 `history.length`가 늘지 않는다. 다른 항목을 보다 닫으면 포커스가 지금 보던 항목의 타일이다.
- 상세가 열린 상태에서 Tab을 열 번 눌러도 제목, 이전, 다음, 닫기 안에서만 돈다.
- 모든 프로젝트에서 `d-word` 우측 끝이 뷰포트 안이고 포스터와 겹치지 않는다(390, 820, 1280, 1440). 가로 스크롤 없음.
- 움직임 줄이기를 켜고 열 때 `document.getAnimations().length`가 0이다.

## 프레임워크로 옮길 때

- 상세는 라우트에서 렌더하는 클라이언트 컴포넌트로 둔다. FLIP은 `useLayoutEffect`에서 위치를 재고, 시작 사각형은 클릭 시점에 모듈 변수나 `ref`에 저장한다(재렌더로 잃지 않게).
- `inert`와 `matchMedia`, 키 이벤트는 효과 안에서 달고, 정리(cleanup)에서 `app.inert = false`를 되돌린다. 언마운트되며 배경이 잠긴 채 남는 일을 막는다.
- Next.js에서는 해시 대신 인터셉팅 라우트나 `pushState` 경로로 맞추고, 직접 진입용 페이지를 서버에서 같이 렌더한다. 닫기는 `router.back()`이지만 직접 진입이면 `router.replace('/')`로 가른다.
