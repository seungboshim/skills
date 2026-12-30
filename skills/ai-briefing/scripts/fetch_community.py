#!/usr/bin/env python3
"""커뮤니티 최근 글을 넓게 긁어 JSON 배열로 stdout 에 낸다.

출처: 디시 AI 활용 마이너갤(일반: 최근 N시간까지, 최대 10페이지 / 개념글 1~3페이지),
      Hacker News(Algolia API, AI 키워드).
항목: id(정규화 URL), source, title, url, posted_at(ISO, KST 기준 +09:00 또는 HN 은 UTC),
      views, recommends, comments
Reddit 은 비로그인 JSON/RSS 가 403/404 로 막혀 있어 넣지 않았다(SKILL.md: 검색 도구로 대체).

사용: python3 fetch_community.py [--hours 24] [--dc-max-pages 10] [--delay-min 4] [--delay-max 10]
디시 요청 사이에는 delay-min~delay-max 초를 무작위로 쉰다(소유자 2026-12-30: 요청량 줄임, 403 차단 뒤).
실패한 출처는 stderr 에 사유를 남기고 나머지는 계속한다. 차단(403/429/빈 페이지)이면 그 출처는
더 두드리지 않고 거기서 멈춰 수집한 만큼만 낸다. 디시 일반이 차단되면 개념글도 요청하지 않는다. 표준 라이브러리만 쓴다.
"""
import argparse
import html
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
DC = "https://gall.dcinside.com/mgallery/board/lists/?id=ai_utilize"
DC_VIEW = "https://gall.dcinside.com/mgallery/board/view/?id=ai_utilize&no="
# HN 은 키워드별로 따로 검색한다(OR 검색이 없다). AI 코딩·모델 쪽만. 관심 목록이 아니라 "AI 글 모으기" 용 넓은 그물.
HN_QUERIES = ["claude", "anthropic", "openai", "codex", "gemini", "gpt", "llm",
              "ai agent", "coding agent", "cursor", "deepseek", "qwen", "mcp"]
DEADLINE_SEC = 170  # 전체 3분을 넘기지 않는다
HN_RESERVE_SEC = 30  # 디시가 느려도 HN 검색 13번이 돌 시간은 남긴다
DC_DEADLINE_SEC = DEADLINE_SEC - HN_RESERVE_SEC
T0 = time.time()


class Blocked(Exception):
    pass


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/json",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.5",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 430, 503):
            raise Blocked(f"HTTP {e.code}")
        raise


def clean(s):
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def num(s):
    s = clean(s).replace(",", "").strip("[]")
    m = re.match(r"([\d.]+)\s*(만|천)?", s)
    if not m:
        return 0
    try:
        v = float(m.group(1))
    except ValueError:
        return 0
    return int(v * {"만": 10000, "천": 1000}.get(m.group(2), 1))


def parse_dc(text, now):
    out = []
    for row in re.findall(r'<tr class="ub-content[^"]*"[^>]*>.*?</tr>', text, re.S):
        m = re.search(r'data-no="(\d+)"', row)
        if not m:  # 광고·설문은 data-no 가 없다
            continue
        t = re.search(r'data-type="([^"]*)"', row)
        if t and "notice" in t.group(1):  # 공지
            continue
        a = re.search(r'<td class="gall_tit[^"]*">\s*<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', row, re.S)
        d = re.search(r'<td class="gall_date"([^>]*)>(.*?)</td>', row, re.S)
        if not a or not d:
            continue
        tt = re.search(r'title="(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)"', d.group(1))
        if not tt:
            continue
        posted = datetime.strptime(tt.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST)
        cnt = re.search(r'<td class="gall_count">(.*?)</td>', row, re.S)
        rec = re.search(r'<td class="gall_recommend">(.*?)</td>', row, re.S)
        rep = re.search(r'class="reply_num">(.*?)</span>', row, re.S)
        url = DC_VIEW + m.group(1)
        out.append({"id": url, "source": "디시 에활갤", "title": clean(a.group(2)), "url": url,
                    "posted_at": posted.isoformat(),
                    "views": num(cnt.group(1)) if cnt else 0,
                    "recommends": num(rec.group(1)) if rec else 0,
                    "comments": num(rep.group(1)) if rep else 0})
    return out


def paged(name, url_fn, parser, max_pages, cutoff, now, delay, stats):
    """페이지를 넘기며 cutoff 이전 글만 남은 페이지가 나오면 멈춘다."""
    items, seen_ids = [], set()
    for p in range(1, max_pages + 1):
        # 첫 디시 요청만 바로 보낸다. 목록이 바뀌는 지점(일반→개념글)에서도 쉰다.
        wait = random.uniform(*delay) if any(s["requests"] for s in stats.values()) else 0
        if time.time() - T0 + wait >= DC_DEADLINE_SEC:
            print(f"[fetch_community] {name}: 디시 시간 상한({DC_DEADLINE_SEC}s)에 걸려 {p-1}페이지에서 멈춤", file=sys.stderr)
            break
        time.sleep(wait)
        stats[name]["requests"] += 1
        try:
            rows = parser(get(url_fn(p), min(20, max(1, DC_DEADLINE_SEC - (time.time() - T0)))), now)
        except Blocked as e:
            stats[name]["blocked"] = True
            print(f"[fetch_community] {name}: p{p} 차단({e}), 수집한 {len(items)}건만 사용", file=sys.stderr)
            break
        except Exception as e:
            print(f"[fetch_community] {name}: p{p} 실패({e}), 수집한 {len(items)}건만 사용", file=sys.stderr)
            break
        if not rows:
            stats[name]["blocked"] = True
            print(f"[fetch_community] {name}: p{p} 가 비었음(차단·마크업 변경 의심), 거기서 멈춤", file=sys.stderr)
            break
        stats[name]["pages"] = p
        fresh = [r for r in rows if datetime.fromisoformat(r["posted_at"]) >= cutoff]
        for r in fresh:
            if r["id"] not in seen_ids:
                seen_ids.add(r["id"])
                items.append(r)
        if not fresh:  # 이 페이지 전부가 범위 밖
            break
    return items


def fetch_hn(cutoff):
    out, ids = [], set()
    ts = int(cutoff.timestamp())
    for q in HN_QUERIES:
        left = DEADLINE_SEC - (time.time() - T0)
        if left < 1:
            break
        u = "https://hn.algolia.com/api/v1/search_by_date?" + urllib.parse.urlencode(
            {"query": q, "tags": "story", "numericFilters": f"created_at_i>{ts}", "hitsPerPage": 50})
        try:
            d = json.loads(get(u, min(20, left)))
        except Exception as e:  # 중간에 실패해도 앞 검색어에서 받은 글은 남긴다
            print(f"[fetch_community] HN: '{q}' 실패({e}), 수집한 {len(out)}건만 사용", file=sys.stderr)
            break
        for h in d.get("hits", []):
            if h["objectID"] in ids or not h.get("title"):
                continue
            ids.add(h["objectID"])
            url = "https://news.ycombinator.com/item?id=" + h["objectID"]
            out.append({"id": url, "source": "Hacker News", "title": h["title"], "url": url,
                        "posted_at": datetime.fromtimestamp(h["created_at_i"], timezone.utc).isoformat(),
                        "views": 0, "recommends": h.get("points") or 0, "comments": h.get("num_comments") or 0})
        time.sleep(0.3)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=24)
    ap.add_argument("--dc-max-pages", type=int, default=10)
    ap.add_argument("--delay-min", type=float, default=4)
    ap.add_argument("--delay-max", type=float, default=10)
    a = ap.parse_args()
    now = datetime.now(KST)
    cutoff = now - timedelta(hours=a.hours)
    delay = (a.delay_min, a.delay_max)
    stats = {k: {"pages": 0, "requests": 0} for k in ("디시 일반", "디시 개념글")}
    result = []

    def run(name, fn):
        try:
            got = fn()
            stats.setdefault(name, {})["count"] = len(got)
            result.extend(got)
        except Exception as e:
            print(f"[fetch_community] {name} 실패: {e}", file=sys.stderr)

    run("디시 일반", lambda: paged("디시 일반", lambda p: f"{DC}&page={p}", parse_dc, a.dc_max_pages, cutoff, now, delay, stats))
    if stats["디시 일반"].get("blocked"):
        print("[fetch_community] 디시 개념글: 같은 사이트의 일반 목록이 차단돼 요청하지 않음", file=sys.stderr)
    else:
        run("디시 개념글", lambda: paged("디시 개념글", lambda p: f"{DC}&exception_mode=recommend&page={p}", parse_dc, 3, cutoff, now, delay, stats))
    run("HN", lambda: fetch_hn(cutoff))

    # 디시 개념글은 일반 목록과 id 가 겹친다. 합치되 추천·조회는 큰 쪽을 남긴다.
    merged = {}
    for r in result:
        o = merged.get(r["id"])
        if o:
            for k in ("views", "recommends", "comments"):
                o[k] = max(o[k], r[k])
        else:
            merged[r["id"]] = r
    out = sorted(merged.values(), key=lambda r: r["posted_at"], reverse=True)
    for name, st in stats.items():
        print(f"[fetch_community] {name}: {st}", file=sys.stderr)
    print(f"[fetch_community] 합계 {len(out)}건, {time.time()-T0:.0f}s, 기준 {cutoff.isoformat()} 이후", file=sys.stderr)
    json.dump(out, sys.stdout, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
