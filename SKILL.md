---
name: x-free-read
description: 免费读取 X（推特）内容——单条推文正文、X 长文（Article）全文、账号最近时间线、批量盯号，全部走 fxtwitter 公开镜像，不要登录、不要 Cookie、不要 API key、不花钱。当用户给你一条 x.com 链接要你读原文，或要"看看某人最近发了什么/盯几个号有没有新帖/抓 X 上的长文"时使用。
---

# 免费读 X

## 何时使用

- 用户丢来一条 `x.com/.../status/...` 链接，问「这篇写了什么 / 帮我读原文 / 翻译一下」
- 要抓某条 X 长文（X Article，带标题和分段正文）的完整正文
- 要看某个账号最近 N 小时发了什么，或按名单批量盯号找新帖
- 需要推文的数据（赞、转、评、藏、阅、粉丝）做选题或拆解

## 不要使用

- **按关键词搜索 X**：fxtwitter 的 `/2/search` 已不可用（恒 503）。这个技能做不了关键词搜索，也没有免费替代，别硬试，直接告诉用户没有免费搜索通道
- 需要写操作（发帖、点赞、关注、私信）：本技能只读
- 需要评论串、转发链全量、视频下载：这些拿不到，见 `docs/limits.md`

## 先跑一句话判断

```bash
python3 scripts/xfetch.py status <链接或ID>
```

有正文就结束；报「取数失败」再往下看通道部分，不要一上来就装依赖。

## 三个命令

```bash
# 1) 单条：正文 + 标题 + 数据
python3 scripts/xfetch.py status https://x.com/Khazix0918/status/2131543712190837060

# 2) 账号时间线：默认补长文全文
python3 scripts/xfetch.py user @Morris_LT --count 20 --hours 48 --json

# 3) 批量盯号：落 md + json，自带去重水位
python3 scripts/xfetch.py watch --accounts accounts.txt --hours 36 --out-dir ./out
```

`accounts.txt` 每行一个 `@handle`，`[分类]` 单独一行表示分组：

```
[认知]
@Morris_LT
[工具]
@dotey
```

公共参数：`--no-browser`（禁浏览器）、`--verbose`（看每次重试）、`--attempts N`（默认 2）。

## 通道决策（按顺序，不要跳）

1. **直连** `api.fxtwitter.com`：标准库 urllib，零依赖。多数的 Mac 家宽 IP 能过。
2. **兜底：无头 Chromium**：直连被 Cloudflare 拦（403「Just a moment…」）或返回假 404/500 时自动切。需要一次性装：

```bash
pip3 install playwright && python3 -m playwright install chromium
```

脚本里 playwright 是可选依赖，写在函数内部 import，没装也不影响直连。

**关键：兜底条件必须是「任何异常」，不能只认 403。** 实测 fxtwitter 对某些 IP 会把失败伪装成 `404 User not found` 或 `500`，同一 URL 换浏览器立刻正常。只认 403 会漏掉一半账号，而且日志看起来像"用户不存在"。

## 数据在哪

| 要的东西 | 位置 |
|---|---|
| 长文正文 | `tweet.article.content.blocks[].text`，段落间空行 |
| 长文标题 | `tweet.article.title` |
| 普通帖正文 | `tweet.text` |
| 数据 | `likes` / `replies` / `reposts` / `bookmarks` / `quotes` / `views` |
| 作者 | `author.screen_name` / `author.name` / `author.followers` |
| 发布时间 | `created_at`（UTC 字符串）/ `created_timestamp`（秒） |
| 图片 | `media.all[].url` |

顶层有两种键名：`/2/status/<id>` 回 `status`，`/<handle>/status/<id>` 回 `tweet`，解析时两个都要兼容。

## 硬规则

1. **只走镜像接口，不爬 x.com 网页。** x.com 有登录墙，无 Cookie 抓不到；Jina Reader 匿名也被拦。
2. **不要用官方 X API 当备用。** 它按条计费且极度容易 402 `credits depleted`，比镜像贵 30 倍以上。镜像挂了就报告，不要换官方接口烧钱。
3. **时间线里的长文只是链接。** 那条帖的 `text` 通常就是 `https://x.com/i/article/<id>`，必须用 `/2/status/<推文id>` 再取一次才有 blocks。脚本默认自动补。
4. **失败要报出来。** `watch` 模式下单号失败不影响整体，但必须把异常写进 md 的「抓取异常」段；一个账号都没抓到时要打印 ⚠ 告警，不许静默。
5. **礼貌间隔。** 账号之间 sleep 1.2 秒，不要并发轰炸镜像。
6. **不要把「接口给了 200」当成成功。** 判据是 `code == 200` 且 `results` 非空；空 results 要重试。

## 已知边界（别当 bug 修）

- `/2/search`、`/2/search/users`：恒 404/503，X 已收紧未授权搜索
- 空时间线被映射成 `{"code":404,"results":[]}`，和「用户不存在」长得一样
- 长文封面 `article.cover_media` 返回 `{}`，封面只能从 `https://fxtwitter.com/i/status/<id>` 页面取
- `count` 只是上限提示，接口常一次给 11-13 条；脚本在本地按时间再截断一次
- 第三方镜像非官方维护，随时可能整站失效；失效就如实说，不要编造内容

详细接口与字段、错误码、历史实测记录见 `references/fxtwitter-api.md`。
