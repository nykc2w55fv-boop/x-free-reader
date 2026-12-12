#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""xfetch.py — 免费读 X：单条推文、长文全文、账号时间线、批量监控。

通道
  1) 直连 api.fxtwitter.com（纯标准库，零依赖）
  2) 直连失败/被 Cloudflare 拦时，用无头 Chromium 过一遍人机校验（可选依赖 playwright）

不花钱、不需要 X 账号、不需要 Cookie、不需要 API key。

用法
  python3 xfetch.py status <推文链接或ID>            # 单条正文（长文自动取全文）
  python3 xfetch.py status <ID> --json               # 原始结构
  python3 xfetch.py user <handle> --count 20         # 账号最近 20 条
  python3 xfetch.py user <handle> --hours 48         # 只要 48 小时内
  python3 xfetch.py watch --accounts accounts.txt --hours 36 --out-dir ./out

公共参数
  --no-browser   只走直连，不启动浏览器
  --timeout N    单次请求超时秒数（默认 25）
  --verbose      打印每次请求的通道与重试

输出
  默认把正文打到 stdout；--out FILE 落盘；--json 输出结构化数据。
  通道信息一律走 stderr，方便管道里取纯文本。
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = 'https://api.fxtwitter.com'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36')
CHANNEL = {'name': None}
VERBOSE = False


class FetchError(RuntimeError):
    pass


def log(msg):
    if VERBOSE:
        print(msg, file=sys.stderr)


# ---------------------------------------------------------------- 取数

def _direct(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8', errors='replace'))


class _Browser:
    """无头 Chromium，复用同一个浏览器进程。playwright 缺失时构造即抛错。"""

    def __init__(self, timeout=45000):
        from playwright.sync_api import sync_playwright  # 可选依赖，放函数里
        self.timeout = timeout
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True, args=['--no-sandbox'])
        self._ctx = self._browser.new_context(user_agent=UA, locale='en-US')

    def json(self, url, retries=2):
        last = None
        for _ in range(retries):
            page = self._ctx.new_page()
            try:
                resp = page.goto(url, wait_until='domcontentloaded', timeout=self.timeout)
                if resp is None:
                    raise RuntimeError('无响应')
                return json.loads(resp.text())
            except Exception as e:  # noqa: BLE001 - 浏览器错误类型很杂，统一重试
                last = e
            finally:
                try:
                    page.close()
                except Exception:
                    pass
        raise RuntimeError('浏览器取数失败: %s' % str(last)[:140])

    def close(self):
        for obj in (getattr(self, '_ctx', None), getattr(self, '_browser', None)):
            try:
                obj and obj.close()
            except Exception:
                pass
        try:
            getattr(self, '_pw', None) and self._pw.stop()
        except Exception:
            pass
        self._ctx = self._browser = self._pw = None


_BF = {'obj': None}


def _browser_json(url):
    if _BF['obj'] is None:
        _BF['obj'] = _Browser()
    return _BF['obj'].json(url)


def _ok(data, want_results):
    """fxtwitter 的失败常常伪装成 200：code 非 200，或 results 为空的假成功。"""
    if not isinstance(data, dict):
        return False
    if data.get('code') not in (200, None):
        return False
    if want_results and not (data.get('results') or []):
        return False
    return True


def fetch(url, want_results=False, allow_browser=True, attempts=2, backoff=3.0):
    """先直连，再（可选）无头浏览器。任何异常都会触发兜底，不只是 403。

    2026-12 实测：fxtwitter 对机房/VPS IP 会返回假 404/500（浏览器同一 URL 正常），
    只认 403 会漏掉一半账号。
    """
    errors = []
    for i in range(attempts):
        try:
            data = _direct(url)
            if _ok(data, want_results):
                CHANNEL['name'] = CHANNEL['name'] or '直连'
                return data
            errors.append('直连返回 code=%s results=%d' % (
                data.get('code'), len(data.get('results') or [])))
        except Exception as e:  # noqa: BLE001
            errors.append('直连: %s' % str(e)[:100])
        log('  直连第 %d 次失败，重试' % (i + 1))
        time.sleep(backoff * (i + 1))

    if allow_browser:
        try:
            for i in range(attempts):
                data = _browser_json(url)
                if _ok(data, want_results):
                    CHANNEL['name'] = '浏览器'
                    return data
                errors.append('浏览器返回 code=%s results=%d' % (
                    data.get('code'), len(data.get('results') or [])))
                time.sleep(backoff)
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if 'playwright' in msg.lower() or 'Executable doesn' in msg:
                errors.append('浏览器不可用（未安装 playwright 或 Chromium）')
            else:
                errors.append('浏览器: %s' % msg[:100])
    raise FetchError('; '.join(errors))


# ---------------------------------------------------------------- 解析

def article_body(article):
    """长文正文：article.content.blocks[].text，段落之间空行。"""
    blocks = ((article or {}).get('content') or {}).get('blocks') or []
    parts = [b.get('text', '').strip() for b in blocks if isinstance(b, dict)]
    return '\n\n'.join(p for p in parts if p)


def tweet_view(t):
    """把一条推文压成统一结构。长文用 blocks，普通帖用 text。"""
    t = t or {}
    art = t.get('article') or {}
    author = t.get('author') or {}
    body = article_body(art) or (t.get('text') or '').strip()
    return {
        'id': str(t.get('id') or ''),
        'url': t.get('url') or ('https://x.com/i/status/%s' % t.get('id')),
        'author': author.get('screen_name') or '',
        'name': author.get('name') or '',
        'followers': author.get('followers') or 0,
        'created_at': t.get('created_at') or '',
        'created_timestamp': t.get('created_timestamp') or 0,
        'title': art.get('title') or '',
        'text': body,
        'is_article': bool(art.get('title') or article_body(art)),
        'is_note_tweet': bool(t.get('is_note_tweet')),
        'lang': t.get('lang'),
        'metrics': {
            'likes': t.get('likes') or 0,
            'replies': t.get('replies') or 0,
            'reposts': t.get('reposts') or 0,
            'bookmarks': t.get('bookmarks') or 0,
            'quotes': t.get('quotes') or 0,
            'views': t.get('views') or 0,
        },
        'media': [m.get('url') for m in ((t.get('media') or {}).get('all') or []) if m.get('url')],
    }


def parse_status_id(arg):
    """从链接、带查询串的分享链接或纯 ID 里抠出 status id。"""
    arg = (arg or '').strip()
    m = re.search(r'/status(?:es)?/(\d+)', arg)
    if m:
        return m.group(1)
    if arg.isdigit():
        return arg
    m = re.search(r'\b(\d{15,25})\b', arg)
    if m:
        return m.group(1)
    raise SystemExit('无法从 %r 里解析出推文 ID' % arg)


# ---------------------------------------------------------------- 命令

def cmd_status(args):
    tid = parse_status_id(args.target)
    data = fetch('%s/2/status/%s' % (API, tid), want_results=False,
                 allow_browser=not args.no_browser, attempts=args.attempts)
    tweet = data.get('tweet') or data.get('status') or {}
    view = tweet_view(tweet)
    if not view['text']:
        raise SystemExit('这条推文没有文字正文（可能是纯图/纯视频）: %s' % tid)
    if args.json:
        out = json.dumps(view, ensure_ascii=False, indent=2)
    else:
        out = render_one(view)
    emit(out, args.out)


def cmd_user(args):
    handle = args.target.lstrip('@')
    count = args.count
    url = '%s/2/profile/%s/statuses?count=%d' % (API, urllib.parse.quote(handle), count)
    data = fetch(url, want_results=True, allow_browser=not args.no_browser,
                 attempts=args.attempts)
    views = [tweet_view(t) for t in data.get('results') or []]
    views.sort(key=lambda v: -v['created_timestamp'])
    views = apply_filters(views, args.hours, args.min_likes)[:count]
    if not args.no_fill_articles:
        views = fill_articles(views, not args.no_browser, args.attempts)
    if args.json:
        out = json.dumps(views, ensure_ascii=False, indent=2)
    else:
        out = '\n\n'.join(render_one(v) for v in views) or '（窗口内没有新帖）'
    emit(out, args.out)


def cmd_watch(args):
    accounts = read_accounts(args.accounts)
    if not accounts:
        raise SystemExit('名单为空: %s' % args.accounts)
    seen_path = args.seen or os.path.join(args.out_dir or '.', 'seen.json')
    seen = load_seen(seen_path)
    rows, errors = [], []
    for cat, handle in accounts:
        try:
            url = '%s/2/profile/%s/statuses?count=%d' % (
                API, urllib.parse.quote(handle), args.count)
            data = fetch(url, want_results=True, allow_browser=not args.no_browser,
                         attempts=args.attempts)
            got = [tweet_view(t) for t in data.get('results') or []]
            got.sort(key=lambda v: -v['created_timestamp'])
            got = apply_filters(got, args.hours, args.min_likes)[:args.count]
            for v in got:
                if v['id'] in seen:
                    continue
                v['category'] = cat
                rows.append(v)
        except Exception as e:  # noqa: BLE001 - 单账号失败不影响整体
            errors.append('%s: %s' % (handle, str(e)[:120]))
        time.sleep(args.sleep)
    rows = fill_articles(rows, not args.no_browser, args.attempts)
    rows.sort(key=lambda v: (not v['is_article'], -v['metrics']['likes']))
    if args.out_dir:
        os.makedirs(args.out_dir, exist_ok=True)
        day = time.strftime('%Y-%m-%d', time.localtime())
        md_path = os.path.join(args.out_dir, 'watch_%s.md' % day)
        json_path = os.path.join(args.out_dir, 'watch_%s.json' % day)
        out = render_watch(rows, errors, len(accounts))
        open(md_path, 'w', encoding='utf-8').write(out)
        json.dump(rows, open(json_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        save_seen(seen_path, seen | {v['id'] for v in rows})
        print(md_path)
    else:
        print(render_watch(rows, errors, len(accounts)))
    print('通道: %s · 新增 %d 条 · 异常 %d 个' % (CHANNEL['name'] or '?', len(rows), len(errors)),
          file=sys.stderr)
    if errors and not rows:
        print('⚠ 全部失败：' + '; '.join(errors[:3]), file=sys.stderr)


# ---------------------------------------------------------------- 辅助

def apply_filters(views, hours=0, min_likes=0):
    if hours:
        cutoff = time.time() - hours * 3600
        views = [v for v in views if not v['created_timestamp'] or v['created_timestamp'] >= cutoff]
    if min_likes:
        views = [v for v in views if v['metrics']['likes'] >= min_likes]
    return views


def fill_articles(views, allow_browser, attempts):
    """时间线里的长文常常只给标题或截断文本，缺正文时按 id 补一次全文。"""
    for v in views:
        # 时间线里的长文只给标题 + 一条 /i/article/ 链接，正文必须按 id 再取一次
        if not (v['is_article'] or v['is_note_tweet']):
            continue
        if len(v['text']) >= 400 and '/i/article/' not in v['text']:
            continue
        try:
            data = fetch('%s/2/status/%s' % (API, v['id']), want_results=False,
                         allow_browser=allow_browser, attempts=attempts)
            full = tweet_view(data.get('tweet') or data.get('status') or {})
            if len(full['text']) > len(v['text']):
                v['text'] = full['text']
                v['title'] = v['title'] or full['title']
        except Exception:  # noqa: BLE001
            pass
    return views


def read_accounts(path):
    rows, cat = [], ''
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('[') and line.endswith(']'):
                cat = line.strip('[]')
                continue
            rows.append((cat, line.lstrip('@')))
    return rows


def load_seen(path):
    try:
        return set(json.load(open(path, encoding='utf-8')).get('ids') or [])
    except Exception:  # noqa: BLE001
        return set()


def save_seen(path, ids):
    keep = sorted(ids)[-5000:]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    json.dump({'ids': keep}, open(path, 'w', encoding='utf-8'), ensure_ascii=False)


def render_one(v):
    head = '[%s] @%s · %s' % (v['created_at'][:16], v['author'], v['url'])
    if v['title']:
        head = '[%s] @%s · %s\n《%s》' % (v['created_at'][:16], v['author'], v['url'], v['title'])
    m = v['metrics']
    stat = '赞 %d / 转 %d / 评 %d / 藏 %d / 阅 %d' % (
        m['likes'], m['reposts'], m['replies'], m['bookmarks'], m['views'])
    return '%s\n%s\n\n%s' % (head, stat, v['text'])


def render_watch(rows, errors, total):
    day = time.strftime('%Y-%m-%d')
    lines = ['# X 监控 · %s · 通道 %s' % (day, CHANNEL['name'] or '?'), '',
             '名单 %d 个 · 本次新增 %d 条 · 异常 %d 个' % (total, len(rows), len(errors)), '']
    for v in rows:
        lines.append('## [%s] @%s · %s' % (v.get('category') or '', v['author'], v['created_at'][:16]))
        lines.append('- 链接：%s' % v['url'])
        lines.append('- 数据：赞 %d / 转 %d / 评 %d / 藏 %d / 阅 %d / 粉丝 %d' % (
            v['metrics']['likes'], v['metrics']['reposts'], v['metrics']['replies'],
            v['metrics']['bookmarks'], v['metrics']['views'], v['followers']))
        if v['title']:
            lines.append('- 标题：%s' % v['title'])
        lines.append('- 正文：%s' % v['text'].replace('\n', ' ')[:1200])
        lines.append('')
    if errors:
        lines.append('## 抓取异常')
        lines.extend('- %s' % e for e in errors)
    return '\n'.join(lines)


def emit(text, out):
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        open(out, 'w', encoding='utf-8').write(text)
        print(out)
    else:
        print(text)


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--no-browser', action='store_true', help='只走直连，不启动无头浏览器')
    common.add_argument('--timeout', type=int, default=25, help='单次请求超时秒数')
    common.add_argument('--attempts', type=int, default=2, help='每通道尝试次数')
    common.add_argument('--verbose', action='store_true')

    p = argparse.ArgumentParser(
        prog='xfetch', parents=[common],
        description='免费读 X：推文、长文、时间线、批量监控（fxtwitter 镜像）')
    sub = p.add_subparsers(dest='cmd', required=True)

    s = sub.add_parser('status', parents=[common], help='单条推文或长文全文')
    s.add_argument('target', help='推文链接或 ID')
    s.add_argument('--json', action='store_true')
    s.add_argument('--out')
    s.set_defaults(func=cmd_status)

    u = sub.add_parser('user', parents=[common], help='账号最近推文')
    u.add_argument('target', help='@handle')
    u.add_argument('--count', type=int, default=20)
    u.add_argument('--hours', type=int, default=0, help='只要最近 N 小时')
    u.add_argument('--min-likes', type=int, default=0)
    u.add_argument('--no-fill-articles', action='store_true', help='不补抓长文全文')
    u.add_argument('--json', action='store_true')
    u.add_argument('--out')
    u.set_defaults(func=cmd_user)

    w = sub.add_parser('watch', parents=[common], help='批量监控名单（带去重水位）')
    w.add_argument('--accounts', required=True, help='名单文件，每行 @handle，[分类] 可用')
    w.add_argument('--hours', type=int, default=36)
    w.add_argument('--count', type=int, default=12)
    w.add_argument('--min-likes', type=int, default=0)
    w.add_argument('--out-dir', help='落盘目录；不给就打到 stdout')
    w.add_argument('--seen', help='去重水位文件路径，默认 <out-dir>/seen.json')
    w.add_argument('--sleep', type=float, default=1.2, help='账号间隔秒数')
    w.set_defaults(func=cmd_watch)
    return p


def main(argv=None):
    global VERBOSE
    args = build_parser().parse_args(argv)
    VERBOSE = args.verbose
    try:
        args.func(args)
    except FetchError as e:
        print('取数失败: %s' % e, file=sys.stderr)
        print('提示：装浏览器通道 `pip install playwright && playwright install chromium`；'
              '镜像还会对高频 IP 限流（表现为连续 500/空结果），等几分钟再试，别密集重跑。', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
