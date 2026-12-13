# 读 X 推文的评论（无登录）

目标：拿到一条推文下游客可见的回复，连同原帖整理成文档。

## 主路：一条命令

```bash
python3 ~/projects/x-free-reader/scripts/xreplies.py 'https://x.com/<handle>/status/<id>'   # markdown
python3 ~/projects/x-free-reader/scripts/xreplies.py <id> --json                           # 结构化
```

实测同一条帖子 2.8 秒，零依赖、不开浏览器。技能目录里也存了一份副本：`scripts/xreplies.py`，仓库丢了直接用它。

## 原理（照这个做，别自己改）

1. `GET https://x.com/i/status/<id>`，普通浏览器 User-Agent 就够。游客页是服务端渲染，HTML 里直接带作者推文、被引用的上游提问和排名靠前的 3~4 条回复。
2. 解析：先把 `\"` 反转义成 `"`，再按 `"id":"VHdlZXRSZXN1bHRzOjx<base64>"` 切块。base64 解出来是 `TweetResults:<推文id>`，用它当块边界。
3. 每块内取：

   - `"full_text"`：正文。JSON 反转义之后还要把字面的 `\n` 还原成换行；
   - 块内第一个 `"rest_id":"<19 位数字>"`：这条推文自己的 id；
   - `"screen_name"` / `"name"`：作者 handle 和显示名；
   - `"created_at_ms"`：UTC 毫秒，输出时转北京时间（+8）。

4. 兜底：从 `"all_tweet_ids"` 取出页面没渲染的 id，逐条打 `https://api.fxtwitter.com/i/status/<id>` 补齐（通常能多捞 1 条）。
5. 去重按推文 id，没有 id 时用「作者 + 正文前 60 字」。
6. 时间字段还有一种写法 `"created_at"`（字符串），两种都要兼容。

## 走过的弯路，别再踩

- **不要用「往前 4000 字符里最后一个 screen_name」这种取法**。推文块里作者在前、`reply_to_user_results` 和媒体 id 在后，取最近的那个会拿到别人的 handle 和别人的 id，结果是重复条目 + 链接串到别的推文上。必须用 TweetResults 块边界。
- 未登录 GraphQL `TweetDetail`：queryId 只能从页面 JS 里翻，翻到了也 404，别当主路。`POST /1.1/guest/activate.json` 能拿到 guest token，但没有可用 queryId，只够做单条读取。
- nitter 系镜像：`xcancel.com` 已停服（451），`sotwe.com`、`twstalker.com`、`lightbrd` 是 Cloudflare 硬盾，真浏览器引擎都过不去。试一家不通立刻回主路，不要逐家轮。
- `nitter.net` 之类实例会返回 **HTTP 200 的空壳占位页**。凡是 200 都要校验正文关键词再判定成功，否则会以为抓到了，解析出来全是空。
- `api.x.com/2/timeline/conversation/<id>.json`：带 guest token 也是 Cloudflare 挑战页（403 Just a moment）。
- **不要为了抓评论重装 playwright + Chromium**，光装就几分钟，只有「明确要全量 N 条」才值得。

## 快读（给人看，不做结构化）

```bash
curl -s -m 60 "https://r.jina.ai/https://x.com/<handle>/status/<id>"
```

输出里的 `## Conversation` 段已经把原帖、上游提问和前排回复排好，带时间链接和赞/转/评数。适合快速通读；要 JSON 仍走上面的脚本。加 `?s=20`、`?lang=en` 换排序实测条数不变，别指望靠这个翻页。

## 全量才走的慢路

明确要「9 条全量」时：找能过 Anubis 的 nitter 实例 + playwright 真浏览器引擎，指定 hkvmiss / laxdmit 出口，避开绑着账号的落地 IP（会污染账号权重）。这条路 20 分钟量级是正常的，开工前先告诉用户要多久。

## 报告口径

- 帖子的 `replies` 是总数，游客页通常只给 3~4 条。两个数字都写出来，缺口说明「未对游客展示」，不要推断或补写。
- 逐条给：作者显示名 + @handle、北京时间、原文、链接、图片地址（`?name=orig` 取原图）。
- 图片用 `vision_analyze` 读出来写进文档（截图里的 prompt 常是评论里最有价值的部分）。
- 整理成 md 存 `~/x-posts/<日期>-<作者>-<主题>.md`，回复里给 `MEDIA:<绝对路径>`；文档末尾留一节「抓取过程留痕」，写清哪些通道成功、哪些没拿到。
