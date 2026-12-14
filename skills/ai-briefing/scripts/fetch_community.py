#!/usr/bin/env python3
"""디시 AI 활용 마이너갤(개념글+일반)·펨코 AI 게시판 첫 페이지를 받아 JSON 배열로 stdout 에 낸다.

항목: source, title, url, date, views, recommends
실패한 출처는 stderr 에 사유를 남기고 나머지는 계속한다. 표준 라이브러리만 쓴다.
사용: python3 fetch_community.py [--limit N]   (출처당 최대 N건, 기본 30)
"""
import html
import json
import re
import sys
import urllib.request

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
DC = "https://gall.dcinside.com/mgallery/board/lists/?id=ai_utilize"
FM = "https://www.fmkorea.com/index.php?mid=ai"


def get(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.5",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", errors="replace")


def clean(s):
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def num(s):
    s = clean(s).replace(",", "")
    m = re.match(r"([\d.]+)\s*(만|천)?", s)
    if not m:
        return 0
    v = float(m.group(1))
    return int(v * {"만": 10000, "천": 1000}.get(m.group(2), 1))


def parse_dc(text, label):
    out = []
    for row in re.findall(r'<tr class="ub-content[^"]*"[^>]*>.*?</tr>', text, re.S):
        m = re.search(r'data-no="(\d+)"', row)
        if not m:  # 광고·설문은 data-no 가 없다
            continue
        t = re.search(r'data-type="([^"]*)"', row)
        if t and "notice" in t.group(1):  # 공지
            continue
        a = re.search(r'<td class="gall_tit[^"]*">\s*<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', row, re.S)
        if not a:
            continue
        d = re.search(r'<td class="gall_date"([^>]*)>(.*?)</td>', row, re.S)
        tt = re.search(r'title="([^"]*)"', d.group(1)) if d else None
        date = (tt.group(1) if tt else clean(d.group(2))) if d else ""
        cnt = re.search(r'<td class="gall_count">(.*?)</td>', row, re.S)
        rec = re.search(r'<td class="gall_recommend">(.*?)</td>', row, re.S)
        href = html.unescape(a.group(1))
        out.append({
            "source": label,
            "title": clean(a.group(2)),
            "url": "https://gall.dcinside.com" + href if href.startswith("/") else href,
            "date": date,
            "views": num(cnt.group(1)) if cnt else 0,
            "recommends": num(rec.group(1)) if rec else 0,
        })
    return out


def parse_fm(text):
    out = []
    for row in re.findall(r"<tr\b[^>]*>.*?</tr>", text, re.S):
        head = re.match(r"<tr\b([^>]*)>", row).group(1)
        if "notice" in head:  # 공지·고정
            continue
        a = re.search(r'<td class="title[^"]*">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', row, re.S)
        if not a:
            continue
        tm = re.search(r'<td class="time">(.*?)</td>', row, re.S)
        nums = re.findall(r'<td class="m_no(?: m_no_voted)?">(.*?)</td>', row, re.S)
        href = html.unescape(a.group(1))
        out.append({
            "source": "펨코 AI",
            "title": clean(a.group(2)),
            "url": "https://www.fmkorea.com" + href if href.startswith("/") else href,
            "date": clean(tm.group(1)) if tm else "",
            "views": num(nums[0]) if nums else 0,
            "recommends": num(nums[1]) if len(nums) > 1 else 0,
        })
    return out


def main():
    limit = 30
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    jobs = [
        ("디시 에활갤 개념글", DC + "&exception_mode=recommend", lambda t: parse_dc(t, "디시 에활갤 개념글")),
        ("디시 에활갤 일반", DC, lambda t: parse_dc(t, "디시 에활갤")),
        ("펨코 AI", FM, parse_fm),
    ]
    result = []
    for name, url, parser in jobs:
        try:
            items = parser(get(url))
            if not items:
                raise ValueError("파싱 결과 0건(마크업 변경 또는 차단 페이지 의심)")
            result.extend(items[:limit])
        except Exception as e:  # 한 출처 실패가 전체를 막지 않게
            print(f"[fetch_community] {name} 실패: {e}", file=sys.stderr)
    json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
