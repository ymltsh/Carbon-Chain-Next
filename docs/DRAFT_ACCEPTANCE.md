# M1 草稿离线验收

基线 `666e74f` 的代码检查：读取、写入、寄出成功后删除都只使用 `draft:<角色编号>`，未包含数据库标识。没有在旧版运行跨库读取演示。以下结果来自修复后的前端生产构建和真实 Chromium，不是旧版实测。

| 检查 | 实测 |
| --- | --- |
| 同源 A → B → A，各库第一位笔友编号相同 | B 打开空草稿，A 恢复原文及原 UUID；同库重启不改标识 |
| A 的写信窗口保持打开，另起 B 库 | 出现信箱变更提示，暂停提交，编辑器仍能复制 A 原文 |
| 回包人工延迟时继续写信、切换笔友 | 确认只作用于原请求；后写的正文与另一笔友的草稿保留 |
| 服务端已收件，但浏览器未收到响应 | 刷新后仍可继续，重试复用相同 UUID；数据库没有重复原信 |
| 无模型、禁止存储、空间不足、损坏 JSON | 未配置可写而不可寄；存储异常明确提示，不把内存编辑显示为已保存 |
| 旧键和损坏记录 | 不自动认领、覆盖或删除 |
| 后端回归、生产构建 | Python 3.12 / Node 24，4 项单测通过，vue-tsc 与 Vite 通过 |

## 重跑

在隔离的开发目录安装项目依赖、构建前端。浏览器依赖仅用于测试，不属于应用运行依赖。

```bash
(cd web && npm ci && npm run build)
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip install playwright
.venv/bin/python -m playwright install chromium
.venv/bin/python tests/browser_drafts.py
git diff --check
```

也可通过 `CHROMIUM_BIN=/path/to/chromium` 指定已有可执行文件。本次在 Debian 13 云开发环境使用 Chromium 158.0.8127.0 无头模式。脚本启动应用真实入口、使用随机回环端口、临时数据库与独立浏览器上下文，全部为合成文字；配置分支只入本地队列且指向回环测试端点，未调用模型。此记录不等于真实供应商、目标实体机器、Android 或其他浏览器验收。关闭/刷新页面无法恢复从未写入磁盘的草稿，保存失败时须复制原文。
