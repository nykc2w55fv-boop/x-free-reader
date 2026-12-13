# x-free-reader

**[English](README.en.md) · 简体中文**

免费读 X（推特）：推文正文、X 长文全文、账号时间线、批量盯号。不登录、不要 Cookie、不要 API key、不花钱。

数据来自公开镜像 `api.fxtwitter.com`，直连被 Cloudflare 拦时自动切无头浏览器。

## 它解决什么

之前读 X 只有两条路：官方 API（按条计费，额度一断就 402 `credits depleted`），或者爬网页（登录墙，抓到的是空壳）。这里走第三方 JSON 镜像：读一条和读一万条都一样免费，代价是它非官方维护，随时可能变。

## 能力

| 功能 | 命令 | 输出 |
|---|---|---|
| 单条推文 / 长文全文 | `xfetch.py status <链接或ID>` | 标题、正文、赞转评藏阅 |
| 账号时间线 | `xfetch.py user <@handle> --hours 48` | 逐条正文 + 数据，长文自动补全文 |
| 批量盯号 | `xfetch.py watch --accounts a.txt --out-dir out` | `watch_<日期>.md/.json` + 去重水位 |

拿不到：关键词搜索、评论串、视频文件、封面图。见 [docs/limits.md](docs/limits.md)。

## 安装（macOS）

只要 Python 3.9+，直连通道零依赖：

```bash
git clone https://github.com/nykc2w55fv-boop/x-free-reader.git
cd x-free-reader
python3 scripts/xfetch.py status 2131543712190837060
```

想加浏览器兜底（机房/代理 IP 常需要）：

```bash
pip3 install playwright
python3 -m playwright install chromium
```

## 使用

单条，直接认 x.com 分享链接（带 `?a=...&s=20` 也没问题）：

```bash
python3 scripts/xfetch.py status 'https://x.com/Khazix0918/status/2131543712190837060?a=1ECe65Rm&s=20'
```

实际输出（2026-12-13 实跑）：

```
[Sat Dec 12 00:16] @Khazix0918 · https://x.com/Khazix0918/status/2131543712190837060
《实测GPT-6.3 Astra，抱歉，这次我真的眩晕瘫坐了...》
赞 1553 / 转 110 / 评 154 / 藏 914 / 阅 268516

大周末的，本来准备睡觉了。
...
```

账号时间线，只要 48 小时内的：

```bash
python3 scripts/xfetch.py user @Morris_LT --count 20 --hours 48
```

结构化数据给程序用：

```bash
python3 scripts/xfetch.py user @Morris_LT --json --out out/morris.json
```

批量盯号，名单格式 `@handle` 一行一个，`[分类]` 单独一行表示分组：

```bash
cat > accounts.txt <<'EOF'
[认知]
@Morris_LT
[工具]
@dotey
@Khazix0918
EOF

python3 scripts/xfetch.py watch --accounts accounts.txt --hours 36 --out-dir ./out
```

跑完打印 md 路径，stderr 出一行摘要：`通道: 直连 · 新增 40 条 · 异常 0 个`。重复跑不会重复推，去重水位存在 `out/seen.json`。

## 通道与判据

1. 直连镜像（urllib），两次尝试。
2. 任何异常都切无头 Chromium 再过一遍，两次尝试。
3. 仍然失败就报错退出，附上各通道原因，不静默、不编造。

**判据不是 HTTP 200，而是 `code == 200` 且 `results` 非空。** 这个镜像会把失败伪装成 200 空列表，或者 404 `User not found`（其实是限流抖动），同一 URL 换浏览器就正常。

## 读评论（游客可见，无登录）

```bash
python3 scripts/xreplies.py 'https://x.com/<handle>/status/<id>'   # markdown
python3 scripts/xreplies.py <id> --json                           # 结构化
```

约 3 秒，零依赖，不开浏览器。做法是解析 x.com 游客页的服务端渲染数据：按
`"id":"VHdlZXRSZXN1bHRzOjx<base64>"` 切块拿正文、作者、时间，页面折叠掉的回复
从 `all_tweet_ids` 取 id 走 fxtwitter 补。

**只有游客可见的 3~4 条**，推文的 `replies` 计数是总数，两者分开报告。要全量必须上
nitter 实例 + playwright，慢且要指定出口，见
[references/comments-guest-page.md](references/comments-guest-page.md)。

## 作为技能给 agent 用

- Hermes：把整个仓库拷进 `~/.hermes/skills/`，或只拷 `SKILL.md` 到技能目录。
- Codex / Claude Code：读 [AGENTS.md](AGENTS.md) 和 [SKILL.md](SKILL.md) 即可，它们是纯文本约定。
- 其他 bot：把 SKILL.md 整段贴进系统提示也能用。

## 测试

离线，不碰网络：

```bash
python3 -m unittest discover -s tests -v
```

## 边界与风险

- 镜像非官方，X 收紧授权时可能整站失效。失效就如实报告，别换官方 API 烧钱（贵 30 倍以上，且容易 402）。
- 只读：发帖、点赞、关注这类写操作一概不做。
- 拿到的数据是公开可见范围，不含私密/受保护账号内容。
- 不要把抓下来的内容当自己的原创发布，来源是本项目的使用者责任。

## 许可

MIT，见 [LICENSE](LICENSE)。
