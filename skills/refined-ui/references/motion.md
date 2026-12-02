# 모션

안무, 스크롤 등장, 이징 고르는 법은 `animation-systems`. 여기는 토큰과 지킬 선만 둔다.

## 토큰

```css
:root {
  --dur-1: 120ms;  /* 누름 */
  --dur-2: 200ms;  /* 손잡이·알약 이동, 색 변화, 사라짐 */
  --dur-3: 320ms;  /* 등장, 펼침, 놓을 때 복귀 */
  --dur-slow: 700ms; /* 상태가 바뀔 때 배경 빛 교차 */
  --ease-out: cubic-bezier(0.2, 0.8, 0.2, 1);
  --ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1); /* 더 단정한 쪽. 둘 중 하나만 고른다 */
  --ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1); /* 손을 뗄 때 복귀에만 */
}
```

## 원칙

- **transform 과 opacity 만 움직인다.** 예외는 펼침의 `grid-template-rows: 0fr → 1fr`, 막대
  조각의 `flex-grow`, 버튼의 `background-color` 정도로 좁힌다. `transition: all` 은 쓰지 않는다.
- **가장 큰 움직임은 하나.** 상태나 탭이 바뀔 때 배경 빛을 opacity 로 700ms 교차시키는 것.
  다른 장식 모션은 두지 않는다.
- **블러를 움직이지 않는다.** 유리 뒤의 오브 크기를 바꾸면 매 프레임 배경 블러를 다시 그린다.
  숨쉬기가 필요하면 좁은 화면에서는 opacity 로만 한다.
- 꺼진 층은 페이드가 끝난 뒤 `visibility: hidden` 으로 빼서 안 보이는 블러를 합성하지 않는다.
  `transition: opacity var(--dur-slow) ease-out, visibility 0s linear var(--dur-slow)`.

## 패턴

| 무엇 | 값 |
|---|---|
| 누름 | `scale(.96–.97)` + `brightness(.92)`(다크 1.15), `--dur-1` ease-out. 뗄 때 `--dur-3` spring |
| 비활성 | opacity .4, 누름 없음 |
| 호버 | 바탕 틴트만(ink-50 또는 흰 50%). 들어 올리지 않는다 |
| 등장 | opacity 0 + 아래 8–12px 에서 제자리, `--dur-3`. 목록은 40ms 간격 |
| 사라짐 | 등장보다 빠르게 `--dur-2` |
| 펼침 | `grid-template-rows` `--dur-3`, 쉐브론 `rotate(180deg)`. 닫힌 내용에 `inert` |
| 고른 표시 이동 | 탭 밑줄·세그먼트 손잡이가 `--dur-2` 로 미끄러진다 |
| 결과 공개 | 처음 나올 때 한 번만. 같은 값이 다시 그려질 때는 움직이지 않는다 |
| 성공·실패 순간 | 테두리 빛이 한 번 번졌다 가라앉는다(2.4–2.6s). 못 들어가면 짧게 흔들린다 |

## reduced-motion

`prefers-reduced-motion: reduce` 면 이동·크기 변화·숨쉬기·흔들림을 끈다. 색과 투명도 변화만
`--dur-1` 로 짧게 남긴다. 전역 미디어쿼리와 컴포넌트의 `motion-reduce:` 를 둘 다 쓴다.
