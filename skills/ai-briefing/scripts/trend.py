#!/usr/bin/env python3
"""fetch_community.py 결과에서 "갑자기 여러 글에 언급되는 용어"를 뽑는다. 결정적(같은 입력이면 같은 출력).

사용: python3 trend.py [fetch.json]      (파일 생략 시 stdin)
데이터 폴더: ${AI_BRIEFING_HOME:-$HOME/Projects/personal/ai-briefing}/posts.jsonl 에 글 단위로 합친다
  (id 중복은 최신 값으로 덮어씀, RETAIN_DAYS 넘은 글은 정리).
배수는 출처별 비율로 낸다. 수집량이 날마다 달라도(상한, 차단) 틀어지지 않게, 평소 그 출처 글 중 용어가 나온
비율 x 오늘 그 출처 글 수를 "평소라면 나올 건수"(baseline_per_day)로 삼는다.
출력(stdout JSON): {"baseline_days", "baseline_note", "now", "candidates":[...상위 TOP_N...]}
후보 항목: term, count_24h, baseline_per_day, ratio(None=기준선 없음/신규), sources, score, posts(대표 5개)
"""
import json
import math
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

# ---- 기준값 (이유) ----
RECENT_HOURS = 24        # "갑자기"를 보는 창. 하루 단위면 요일·시간대 편차가 평균에 흡수된다
BASE_DAYS = 7            # 기준선 창. 한 주면 주말/평일 리듬이 한 번씩 들어간다
RETAIN_DAYS = 14         # 기준선 7일 + 여유. 더 오래 들고 있어도 쓰지 않는다
MIN_COUNT = 3            # 24h 글 3건 미만은 우연히 겹친 것과 구분이 안 된다
MIN_RATIO = 3.0          # 평소의 3배 이상이어야 "급상승". 2배는 일상 변동 범위
MIN_BASE_DAYS = 1.0      # 기준선 데이터가 이보다 짧으면 비율을 못 믿는다 -> 건수·출처 수로만 순위
MULTI_SOURCE_BONUS = 1.5 # 서로 다른 출처에서 동시에 나오면 한 커뮤니티 유행어일 가능성이 낮다
TOP_N = 40
KST = timezone(timedelta(hours=9))

# 조사 꼬리. 긴 것부터 맞춰야 "이랑" 이 "랑" 보다 먼저 떼어진다.
JOSA = ["에서는", "에게서", "으로는", "이라는", "이라고", "한테는", "에서", "에게", "한테", "이랑", "으로", "까지", "부터",
        "처럼", "보다", "라고", "이다", "에는", "에도", "으론", "은", "는", "이", "가", "을", "를", "에", "의", "도",
        "로", "랑", "와", "과", "만", "다"]
STOP_KO = set("""이거 그거 저거 이건 그건 요즘 오늘 어제 내일 진짜 그냥 이제 지금 근데 그리고 하는 하고 해서 했는데 있는 없는 있음 없음
같은 같음 너무 정말 완전 아니 왜냐 어떻게 이런 저런 그런 뭔가 다들 우리 나도 나만 내가 제가 저는 여러분 그럼 혹시 아직 계속 다시 먼저
사실 생각 이유 때문 하면 되는 되면 된다 한다 합니다 입니다 있나 있냐 없냐 같은데 인데 인가 건가 할까 해도 하나 하자 해야 좀 더 잘
질문 후기 정리 공유 추천 문의 관련 질문드립니다 궁금 해결 방법 사용 사용법 이용 가능 가능한 가능함 하는법 ㅇㅇ ㅋㅋ ㅎㅎ ㅠㅠ""".split())
STOP_EN = set("""the a an and or of to in on for with is are was be it this that how what why who when where can do does i you we my your
from at by as not no yes new use using used just now vs via about into over out up if so but have has had will would should could
show hn ask""".split())
# 첫 실행에서 도배하던 상시 단어. 기준선이 쌓이면 비율이 알아서 거르므로 최소한만 둔다(관심 목록 아님).
STOP_ALWAYS = set("ai 에이아이 인공지능 llm 모델 챗지피티 챗gpt 에활갤 갤러리 게시판 사람 얘기 이야기 글 개념글".split())
STOP = STOP_KO | STOP_EN | STOP_ALWAYS

TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9.+_-]*|[0-9]+(?:\.[0-9]+)+|[가-힣]+|[0-9]+[A-Za-z]+")


def home():
    return os.environ.get("AI_BRIEFING_HOME") or os.path.join(os.path.expanduser("~"), "Projects/personal/ai-briefing")


# 끝글자가 조사처럼 보이지만 단어의 일부인 흔한 AI 이름. 그 외는 못 지킨다(한계)
PROTECT = {"제미나이", "코파일럿"}


def strip_josa(w):
    if w in PROTECT:
        return w
    for j in JOSA:
        if w.endswith(j) and len(w) - len(j) >= 2:
            return w[: -len(j)]
    return w


def tokens(title):
    out = []
    for t in TOKEN_RE.findall(title):
        t = t.lower().strip(".+_-")
        if re.fullmatch(r"[가-힣]+", t):
            t = strip_josa(t)
        if len(t) < 2 or t in STOP or re.fullmatch(r"[\d.]+", t):
            continue
        out.append(t)
    return out


def terms(title):
    """유니그램+바이그램 집합(한 글에서 한 번만 센다)."""
    tk = tokens(title)
    s = set(tk)
    # 바이그램은 불용어가 사이에 끼어 끊긴 쌍을 만들지 않게 원문 순서 기준 인접 토큰만
    raw = [t.lower() for t in TOKEN_RE.findall(title)]
    clean = []
    for t in raw:
        t = t.strip(".+_-")
        if re.fullmatch(r"[가-힣]+", t):
            t = strip_josa(t)
        clean.append(t)
    for a, b in zip(clean, clean[1:]):
        if len(a) >= 2 and len(b) >= 2 and a not in STOP and b not in STOP and not re.fullmatch(r"[\d.]+", a + b):
            s.add(a + " " + b)
    return s


def load_posts(path):
    posts = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        p = json.loads(line)
                        posts[p["id"]] = p
                    except (ValueError, KeyError):
                        pass
    return posts


def main():
    src = open(sys.argv[1], encoding="utf-8") if len(sys.argv) > 1 else sys.stdin
    fetched = json.load(src)
    now = datetime.now(timezone.utc)

    d = home()
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "posts.jsonl")
    posts = load_posts(path)
    for p in fetched:
        if p.get("id") and p.get("posted_at"):
            posts[p["id"]] = p  # 같은 id 는 최신 값(조회·추천이 늘어 있다)으로 덮어씀
    keep_after = now - timedelta(days=RETAIN_DAYS)
    posts = {i: p for i, p in posts.items() if datetime.fromisoformat(p["posted_at"]) >= keep_after}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for p in sorted(posts.values(), key=lambda p: p["posted_at"]):
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    os.replace(tmp, path)

    # 기준선 일수 = 저장된 가장 오래된 글과 "최근 창 시작" 사이(최대 BASE_DAYS)
    recent_start = now - timedelta(hours=RECENT_HOURS)
    base_start = recent_start - timedelta(days=BASE_DAYS)
    times = [datetime.fromisoformat(p["posted_at"]) for p in posts.values()]
    older = [t for t in times if t < recent_start]
    base_days = 0.0
    if older:
        base_days = min(BASE_DAYS, (recent_start - min(older)).total_seconds() / 86400)

    recent = defaultdict(list)
    base_count = defaultdict(lambda: defaultdict(int))  # 용어 -> 출처 -> 글 수
    recent_total, base_total = defaultdict(int), defaultdict(int)  # 출처별 전체 글 수
    for p in posts.values():
        t = datetime.fromisoformat(p["posted_at"])
        ts = terms(p["title"])
        if t >= recent_start:
            recent_total[p["source"]] += 1
            for w in ts:
                recent[w].append(p)
        elif t >= base_start:
            base_total[p["source"]] += 1
            for w in ts:
                base_count[w][p["source"]] += 1

    use_ratio = base_days >= MIN_BASE_DAYS
    cands = []
    for w, ps in recent.items():
        n = len(ps)
        if n < MIN_COUNT:
            continue
        srcs = sorted({p["source"] for p in ps})
        # 평소 비율 x 오늘 수집량. 오늘 0건인 출처(차단)는 0 을 보태므로 기준에서 빠진다.
        per_day = sum(c * recent_total.get(s, 0) / base_total[s]
                      for s, c in base_count.get(w, {}).items()) if use_ratio else None
        if use_ratio:
            ratio = None if per_day == 0 else n / per_day
            if ratio is not None and ratio < MIN_RATIO:
                continue
            # 신규(ratio None)는 건수로 순위. 비율이 있으면 비율을 로그로 눌러 건수와 합친다.
            strength = n * (math.log2(ratio) if ratio else 3.0)
        else:
            ratio = None
            strength = float(n)
        score = strength * (MULTI_SOURCE_BONUS if len(srcs) > 1 else 1.0)
        top = sorted(ps, key=lambda p: (p.get("recommends", 0), p.get("views", 0), p.get("comments", 0)), reverse=True)[:5]
        cands.append({
            "term": w, "count_24h": n,
            "baseline_per_day": None if per_day is None else round(per_day, 2),
            "ratio": None if ratio is None else round(ratio, 1),
            "sources": srcs, "score": round(score, 2),
            "posts": [{k: p.get(k) for k in ("title", "url", "source", "posted_at", "recommends", "views", "comments")} for p in top],
        })
    # 같은 글 집합을 가리키는 중복(유니그램이 바이그램에 완전히 포함) 정리: 바이그램이 있으면 그 유니그램은 뒤로
    cands.sort(key=lambda c: (-c["score"], -c["count_24h"], c["term"]))
    kept = []
    for c in cands:
        if " " not in c["term"] and any(c["term"] in k["term"].split() and k["count_24h"] >= c["count_24h"] for k in kept):
            continue
        kept.append(c)
        if len(kept) >= TOP_N:
            break
    note = ("기준선 데이터 %.1f일치(<%.0f일): 비율을 못 믿어 24h 글 수·출처 수로만 순위. 상시 단어가 섞일 수 있음" % (base_days, MIN_BASE_DAYS)
            if not use_ratio else "기준선 %.1f일치 사용. ratio None = 평소 0건(신규)" % base_days)
    json.dump({"baseline_days": round(base_days, 2), "baseline_note": note, "now": now.isoformat(),
               "posts_stored": len(posts), "candidates": kept}, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
