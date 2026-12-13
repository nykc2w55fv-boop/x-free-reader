#!/usr/bin/env python3
"""xreplies.py — 免费抓 X 推文评论串（无需登录、无需 playwright）

原理：x.com 游客页是服务端渲染的，HTML 里直接带作者推文 + 排名靠前的回复。
被 LowQuality 折叠（页面上没有 items）的回复，把 all_tweet_ids 里剩下的 id
拿去 fxtwitter 单条兜底。

用法：
  python3 xreplies.py <url|tweet_id>            # 打印 markdown
  python3 xreplies.py <url|tweet_id> --json     # 打印 JSON
  python3 xreplies.py <url|tweet_id> --no-browser  # 默认就不开浏览器，参数只为兼容

限制：游客可见的只有 3~4 条回复；完整 9 条要登录态或 nitter+playwright，本脚本不碰。
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone, timedelta

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
BJT = timezone(timedelta(hours=8))


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "zh-CN,zh;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def tweet_id(arg):
    m = re.search(r"status/(\d{10,})", arg) or re.search(r"(\d{15,})", arg)
    if not m:
        sys.exit("抓不到推文 id：%s" % arg)
    return m.group(1)


def unescape(s):
    return s.replace('\\"', '"').replace("\\/", "/")


def parse_page(html):
    """从游客页 HTML 里抽出推文对象。

    页面的推文都以 "id":"VHdlZXRSZXN1bHRzOjx<base64>" 开头，base64 解出来是
    TweetResults:<推文id>，用它切块，块内取 full_text / 作者 / 时间。
    """
    import base64
    s = unescape(html)
    marks = []
    for m in re.finditer(r'"id":"VHdlZXRSZXN1bHRzOj([A-Za-z0-9+/]+={0,2})"', s):
        b = m.group(1)
        try:
            name = base64.b64decode(b + "=" * (-len(b) % 4)).decode("utf-8", "ignore")
        except Exception:
            name = ""
        marks.append((m.start(), m.end(), name))
    out, seen = [], set()
    for i, (st, en, name) in enumerate(marks):
        seg = s[en:marks[i + 1][0] if i + 1 < len(marks) else len(s)]
        m = re.search(r'"full_text":"((?:[^"\\]|\\.)*)"', seg)
        if not m:
            continue
        try:
            text = json.loads('"' + m.group(1) + '"')
        except Exception:
            continue
        tid = None
        m2 = re.search(r'"rest_id":"(\d{15,})"', seg[:300])
        if m2:
            tid = m2.group(1)
        elif ":" in name:
            tid = name.split(":", 1)[1]
        sn = re.findall(r'"screen_name":"([^"]+)"', seg)
        nm = re.findall(r'"name":"([^"]+)"', seg)
        ts = re.findall(r'"created_at_ms":"?(\d{10,})', seg)
        text = text.replace("\\n", "\n")
        key = tid or (sn[0] if sn else "") + text[:60]
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "id": tid,
            "handle": sn[0] if sn else None,
            "name": nm[0] if nm else None,
            "created_at_ms": int(ts[0]) if ts else None,
            "text": text,
        })
    return out


def all_ids(html):
    s = unescape(html)
    ids = []
    for g in re.findall(r'"all_tweet_ids":\[([^\]]*)\]', s):
        ids += re.findall(r'"(\d{15,})"', g)
    return ids


def fetch_one(tid):
    try:
        d = json.loads(get("https://api.fxtwitter.com/i/status/%s" % tid, 20))
    except Exception:
        return None
    t = d.get("tweet") or d.get("status") or {}
    if not t:
        return None
    return {
        "id": str(t.get("id") or tid),
        "handle": (t.get("author") or {}).get("screen_name"),
        "name": (t.get("author") or {}).get("name"),
        "created_at_ms": (t.get("created_timestamp") or 0) * 1000 or None,
        "text": t.get("text") or "",
        "likes": t.get("likes"),
        "url": t.get("url"),
        "via": "fxtwitter",
    }


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    if not args:
        sys.exit(__doc__)
    tid = tweet_id(args[0])

    html = get("https://x.com/i/status/%s" % tid)
    tweets = parse_page(html)
    have = {t["id"] for t in tweets if t["id"]}

    for extra in all_ids(html):
        if extra not in have:
            t = fetch_one(extra)
            if t:
                tweets.append(t)
                have.add(extra)

    # 只保留本串相关（排除本推文以外的杂项）
    rows = []
    for t in tweets:
        ts = t.get("created_at_ms")
        t["time"] = (datetime.fromtimestamp(ts / 1000, BJT).strftime("%Y-%m-%d %H:%M")
                     if ts else "")
        t["url"] = t.get("url") or "https://x.com/i/status/%s" % t.get("id")
        rows.append(t)

    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return

    print("# %s\n" % ("https://x.com/i/status/%s" % tid))
    for t in rows:
        print("### @%s（%s）%s" % (t.get("handle"), t.get("name") or "", t.get("time")))
        print("")
        print(t["text"])
        print("")
        print(t["url"])
        print("")
    hidden = max(0, len(all_ids(html)) - len(have))
    print("> 游客可见 %d 条；页面上被折叠/未渲染的另有 %d 个 id 未能取回。" % (len(rows), hidden))


if __name__ == "__main__":
    main()
