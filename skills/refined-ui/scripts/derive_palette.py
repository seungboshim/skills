#!/usr/bin/env python3
"""키컬러 하나에서 key 계열, 물든 먹색 단계, 장식 파스텔, 신호색 글자판을 계산해 CSS 로 낸다.

표준 라이브러리만 쓴다. 대비는 WCAG 2.x 상대 휘도 공식, 색 조정은 OKLCH 의 L 만 움직이고
hue 는 지킨다. sRGB 밖으로 나가면 chroma 를 줄여 안으로 넣는다.

    python3 derive_palette.py '#2C2A72'
    python3 derive_palette.py '#FFD27A' --signal warn=#B3261E --signal ok=#1F8A4C
    python3 derive_palette.py '#2C2A72' --hues 60,10,300,240,270,90   # 컨셉이 정한 오브 hue
    python3 derive_palette.py check '#5D59D6' '#FFFFFF'                # 손으로 고친 값의 대비
    python3 derive_palette.py '#3A2F2C' --category weed=#AFDA97 --category study=#FDB0D4 \
        --backdrop '#E6F4FB' --backdrop '#AFDA97' --light-only           # 범주색, 정체성 배경, 라이트만
"""
import argparse
import math
import sys

TEXT = 4.5   # 본문 글자
LARGE = 3.0  # 큰 글자(24px, 또는 19px 굵게)·아이콘·채운 조작부의 경계
DARK_INK = 7.0  # 다크 면 위 색 글자. 4.5 로 맞추면 탁해 보여서 한 단계 올린다(바르셀로나 손 값 8.7:1)
GLASS_A = 0.6  # 유리 면의 흰색 비율. 두 앱 모두 60%

# 1. 변환 -------------------------------------------------------------------


def hex_to_rgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6 or any(c not in "0123456789abcdefABCDEF" for c in h):
        raise ValueError(f"hex 색이 아닙니다: {h!r}")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#" + "".join(f"{round(min(1, max(0, c)) * 255):02X}" for c in rgb)


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gam(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def luminance(rgb):
    r, g, b = (_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """두 색(hex 또는 rgb 튜플)의 WCAG 대비."""
    a = hex_to_rgb(a) if isinstance(a, str) else a
    b = hex_to_rgb(b) if isinstance(b, str) else b
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def rgb_to_oklch(rgb):
    r, g, b = (_lin(c) for c in rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360


def _oklch_to_linear(L, C, h):
    A, B = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3
    m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3
    s = (L - 0.0894841775 * A - 1.2914855480 * B) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def oklch_to_rgb(L, C, h):
    """sRGB 밖이면 hue·L 은 두고 chroma 만 줄여 넣는다."""
    L = min(1, max(0, L))
    lo, hi = 0.0, C
    if all(-1e-6 <= c <= 1 + 1e-6 for c in _oklch_to_linear(L, C, h)):
        lo = C
    else:
        for _ in range(30):
            mid = (lo + hi) / 2
            if all(-1e-6 <= c <= 1 + 1e-6 for c in _oklch_to_linear(L, mid, h)):
                lo = mid
            else:
                hi = mid
    return tuple(_gam(min(1, max(0, c))) for c in _oklch_to_linear(L, lo, h))


def oklch_hex(L, C, h):
    return rgb_to_hex(oklch_to_rgb(L, C, h))


def over(fg_hex, alpha, bg_hex):
    """fg 를 alpha 로 bg 위에 얹은 결과(sRGB 감마 공간 합성, 브라우저 기본과 같음)."""
    f, b = hex_to_rgb(fg_hex), hex_to_rgb(bg_hex)
    return rgb_to_hex(tuple(alpha * x + (1 - alpha) * y for x, y in zip(f, b)))


def rgba(hex_, a):
    r, g, b = (round(c * 255) for c in hex_to_rgb(hex_))
    return f"rgba({r}, {g}, {b}, {a:g})"


def triplet(hex_):
    return ", ".join(str(round(c * 255)) for c in hex_to_rgb(hex_))


# 2. 조정 -------------------------------------------------------------------


def push_until(hex_, bgs, target, direction):
    """L 을 direction(-1 어둡게, +1 밝게)으로 밀어 모든 bg 에 target 대비가 나올 때까지. 못 닿으면 끝값."""
    L, C, h = rgb_to_oklch(hex_to_rgb(hex_))
    out = hex_
    for _ in range(201):
        if min(contrast(out, bg) for bg in bgs) >= target:
            return out
        L = min(1, max(0, L + 0.005 * direction))
        out = oklch_hex(L, C, h)
    return out


def worst(hex_, bgs):
    return min(contrast(hex_, bg) for bg in bgs)


# 3. 파생 -------------------------------------------------------------------

INK_L_LIGHT = {900: 0.21, 800: 0.29, 700: 0.37, 600: 0.45, 500: 0.54, 400: 0.64}
INK_L_DARK = {900: 0.97, 800: 0.92, 700: 0.85, 600: 0.77, 500: 0.67, 400: 0.57}
VEIL_A_LIGHT = {50: 0.04, 100: 0.07, 200: 0.12, 300: 0.22}
VEIL_A_DARK = {50: 0.05, 100: 0.08, 200: 0.14, 300: 0.24}
PASTEL_L, PASTEL_C = 0.84, 0.10
SIGNAL_NEAR = 20  # 장식 hue 가 신호 hue 에 이 각도 안이면 신호로 읽힐 수 있다
CAT_MAX = 6       # 범주색 개수 상한. 넘으면 색으로 못 가른다
CAT_NEAR = 30     # 범주색끼리 이 각도 안이면 서로 헷갈린다
CAT_L, CAT_C_MAX = (0.78, 0.92), 0.14  # 범주색 채움 띠. 밖이면 신호나 key 처럼 튄다


def hue_gap(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def derive(key, hues=None, signals=None, orb_alpha=0.36, page=None, paper=None,
           page_dark=None, paper_dark=None, categories=None, backdrops=None, orbs=None):
    key = rgb_to_hex(hex_to_rgb(key))
    kL, kC, kh = rgb_to_oklch(hex_to_rgb(key))
    tint = min(kC * 0.25, 0.035)  # 먹색이 키 쪽으로 물드는 정도. 무채색 키면 0
    notes = []

    # 면: 키 hue 로 아주 살짝 물든 흰 바탕과 어두운 바탕
    page = page or oklch_hex(0.99, min(tint, 0.004), kh)
    paper = paper or "#FFFFFF"
    page_dark = page_dark or oklch_hex(0.18, tint * 0.7, kh)
    paper_dark = paper_dark or oklch_hex(0.23, tint * 0.8, kh)
    light_bgs, dark_bgs = [page, paper], [page_dark, paper_dark]

    ink = {k: oklch_hex(L, tint, kh) for k, L in INK_L_LIGHT.items()}
    ink_d = {k: oklch_hex(L, tint * 0.6, kh) for k, L in INK_L_DARK.items()}
    white, dark_text = "#FFFFFF", ink[900]

    # 라이트 key: 키는 그대로 둔다. 위 글자는 흰색 우선, 안 되면 먹색
    on = white if contrast(key, white) >= TEXT else dark_text
    if contrast(key, on) < TEXT:
        on = max((white, dark_text), key=lambda c: contrast(key, c))
        notes.append(f"key {key} 는 흰 글자도 먹 글자도 {TEXT}:1 이 안 나온다. 아래 key-for-white 로 바꾸는 것을 권한다")
    for_white = push_until(key, [white], TEXT, -1)
    if worst(key, light_bgs) < LARGE:
        notes.append(f"key 가 밝은 면과 {worst(key, light_bgs):.2f}:1 이다. 채운 칩·토글은 key-ink 테두리를 함께 둔다")
    key_ink = push_until(key, light_bgs, TEXT, -1)
    if key_ink != key:
        notes.append(f"key 가 면 위 글자로 {worst(key, light_bgs):.2f}:1 이라 key-ink 를 {key_ink} 로 내렸다")

    # 다크 key: 어두운 면과 3:1 이 될 때까지 밝힌다. 위 글자는 다시 고른다.
    # 먹색을 키로 쓰는 앱(무채색에 가까운 어두운 키)은 밝히면 탁한 회색이 되니 거의 흰 먹색으로 뒤집는다
    inkish = kC < 0.04 and kL < 0.4
    key_d = ink_d[900] if inkish else push_until(key, dark_bgs, LARGE, +1)
    on_d = white if contrast(key_d, white) >= TEXT else dark_text
    if contrast(key_d, on_d) < TEXT:
        on_d = max((white, dark_text), key=lambda c: contrast(key_d, c))
        notes.append(f"다크 key {key_d} 위 글자가 {contrast(key_d, on_d):.2f}:1 이다. key 를 손으로 조정한다")
    key_ink_d = ink_d[900] if inkish else push_until(key_d, dark_bgs, DARK_INK, +1)

    # 장식 파스텔: 키 hue 양옆으로 부채꼴. 컨셉이 hue 를 주면 그걸 쓰되 L·C 띠는 같다
    # 오브를 안 쓰는 구성(플랫, 또는 hue 없이 정체성 배경만 준 경우)은 파스텔과 그 확인을 건너뛴다
    backdrops = [rgb_to_hex(hex_to_rgb(b)) for b in (backdrops or [])]
    if orbs is None:
        orbs = bool(hues) or not backdrops
    hue_list = (hues if hues else [(kh + d) % 360 for d in (-60, -30, 0, 30, 60)]) if orbs else []
    if orbs and not hues and kC < 0.02:
        notes.append("무채색 키라 파스텔 hue 가 뜻이 없다. 컨셉에서 hue 를 골라 --hues 로 넘기거나, 오브를 안 쓰면 --no-orb")
    pastels = [oklch_hex(PASTEL_L, PASTEL_C, h) for h in hue_list]
    # 정체성 배경(하늘·풀밭처럼 글자가 바로 놓이는 바탕색)도 가장 나쁜 자리 후보에 넣는다
    orb_bgs = [over(p, orb_alpha, page) for p in pastels] + backdrops
    glass_bgs = [over("#FFFFFF", GLASS_A, b) for b in orb_bgs]
    floor = lambda bgs: next((g for g in (400, 500, 600, 700, 800, 900) if worst(ink[g], bgs) >= TEXT), None)

    # 그림자 색: 먹색과 같은 hue 에서 L 0.28, chroma 는 키의 70%(최대 0.09). 두 앱 손 값이 이 근처다
    shadow = oklch_hex(0.28, min(kC * 0.7, 0.09), kh)

    sig_out = {}
    for name, hx in (signals or {}).items():
        hx = rgb_to_hex(hex_to_rgb(hx))
        sh = rgb_to_oklch(hex_to_rgb(hx))[2]
        s_ink = push_until(hx, light_bgs, TEXT, -1)
        s_ink_d = push_until(hx, dark_bgs, TEXT, +1)
        sig_out[name] = (hx, s_ink, s_ink_d)
        for p, h in zip(pastels, hue_list):
            if hue_gap(h, sh) < SIGNAL_NEAR:
                notes.append(f"파스텔 {p}(hue {h:.0f}) 가 신호 {name}(hue {sh:.0f}) 와 {hue_gap(h, sh):.0f}° 차이다. 신호로 읽힐 수 있으니 hue 를 옮긴다")
        if kC > 0.04 and hue_gap(kh, sh) < SIGNAL_NEAR:
            notes.append(f"key 와 신호 {name} 가 같은 계열이다(hue {kh:.0f} / {sh:.0f}). 누를 수 있는 것과 상태가 섞여 읽힌다")

    # 범주색: 종류를 가르는 색. 신호도 장식도 아니다. 채움은 파스텔 띠, 글자는 -ink
    cat_out = {}
    sig_hues = {n: rgb_to_oklch(hex_to_rgb(v[0]))[2] for n, v in sig_out.items()}
    cats = [(n, rgb_to_hex(hex_to_rgb(v))) for n, v in (categories or {}).items()]
    if len(cats) > CAT_MAX:
        notes.append(f"범주색이 {len(cats)}개다. {CAT_MAX}개를 넘으면 색으로 못 가른다. 묶거나 글자·아이콘으로 가른다")
    for i, (name, hx) in enumerate(cats):
        cL, cC, ch = rgb_to_oklch(hex_to_rgb(hx))
        # 그룹 머리처럼 정체성 배경 위에 바로 놓일 수 있으니 -ink 는 그 배경까지 함께 잰다
        c_bgs = light_bgs + backdrops
        c_ink = push_until(hx, c_bgs, TEXT, -1)
        if worst(c_ink, c_bgs) < TEXT:
            notes.append(f"범주 {name} 의 -ink 가 배경 위에서 {worst(c_ink, c_bgs):.2f}:1 이다. 배경 위 라벨은 먹색 글자 + 범주 네모로 둔다")
        cat_out[name] = (hx, c_ink, push_until(hx, dark_bgs, TEXT, +1))
        if not CAT_L[0] <= cL <= CAT_L[1] or cC > CAT_C_MAX:
            notes.append(f"범주 {name} {hx} 가 띠(L {CAT_L[0]}–{CAT_L[1]}, C ≤{CAT_C_MAX}) 밖이다(L {cL:.2f} C {cC:.2f}). 신호나 key 처럼 튄다")
        for n2, h2 in sig_hues.items():
            if hue_gap(ch, h2) < SIGNAL_NEAR:
                notes.append(f"범주 {name}(hue {ch:.0f}) 가 신호 {n2}(hue {h2:.0f}) 와 {hue_gap(ch, h2):.0f}° 차이다. 종류가 상태로 읽힌다")
        for name2, hx2 in cats[i + 1:]:
            h2 = rgb_to_oklch(hex_to_rgb(hx2))[2]
            if hue_gap(ch, h2) < CAT_NEAR:
                notes.append(f"범주 {name} 와 {name2} 가 {hue_gap(ch, h2):.0f}° 차이다. {CAT_NEAR}° 이상 벌린다")

    return {
        "key": key, "oklch": (kL, kC, kh), "page": page, "paper": paper,
        "page_dark": page_dark, "paper_dark": paper_dark,
        "ink": ink, "ink_dark": ink_d,
        "light": {"key": key, "key-on": on, "key-ink": key_ink, "key-soft": rgba(key, 0.1)},
        "dark": {"key": key_d, "key-on": on_d, "key-ink": key_ink_d, "key-soft": rgba(key_ink_d, 0.16)},
        "key_for_white": for_white, "pastels": pastels, "orb_alpha": orb_alpha,
        "floor": {"면": floor(light_bgs), **({"유리": floor(glass_bgs), "오브·배경": floor(orb_bgs)} if orb_bgs else {})},
        "backdrops": backdrops,
        "shadow": shadow, "signals": sig_out, "categories": cat_out, "notes": notes,
    }


# 4. 출력 -------------------------------------------------------------------


def to_css(d, light_only=False):
    lb = [d["page"], d["paper"]]
    db = [d["page_dark"], d["paper_dark"]]
    L, C, h = d["oklch"]
    lt, dk = d["light"], d["dark"]
    ink, ink_d = d["ink"], d["ink_dark"]
    out = [f"/* key {d['key']}  oklch({L:.3f} {C:.3f} {h:.0f})",
           "   대비는 WCAG 2.x. 면 대비는 page·paper 중 나쁜 쪽 */", ":root {",
           f"  --page: {d['page']};", f"  --paper: {d['paper']};"]
    for k in (900, 800, 700, 600, 500, 400):
        r = worst(ink[k], lb)
        use = "본문" if r >= TEXT else ("큰 글자·아이콘" if r >= LARGE else "장식")
        out.append(f"  --ink-{k}: {ink[k]}; /* {r:.1f}:1 {use} */")
    for k, a in VEIL_A_LIGHT.items():
        out.append(f"  --ink-{k}: {rgba(ink[900], a)};")
    out += [f"  --key: {lt['key']}; /* key-on 과 {contrast(lt['key'], lt['key-on']):.1f}:1, 면과 {worst(lt['key'], lb):.1f}:1 */",
            f"  --key-on: {lt['key-on']};",
            f"  --key-ink: {lt['key-ink']}; /* 면 위 {worst(lt['key-ink'], lb):.1f}:1 */",
            f"  --key-soft: {lt['key-soft']};"]
    for name, (hx, s_ink, _) in d["signals"].items():
        out += [f"  --{name}: {hx}; /* 면 위 {worst(hx, lb):.1f}:1 */",
                f"  --{name}-ink: {s_ink}; /* 면 위 {worst(s_ink, lb):.1f}:1 */",
                f"  --{name}-soft: {rgba(hx, 0.1)};"]
    for name, (hx, c_ink, _) in d["categories"].items():
        out += [f"  --cat-{name}: {hx}; /* 채움. 면과 {worst(hx, lb):.1f}:1 */",
                f"  --cat-{name}-ink: {c_ink}; /* 글자·작은 표시. 면 위 {worst(c_ink, lb):.1f}:1{f', 배경 위 {worst(c_ink, d["backdrops"]):.1f}:1' if d['backdrops'] else ''} */"]
    names = ["a", "b", "c", "d", "e", "f", "g", "h"]
    for n, p in zip(names, d["pastels"]):
        out.append(f"  --orb-{n}: {triplet(p)}; /* {p} */")
    if d["pastels"]:
        out.append(f"  --orb-alpha: {d['orb_alpha']:g};")
    sh = d["shadow"]
    out += [f"  --shadow-rest: 0 1px 2px {rgba(sh, 0.04)}, 0 12px 32px -20px {rgba(sh, 0.16)}; /* 놓인 카드·유리 */",
            f"  --shadow-float: 0 2px 6px {rgba(sh, 0.06)}, 0 12px 28px -8px {rgba(sh, 0.22)}; /* 떠 있는 것: 지도 위 버튼, 토스트 */",
            f"  --shadow-overlay: 0 8px 24px -4px {rgba(sh, 0.18)}, 0 32px 64px -24px {rgba(sh, 0.32)}; /* 시트·팝오버 */"]
    out.append("  color-scheme: light;" if light_only else "  color-scheme: light dark;")
    out.append("}")
    if light_only:
        out.append("")
        return _tail(d, out)
    out += ["", "@media (prefers-color-scheme: dark) {", "  :root {",
            f"    --page: {d['page_dark']};", f"    --paper: {d['paper_dark']};"]
    for k in (900, 800, 700, 600, 500, 400):
        r = worst(ink_d[k], db)
        use = "본문" if r >= TEXT else ("큰 글자·아이콘" if r >= LARGE else "장식")
        out.append(f"    --ink-{k}: {ink_d[k]}; /* {r:.1f}:1 {use} */")
    for k, a in VEIL_A_DARK.items():
        out.append(f"    --ink-{k}: {rgba('#FFFFFF', a)};")
    out += [f"    --key: {dk['key']}; /* key-on 과 {contrast(dk['key'], dk['key-on']):.1f}:1, 면과 {worst(dk['key'], db):.1f}:1 */",
            f"    --key-on: {dk['key-on']};",
            f"    --key-ink: {dk['key-ink']}; /* 면 위 {worst(dk['key-ink'], db):.1f}:1 */",
            f"    --key-soft: {dk['key-soft']};"]
    for name, (hx, _, s_ink_d) in d["signals"].items():
        out += [f"    --{name}: {s_ink_d};", f"    --{name}-ink: {s_ink_d}; /* 면 위 {worst(s_ink_d, db):.1f}:1 */",
                f"    --{name}-soft: {rgba(s_ink_d, 0.16)};"]
    for name, (hx, _, c_ink_d) in d["categories"].items():
        out += [f"    --cat-{name}: {hx};", f"    --cat-{name}-ink: {c_ink_d}; /* 면 위 {worst(c_ink_d, db):.1f}:1 */"]
    if d["pastels"]:
        out.append(f"    --orb-alpha: {round(d['orb_alpha'] * 0.25, 2):g}; /* 라이트의 1/4 (바르셀로나 0.6 → 0.15) */")
    out += ["    --shadow-rest: 0 12px 32px -20px rgba(0, 0, 0, 0.6);",
            "    --shadow-float: 0 12px 28px -8px rgba(0, 0, 0, 0.6);",
            "    --shadow-overlay: 0 32px 64px -24px rgba(0, 0, 0, 0.7);"]
    out += ["  }", "}", ""]
    return _tail(d, out)


def _tail(d, out):
    fl = ", ".join(f"{k} --ink-{v}" if v else f"{k} 없음(진하기를 낮추거나 글자를 면에 올린다)" for k, v in d["floor"].items())
    why = (f". 오브·배경은 파스텔을 alpha {d['orb_alpha']:g} 로 page 에 얹은 자리와 --backdrop 색 중 가장 나쁜 곳,"
           f" 유리는 그 위 흰 {GLASS_A:g}") if len(d["floor"]) > 1 else ""
    out.append(f"/* 보조 글자 하한(4.5:1): {fl}{why} */")
    if d["light"]["key-on"] != "#FFFFFF" or contrast(d["key"], "#FFFFFF") < TEXT:
        out.append(f"/* 흰 글자를 쓰고 싶으면 key 를 {d['key_for_white']} 로 내린다 (흰 글자 {contrast(d['key_for_white'], '#FFFFFF'):.1f}:1) */")
    for n in d["notes"]:
        out.append(f"/* 확인: {n} */")
    return "\n".join(out)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["check"]:  # 손으로 고친 값 검사: check 글자색 바탕색
        try:
            print(f"{contrast(argv[1], argv[2]):.2f}:1")
        except (IndexError, ValueError) as e:
            print(f"사용법: check '#글자' '#바탕' ({e})", file=sys.stderr)
            return 2
        return 0
    ap = argparse.ArgumentParser(description="키컬러 하나에서 테마 토큰을 계산한다")
    ap.add_argument("key", help="키컬러 hex, 예: '#2C2A72'")
    ap.add_argument("--signal", action="append", default=[], metavar="이름=hex",
                    help="의미색·도메인 상태색. 예: warn=#B3261E up=#FF6B5A down=#5C66BD")
    ap.add_argument("--category", action="append", default=[], metavar="이름=hex",
                    help="범주색(종류 구분). 예: weed=#AFDA97 study=#FDB0D4. 신호와 따로 검사한다")
    ap.add_argument("--backdrop", action="append", default=[], metavar="hex",
                    help="글자가 바로 놓이는 정체성 배경색(하늘, 풀밭). 글자 하한 계산에 넣는다")
    ap.add_argument("--light-only", action="store_true", help="다크 블록을 내지 않는다")
    ap.add_argument("--no-orb", action="store_true",
                    help="오브를 안 쓰는 구성. 파스텔과 그 확인을 건너뛴다(--backdrop 만 주고 --hues 를 안 주면 저절로)")
    ap.add_argument("--hues", help="컨셉이 정한 장식 hue 목록(OKLCH 각도, 쉼표). 비우면 키 hue ±30°, ±60°")
    ap.add_argument("--orb-alpha", type=float, default=0.36,
                    help="오브 한가운데의 실제 불투명도(그라디언트 알파 × 층 알파). 기본 0.36 = 0.6 × 0.6")
    ap.add_argument("--page", help="라이트 바탕 hex. 비우면 키 hue 로 살짝 물든 흰색")
    ap.add_argument("--paper", help="라이트 종이 면 hex. 기본 #FFFFFF")
    ap.add_argument("--page-dark")
    ap.add_argument("--paper-dark")
    a = ap.parse_args(argv)
    try:
        signals = dict(s.split("=", 1) for s in a.signal)
        hues = [float(x) for x in a.hues.split(",")] if a.hues else None
        categories = dict(s.split("=", 1) for s in a.category)
        d = derive(a.key, hues, signals, a.orb_alpha, a.page, a.paper, a.page_dark, a.paper_dark,
                   categories, a.backdrop, False if a.no_orb else None)
    except ValueError as e:
        print(f"입력 오류: {e}", file=sys.stderr)
        return 2
    print(to_css(d, a.light_only))
    return 0


if __name__ == "__main__":
    sys.exit(main())
