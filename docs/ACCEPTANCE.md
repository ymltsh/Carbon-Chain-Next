# 开发分支验收与重跑

分支：`sol/m1-mailbox-recovery`。生产代码不带示例信箱、演示回复或备用假模型。验收使用新建临时目录、随机本机端口和合成信件；用本机测试端点检查请求与回包，不向真实供应商发送内容。

从仓库根目录运行（Python 3.12、Node 24、npm、OpenSSL、Chromium）：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt playwright
(cd web && npm ci && npm run build)
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m playwright install chromium
# 已安装兼容 Chromium 时可改用 export CHROMIUM_BIN=/path/to/chromium
for suite in drafts creative study agency_panel agency_e2e; do
  .venv/bin/python "tests/browser_${suite}.py" || exit 1
done
```

| 验收范围 | 实际检查 |
| --- | --- |
| 基础与书信 | 本地 HTTP/HTTPS、身份校验、快照和不覆盖恢复；跨库草稿、迟到回包、去重、积压与故障恢复、跨世界同名笔友隔离、连接和版本管理 |
| 自主决策 | 暂停、取消计划、预算、跨日恢复、离线合并、迟到决策丢弃；真实浏览器经 API 寄合成信，本机服务仅收到一次决策调用，产生回信、记忆、日记和可取消计划 |
| 创作资源 | 文件或粘贴预览不写入；确认后持久化。跨角色与世界归属、深度、宏和预算等由后端用例验证。详见[支持的格式子集](CREATIVE_IMPORT.md) |
| 学习复盘 | 只按需对选中的已寄原信分析；关闭、取消、缓存、独立模型与 RP 隔离。见[历史信件复盘](STUDY.md) |

未做：真实供应商的可用性、花费和回信质量；用户实际目标设备上的安装、证书信任、局域网及长期运行；公开部署或发布。单用户、单进程、服务端数据库明文保存通信与界面配置的模型凭据，应保护数据目录及备份。完整酒馆兼容、可执行扩展、多用户和群聊不在本版范围。
