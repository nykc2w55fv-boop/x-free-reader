# AGENTS.md — 给编码 agent 的调用约定

这个仓库提供一个只读的 X 抓取器，单文件脚本 `scripts/xfetch.py`（Python 3.9+，标准库）。

## 命令

```bash
python3 scripts/xfetch.py status <x.com链接或推文ID> [--json] [--out FILE]
python3 scripts/xfetch.py user <@handle> [--count 20] [--hours 48] [--min-likes 0] [--json]
python3 scripts/xfetch.py watch --accounts FILE [--hours 36] [--out-dir DIR] [--sleep 1.2]
```

公共参数必须在子命令前或后都能用：`--no-browser`、`--attempts N`、`--verbose`、`--timeout N`。

## 改代码的硬约束

1. 只用标准库；playwright 是可选依赖，只能在函数体内 import，不能出现在模块顶层。
2. 成功判据是 `code == 200` 且（时间线）`results` 非空，不是 HTTP 状态码。
3. 兜底条件必须是「任何异常都试浏览器」，不能写成只认 403。
4. 错误一律写 stderr，stdout 只放正文/数据，方便管道。
5. 单账号失败不能中断批量任务，但必须出现在输出的异常段并计数。
6. 不引入任何密钥、Cookie、账号配置；这个项目永远不需要登录。

## 验证

```bash
python3 -m compileall -q scripts tests
python3 -m unittest discover -s tests -v     # 离线，不联网
```

联网冒烟（可选，会打镜像）：

```bash
python3 scripts/xfetch.py status 2131543712190837060 | head -5
python3 scripts/xfetch.py watch --accounts .examples/accounts.txt --hours 48
```

## 别做的事

- 不要用官方 X API 做备用通道（按条计费，容易 402，成本高 30 倍）
- 不要试图抓 x.com 网页或登录后的内容
- 不要在失败时编造正文；拿不到就报错
