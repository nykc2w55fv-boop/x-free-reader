---
name: x-free-read
description: 免费读 X 推文正文、长文与可见评论（无登录、不花钱）。
version: 1.0.0
author: nykc2w55fv-boop
license: MIT
metadata:
  hermes:
    tags: [x, twitter, scraping, fxtwitter]
    related_skills: [x-topic-radar, ai-en-watch, x-article-fetch]
---

# 免费读 X

脚本在仓库里，本机路径 `~/projects/x-free-reader/scripts/`：`xfetch.py` 取正文/长文/时间线，`xreplies.py` 取评论串；仓库 `nykc2w55fv-boop/x-free-reader`（丢了就 `git clone` 恢复，技能目录下 `scripts/xreplies.py` 有副本）。

## When to Use（何时使用）

- 用户给一条 `x.com/.../status/...` 链接，要读原文、翻译、提炼
- 要 X 长文（Article）的完整正文（带标题和分段）
- 要看某账号最近 N 小时发了什么，或按名单批量盯号
- 要推文数据（赞/转/评/藏/阅/粉丝）做选题或拆解

## 不要使用

- **按关键词搜索 X**：镜像 `/2/search` 恒 404/503，没有免费替代，直接告诉用户没有这条通道，不要硬试、不要换官方 API
- 写操作（发帖/点赞/关注/私信）：只读
- 评论串全量、转发链、视频文件：拿不到。评论只能拿「游客可见的那 3~4 条」，路径与边界见下一节和 `references/comments-guest-page.md`

## 三个命令

```bash
XF=~/projects/x-free-reader/scripts/xfetch.py

python3 $XF status 'https://x.com/Khazix0918/status/2131543712190837060'
python3 $XF user @Morris_LT --count 20 --hours 48 --json
python3 $XF watch --accounts 名单.txt --hours 36 --out-dir ./out
```

名单每行一个 `@handle`，`[分类]` 单独一行表示分组。公共参数：`--no-browser`、`--attempts N`、`--verbose`。

## 通道决策

1. 直连 `api.fxtwitter.com`，标准库，零依赖。
2. 直连被 Cloudflare 拦（403 Just a moment）或返回假 404/500 时，自动切无头 Chromium（需要 `~/.hermes/hermes-agent/venv/bin/python`，里面有 playwright）。
3. 都失败就如实报错，不编造内容。

**兜底条件是「任何异常」，不是只认 403。** 2026-12 实测镜像对某些 IP 会把失败伪装成 `404 User not found` 或 `500`，同一 URL 换浏览器立刻正常。

## 判据

成功 = HTTP 200 **且** `code == 200` **且**（时间线）`results` 非空。镜像会用 200 + 空数组伪装失败，也会用 404 表示限流抖动。

## 数据位置

长文正文在 `tweet.article.content.blocks[].text`（段落空行连接），标题 `article.title`；普通帖 `tweet.text`；数据 `likes/replies/reposts/bookmarks/quotes/views`；作者 `author.screen_name / name / followers`。顶层键有两种：`/2/status/<id>` 回 `status`，`/<handle>/status/<id>` 回 `tweet`，都要兼容。

## 硬规则

1. 正文不爬 x.com 网页（有登录墙，拿不到结构化字段，正文一律走 fxtwitter 镜像）。**但读评论必须走 x.com 游客页 HTML 或 `r.jina.ai` 转写**，见「读评论」一节。
2. 不拿官方 X API 当备用：按条计费、常 402、比镜像贵一个数量级。
3. 时间线里的长文 `text` 只是一条 `/i/article/<id>` 链接，必须按推文 id 再取一次 `/2/status/<id>`（脚本默认自动补）。
4. 批量时账号之间 sleep 1.2 秒，被限流表现为连续 500/空，等几分钟再试，不要密集重跑。
5. 失败必须报出来，单号失败不影响整体，但要点名并计数。

## 已知边界

- 搜索不可用；空时间线映射成 `code 404 + results []`；长文封面 `cover_media` 是 `{}`；`count` 只是提示，接口常给 11-13 条（脚本本地再截断）；镜像非官方维护，可能整站失效。

## 读评论

用户给一条推文链接说「连评论一起看」时，**先跑脚本，一条命令，3 秒内出结果，零依赖，不开浏览器**：

```bash
python3 ~/projects/x-free-reader/scripts/xreplies.py 'https://x.com/<handle>/status/<id>'   # markdown
python3 ~/projects/x-free-reader/scripts/xreplies.py <id> --json                           # 结构化
```

原理（细节和踩过的坑见 `references/comments-guest-page.md`）：

1. `https://x.com/i/status/<id>` 游客页服务端渲染，HTML 里直接带作者推文和被引用的上游提问、前排 3~4 条回复；
2. 按 `"id":"VHdlZXRSZXN1bHRzOjx<base64>"`（解出 `TweetResults:<推文id>`）切块，块内取 `full_text` / 首个 `rest_id` / `screen_name` / `created_at_ms`（UTC 毫秒，输出转北京时间）；
3. 被降权折叠、页面没渲染的回复只在 `"all_tweet_ids"` 里留 id，逐条打 `api.fxtwitter.com/i/status/<id>` 补齐。

**游客可见条数一定小于帖子的 `replies` 计数**，报告时两个数字分开写，缺的明说「未对游客展示」，不要推测补齐。要整份文档时整理成 md 落到 `~/x-posts/`，回复里给 `MEDIA:` 绝对路径。

只有明确要「全量 N 条」才值得走 nitter + playwright：选能过 Anubis 的实例，指定 hkvmiss / laxdmit 出口，避开绑着账号的落地 IP，装 Chromium 本身就要几分钟，慢是必然，提前说清。

详见 `references/fxtwitter-api.md`（与本技能同目录）。
