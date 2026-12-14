#!/usr/bin/env python3
"""커뮤니티 최근 글을 넓게 긁어 JSON 배열로 stdout 에 낸다.

출처: 디시 AI 활용 마이너갤(일반: 최근 N시간까지 페이지 넘김, 개념글 1~3페이지),
      펨코 AI 게시판(최근 N시간까지), Hacker News(Algolia API, AI 키워드).
항목: id(정규화 URL), source, title, url, posted_at(ISO, KST 기준 +09:00 또는 HN 은 UTC),
      views, recommends, comments
Reddit 은 비로그인 JSON/RSS 가 403/404 로 막혀 있어 넣지 않았다(SKILL.md: 검색 도구로 대체).

사용: python3 fetch_community.py [--hours 24] [--dc-max-pages 50] [--fm-max-pages 14] [--delay 0.7]
실패한 출처는 stderr 에 사유를 남기고 나머지는 계속한다. 차단(403/429/빈 페이지)이면 그 출처는
더 두드리지 않고 거기서 멈춰 수집한 만큼만 낸다. 표준 라이브러리만 쓴다.
"""
import argparse
import html
import json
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
FM = "https://www.fmkorea.com/index.php?mid=ai"
# HN 은 키워드별로 따로 검색한다(OR 검색이 없다). AI 코딩·모델 쪽만. 관심 목록이 아니라 "AI 글 모으기" 용 넓은 그물.
HN_QUERIES = ["claude", "anthropic", "openai", "codex", "gemini", "gpt", "llm",
              "ai agent", "coding agent", "cursor", "deepseek", "qwen", "mcp"]
DEADLINE_SEC = 170  # 전체 3분을 넘기지 않는다
T0 = time.time()


class Blocked(Exception):
    pass


def get(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/json",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.5",
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 430, 503):  # 430 은 펨코의 요청 과다 응답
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


def fm_time(s, now):
    """펨코 표시 문자열 -> datetime. 'HH:MM'=오늘, 'MM.DD'=그날(시각 모르니 23:59 로 둬 보수적으로 포함), 'YY.MM.DD'."""
    s = s.strip()
    try:
        if re.fullmatch(r"\d\d:\d\d", s):
            h, mi = map(int, s.split(":"))
            dt = now.replace(hour=h, minute=mi, second=0, microsecond=0)
            return dt - timedelta(days=1) if dt > now + timedelta(minutes=5) else dt
        m = re.fullmatch(r"(\d\d)\.(\d\d)", s)
        if m:
            dt = now.replace(month=int(m.group(1)), day=int(m.group(2)), hour=23, minute=59, second=0, microsecond=0)
            return dt.replace(year=now.year - 1) if dt > now else dt
        m = re.fullmatch(r"(\d\d)\.(\d\d)\.(\d\d)", s)
        if m:
            return datetime(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)), 23, 59, tzinfo=KST)
    except ValueError:
        pass
    return None


def parse_fm(text, now):
    out = []
    for row in re.findall(r"<tr\b[^>]*>.*?</tr>", text, re.S):
        head = re.match(r"<tr\b([^>]*)>", row).group(1)
        if "notice" in head:
            continue
        a = re.search(r'<td class="title[^"]*">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', row, re.S)
        tm = re.search(r'<td class="time">(.*?)</td>', row, re.S)
        if not a or not tm:
            continue
        posted = fm_time(clean(tm.group(1)), now)
        if not posted:
            continue
        nums = re.findall(r'<td class="m_no(?: m_no_voted)?">(.*?)</td>', row, re.S)
        rep = re.search(r'class="replyNum"[^>]*>(.*?)</a>', row, re.S)
        href = html.unescape(a.group(1)).split("#")[0].split("?")[0]
        url = "https://www.fmkorea.com" + href if href.startswith("/") else href
        out.append({"id": url, "source": "펨코 AI", "title": clean(a.group(2)), "url": url,
                    "posted_at": posted.isoformat(),
                    "views": num(nums[0]) if nums else 0,
                    "recommends": num(nums[1]) if len(nums) > 1 else 0,
                    "comments": num(rep.group(1)) if rep else 0})
    return out


def paged(name, url_fn, parser, max_pages, cutoff, now, delay, stats, label_fn=None):
    """페이지를 넘기며 cutoff 이전 글만 남은 페이지가 나오면 멈춘다."""
    items, seen_ids = [], set()
    for p in range(1, max_pages + 1):
        if time.time() - T0 > DEADLINE_SEC:
            print(f"[fetch_community] {name}: 전체 시간 상한({DEADLINE_SEC}s)에 걸려 {p-1}페이지에서 멈춤", file=sys.stderr)
            break
        try:
            rows = parser(get(url_fn(p)), now)
        except Blocked as e:
            print(f"[fetch_community] {name}: p{p} 차단({e}), 수집한 {len(items)}건만 사용", file=sys.stderr)
            break
        except Exception as e:
            print(f"[fetch_community] {name}: p{p} 실패({e}), 수집한 {len(items)}건만 사용", file=sys.stderr)
            break
        if not rows:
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
        time.sleep(delay)
    return items


def fetch_hn(cutoff, delay):
    out, ids = [], set()
    ts = int(cutoff.timestamp())
    for q in HN_QUERIES:
        if time.time() - T0 > DEADLINE_SEC:
            break
        u = "https://hn.algolia.com/api/v1/search_by_date?" + urllib.parse.urlencode(
            {"query": q, "tags": "story", "numericFilters": f"created_at_i>{ts}", "hitsPerPage": 50})
        d = json.loads(get(u))
        for h in d.get("hits", []):
            if h["objectID"] in ids or not h.get("title"):
                continue
            ids.add(h["objectID"])
            url = "https://news.ycombinator.com/item?id=" + h["objectID"]
            out.append({"id": url, "source": "Hacker News", "title": h["title"], "url": url,
                        "posted_at": datetime.fromtimestamp(h["created_at_i"], timezone.utc).isoformat(),
                        "views": 0, "recommends": h.get("points") or 0, "comments": h.get("num_comments") or 0})
        time.sleep(min(delay, 0.3))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=24)
    ap.add_argument("--dc-max-pages", type=int, default=50)
    ap.add_argument("--fm-max-pages", type=int, default=14)
    ap.add_argument("--delay", type=float, default=0.7)
    a = ap.parse_args()
    now = datetime.now(KST)
    cutoff = now - timedelta(hours=a.hours)
    stats = {k: {"pages": 0} for k in ("디시 일반", "디시 개념글", "펨코")}
    result = []

    def run(name, fn):
        try:
            got = fn()
            stats.setdefault(name, {})["count"] = len(got)
            result.extend(got)
        except Exception as e:
            print(f"[fetch_community] {name} 실패: {e}", file=sys.stderr)

    run("디시 일반", lambda: paged("디시 일반", lambda p: f"{DC}&page={p}", parse_dc, a.dc_max_pages, cutoff, now, a.delay, stats))
    run("디시 개념글", lambda: paged("디시 개념글", lambda p: f"{DC}&exception_mode=recommend&page={p}", parse_dc, 3, cutoff, now, a.delay, stats))
    run("펨코", lambda: paged("펨코", lambda p: f"{FM}&page={p}", parse_fm, a.fm_max_pages, cutoff, now, max(a.delay, 1.5), stats))
    run("HN", lambda: fetch_hn(cutoff, a.delay))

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
