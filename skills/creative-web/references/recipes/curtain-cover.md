# 덮는 표지

- 쓰는 곳: 첫 화면 → 본문 전환. 첫 화면이 한 장의 표지로 서 있고 본문이 그 위로 올라오는 페이지
- 역할: 정체성 / 탐색 (표지에서 본문으로 넘어가는 순간)
- 비용: 하 (CSS 몇 줄. 표지 안의 장면 비용은 따로)
- 출처: 합본 프로토타입에서 owner 요청으로 추가해 1440·390에서 가로 넘침 0, 콘솔 오류 0을 확인했다. 레퍼런스 사이트의 구현을 그대로 옮긴 것이 아니라 sticky 표지 패턴이고, 최소 구현은 브라우저에서 스크롤에 따른 덮임·후퇴·푸터 끝을 확인했다

## 원리

표지를 `position: sticky; top: 0`에 한 화면 높이로 둔다. 스크롤하면 표지는 제자리에 머물고 뒤따르는 섹션이 위로 올라와 덮는다. 표지를 옮기지 않으므로 레이아웃이 단순하고 스크롤 하이재킹도 없다.

덮는 면은 두 가지가 필요하다. 표지보다 높은 `z-index`와 불투명한 배경이다. 둘 중 하나라도 빠지면 표지가 비쳐 보인다. 덮는 면의 위쪽 가장자리에 그림자를 두면 "위로 올라온다"는 깊이가 생긴다.

덮이는 동안 표지 전체를 움직이면 상단 바와 날짜줄이 깨진다. 후퇴 연출은 워드마크 하나에만 주고, 스크롤 위치에 묶인 CSS 애니메이션으로 만든다. JS 스크롤 핸들러가 필요 없다.

## 최소 구현

```html
<section class="cover" id="cover">
  <p class="dateline">8 PROJECTS · 2026</p>
  <h1 class="wm">fromshim</h1>
  <div class="cover-foot"><a href="#projects">프로젝트 ↓</a></div>
</section>
<main class="next" id="projects">…</main>
<footer class="foot">fromshim · 2026</footer>
```

```css
:root { --wall: #d9dad5; --ink: #14161a; --gut: clamp(16px, 2.8vw, 44px); }
.cover {
  position: sticky; top: 0; z-index: 0;
  height: 100svh; min-height: 460px; overflow: hidden;   /* 작은 화면에서도 최소 높이 */
  display: grid; grid-template-rows: auto 1fr auto;
  padding: 0 var(--gut); background: var(--wall);
}
.next {
  position: relative; z-index: 1; background: var(--wall);   /* 불투명 배경 필수 */
  box-shadow: 0 -28px 56px -28px rgb(20 22 26 / .45);        /* 덮는 면 위쪽 가장자리 */
}
.foot {
  position: relative; z-index: 1; margin: 0 var(--gut);
  background: var(--wall);
  box-shadow: 0 0 0 100vmax var(--wall); clip-path: inset(0 -100vmax);  /* 좌우 거터까지 바탕을 채운다 */
}
/* 덮이는 동안 워드마크만 물러난다. 미지원·움직임 줄이기에서는 그냥 덮이기만 한다 */
@supports (animation-timeline: scroll()) {
  @media (prefers-reduced-motion: no-preference) {
    .cover .wm { animation: recede linear both; animation-timeline: scroll(root); animation-range: 0 100svh; }
    @keyframes recede { to { transform: scale(.94); opacity: .4; } }
  }
}
```

`.foot`가 거터(`margin`) 안쪽에 앉아 있으면 좌우 여백으로 뒤의 표지가 비친다. `box-shadow: 0 0 0 100vmax`로 바탕색을 가로로 퍼뜨리고, 그 번짐이 아래 위로 새지 않도록 `clip-path: inset(0 -100vmax)`로 좌우만 열어 둔다.

## 조절 값

| 값 | 권장 | 이유 |
|---|---|---|
| 표지 높이 | `100svh`, `min-height: 460px` | `vh`는 모바일 주소창이 줄면 어긋난다. `min-height`는 가로로 눕힌 폰 같은 낮은 화면 방어(최소값은 시작점, 추정) |
| 후퇴 크기 / 투명도 | `scale(.94)` / `opacity .4` | 합본 프로토타입 값. 글자가 사라지지 않고 "뒤로 물러난다"만 읽힌다 |
| `animation-range` | `0 100svh` | 표지가 완전히 덮이는 스크롤 거리와 맞춘다 |
| 덮는 면 그림자 | `0 -28px 56px -28px rgb(20 22 26 / .45)` | 음의 퍼짐으로 위쪽에만 번진다. 노이즈 질감 바탕에서 검증 |
| `z-index` | 표지 0, 덮는 면 1, 고정 헤더 6 | 값 자체보다 순서가 중요하다. 덮는 면 안의 sticky 헤더는 그 위에 둔다 |

## 대체 동작

- 터치: 같다. 스크롤만 있고 호버 의존이 없다
- 키보드: 표지 안의 링크가 먼저 포커스를 받는다. `#projects` 같은 앵커 링크로 덮는 면까지 바로 건너뛸 수 있게 한다
- 움직임 줄이기: 후퇴 애니메이션이 없고 덮임만 일어난다. 이것이 완성 상태다
- 미지원 브라우저(`animation-timeline`): 같은 화면, 후퇴 없이 덮이기만 한다
- JS 없음: 전부 CSS라 동일하다

## 성능

- 스크롤 연동 애니메이션은 `transform`, `opacity`만 쓰고 JS가 필요 없다
- 표지가 `overflow: hidden`이고 한 화면 높이로 묶여 있어 표지 안의 무거운 장면은 계속 그려진다. 표지 안에 rAF 루프가 있다면 덮인 뒤 멈춰야 한다(아래 문제 참고)
- 표지에 질감 레이어(`::after`)를 두면 `pointer-events: none`으로 입력을 막지 않는다

## 자주 생기는 문제

- 날짜줄이 상단 바 밑으로 미끄러진다 → 후퇴 연출을 표지 전체나 하위 묶음에 `translate`로 걸었다 → 연출은 워드마크에만 주고, 바·날짜줄·하단 줄은 건드리지 않는다
- 덮는 면 뒤로 표지가 비친다 → 덮는 면의 배경이 투명하거나 `z-index`가 같다 → 불투명 배경과 `z-index: 1`
- 푸터 좌우 여백에 표지가 비친다 → 푸터에 `margin`을 주고 배경이 안쪽만 칠했다 → `box-shadow: 0 0 0 100vmax` + `clip-path: inset(0 -100vmax)`
- 덮인 표지의 렌더 루프가 계속 돈다 → `IntersectionObserver`가 표지를 관찰하는데 sticky 표지는 덮여도 뷰포트와 교차한 것으로 보고된다 → 루프 정지 조건에 `scrollY`가 표지 높이에 가까운지(예: `scrollY > innerHeight * .9`)를 더하거나 덮는 면 쪽을 관찰한다. 이 처방은 측정하지 않은 추정이다
- 모바일에서 표지 높이가 주소창 때문에 출렁인다 → `100vh` 사용 → `100svh`
- 앵커 이동 시 덮는 면의 sticky 헤더가 제목을 가린다 → 대상에 `scroll-margin-top`을 헤더 높이만큼 준다

## 확인할 것

- 스크롤 450px(화면 높이 900 기준)에서 표지 `getBoundingClientRect().top`이 0이고 덮는 면 top이 450이다
- 같은 위치에서 워드마크의 computed `transform`이 1과 .94 사이, `opacity`가 1과 .4 사이다
- 문서 끝까지 내렸을 때 푸터 하단이 화면 하단과 맞고 좌우로 표지가 비치지 않는다
- 움직임 줄이기를 켜면 `getAnimations()`가 0이고 덮임은 그대로다
- 1440, 390에서 `scrollWidth === innerWidth`(`100vmax` 번짐이 가로 스크롤을 만들지 않는다)
- 표지 안에 JS 루프가 있다면 덮인 뒤 갱신이 0이다

## 프레임워크로 옮길 때

- 전부 CSS라 서버 컴포넌트에서도 그대로 동작한다. 표지와 본문 섹션을 같은 부모의 형제로 둬야 sticky가 먹는다. 부모에 `overflow`가 걸려 있으면 sticky가 깨진다
- 표지 안의 클라이언트 장면(워드마크 등)은 덮인 뒤 정지 조건을 라우터 상태와 스크롤 위치 양쪽으로 건다
- 라우트 전환으로 표지가 사라지면 `animation-timeline: scroll(root)`는 문서가 바뀔 때 같이 정리되지만, 스크롤 복원 위치가 표지 구간이면 후퇴 상태로 시작할 수 있다. 전환 후 위치를 확인한다
