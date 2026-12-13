# fxtwitter 镜像接口速查

所有请求带 `User-Agent: Mozilla/5.0 ...`，返回 JSON。

## 端点

| 用途 | 端点 | 说明 |
|---|---|---|
| 单条推文/长文 | `GET /2/status/<id>` | 顶层键 `status` |
| 单条（别写法） | `GET /<handle>/status/<id>` | 顶层键 `tweet` |
| 账号资料 | `GET /2/profile/<handle>` | 含 `user`，不含时间线 |
| 账号时间线 | `GET /2/profile/<handle>/statuses?count=N` | 顶层 `code`/`results`/`cursor` |
| 搜索 | `GET /2/search?q=...` | **不可用**，恒 404/503 |

不带 `/2/` 的 `/<handle>/statuses` 是旧路径，404。

## 字段

推文对象：`id url text created_at created_timestamp lang likes replies reposts bookmarks quotes views is_note_tweet media{} article{} author{}`。

`author`：`screen_name name followers following description avatar_url verification{verified,type}`。

`article`：`id title preview_text created_at modified_at content.blocks[] media_entities cover_media`（`cover_media` 实测为 `{}`）。

`content.blocks[]` 每项 `{key,text,type,data,entityRanges,inlineStyleRanges}`，正文取 `text` 按空行连接；常见 `type`：`unstyled`、`header-one`、`unordered-list-item`。

## 真值与失败长相

| 情况 | HTTP | 响应 |
|---|---|---|
| 成功 | 200 | `{"code":200,"status":{...}}` |
| 时间线成功 | 200 | `{"code":200,"results":[...],"cursor":{...}}` |
| 用户不存在 | 404 | `{"code":404,"message":"User not found"}` |
| 空/不可见时间线 | 404 或 200 | `{"code":404,"results":[],"cursor":{...}}` |
| 搜索禁令 | 503 | `search is unavailable due to current API limitations` |
| Cloudflare 校验 | 403 | HTML `Just a moment…` |
| 镜像抖动/限流 | 500 | `{"code":500,"results":[]}` |

**404/500 不一定是真错误**：同一 URL 用无头浏览器通常拿回 200。客户端必须「任何异常都试浏览器」，并对「200 但 results 空」重试。

## 长文的两种形态

1. 推文本身就是长文：`/2/status/<id>` 直接带 `article.title` + `article.content.blocks`。
2. 时间线里的长文：`results[i].text` 只有一条 `https://x.com/i/article/<article_id>`，有 `article.title` 没有 blocks。要按**推文 id**（不是 article id）再调一次 `/2/status/<id>`。

## 实测记录

- 2026-10-24：`/2/search` 中英文查询一律 404；时间线可用；官方 API 已 402。
- 2026-10-28：整站被 Cloudflare 拦，机房 IP 全 403；无头 Chromium 过后 200，20 个号 1 分 40 秒 82 条。
- 2026-12-13：单条直连 200；时间线直连出现假 404/500，浏览器 1.6 秒拿到 11 条；搜索 503；官方 API 持续 `credits depleted`；密集请求后镜像对我们 IP 连续 500，隔一段时间自行恢复。

镜像非官方维护，以上只是当时观测，不当永久承诺。
