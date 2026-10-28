# 설명형 조작 도구

- 쓰는 곳: 긴 글, 프로젝트 설명. 개념 하나를 독자가 직접 만져 확인하는 자리.
- 역할: 설명 (피드백, 놀이를 겸함)
- 비용: 하~중 (네이티브 컨트롤이라 코드는 적다. 파생값 계산이 무거우면 중)
- 출처: [Josh Comeau의 Interactive Guide to Flexbox](https://www.joshwcomeau.com/css/interactive-guide-to-flexbox/)와 [The Pudding의 양파 썰기](https://pudding.cool/2025/08/onions/). 두 사이트의 컨트롤 마크업·CSS·번들을 소스로 읽고, 슬라이더 키보드 조작과 explode 토글을 헤드리스 Chromium에서 직접 움직여 확인했다. 최소 구현은 이 레시피용으로 새로 쓴 것이다.

## 원리

독자가 읽다가 만지는 도구라서 조작하지 않고 읽기만 해도 글이 성립해야 한다. 컨트롤의 초기값은 바로 옆 문장과 같게 맞춘다. Josh Comeau의 첫 데모는 폭 600에서, Pudding은 서술 순서에 맞춰 단계마다 초깃값을 다르게 둔다(최적 단계에서는 값이 미리 96%).

컨트롤은 네이티브를 쓴다. `<input type=range>`, `<select>`, 라디오, `<button role="switch">`는 키보드와 터치가 이미 된다. 두 사이트도 같은 선택을 했다.

상태 하나에서 파생값을 계산해 SVG나 DOM을 다시 그린다. 값마다 요소를 따로 만지지 말고 한 함수가 한 번에 그린다. 비교가 목적이면 같은 요소를 CSS `transform`으로 "흩은 위치"로 옮긴다. 비교가 눈에 들어오는 것은 이동하는 동안이다.

## 최소 구현

폭 슬라이더, 정렬 라디오, 조각 흩기 스위치로 이루어진 작은 플렉스 데모다.

```html
<p>세 칸은 120px이고 컨테이너 폭이 <b>480px</b>일 때 한 줄에 놓인다.</p>  <!-- 초기값과 일치 -->
<label for="w">컨테이너 폭 <output id="wv" for="w">480</output>px</label>
<input id="w" type="range" min="250" max="600" step="10" value="480">
<fieldset><legend>정렬</legend>
  <label><input type="radio" name="j" value="flex-start" checked>왼쪽</label>
  <label><input type="radio" name="j" value="center">가운데</label></fieldset>
<button id="ex" type="button" role="switch" aria-checked="false">조각 흩기</button>
<div class="box" id="box" style="width:480px"><i>1</i><i>2</i><i>3</i></div>
<p id="out" role="status">한 줄에 3칸</p>
```

```css
/* 입력 높이는 44px, 보이는 트랙은 6px: 얇은 슬라이더의 조작 영역을 키운다 */
input[type=range] { width: 100%; height: 44px; margin: 0; background: transparent; }
input[type=range]::-webkit-slider-runnable-track { height: 6px; border-radius: 3px; background: #14161a33; }
input[type=range]::-moz-range-track { height: 6px; border-radius: 3px; background: #14161a33; }
.box { box-sizing: border-box; display: flex; flex-wrap: wrap; gap: 8px; padding: 8px; }
.box i { flex: none; width: 120px; height: 44px; }
.box.explode i:nth-child(1) { transform: translate(-14px, -10px) rotate(-4deg); }
.box.explode i:nth-child(2) { transform: translateY(12px); }
.box.explode i:nth-child(3) { transform: translate(14px, -10px) rotate(4deg); }
/* 기본 CSS에는 transition이 없다. 움직임을 허용한 사람에게만 켠다 */
@media (prefers-reduced-motion: no-preference) {
  .box i { transition: transform .5s cubic-bezier(.17,.67,.36,1.04); }
}
```

```js
let raf = 0, last = -1;
const rowsFor = px => Math.ceil(3 / Math.max(1, Math.floor((px - 16 + 8) / 128)));  // 파생값: 패딩 16, 칸 120+간격 8
function paint() {                                    // 입력이 몰려도 프레임당 한 번만 그린다
  raf = 0; const px = +w.value; if (px === last) return; last = px;
  box.style.width = px + 'px'; wv.textContent = px;
  const r = rowsFor(px); out.textContent = r === 1 ? '한 줄에 3칸' : `${r}줄로 나뉨`;
}
w.addEventListener('input', () => { raf || (raf = requestAnimationFrame(paint)); });
document.querySelectorAll('[name=j]').forEach(r =>
  r.addEventListener('change', () => { box.style.justifyContent = r.value; }));
ex.addEventListener('click', () => {
  const on = ex.getAttribute('aria-checked') !== 'true';
  ex.setAttribute('aria-checked', on); box.classList.toggle('explode', on);
});
```

## 조절 값

| 값 | 권장 | 이유 |
|---|---|---|
| 슬라이더 입력 높이 | 44px (트랙 6px) | Pudding의 트랙은 6px라 390 폭에서 썸 크기에만 의존한다 |
| 슬라이더 `step` | 값의 의미 단위(예: 폭 10px) | Josh Comeau 데모는 min 250, max 600이고 ←→가 10px씩 움직였다 |
| 슬라이더 최대 폭 | `max-width: 80vw` | 본문 폭을 넘지 않게. Josh Comeau가 이렇게 둔다 |
| 흩기 전환 | transform 0.8s, 선 페이드 0.2s | Pudding 값. 위 구현의 0.5s는 시작점으로 둔 값(추정) |
| 포커스 링 | 3px 이상, 슬라이더·스위치 모두 | Pudding은 슬라이더에 4px 링을 쓴다 |

## 대체 동작

- 터치: 네이티브 range와 button이라 별도 제스처 코드가 없다. 모바일은 컨트롤을 세로로 쌓는다(Pudding: 500px 이하에서 한 열). 슬라이더 높이로 손가락 영역을 확보한다.
- 키보드: 슬라이더는 방향키, Home, End. 스위치는 Space, Enter. 라디오는 `fieldset` + `legend`로 묶고 방향키로 이동한다. Josh Comeau는 라디오 21개를 `fieldset` 없이 두어 그룹 이름이 읽히지 않는다.
- 움직임 줄이기: 상태 변화는 그대로 일어나되 `transition`이 없어 결과 위치로 바로 간다. 흩은 상태라는 정보는 잃지 않는다.
- JS 없음: 초기 상태의 마크업이 서버 HTML에 있어야 한다. Pudding은 SVG·본문·기본 차트가 원 HTML에 들어 있다. 컨트롤은 동작하지 않지만 글은 읽힌다.

## 성능

- 값이 바뀔 때만 그린다(`px === last`). `input`은 드래그 중 프레임보다 자주 오므로 rAF로 합친다.
- 계산이 무거우면 같은 입력의 결과를 메모한다. Pudding은 깊이 슬라이더 첫 변경에 약 758ms, 이후 약 59ms가 걸렸고 키보드 연타 중 탭이 멈춘 사례가 한 번 있었다(헤드리스, 원인은 추정이며 디바운스·메모 부재로 보인다). 컷 수는 10~32ms였다.
- 무거운 연산은 `input`이 아니라 rAF 안에서 하고, 더 무거우면 값이 멈춘 뒤(`change`) 정확한 계산을 한 번 더 한다.
- 스크롤 연동 루프가 없다. 정지 상태의 일은 0이어야 한다.

## 자주 생기는 문제

- 움직임 줄이기를 켜도 흩기 이동이 0.8s 걸린다 → 두 사이트 모두 이동 전환을 `prefers-reduced-motion` 분기 없이 둠(Pudding의 `--duration-transform`은 reduce에서도 `.8s`. Josh Comeau는 `no-preference` 안에서 전환을 걸지만 아이템 이동은 reduce에서도 약 0.5초 보간됐다. 후자는 CSS가 아닌 다른 경로로 추정) → 전환은 `@media (prefers-reduced-motion: no-preference)` 안에만 쓰고, JS 보간·스프링을 쓰면 `matchMedia`로 분기한다.
- 슬라이더 값이 글과 다르다 → 초기값을 문장과 따로 적었다 → 값을 한 곳(`value` 속성)에서 읽어 문장에 채우거나, 문장이 바뀌면 초기값도 같이 바꾼다.
- 라디오 그룹의 이름이 읽히지 않는다 → `fieldset`이 없다 → `fieldset` + `legend`로 묶는다.
- 모바일에서 슬라이더를 잡기 어렵다 → 트랙 6px만 눌린다 → 입력 높이 44px, 트랙은 의사 요소로 6px.
- 모바일에서 `select` 라벨이 줄바꿈되고 컨트롤이 밀려난다(Josh Comeau 390폭) → 라벨과 컨트롤이 한 줄 가정 → 좁은 폭에서 `grid-auto-flow: row`.
- 색만으로 조각 상태를 구분한다 → 본문에 위치 설명이 없다 → Pudding처럼 문장에 위치를 같이 쓴다("가운데 선 가까이").
- 상태 문구가 화면 밖에서만 바뀐다 → 스크린리더가 모른다 → 결과 문구에 `role="status"`를 두고 rAF에서 한 번만 갱신한다.

## 확인할 것

- 조작 없이 새로 고친 화면의 데모가 바로 위 문장과 일치한다(문장의 수치와 컨트롤 `value`를 비교).
- 슬라이더에 포커스를 두고 ←를 눌러 `value`가 `step`만큼 줄고 결과가 같은 프레임에 갱신된다. 390 폭에서 슬라이더의 `offsetHeight`가 44 이상이다.
- DevTools에서 reduced-motion을 켜고 스위치를 눌렀을 때 `document.getAnimations().length`가 0이고 `transition-duration`이 0s다.
- 입력을 50번 연달아 보내도(`dispatchEvent`) `paint`가 프레임당 한 번만 불린다. 무거운 계산이면 첫 변경과 이후의 시간을 `performance.now()`로 잰다.
- 라디오 그룹에 `legend`가 있고, Tab으로 그룹에 한 번 들어가 방향키로 바뀐다. 스위치는 Space로 `aria-checked`가 바뀐다.

## 프레임워크로 옮길 때

- 컨트롤과 파생 렌더링은 클라이언트 컴포넌트 하나로 묶는다. 글 본문은 서버 컴포넌트로 두고 초기값 마크업이 서버 HTML에 들어가게 한다.
- 상태는 `useState` 하나, 파생값은 `useMemo`로 계산한다. 무거우면 `useDeferredValue`나 rAF 합치기로 입력 반응과 렌더를 떼어 놓는다.
- `matchMedia('(prefers-reduced-motion: reduce)')`는 효과 안에서 읽고 정리한다. 스프링 라이브러리를 쓰면 설정에서 즉시 이동으로 분기한다.
- 같은 데모를 한 글에 여러 개 넣을 때는 `useId`로 `label for`와 설명 id를 인스턴스마다 만든다.
