# 작업 벽

- 쓰는 곳: 시각물이 좋은 프로젝트 몇 개를 끌어서 둘러보게 하는 모음 화면
- 역할: 탐색 / 정체성 (놀이 성격)
- 비용: 상 (코드 약 110줄, 입력 처리가 많다, 포스터 이미지 품질에 전적으로 의존)
- 출처: AltoLab 홈의 지구본(https://altolab.ai/)은 WebGL이 아니라 DOM + CSS 3D였다. `app.js`·`styles.css` 소스로 `place()` 수식, 풀링, 관성 0.935, 탭 판정을 확인했고 프로토타입으로 같은 구조를 구현해 1440×900·390×844에서 측정했다.

## 원리

포스터를 평면 격자에 놓고 중심에서 멀수록 곡면 위로 말아 올린다. 평면 거리 `s`를 각 `a = s / R`로 바꾸고 `x = R·sin a`, `z = R·(cos a − 1)`로 배치하면 가장자리는 뒤로 물러나고 `rotateY(a)`로 안쪽을 본다. 3D 엔진 없이 `perspective` + `preserve-3d`와 `transform`만으로 된다.
화면에 보이는 칸만 DOM으로 만든다. 칸 키로 `Map`에 두고, 밖으로 나간 노드는 프로젝트별 풀에 되돌린다. 노드가 프로젝트에 묶여 있어 재사용해도 이미지가 깜박이지 않는다.
멀수록 벽 색으로 흐려져 시선이 가운데로 모인다. 이 장면은 이미지가 좋고 프로젝트가 많지 않을 때(8개 안팎) 맞다. 이름으로 찾는 일에는 약하므로 반드시 일반 목록과 짝으로 둔다.

## 최소 구현

```html
<div class="wall" id="wall" tabindex="0" role="group" aria-label="작업 벽. 방향키로 이동하고 Enter로 엽니다"><canvas id="glow" aria-hidden="true"></canvas><div class="world" id="world" aria-hidden="true"></div></div>
<div class="peek" id="peek" aria-hidden="true"></div>
<nav class="plain" id="plain" aria-label="프로젝트 목록"></nav>
```

```css
.wall{position:fixed;inset:0;overflow:hidden;background:#d9dad5;perspective:1250px;touch-action:none;cursor:grab;user-select:none}
.wall:active{cursor:grabbing}
.wall:focus{outline:none}.wall:focus-visible{outline:3px solid #ff4b1f;outline-offset:-3px}
#glow{position:absolute;inset:0;width:100%;height:100%}                 /* 1/8 해상도를 늘려 그린다 */
.world{position:absolute;left:50%;top:50%;transform-style:preserve-3d}
.tile{position:absolute;left:0;top:0;will-change:transform}
.card{position:relative;padding:6px;background:#f5f4f0;box-shadow:0 10px 24px rgba(20,22,26,.18);transition:transform .25s}
.card img{display:block;width:100%;height:auto;aspect-ratio:16/10;object-fit:cover;pointer-events:none}
.fog{position:absolute;inset:0;background:#d9dad5;opacity:0;pointer-events:none}
.lbl{padding-top:8px;font-weight:700}
.tile.hot .card{transform:scale(1.04)}
.tile.hot .fog{opacity:0!important}
.wall:focus-visible .tile.hot .card{outline:3px solid #ff4b1f;outline-offset:6px}
.peek{position:fixed;top:0;left:0;z-index:3;width:260px;padding:14px;background:#f5f4f0;opacity:0;pointer-events:none;transition:opacity .15s}
.peek.on{opacity:1}
.plain{position:fixed;left:8px;bottom:8px;z-index:2;display:flex;gap:8px;transform:translateY(200%)}
.plain:focus-within{transform:none}                                     /* 포커스가 들어오면 보인다 */
.plain a{padding:12px;background:#f5f4f0;color:inherit}
```

```js
const svg=c=>`data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 10"><rect width="16" height="10" fill="${c}"/></svg>`)}`;
const items=[['matsuyama','마쓰야마','#f2b705'],['politic','정치 그래프','#2a66a5'],['squad','스쿼드 타임','#d2542a'],['reels','도레미 릴스','#6164d2'],['gacha','카드 갸챠','#2c8a5b'],['letterbox','레터박스','#8a4fa0'],['tactics','전술판','#737572'],['channy','채니 지도','#c0396b']]
  .map(([id,title,color])=>({id,title,poster:svg(color)}));
const N=items.length, $=id=>document.getElementById(id), wall=$('wall'), world=$('world'), peek=$('peek'), glow=$('glow'), g2=glow.getContext('2d');
const clamp=(v,a,b)=>v<a?a:v>b?b:v, RM=matchMedia('(prefers-reduced-motion: reduce)').matches, FINE=matchMedia('(hover:hover) and (pointer:fine)');
$('plain').innerHTML=items.map(p=>`<a href="#/p/${p.id}">${p.title}</a>`).join('');   // 평범한 경로

let vw,vh,W,PX,PY,Rx,Ry,P=1250; const scroll={x:0,y:0}, vel={x:0,y:0};
function measure(){vw=innerWidth;vh=innerHeight;const m=vw<720;W=m?Math.min(vw*.64,300):clamp(vw*.24,240,400);
  PX=W*(m?1.1:1.2);PY=W*.625+46+(m?30:54);Rx=vw*(m?1.35:.82);Ry=vh*(m?1.5:1.15);wall.style.perspective=(m?1000:1250)+'px';P=m?1000:1250;
  glow.width=Math.ceil(vw/8);glow.height=Math.ceil(vh/8);dirty=true}

/* 풀: 칸 키 → 레코드(live), 프로젝트별 놀고 있는 노드(pools). 노드가 프로젝트에 묶여 재사용해도 이미지가 깜박이지 않는다 */
const live=new Map(), pools={}; let stamp=0,made=0;
function acquire(p){const rec=(pools[p.id]||(pools[p.id]=[])).pop();if(rec){rec.el.style.display='';return rec}
  const el=document.createElement('div');el.className='tile';el.dataset.id=p.id;el.style.width=W+'px';
  el.innerHTML=`<div class="card"><img alt="" width="1600" height="1000" draggable="false" loading="${made++<8?'eager':'lazy'}" src="${p.poster}"><div class="fog"></div></div><div class="lbl">${p.title}</div>`;
  world.append(el);return{el,fog:el.querySelector('.fog'),lbl:el.lastChild,id:p.id,stamp:0,rr:9}}
const release=r=>{r.el.classList.remove('hot');r.el.style.display='none';pools[r.id].push(r)};

let dirty=true,center=null;
function render(){dirty=false;stamp++;let best=9;
  const hx=vw*.75+W,hy=vh*.75+W*.625,c0=Math.floor((scroll.x-hx)/PX),c1=Math.ceil((scroll.x+hx)/PX),r0=Math.floor((scroll.y-hy)/PY)-1,r1=Math.ceil((scroll.y+hy)/PY)+1;
  for(let c=c0;c<=c1;c++)for(let r=r0;r<=r1;r++){
    const gx=c*PX,gy=r*PY+((c&1)?PY/2:0),a=(gx-scroll.x)/Rx,b=(gy-scroll.y)/Ry;   // 평면 거리 → 각
    if(Math.abs(a)>1.2||Math.abs(b)>1.2) continue;
    const x=Rx*Math.sin(a),y=Ry*Math.sin(b),z=Rx*(Math.cos(a)-1)+Ry*(Math.cos(b)-1),k=P/(P-z);  // 가장자리는 뒤로
    if(Math.abs(x*k)-W*k/2>vw/2+24||Math.abs(y*k)-W*k*.4>vh/2+24) continue;     // 화면 밖은 만들지 않는다
    const key=c*100003+r;let rec=live.get(key);if(!rec){rec=acquire(items[((c+r*3)%N+N)%N]);live.set(key,rec)}
    rec.stamp=stamp;rec.el.style.transform=`translate3d(${(x-W/2).toFixed(2)}px,${(y-W*.4).toFixed(2)}px,${z.toFixed(2)}px) rotateY(${a.toFixed(4)}rad) rotateX(${(-b).toFixed(4)}rad)`;
    const rr=Math.hypot(x*k/(vw/2),y*k/(vh/2)),dim=clamp(rr-.5,0,.82);          // 멀수록 벽 색으로 흐려짐
    rec.fog.style.opacity=dim.toFixed(3);rec.lbl.style.opacity=clamp(1-dim*1.1,.06,1).toFixed(3);rec.rr=rr;
    if(rr<best){best=rr;center=rec}}
  for(const[k,rec]of live) if(rec.stamp!==stamp){live.delete(k);release(rec)}}

/* 루프: 입력이 있을 때만 돈다. 관성·글라이드·흐름 */
let raf=0,last=0,drag=null,glide=null,drifting=false,idleT=0,lastDrift=0,touch=false,hot=null;
const wake=()=>{if(!raf&&!document.hidden){last=performance.now();raf=requestAnimationFrame(frame)}};
function frame(now){raf=0;if(document.hidden) return;const f=Math.min(50,now-last)/16.667;last=now;let active=false;
  if(glide){const k=clamp((now-glide.t)/520,0,1),e=1-Math.pow(1-k,3);scroll.x=glide.x0+(glide.x1-glide.x0)*e;scroll.y=glide.y0+(glide.y1-glide.y0)*e;active=dirty=true;
    if(k>=1){glide=null;highlight(center)}}
  else if(!drag&&Math.abs(vel.x)+Math.abs(vel.y)>.05){scroll.x+=vel.x*f;scroll.y+=vel.y*f;const d=Math.pow(.935,f);vel.x*=d;vel.y*=d;active=dirty=true}  // 관성
  else if(drifting&&!drag){if(now-lastDrift>=33){const dt=now-lastDrift;lastDrift=now;scroll.x+=30*dt/1000;scroll.y+=Math.cos(now/9000)*7*dt/1000;dirty=true} active=true}  // ≈30fps
  if(dirty) render(); if(active||drag) raf=requestAnimationFrame(frame); drawGlow(now)}
function armIdle(){clearTimeout(idleT);drifting=false;if(RM||touch||!FINE.matches) return;idleT=setTimeout(()=>{if(!drag&&!hot&&!glide){drifting=true;wake()}},2000)}

/* 입력: 포인터 캡처 드래그, 탭 판정, 휠, 방향키 */
const tileAt=(x,y)=>document.elementFromPoint(x,y)?.closest('.tile')||null;
wall.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse'&&e.button) return;touch=e.pointerType!=='mouse';
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,sx:e.clientX,sy:e.clientY,t0:e.timeStamp,lt:e.timeStamp,dist:0};vel.x=vel.y=0;glide=null;
  wall.setPointerCapture(e.pointerId);hidePeek();armIdle();wake()});
wall.addEventListener('pointermove',e=>{
  if(drag&&e.pointerId===drag.id){const dx=e.clientX-drag.x,dy=e.clientY-drag.y,dt=Math.max(8,e.timeStamp-drag.lt);
    scroll.x-=dx;scroll.y-=dy;vel.x=vel.x*.5+(-dx*16.667/dt)*.5;vel.y=vel.y*.5+(-dy*16.667/dt)*.5;
    drag.x=e.clientX;drag.y=e.clientY;drag.lt=e.timeStamp;drag.dist=Math.max(drag.dist,Math.hypot(e.clientX-drag.sx,e.clientY-drag.sy));dirty=true;wake()}
  else if(e.pointerType==='mouse'&&FINE.matches){touch=false;armIdle();const t=tileAt(e.clientX,e.clientY);highlight(t&&[...live.values()].find(r=>r.el===t),e)}});
const end=(e,cancel)=>{if(!drag||e.pointerId!==drag.id) return;const d=drag;drag=null;
  if(!cancel&&d.dist<6&&e.timeStamp-d.t0<600){vel.x=vel.y=0;const t=tileAt(e.clientX,e.clientY);if(t){open(t.dataset.id);return}}   // 탭
  if(RM||cancel||e.timeStamp-d.lt>90) vel.x=vel.y=0;armIdle();wake()};                                            // 멈췄다 놓으면 관성 없음
wall.addEventListener('pointerup',e=>end(e,false));wall.addEventListener('pointercancel',e=>end(e,true));
wall.addEventListener('pointerleave',e=>{if(e.pointerType==='mouse'){highlight(null);armIdle()}});
wall.addEventListener('wheel',e=>{e.preventDefault();const m=e.deltaMode===1?24:1;scroll.x+=e.deltaX*m;scroll.y+=e.deltaY*m;vel.x=vel.y=0;glide=null;hidePeek();armIdle();dirty=true;wake()},{passive:false});
wall.addEventListener('keydown',e=>{
  if(e.key==='Enter'&&hot){open(hot.id);return}
  const dx=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0,dy=e.key==='ArrowDown'?1:e.key==='ArrowUp'?-1:0;if(!dx&&!dy) return;e.preventDefault();
  const x1=(glide?glide.x1:scroll.x)+dx*PX,y1=(glide?glide.y1:scroll.y)+dy*PY;vel.x=vel.y=0;highlight(null);armIdle();
  if(RM){scroll.x=x1;scroll.y=y1;dirty=true;render();highlight(center)} else{glide={x0:scroll.x,y0:scroll.y,x1,y1,t:performance.now()};wake()}});
wall.addEventListener('focus',()=>{if(wall.matches(':focus-visible')) highlight(center)});wall.addEventListener('blur',()=>highlight(null));

/* 강조 + peek 패널: 마우스일 때만 커서 반대편, 키보드는 타일 옆 */
function highlight(rec,e){if(hot&&(!rec||rec.id!==hot.id)) hot.el.classList.remove('hot');hot=rec||null;
  if(!hot){hidePeek();return}hot.el.classList.add('hot');const p=items.find(i=>i.id===hot.id);peek.textContent=p.title;
  const r=hot.el.getBoundingClientRect(),right=r.right+12+260<vw;peek.style.transform=`translate(${(e?(e.clientX<vw/2?vw-280:20):right?r.right+12:r.left-272)}px,${clamp(r.top,16,vh-120)}px)`;peek.classList.add('on');drifting=false}
const hidePeek=()=>peek.classList.remove('on');
function open(id){location.hash='#/p/'+id}                                   // 상세는 project-detail 레시피

/* 선택: 1/8 해상도 캔버스 빛 번짐. 가장 가까운 타일 색으로, ≤30fps */
let lastGlow=0;
function drawGlow(now){if(now-lastGlow<32) return;lastGlow=now;const w=glow.width,h=glow.height;g2.fillStyle='#d9dad5';g2.fillRect(0,0,w,h);
  for(let i=0;i<3;i++){const cx=w*(.5+.42*Math.sin(scroll.x*.0007+i*2.3)),cy=h*(.5+.38*Math.cos(scroll.y*.0009+i*1.9)),gr=g2.createRadialGradient(cx,cy,0,cx,cy,w*(.4+.08*i));
    gr.addColorStop(0,'rgba(255,255,252,.4)');gr.addColorStop(1,'rgba(255,255,252,0)');g2.fillStyle=gr;g2.fillRect(0,0,w,h)}}

addEventListener('resize',()=>{measure();render();wake()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden){armIdle();wake()}});
measure();render();drawGlow(performance.now());armIdle();wake();
```

## 조절 값

| 값 | 권장 | 이유 |
|---|---|---|
| 곡률 반경 | `Rx = 0.82vw`, `Ry = 1.15vh` (모바일 `1.35vw`, `1.5vh`) | 곡면이 뚜렷하되 글자가 읽히는 정도로 프로토타입에서 정했다. 작을수록 휘어진다 |
| `perspective` | 데스크톱 1250px, 모바일 1000px | 프로토타입 값 |
| 관성 감쇠 | 프레임당 ×0.935 (`Math.pow(0.935, dt/16.667)`) | AltoLab과 프로토타입에서 같은 값. 프레임 시간으로 환산해 주사율과 무관하게 한다 |
| 탭 판정 | 이동 6px 미만, 600ms 미만 | 프로토타입 값. 그보다 길거나 움직이면 드래그 |
| 멈췄다 놓기 | 마지막 이동 후 90ms 넘으면 관성 0 | 가만히 쥐었다 놓을 때 튀지 않게 |
| 안개 | 투영 중심 거리 − 0.5, 최대 0.82 | 프로토타입 값. 호버·강조 타일은 해제 |
| 방향키 글라이드 | 한 칸 간격, 520ms, 3차 ease-out | 프로토타입 값 |
| 흐름(drift) | 2초 무입력 뒤 시작, 약 30px/s, 33ms 간격 | 프로토타입은 3.2초 램프업을 더했다. 최소 구현은 생략했고 렌더 호출은 1.5초에 45회(30fps)로 측정했다 |
| 캔버스 빛 | 1/8 해상도, 32ms 간격 | 프로토타입 값. DPR과 무관하게 낮은 해상도를 늘려 그린다 |
| 보이는 칸 수 | 1440에서 47개(최소 구현), 프로토타입 43~46개 | 컬링 여유가 후하다. `hx, hy` 계수를 줄이면 줄지만 시험하지 않았다 |

## 대체 동작

- 터치: 드래그와 관성, 탭으로 열기가 같다. peek 패널은 없고(마우스 전용) 칸마다 라벨이 항상 보인다. 흐름은 끈다. 모바일은 카드 폭 64vw로 이웃 열이 가장자리에 걸쳐 보인다.
- 키보드: `#wall`이 `tabindex="0"` 그룹이다. 방향키로 한 칸 이동하면 가운데 타일이 강조되고 Enter로 열린다. 포커스 링은 `:focus-visible`에서 벽 안쪽 3px와 강조 타일 바깥 링으로 보인다. 키보드에는 peek를 타일 옆에 둔다. 마우스를 쓸 때는 링이 없다.
- 움직임 줄이기: 흐름을 시작하지 않고 관성은 0, 방향키는 글라이드 없이 즉시 이동한다. 3초 동안 DOM 변이 0회로 측정했다. 드래그 이동은 그대로 된다.
- JS 없음: 벽은 비어 있고 일반 링크 목록만 남아야 한다. 최소 구현은 짧게 하려고 목록을 JS로 만들었지만 실제로는 HTML에 직접 쓴다. 프로토타입은 정적 `<nav>`를 항상 DOM에 두고 JS가 링크를 가로챘다.

## 성능

- 루프는 입력·글라이드·관성·흐름 중에만 돈다. 정착하면 `requestAnimationFrame`을 걸지 않고, `document.hidden`이면 멈춘다. 상세가 열리면 벽 루프도 정지한다.
- 흐름은 33ms 미만이면 작업을 건너뛴다. 이 상한이 없으면 주사율대로 돈다(처음 구현에서 렌더 호출이 57회/초로 측정됐다).
- 한 번 렌더에 보이는 칸 40여 개의 `transform`을 다시 쓴다. 저사양 실기기 프레임은 측정하지 못했다. 안개 값이 같으면 쓰기를 건너뛰면 줄어든다.
- 이미지는 처음 8장만 `eager`, 나머지는 `loading="lazy"`. 화면에 한 번도 안 들어온 프로젝트는 요청하지 않는다.
- 캔버스는 선택이다. 쓰면 1/8 해상도와 ≤30fps를 지키고, 뺀다고 장면이 무너지지 않는다.
- 곡면 가장자리 글자는 3D 합성 때문에 약간 흐리다. 가운데는 선명하다.

## 자주 생기는 문제

- 방향키로 벽만 움직이고 아무것도 열 수 없음 → 선택 표시가 없음 → 글라이드가 끝나면 가운데 타일을 강조하고 Enter로 연다. `:focus-visible` 링을 반드시 보이게 한다.
- 입력이 없어도 벽이 주사율대로 계속 흐름 → 흐름 루프에 프레임 상한이 없음 → 33ms 간격으로 줄이고, 마우스 전용·무입력 2초 뒤·호버/포커스/터치에서 정지시킨다.
- 터치에서 읽는 사이 누르려던 카드가 움직임 → 터치에도 흐름이 켜짐 → 터치 입력이 한 번이라도 있으면 끈다.
- 키보드로 포커스해도 포커스 링이 안 보임 → 마우스 클릭의 `outline`을 지우려다 `:focus-visible`까지 지움 → `.wall:focus:not(:focus-visible)`만 지운다.
- 모바일 첫 화면에서 또렷한 프로젝트가 3개뿐이고 이름으로 찾을 수 없음 → 벽은 한 화면에 다 못 보여 줌 → 목록 보기를 같은 자리에 두고 모바일 기본으로 삼는다(프로토타입 최종본은 목록이 기본, 벽은 대체 뷰였다).
- "글 준비 중" 같은 비활성 글자 대비 2.79:1 → `opacity: .7`로 흐리게 함 → 색을 직접 지정한다. 본문은 벽 배경 4.87:1, 종이 배경 6.23:1이었다.
- 가장자리 타일에서 상세로 날 때 시작점이 튐 → 3D로 회전한 타일의 바운딩 박스에서 시작 → 알려진 한계. 가운데에 가까운 타일을 먼저 가운데로 글라이드한 뒤 여는 방법이 있으나 시험하지 않았다.
- 포인터가 가장자리에서 벽보다 빨리 움직임 → 원근으로 축소돼 있어 같은 거리가 덜 움직임 → 보정하지 않았다. 알려진 한계.

## 확인할 것

1. 1440×900에서 보이는 칸 수를 센다(`display !== 'none'`인 `.tile`). 50개 안쪽이어야 하고 드래그 뒤에도 총 노드 수가 늘지 않는다.
2. 마우스로 8픽셀씩 끌었다 놓았을 때 관성으로 `scroll.x`가 더 진행하고, 멈췄다 놓으면 진행하지 않는다.
3. 움직임 줄이기 에뮬레이션 후 3초간 `MutationObserver`로 센 변이 0회.
4. 입력 없이 4초 뒤 `render` 호출 횟수를 1.5초 동안 세어 45 안팎(30fps)이어야 한다.
5. ArrowRight → 가운데 타일 `.hot` → Enter → 해시 변경, 포커스 링이 스크린샷에서 보인다.
6. 제자리 클릭(<6px, <600ms)은 열린다(측정). 6px 이상 끌었다 떼면 열리지 않는다(코드 조건, 직접 측정은 안 했다).
7. JS를 끈 상태와 Tab만 쓴 상태 모두에서 모든 프로젝트에 도달한다.

## 프레임워크로 옮길 때

- 칸 노드는 React가 관리하면 입력마다 리렌더가 터진다. 벽 컨테이너만 `'use client'` 컴포넌트로 두고 노드 생성·`transform` 쓰기는 `ref`로 직접 하며, 데이터(프로젝트 배열)만 props로 받는다.
- `useEffect`에서 리스너(`pointer*`, `wheel`, `keydown`, `resize`, `visibilitychange`)와 rAF, `setTimeout`을 모두 정리한다. `wheel`은 `passive: false`여야 하므로 `addEventListener`로 직접 붙인다(React `onWheel`은 passive라 `preventDefault`가 안 된다).
- 상세는 라우트 전환으로 열고, 열리면 벽 루프를 멈춘다(`canRun()` 같은 단일 조건). 닫으면 스크롤 위치와 포커스를 복원한다.
- 일반 목록은 서버 컴포넌트로 렌더해 벽과 같은 데이터에서 나오게 한다.
