# fxtwitter 镜像接口速查

所有请求都带 `User-Agent: Mozilla/5.0 ...`。返回都是 JSON。

## 端点

| 用途 | 端点 | 说明 |
|---|---|---|
| 单条推文/长文 | `GET /2/status/<id>` | 顶层键是 `status` |
| 单条（另一种写法） | `GET /<handle>/status/<id>` | 顶层键是 `tweet` |
| 账号资料 | `GET /2/profile/<handle>` | 含 `user`，不含时间线 |
| 账号时间线 | `GET /2/profile/<handle>/statuses?count=N` | 顶层 `code` / `results` / `cursor` |
| 搜索 | `GET /2/search?q=...` | **不可用**，恒 404/503 |

不带 `/2/` 的 `/<handle>/statuses` 是旧路径，会 404。

## 字段

单条推文对象：

```
id  url  text  raw_text  created_at  created_timestamp  lang
likes  replies  reposts  bookmarks  quotes  views
is_note_tweet  media{all[],photos[],videos[]}  article{}  author{}
```

`author`：`screen_name`、`name`、`followers`、`following`、`description`、`avatar_url`、`verification{verified,type}`。

`article`：`id`、`title`、`preview_text`、`created_at`、`modified_at`、`content.blocks[]`、`media_entities`、`cover_media`（实测为 `{}`）。

`content.blocks[]` 每项 `{key, text, type, data, entityRanges, inlineStyleRanges}`，正文取 `text`，按顺序用空行连接。`type` 常见 `unstyled`、`header-one`、`unordered-list-item`。

## 真值与失败长相

| 情况 | HTTP | 响应 |
|---|---|---|
| 成功 | 200 | `{"code":200,"status":{...}}` |
| 时间线成功 | 200 | `{"code":200,"results":[...],"cursor":{...}}` |
| 用户不存在 | 404 | `{"code":404,"message":"User not found"}` |
| 空/不可见时间线 | 404 或 200 | `{"code":404,"results":[],"cursor":{"top":null,"bottom":null}}` |
| 搜索禁令 | 503 | `{"code":503,"message":"X/Twitter search is unavailable due to current API limitations."}` |
| Cloudflare 人机校验 | 403 | HTML「Just a moment…」 |
| 镜像自身抖动 | 500 | `{"code":500,"results":[]}` |

**404/500 不一定是真错误**：同一 URL 用无头浏览器请求通常能拿回 200 + 数据。所以客户端必须「任何异常都去试浏览器」，并且对「200 但 results 空」也重试。

## 长文的两种形态

1. 推文本身就是长文：`/2/status/<id>` 直接带 `article.title` + `article.content.blocks`。
2. 时间线里的长文：`results[i].text` 只有一条 `https://x.com/i/article/<article_id>`，`article.title` 有、`blocks` 没有。要按**推文 id**（不是 article id）再调一次 `/2/status/<id>`。

## 实测记录

- 2026-10-24：`/2/search` 对中英文查询一律 404；`/2/profile/<handle>/statuses` 可用；官方 X API 题下 `xurl` 已 402。
- 2026-10-28：整站被 Cloudflare 拦，机房 IP 全 403；改用无头 Chromium 过后 200，20 个号 1 分 40 秒抓 82 条。
- 2026-12-13：`/2/status` 直连 200；`/2/profile/<handle>/statuses` 直连出现假 404/500，同一 URL 浏览器 1.6 秒拿到 11 条。关键词搜索 503。官方 API `credits depleted` 持续。

镜像非官方维护，以上只是当时的观测，不要当永久承诺。
