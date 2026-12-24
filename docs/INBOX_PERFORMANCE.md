# P2 信箱刷新性能与回归

2026-12-24，起始基线 `9f2a2c6`。使用临时 SQLite、纯合成原文（每封约 11,000 个 ASCII 字符）、无模型配置。先用 `tests/measure_mailbox.py old` 逐步建立 0、100、1000 封同一笔友可见信件，按照现有两秒刷新频率预热后每组测量整一分钟（30 次）。新增分页接口后按同样步骤执行 `new`。HTTP 响应体字节数为解码后的实体长度，**不含 HTTP 头、TLS 或传输压缩开销**。响应耗时在本机 FastAPI TestClient（进程内 ASGI 请求）测量，不是生产公网或浏览器渲染延迟。Chromium 真实页面测试另见下文。

| 可见信件 | 每分钟请求数（旧 / 新） | 旧版响应体 / 分钟 | 新版响应体 / 分钟 | 中位请求耗时（旧 / 新） | 最大请求耗时（旧 / 新） |
|---:|---:|---:|---:|---:|---:|
| 0 | 30 / 30 | 60 B | 0 B | 4.80 / 8.16 ms | 11.13 / 18.47 ms |
| 100 | 30 / 30 | 33,464,490 B | 0 B | 12.28 / 8.02 ms | 32.28 / 118.04 ms |
| 1000 | 30 / 30 | 334,703,520 B | 0 B | 107.15 / 24.53 ms | 290.47 / 59.32 ms |

原接口首次实体分别 2 B / 1,115,483 B / 11,156,784 B。分页首次元数据为 47 B / 9,899 B / 9,950 B，另有按需读取的原文请求。无变化时每组 30 次均为 304。小信箱存在固定请求开销，不承诺所有规模都更快；1000 封测试的中位耗时约下降 77%。测量中两个组的测试进程并行，耗时仅为当次环境参考，不代表目标机器实测。

## 最小改动

- 保留原本 GET /api/letters/{person} 完整正文契约；新前端使用 /api/letters/{person}/page，默认 50 条，返回预览、当前页元数据、总数以及正在读的信的元数据，即使它不在这一页。
- 页元数据内容哈希作为 ETag，客户端 If-None-Match 比对后无变化响应 304；正文单独 GET /api/letters/{person}/{letter}，遵守角色归属和到达时点校验。正文不可修改，不参与普通刷新；只在选择不同信件时读取。分页和原文响应带 Cache-Control: no-store，HTTP 缓存不保存私人信件。没有改变原文持久化和草稿机制。
- 查询不以最大 ID 作为游标；每次按可见时间查询，能够发现此前未到达且编号更小的回信。页外的正在阅读项也检查失败状态和路由状态。普通翻页及刷新保留选中正文，浏览器标签页 sessionStorage 仅记住信箱/笔友/页码/信件编号（不保存原文），重载后还原；不跨信箱，浏览器储存受限时仍可以读写。
- 页请求与正文请求独立使用序号及当前笔友、选中信件校验；迟到的响应不能覆盖新的选择。没有未完成请求时才发下一次轮询。不引入额外框架或事件流。

## 测试

```sh
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
(cd web && npm run build)
CHROMIUM_BIN=/path/to/chromium PYTHONPATH=. .venv/bin/python tests/browser_inbox_pages.py
CHROMIUM_BIN=/path/to/chromium PYTHONPATH=. .venv/bin/python tests/browser_drafts.py
PYTHONPATH=. .venv/bin/python tests/measure_mailbox.py old
PYTHONPATH=. .venv/bin/python tests/measure_mailbox.py new
```

独立分支验收：32/32 后端、Vue 类型检查、Vite 生产构建。Chromium 158.0.8127.0 使用真实本机 HTTP 应用验证 50 条页、304、页外正在阅读的旧信状态改变、编号低的晚到回信、翻页与手动刷新保持阅读、笔友切换竞态、草稿保留；既有草稿（含本机合成模型）、自主设置 UI、自主真实本机合成端点、创作、复盘五套浏览器脚本全通过。真实供应商和目标机性能未验证。

当前无数据库结构改动，分页 COUNT/预览查询仍需访问 SQLite；超大信箱、极深分页的查询成本未来应先测量再决定索引或游标。ETag 不减去 HTTP 头开销，频率保持两秒是为了保持当前到信状态可见性。
