# 포스터 워드마크

- 쓰는 곳: 홈·행사 첫 화면. 이름이 곧 대표 그래픽인 페이지
- 역할: 정체성 (놀이 겸함)
- 비용: 중 (코드는 짧지만 큰 면적의 SVG 필터라 입력 중 렌더 비용이 있다)
- 출처: KIROTHON(https://kirothon.ausg.me/)의 물결 제목을 소스로 읽고, 프로토타입 네 개 중 포스터 시안에서 만든 뒤 리뷰 두 번으로 값을 낮췄다. 최소 구현은 브라우저에서 로드 감쇠, 마우스 입력, 정착 후 DOM 갱신 0을 확인했다

## 원리

이름을 SVG `<text>`로 그리고 `textLength`로 정해진 폭에 꽉 채운다. 폰트가 늦게 로드돼도 폭이 변하지 않는다. 글자 위에 `feTurbulence`로 노이즈를 만들고 `feDisplacementMap`으로 글자를 밀어 물결처럼 일렁이게 한다. 움직임의 세기는 필터의 `scale` 하나가 정한다.

움직임은 "기본값 → 입력이 올린 값 → 다시 기본값"으로만 흐른다. 정착하면 루프를 멈춘다. 가만히 있는 화면에서 필터를 계속 다시 그리면 이름이 살아 보이는 대가로 CPU를 계속 쓴다. 한 번 이 비용을 리뷰에서 지적받았다.

가장 중요한 건 글자가 읽히는 것이다. 포스터 시안은 화면을 꽉 채우는 글자에 `scale` 최대 140까지 올렸고, 리뷰는 "기억에 남는다"고 하면서도 가독성을 문제로 꼽았다. 최종본은 폭을 62%로 줄이고 상한을 30으로 눌렀다.

## 최소 구현

```html
<svg width="0" height="0" aria-hidden="true" style="position:absolute">
  <filter id="warp" x="-8%" y="-40%" width="116%" height="180%" color-interpolation-filters="sRGB">
    <feTurbulence type="fractalNoise" baseFrequency="0.011 0.03" numOctaves="2" seed="7" result="n"/>
    <feDisplacementMap in="SourceGraphic" in2="n" scale="5.5" xChannelSelector="R" yChannelSelector="G" result="d"/>
    <feGaussianBlur in="d" stdDeviation="0.8" result="b"/>
    <feComponentTransfer in="b"><feFuncA type="table" tableValues="0 0 1 1"/></feComponentTransfer>
  </filter>
</svg>
<section class="cover" id="cover"><h1 class="wm"><span class="sr">fromshim</span>
  <svg viewBox="0 0 1000 250" preserveAspectRatio="xMidYMid meet" aria-hidden="true" focusable="false"><text x="6" y="226" textLength="988" lengthAdjust="spacingAndGlyphs">fromshim</text></svg>
</h1></section>
```

```css
.wm { width: clamp(300px, 62vw, 1020px); margin: 0; line-height: 0; }
.wm svg { display: block; width: 100%; height: auto; overflow: visible; }
.wm text { font: 800 236px "Anybody", Impact, sans-serif; fill: #14161a; filter: url(#warp); }
.sr { position: absolute; width: 1px; height: 1px; margin: -1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
```

```js
const BASE = 5.5, S0 = 30, CAP = 30;               // 정착값 / 로드 직후 / 총량 상한
const cover = document.getElementById('cover');
const turb = document.querySelector('#warp feTurbulence');
const disp = document.querySelector('#warp feDisplacementMap');
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
let S = reduce ? BASE : S0, impulse = 0, inside = false, nx = .5, nxS = .5;
let raf = 0, last = 0, visible = true;

function paint() {
  disp.setAttribute('scale', S.toFixed(1));
  turb.setAttribute('baseFrequency', (.0065 + .011 * nxS).toFixed(5) + ' .021');   // 커서 x가 물결 간격에 반영
}
function tick(now) {
  raf = 0;
  if (!visible || document.hidden) return;
  if (now - last < 33) { raf = requestAnimationFrame(tick); return; }              // 약 30fps 상한
  const dt = Math.min(.1, (now - (last || now - 33)) / 1000); last = now;
  impulse *= Math.exp(-dt * 2.6);
  const target = Math.min(CAP, BASE + (inside ? 10 : 0) + impulse * 20);
  S += (target - S) * (1 - Math.exp(-dt * (target > S ? 10 : 4)));                 // 오를 땐 빠르게, 내릴 땐 느리게
  nxS += (nx - nxS) * (1 - Math.exp(-dt * 4));
  paint();
  if (Math.abs(S - target) < .25 && impulse < .02 && Math.abs(nx - nxS) < .005) {  // 정착: 마지막 프레임 그리고 멈춤
    S = target; nxS = nx; paint(); return;
  }
  raf = requestAnimationFrame(tick);
}
const wake = () => { if (!raf && !reduce && visible && !document.hidden) { last = 0; raf = requestAnimationFrame(tick); } };

paint();
if (!reduce) {
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) wake(); else { cancelAnimationFrame(raf); raf = 0; } }).observe(cover);
  document.addEventListener('visibilitychange', () => { if (document.hidden) { cancelAnimationFrame(raf); raf = 0; } else wake(); });
  let prev = null;
  cover.addEventListener('pointermove', (e) => {
    nx = Math.min(1, Math.max(0, e.clientX / innerWidth));
    if (e.pointerType === 'touch') return;                                         // 터치는 탭할 때만
    inside = true;
    const t = performance.now();
    if (prev) impulse = Math.max(impulse, Math.min(1, Math.hypot(e.clientX - prev.x, e.clientY - prev.y) / Math.max(8, t - prev.t) * 1000 / 1700));
    prev = { x: e.clientX, y: e.clientY, t };
    wake();
  });
  cover.addEventListener('pointerleave', () => { inside = false; prev = null; wake(); });
  cover.addEventListener('pointerdown', (e) => {
    if (e.pointerType !== 'touch') return;
    nx = e.clientX / innerWidth; impulse = 1; wake();
  });
  wake();                                                                          // 로드 직후 S0에서 BASE로 한 번 가라앉음
}
```

`preserveAspectRatio`는 둘 중 고른다. 위처럼 `meet`(기본)이면 글자 비율이 유지된다. 좁은 가변 폰트(`font-stretch` 50%대)를 쓰고 높이를 화면별로 다르게 주고 싶다면 `none`으로 바꿔 세로로만 늘린다. 이때는 글자가 비율과 무관하게 늘어나므로 폰트가 좁아야 어색하지 않다.

## 조절 값

| 값 | 권장 | 이유 |
|---|---|---|
| 워드마크 폭 | `clamp(300px, 62vw, 1020px)`, 모바일 `min(78vw, 480px)` | 1440에서 893px(62%)로 검증. 화면의 55~70%가 시작점. 80%로 넓히면 긴 이름이 잘렸다 |
| `BASE` (정착 후) | 5.5 | 11에서 시작해 절반으로 낮췄다. 가만히 있어도 살아 있는 정도 |
| `S0` (로드 직후) | 30 | 280, 100에서 시작했다가 리뷰에서 "로드 연출이 가독성을 깬다"는 지적으로 낮췄다. 측정 최대 28.4 |
| `CAP` | 30 | 어떤 입력에도 총 왜곡이 넘지 못하는 상한. 마우스를 휘저은 직후 측정값 25.9 |
| 포인터가 안에 있을 때 | +10 | 처음에는 +34였다 |
| 속도 → 임펄스 | ×20, 속도 1700px/s에서 1 | 처음에는 ×105였다 |
| 임펄스 감쇠 | `exp(-dt * 2.6)` | 휘저은 뒤 약 2초 안에 정착 |
| 오를 때 / 내릴 때 | k=10 / k=4 | 반응은 빠르게, 가라앉는 건 약 1초 |
| 정착 판정 | `abs(S-target)<.25`, 임펄스 `<.02` | 감쇠 2.1일 때는 정착까지 약 14초 걸렸다 |
| 필터 영역 | `x -8% y -40% w 116% h 180%` | 변위로 글자가 번져도 잘리지 않을 여유 |
| `baseFrequency` | `0.011 0.03`에서 시작 | 가로 간격이 길고 세로는 촘촘한 물결. 추정 시작점, 글자 굵기에 따라 조정 |
| `feGaussianBlur` + `feFuncA` | `0.8`, `0 0 1 1` | 변위로 생긴 계단 가장자리를 블러 후 알파 테이블로 다시 또렷하게 한다 |

## 대체 동작

- 터치: 로드 때 한 번 가라앉는 연출, 이후 탭할 때만 한 번 출렁인다. 3.6초마다 반복하던 `setInterval`은 리뷰 후 지웠다
- 키보드: 포커스를 받는 요소가 없다. 이름은 `h1`의 `sr-only` 텍스트로 읽힌다
- 움직임 줄이기: `S = BASE`로 한 번 그린 정지 프레임만 보이고 루프와 옵저버를 만들지 않는다. CSS로는 필터 속성을 바꿀 수 없으니 JS에서 분기해야 한다
- JS 없음: `scale="5.5"` 그대로 정지한 완성된 이름이 나온다. 필터 속성에 기본값을 넣어 두는 이유다

## 성능

- 루프는 정착하면 멈추고 `pointermove`, `pointerdown`, 옵저버 복귀에서만 깨어난다. 정착 후 DOM 변이 3초 동안 0회로 측정했다
- 약 30fps 상한. 프레임 간격이 33ms보다 짧으면 작업을 건너뛴다
- 화면 밖(`IntersectionObserver`)과 탭 숨김(`visibilitychange`)에서 멈춘다
- 큰 면적에 필터를 거는 것이라 저사양에서 입력 중 비용이 있다. 정체성 장면 하나에만 쓴다
- 첫 프레임 깜빡임을 막으려면 폰트 로드(`document.fonts.load`)까지 SVG를 숨기되 약 1.4~1.6초 안에 시작하지 못하면 해제한다. 움직임 줄이기에서는 숨기지 않는다

## 자주 생기는 문제

- 로드 직후 글자가 알아볼 수 없다 → `S0`가 `CAP`보다 훨씬 컸다 → `S0`를 `CAP`과 같게 둔다(30)
- 화면을 꽉 채운 큰 글자에서 긴 이름이 잘린다 → 1440에서 폭 80%이면 36~1567px로 퍼져 오른쪽이 잘렸다 → 폭을 62%로 줄이거나 `font-size`를 이름 길이 기준으로 정한다
- 가만히 있는데 필터가 계속 갱신된다 → 시간(`sin(t)`)으로 `baseFrequency`를 늘 바꿨다 → 정착하면 루프를 멈추고 시간 항은 입력 중에만 쓴다
- 정착까지 10초 넘게 걸린다 → 내림 감쇠가 너무 느렸다 → 내림 k를 4로 올리고 정착 판정을 완화한다
- 터치 기기에서 주기적으로 계속 출렁인다 → `setInterval` 펄스 → 로드 1회 + 탭 1회만
- 탭한 곳이 아니라 전체가 일렁인다 → 임펄스가 위치를 모른다 → 현재 값은 x 위치가 물결 간격에만 반영된다. 국소 반응이 필요하면 별도 설계가 필요하다(미검증)

## 확인할 것

- 로드 후 첫 1.5초 동안 이름이 읽힌다. `feDisplacementMap`의 `scale`을 샘플링해 최대 30 이하인지 본다
- 마우스를 휘저은 뒤 약 2초 안에 정착하고, 정착 뒤 속성 변이가 0회다. `MutationObserver`로 2~3초 센다
- 화면 밖으로 스크롤하면 갱신이 0회다. 탭을 숨겨도 같다
- 움직임 줄이기를 켜고 로드하면 `scale`이 5.5로 고정되고 포인터를 움직여도 안 변한다
- 390, 820, 1440 폭에서 이름 전체가 보이고 가로 스크롤이 없다(`scrollWidth === innerWidth`)
- 스크린리더가 `h1`에서 "fromshim"을 읽는다(SVG는 `aria-hidden`)

## 프레임워크로 옮길 때

- 필터와 rAF 루프는 클라이언트 컴포넌트(`"use client"`)로 분리한다. 서버 HTML에는 `<h1>`의 `sr-only` 텍스트와 SVG, 필터 정의가 그대로 들어가야 JS 전에도 완성된 이름이 보인다
- `useEffect`의 정리 함수에서 `cancelAnimationFrame`, `IntersectionObserver.disconnect()`, `visibilitychange` 해제를 한다. 라우트를 오가면 필터 `id`가 중복되지 않게 한 곳에서만 렌더한다
- 상태는 `useRef`에 둔다. `scale`을 `useState`로 올리면 매 프레임 렌더가 돈다
- 페이지 이동이나 상세 모달이 위에 열리면 루프를 멈추는 조건에 라우트 상태를 추가한다
