#!/usr/bin/env python3
"""derive_palette.py 자체 검사. 실행: python3 test_derive_palette.py (실패하면 AssertionError)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from derive_palette import (DARK_INK, LARGE, TEXT, contrast, derive, hex_to_rgb, main,  # noqa: E402
                            oklch_hex, rgb_to_oklch, to_css, worst)


def near(a, b, tol=0.05):
    return abs(a - b) <= tol


# 1. WCAG 공식 자체
assert near(contrast("#FFFFFF", "#000000"), 21.0, 1e-9)
assert near(contrast("#777777", "#777777"), 1.0, 1e-9)
assert contrast("#2C2A72", "#FFFFFF") == contrast("#FFFFFF", "#2C2A72")

# 2. 바르셀로나 es 테마 주석값(themes.css)과 대조. 주석은 소수 한 자리
assert round(contrast("#2C2A72", "#FFFFFF"), 1) == 12.5, contrast("#2C2A72", "#FFFFFF")   # 라이트 key 흰 글자
assert round(contrast("#5D59D6", "#FFFFFF"), 1) == 5.4, contrast("#5D59D6", "#FFFFFF")    # 다크 key 흰 글자
assert near(contrast("#B9B6FF", "#211E31"), 8.65, 0.01)  # 다크 key-ink, 종이 면. 주석은 8.7 이지만 실제 8.649
assert round(contrast("#B3261E", "#FFFDFB"), 1) == 6.4, contrast("#B3261E", "#FFFDFB")    # warn, 흰 종이 면
assert contrast("#56526E", "#FFFDFB") >= 5.6  # gray-600: 유리·종이 위 보조 글자 하한

# 3. OKLCH 왕복은 hex 를 그대로 돌려준다
for h in ("#2C2A72", "#5D59D6", "#FFD27A", "#1F8A4C", "#000000", "#FFFFFF", "#808080"):
    assert oklch_hex(*rgb_to_oklch(hex_to_rgb(h))) == h, h

# 4. 어두운 키: 그대로 쓰고 흰 글자, key-ink 도 키 그대로
d = derive("#2C2A72", signals={"warn": "#B3261E"})
L, Dk = d["light"], d["dark"]
lb, db = [d["page"], d["paper"]], [d["page_dark"], d["paper_dark"]]
assert L["key"] == "#2C2A72" and L["key-on"] == "#FFFFFF" and L["key-ink"] == "#2C2A72"
assert contrast(Dk["key"], Dk["key-on"]) >= TEXT
assert worst(Dk["key"], db) >= LARGE           # 다크 면에서 채운 key 가 보인다
assert worst(Dk["key-ink"], db) >= DARK_INK
kh = rgb_to_oklch(hex_to_rgb("#2C2A72"))[2]
for v in (Dk["key"], Dk["key-ink"]):           # hue 는 지킨다
    assert abs(rgb_to_oklch(hex_to_rgb(v))[2] - kh) < 4, v
assert d["floor"]["면"] is not None and d["floor"]["오브·배경"] >= d["floor"]["면"]

# 5. 너무 밝은 키(노랑): 위 글자는 먹색, key-ink 는 4.5:1 까지 내리고, 칩 테두리 경고가 뜬다
d = derive("#FFD27A")
assert d["light"]["key-on"] != "#FFFFFF" and contrast("#FFD27A", d["light"]["key-on"]) >= TEXT
assert worst(d["light"]["key-ink"], [d["page"], d["paper"]]) >= TEXT
assert contrast(d["key_for_white"], "#FFFFFF") >= TEXT
assert any("테두리" in n for n in d["notes"])

# 6. 너무 어두운 키: 다크에서 밝혀서 3:1 을 넘긴다
d = derive("#0A0A14")
assert worst(d["dark"]["key"], [d["page_dark"], d["paper_dark"]]) >= LARGE
assert contrast(d["dark"]["key"], d["dark"]["key-on"]) >= TEXT

# 7. 중간 톤 키(흰 글자 3.7:1 쯤인 파랑): 흰 글자를 원하면 내린 key 를 알려 준다
d = derive("#3B82F6")
assert contrast("#3B82F6", d["light"]["key-on"]) >= TEXT
assert contrast(d["key_for_white"], "#FFFFFF") >= TEXT

# 8. 먹색 단계는 어두운 쪽부터 대비가 줄고, 900 은 본문으로 충분하다
d = derive("#2C2A72")
r = [contrast(d["ink"][k], d["page"]) for k in (900, 800, 700, 600, 500, 400)]
assert r == sorted(r, reverse=True) and r[0] >= 15

# 9. 파스텔이 신호 hue 에 붙으면 경고한다(노랑 키 부채꼴은 붉은 warn 에 닿는다)
d = derive("#FFD27A", signals={"warn": "#B3261E"})
assert any("신호로 읽힐" in n for n in d["notes"])
d = derive("#2C2A72", hues=[200, 260, 300], signals={"warn": "#B3261E"})
assert not any("신호로 읽힐" in n for n in d["notes"])

# 10. 먹색을 키로 쓰면(fc-market) 다크에서 거의 흰 먹색으로 뒤집고 위 글자는 어두운 색
d = derive("#1A1D2B")
assert d["dark"]["key"] == d["ink_dark"][900] and d["dark"]["key-on"] != "#FFFFFF"
assert contrast(d["dark"]["key"], d["dark"]["key-on"]) >= TEXT

# 11. 범주색(치이카와 할 일 종류 넷): -ink 는 면 위 4.5:1, 띠 안·서로 30° 이상이면 경고 없음
CATS = {"weed": "#AFDA97", "study": "#FDB0D4", "hunt": "#FBBB87", "play": "#C0C5FF"}
d = derive("#3A2F2C", hues=[135, 350, 60, 280, 220], categories=CATS)
assert set(d["categories"]) == set(CATS)
for name, (fill, c_ink, c_ink_d) in d["categories"].items():
    assert fill == CATS[name]
    assert worst(c_ink, [d["page"], d["paper"]]) >= TEXT, name
    assert worst(c_ink_d, [d["page_dark"], d["paper_dark"]]) >= TEXT, name
assert not any("범주" in n for n in d["notes"]), d["notes"]
# 경고가 뜨는 경우: 서로 붙은 hue, 띠 밖 채도, 신호와 같은 계열, 개수 초과
d = derive("#3A2F2C", categories={"a": "#AFDA97", "b": "#B8DA97"})
assert any("30° 이상" in n for n in d["notes"])
d = derive("#3A2F2C", categories={"loud": "#FF0000"})
assert any("띠" in n for n in d["notes"])
d = derive("#3A2F2C", signals={"warn": "#C2352B"}, categories={"red": "#FDB0B0"})
assert any("상태로 읽힌다" in n for n in d["notes"])
d = derive("#3A2F2C", categories={f"c{i}": oklch_hex(0.85, 0.08, i * 50) for i in range(7)})
assert any("7개" in n for n in d["notes"])

# 12. 정체성 배경(--backdrop)이 진하면 글자 하한이 올라간다
plain = derive("#3A2F2C", hues=[135, 350])["floor"]["오브·배경"]
withbg = derive("#3A2F2C", hues=[135, 350], backdrops=["#9FD07F"])["floor"]["오브·배경"]
assert withbg > plain, (plain, withbg)

# 13. 라이트만: 다크 블록이 없고 color-scheme 은 light, 범주 토큰은 나온다
css = to_css(derive("#3A2F2C", categories=CATS), light_only=True)
assert "@media (prefers-color-scheme: dark)" not in css and "color-scheme: light;" in css
assert "--cat-weed-ink:" in css and "보조 글자 하한" in css
assert "@media (prefers-color-scheme: dark)" in to_css(derive("#3A2F2C"))

# 14. 정체성 배경을 주면 범주 -ink 는 그 배경 위에서도 4.5:1 (치이카와 2차: 종이 기준만이면 3.2–3.9:1)
SKY, GRASS = "#D6ECF7", "#BFE0AC"
CATS2 = {"weed": "#A2D488", "study": "#F6B3C4", "hunt": "#F5AB73", "play": "#C3B5F0"}
d = derive("#3A2F2C", categories=CATS2, backdrops=[SKY, GRASS])
for name, (_, c_ink, _) in d["categories"].items():
    assert worst(c_ink, [d["page"], d["paper"], SKY, GRASS]) >= TEXT, name
paper_only = derive("#3A2F2C", categories=CATS2)["categories"]["weed"][1]
assert worst(paper_only, [SKY, GRASS]) < TEXT  # 배경을 안 주면 예전처럼 종이 기준이라 모자란다
css = to_css(d, light_only=True)
assert "배경 위" in css

# 15. 오브를 안 쓰는 구성: 무채색 키 확인이 안 뜨고 오브 토큰도 없다
for d in (derive("#3A2F2C", backdrops=[SKY]), derive("#3A2F2C", orbs=False)):
    assert not any("무채색" in n for n in d["notes"]) and d["pastels"] == []
    assert "--orb-alpha" not in to_css(d)
assert any("무채색" in n for n in derive("#3A2F2C")["notes"])          # 오브 구성이면 그대로 뜬다
assert derive("#3A2F2C", hues=[135], backdrops=[SKY])["pastels"]     # hue 를 주면 오브를 쓴다
assert list(derive("#3A2F2C", orbs=False)["floor"]) == ["면"]

# 16. 잘못된 입력은 종료 코드 2
assert main(["#12"]) == 2 and main(["check", "#fff"]) == 2

print("ok: derive_palette 자체 검사 통과")
