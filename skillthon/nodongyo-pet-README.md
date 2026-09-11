# 노동요정 친구 공유용 프로토타입

엘모와 치이카와 우사기 중 하나를 골라 현재 곡과 작업 상태를 보여주는 로컬 데모다.
두 캐릭터 이미지는 HTML 안에 들어 있으므로 별도 이미지 파일이 필요 없다.

## 실행

macOS에서 `nodongyo-pet-start.command`를 더블 클릭한다. 처음 실행이 차단되면 파일을 우클릭하고
`열기`를 선택한다. 브라우저가 열리면 `세션 시작`을 눌러야 음악이 재생된다.

터미널에서 직접 실행하려면 압축을 푼 폴더에서 다음 명령을 사용한다.

```bash
python3 -m http.server 8766 --bind 127.0.0.1
```

그다음 `http://127.0.0.1:8766/nodongyo-pet-prototype.html`을 연다.

## 놀아보기

- `ELMO`, `USAGI`: 펫 스킨을 바꾼다.
- `AUTO`: 실제 플레이어 상태를 따라간다.
- 상태 선택 메뉴: `질문 도착`, `완료`, `오류`, `회복 중` 같은 모션을 미리 본다.
- URL 예시: `?pet=usagi&state=question`
- 개발자 콘솔: `window.nodongyoPet.setState('done')`, `window.nodongyoPet.setSkin('elmo')`

## 범위와 이미지 출처

친구들과 기능과 분위기를 확인하기 위한 비상업 로컬 프로토타입이다. 공개 스킬 패키지에는 이
캐릭터 이미지가 포함되지 않는다.

- Elmo character © Sesame Workshop. Prototype cutout source: https://www.pngaaa.com/detail/827808
- Usagi / Chiikawa character © Nagano / Chiikawa Production Committee. Prototype source:
  https://item.rakuten.co.jp/kokemomo/puchiteru_dhiikawa_parts/

