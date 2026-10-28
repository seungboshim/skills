# 타이포 인덱스

- 쓰는 곳: 프로젝트·글 목록을 큰 이름 한 줄씩으로 보여 주는 홈이나 목록 페이지
- 역할: 탐색 (정체성 보조)
- 비용: 중 (코드 약 80줄 + CSS, 성능은 가볍다, 포스터 이미지와 한 줄 설명이 있어야 살아남)
- 출처: Museum of Motion 컬렉션 목록(https://tympanus.net/Demos/MuseumOfMotion/ 의 hover 폭 확장, 소스로 확인)과 AltoLab 목록 호버 이미지(https://altolab.ai/, 소스로 확인). 프로토타입에서 1440×900·1280×720·390×844·820×1180을 실행해 측정했다.

## 원리

이름이 곧 그래픽이므로 이미지 없이도 첫 화면이 성립한다. 포스터는 고른 뒤에만 나온다.
호버하면 이름의 `font-stretch`가 넓어지는데, 레이아웃 박스가 같이 늘면 이웃이 밀려 목록이 출렁인다. 그래서 늘리기 전에 폭을 재서 박스에 고정하고 글자만 그 안에서 넓어지게 한다.
얼마나 넓힐 수 있는지는 이름마다 다르다. 메타 열(종류·연도) 앞에서 멈추도록 최대값을 이분 탐색으로 구한다.
글자 크기는 행 높이만으로 정하면 세로로 긴 화면에서 이름이 화면 폭을 넘는다. 행 높이와 화면 폭 둘 다로 상한을 둔다.
미리보기는 커서를 lerp로 따라가되 이름을 가리지 않게 행 아래(자리가 없으면 위)에 둔다. 터치에는 hover가 없으므로 첫 탭이 행 안 패널을 펴고 두 번째 탭이 이동한다.

## 최소 구현

```html
<nav class="list" id="list" aria-label="프로젝트">
  <div class="row" data-poster="/img/matsuyama.jpg">
    <a class="item" href="#/matsuyama">
      <span class="title"><span class="name">MATSUYAMA<sup>1</sup></span></span>
      <span class="meta">영상 2024</span>
    </a>
    <div class="panel"><div>한 줄 설명</div></div>  <!-- 터치 전용 인라인 패널 -->
  </div>
  <!-- 행 반복 -->
</nav>
<div class="pk" id="pk" aria-hidden="true"></div>
```

```css
:root{--paper:#e9e9e4;--ink:#141414;--ink2:#4f545a;--line:#c9c9c2;--head:64px;
  --row:clamp(58px,calc((100svh - var(--head) - 8px)/8),100px);
  --fs:min(calc(var(--row)*1.14),8vw)}  /* 행 높이와 화면 폭 둘 다로 상한 */
.list{display:block}
.row{border-top:1px solid var(--line);position:relative}
.item{display:grid;grid-template-columns:1fr auto;align-items:center;height:var(--row);color:inherit;text-decoration:none;padding:0 24px}
.title{justify-self:start;white-space:nowrap;font:800 var(--fs)/.86 "Anybody","Arial Narrow",sans-serif;letter-spacing:-.01em}
.name{display:inline-block;font-stretch:100%;transition:font-stretch .55s cubic-bezier(.2,.7,.2,1)}
.meta{font-size:15px;color:var(--ink2);font-variant-numeric:tabular-nums}
.row.on .name{font-stretch:var(--s)}                 /* --s는 measure()가 채운다 */
.list.has-on .row:not(.on) .title{opacity:.2}
.title{transition:opacity .3s}
.panel{display:grid;grid-template-rows:0fr;transition:grid-template-rows .4s}
.panel>div{overflow:hidden;padding:0 24px}
.row.open .panel{grid-template-rows:1fr}
.row.open .panel>div{padding-bottom:16px}
.pk{position:fixed;left:0;top:0;z-index:4;width:clamp(220px,23vw,360px);aspect-ratio:16/10;
  background:#ccc center/cover;pointer-events:none;opacity:0;transition:opacity .2s;will-change:transform}
.pk.on{opacity:1}
.item:focus-visible{outline:3px solid var(--ink);outline-offset:-3px}
@media (max-width:700px){.name,.row.on .name{font-stretch:62%}}  /* 모바일은 압축, 폭 변화 없음 */
```

```js
/* 전제: 스티키 헤더가 .bar. 없으면 top을 8로 둔다 */
const $=(s,r=document)=>r.querySelector(s), list=$('#list'), rows=[...list.children], pk=$('#pk');
const RM=matchMedia('(prefers-reduced-motion: reduce)').matches, MAX=150, clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
let input='mouse';                                    // 'touch'면 hover 계열을 모두 끈다
const canExpand=()=>input==='mouse'&&matchMedia('(hover:hover) and (pointer:fine)').matches&&innerWidth>700;

/* 폭 측정: 늘리기 전 폭(소수 px 그대로)으로 .title을 고정하고, 메타 열 앞까지 가는 최대 stretch를 구한다 */
function measure(){
  for(const row of rows){
    const title=$('.title',row),name=$('.name',row),meta=$('.meta',row);
    name.style.transition='none';name.style.fontStretch='';title.style.width='';
    const rest=parseFloat(getComputedStyle(name).fontStretch)||100;
    const w0=name.getBoundingClientRect().width;                       // 반올림하지 않는다
    const avail=meta.getBoundingClientRect().left-title.getBoundingClientRect().left-24;
    let s=rest;
    if(canExpand()&&avail>w0){
      name.style.fontStretch=MAX+'%';
      if(name.getBoundingClientRect().width<=avail) s=MAX;
      else{let lo=rest,hi=MAX;for(let i=0;i<8;i++){const m=(lo+hi)/2;name.style.fontStretch=m+'%';
        if(name.getBoundingClientRect().width<=avail) lo=m; else hi=m;} s=lo;}
    }
    name.style.fontStretch='';name.style.transition='';
    title.style.width=w0+'px';row.style.setProperty('--s',s+'%');
  }
}
document.fonts.ready.then(measure);addEventListener('resize',()=>{clearTimeout(measure.t);measure.t=setTimeout(measure,100)});

/* 활성 행 */
let active=null;
function setActive(row){
  if(row===active) return; active?.classList.remove('on'); active=row;
  list.classList.toggle('has-on',!!row); row?.classList.add('on');
  if(row&&input==='mouse'){pk.style.backgroundImage=`url("${row.dataset.poster}")`;pk.classList.add('on');kick()} else pk.classList.remove('on');
}

/* 커서 미리보기: lerp, 마우스 전용, 수렴하면 정지 */
const cur={x:0,y:0},P={x:0,y:0,raf:0,last:0};
function target(){
  const w=pk.offsetWidth,h=pk.offsetHeight,r=active.getBoundingClientRect(),top=$('.bar').offsetHeight+8;
  let y=r.bottom+14; if(y+h>innerHeight-8) y=r.top-14-h;     // 아래, 자리 없으면 위
  return {x:clamp(cur.x+28,8,innerWidth-w-8),y:clamp(y,top,innerHeight-h-8)}; // 스티키 헤더 아래로
}
function kick(){if(!P.raf&&!document.hidden){P.last=performance.now();P.raf=requestAnimationFrame(tick)}}
function tick(t){
  P.raf=0; if(!active||document.hidden) return;
  const g=target(),k=RM?1:1-Math.exp(-Math.min(50,t-P.last)/1000*11);P.last=t;
  const dx=g.x-P.x,dy=g.y-P.y; P.x+=dx*k;P.y+=dy*k;
  pk.style.transform=`translate3d(${P.x}px,${P.y}px,0)`;
  if(Math.abs(dx)>.15||Math.abs(dy)>.15) P.raf=requestAnimationFrame(tick); // 정착하면 멈춘다
}
list.addEventListener('pointermove',e=>{
  if(e.pointerType==='touch') return; input='mouse'; cur.x=e.clientX;cur.y=e.clientY;
  const row=e.target.closest('.row'); if(row&&!active){P.x=cur.x+28;P.y=row.getBoundingClientRect().bottom+14} // 첫 진입은 그 자리에서 시작
  setActive(row); if(row) kick();
});
list.addEventListener('pointerleave',e=>{if(e.pointerType!=='touch') setActive(null)});
list.addEventListener('focusin',e=>{if(e.target.matches(':focus-visible')){cur.x=innerWidth-pk.offsetWidth-40;setActive(e.target.closest('.row'))}});
list.addEventListener('focusout',()=>setActive(null));

/* 터치: 첫 탭은 행 안 패널을 펴고, 같은 행을 한 번 더 누르면 이동. 누른 행은 손가락 아래에 둔다 */
list.addEventListener('pointerdown',e=>{if(e.pointerType==='touch'){input='touch';pk.classList.remove('on');measure()}});
list.addEventListener('click',e=>{
  const row=e.target.closest('.row'); if(!row||input!=='touch'||row.classList.contains('open')) return;
  e.preventDefault();
  const top0=row.getBoundingClientRect().top, prev=$('.row.open',list);
  if(prev){prev.querySelector('.panel').style.transition='none';prev.classList.remove('open')}
  row.classList.add('open');
  const dy=row.getBoundingClientRect().top-top0; if(dy) scrollBy({top:dy,behavior:'instant'}); // 접힌 높이만큼 보정
  if(prev) requestAnimationFrame(()=>prev.querySelector('.panel').style.transition='');
});
document.addEventListener('keydown',e=>{if(e.key==='Escape') $('.row.open',list)?.classList.remove('open')});
```

## 조절 값

| 값 | 권장 | 이유 |
|---|---|---|
| 글자 크기 | `min(행 높이 × 1.14, 8vw)` | 행 높이만 쓰면 820×1180에서 134.5px가 되어 6행이 잘렸다. 폭 상한 후 820에서 66px로 8행이 모두 들어왔다(`8vw`는 이 측정에서 역산한 시작점) |
| 평상시 `font-stretch` | 데스크톱 100%, 모바일 62% | 모바일에서는 62%로 압축해야 이름 8개가 한 줄에 들어왔다 |
| 최대 stretch | 150% (Anybody의 wdth 상한) | 폰트 축 범위가 상한이다. 메타 열에 닿는 이름은 이분 탐색이 줄인다(POLITIC GRAPH 144.5~148.6%) |
| 이분 탐색 횟수 | 8회 | 150%와 62% 사이를 8번 쪼개면 0.5% 미만으로 좁혀진다(계산) |
| 메타와의 여유 | 24px | 프로토타입이 쓴 값. 다른 간격은 시험하지 않았으니 시작점으로 본다 |
| 미리보기 폭 | `clamp(220px, 23vw, 360px)`, 16:10 | 프로토타입 값 |
| lerp | `1 - exp(-dt × 11)` | 프레임 속도와 무관한 감쇠. 11은 AltoLab 분석에서 가져온 값 |
| 정지 판정 | 남은 거리 0.15px 미만 | 그 아래는 눈에 안 띈다 |
| 모바일 행 높이 | 66px 이상 | 터치 대상 44px 이상으로 고친 값 |
| 보조 글자색 | `#4f545a` | `#6a6a64`는 종이색 위에서 4.47:1로 AA 4.5 미달이었다 |

## 대체 동작

- 터치: 폭을 바꾸지 않는다. 첫 탭은 행 아래 패널(포스터, 한 줄 설명, "자세히 보기")을 펴고, 같은 행을 한 번 더 누르면 이동한다. 다른 행을 누르면 선택이 옮겨 가고, 목록 밖을 누르거나 Esc를 누르면 접는다. 390 터치 에뮬레이션에서 첫 탭은 hash 불변, 두 번째 탭은 상세로 이동했다.
- 키보드: `:focus-visible`이면 hover와 같은 효과를 낸다. 미리보기는 커서가 없으므로 화면 오른쪽에 고정한다.
- 움직임 줄이기: lerp의 `k`를 1로 둬 즉시 위치로 간다. 폭 전환 transition은 CSS에서 끈다. 정보는 그대로다.
- JS 없음: 목록이 일반 `<nav>` 링크이므로 그대로 읽히고 이동된다. 이름 폭 고정과 stretch는 `measure()`가 돌아야 생기므로 평상시 폭으로 보인다. 큰 글자는 CSS `min()`만으로 폭 상한이 걸린다.

## 성능

- rAF는 미리보기 하나뿐이다. 목표에 수렴하면 멈추고, `pointermove`가 오면 다시 시작한다. `document.hidden`이면 돌지 않는다.
- 프로토타입은 30fps 상한을 걸지 않았다. 움직일 때만 돌기 때문이다.
- 미리보기 이미지는 마우스가 처음 목록에 들어올 때 요청한다(첫 로드 이미지 0장). 인라인 패널 이미지는 `loading="lazy"`.
- `measure()`는 리사이즈(100ms 디바운스)와 폰트 로드 뒤에만 돈다. 호버 중에는 재지 않는다.
- 인트로 애니메이션이 `font-stretch`를 움직이는 동안에는 폭이 틀리게 재어진다. 인트로를 쓰면 끝난 뒤로 미룬다.

## 자주 생기는 문제

- 세로형 태블릿(820×1180)에서 이름이 잘리고 메타가 사라짐 → 글자 크기가 행 높이에서만 계산됨 → `min(행 높이 × 1.14, 8vw)`처럼 폭 상한을 둔다. 프로토타입 최종본은 가장 긴 이름과 메타의 폭을 재어 `--row`를 줄였다(820에서 66px, 1024×1366에서 77px).
- hover하면 이웃 행의 글자가 움직임 → `.title` 박스가 stretch와 함께 늘어남 → 늘리기 전 폭을 `getBoundingClientRect().width` 그대로(반올림하지 않는다) 고정한다. 1440×900에서 8행 hover와 Tab 9번으로 비교한 최대 차이가 0px였다.
- 넓어진 이름이 메타 열에 닿음 → 최대 stretch가 이름마다 다름 → `avail`을 재고 이분 탐색한다. 820에서 이름 오른쪽 655 < 메타 680이었다.
- 포커스 미리보기가 스티키 헤더 밑에 가려짐 → y를 행 기준으로만 계산 → `max(헤더 하단 + 8, y)`로 clamp. 820×640에서 8행 모두 미리보기 top ≥ 72(헤더 64)였다.
- 터치로 선택을 바꾸면 눌러 둔 행이 손가락 밑에서 약 300px 튐 → 위 패널이 접히며 행이 올라감 → 이전 패널을 transition 없이 접고 `scrollBy`로 top 차이만큼 보정한다. 측정 711→711. 문서가 짧아 스크롤할 수 없으면 보정이 안 된다.
- 한글 제목에 stretch를 주면 효과가 없고 폰트가 섞여 보임 → 라틴 디스플레이 폰트에는 한글 글리프가 없어 fallback으로 그려짐 → 아래 "한글 제목" 참고.
- 상세의 반투명 보조 글자 대비 부족 → 어두운 배경에 `opacity .6~.7`을 쓰면 3.0~3.9:1 → 불투명도를 올리거나 색을 직접 지정한다(리뷰 측정 3.26~3.92:1, 수정 후 값은 추정 4.5 이상).

한글 제목: Anybody 같은 가변 디스플레이 폰트는 라틴 전용이다. 한글 이름은 Pretendard 800~900으로 그리고 `font-stretch` 확장은 걸지 않는다(축이 없다). 한글 행은 폭 고정이 필요 없고, 반응은 띠·불투명도·미리보기로 준다. 프로토타입은 행에 `titleEn`을 쓰고 한글 제목은 미리보기 카드와 상세에 뒀다. 한글 폭은 라틴 대문자보다 넓으므로 글자 크기 상한도 한글 기준으로 다시 잰다.

## 확인할 것

1. 1440×900에서 행마다 hover하며 모든 `.title`·`.meta`의 x/y/w/h를 기준값과 비교해 최대 차이 0px. `getBoundingClientRect()`로 잰다.
2. 820×1180과 1024×1366에서 가장 긴 이름과 메타의 오른쪽 끝이 `innerWidth` 안이고 `scrollWidth === innerWidth`.
3. 펼친 이름의 오른쪽 끝이 메타의 왼쪽 − 24px 이내. 가장 긴 이름으로 본다.
4. 마우스를 멈추고 1초 뒤 `requestAnimationFrame` 호출이 없다(`rAF` 래핑해서 센다).
5. 스티키 헤더가 있으면 키보드 포커스 미리보기 top이 헤더 하단 이상.
6. 390 터치 에뮬레이션: 첫 탭에 hash 불변, 두 번째 탭에 이동, 다른 행을 눌러도 눌린 행 top 변화 ≤1px.
7. 보조 글자 대비 4.5:1 이상(종이색 바탕 위 `--ink-2`).

## 프레임워크로 옮길 때

- 목록은 서버 컴포넌트로 링크까지 렌더하고, 호버·측정·미리보기는 `'use client'` 래퍼 하나에 둔다. `<nav>` 링크 마크업은 JS가 없어도 남아야 한다.
- `measure()`는 `useLayoutEffect`에서 `document.fonts.ready` 뒤와 리사이즈에 돌리고, 정리에서 타이머·rAF·`resize`·`pointermove` 리스너를 해제한다. `next/font`로 폰트를 쓰면 로드 완료 시점을 `fonts.ready`로 기다린다.
- 폭 고정은 DOM에 직접 쓴 `style.width`이므로 React 리렌더가 덮어쓰지 않게 `ref`로 다루고 `style` prop에 넣지 않는다.
- 이동은 `<Link>`로 하고, 터치 첫 탭만 `onClick`에서 `preventDefault()`한다.
