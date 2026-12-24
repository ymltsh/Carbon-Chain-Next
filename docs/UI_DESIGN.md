# Carbon Chain Next · Corporate Clean 产品界面规范

本版按用户选定的 [StyleKit Corporate Clean v1.0.0](https://www.stylekit.top/en/styles/corporate-clean) 实际 design.md 和组件示例进行生产前端迁移，不是在先前自制主题上只换色。连续三栏信箱参考 [StyleKit Email Inbox](https://www.stylekit.top/zh/templates/email-inbox) 实际模板；[Fixed Sidebar](https://www.stylekit.top/en/styles/sidebar-fixed) 只提供固定导航与内容区域的结构依据，不混合视觉主题。原先通过评审的通信 UI 与独立控制台任务边界继续保留，见 [UI_SURFACES](UI_SURFACES.md)。AstrBot 等成熟应用曾作为架构参考；本版不复制任何第三方产品代码、商标、邮件示例或营销页面。

## 规范的单一来源

- [uiTheme.ts](../web/src/uiTheme.ts) 定义唯一明暗语义色 palette，同一份 token 生成真实 Vuetify theme 和根 CSS custom properties；[appearance.ts](../web/src/appearance.ts) 只管理本机主题选择。
- [style.css](../web/src/style.css) 统一基础尺寸、文字、布局、Vuetify 与原生控件的语义样式、响应式和减少运动偏好。新增工作区优先使用已注册标准组件和类，不为每页重新发明颜色、边框、字号、阴影或交互状态。
- Vue + Vuetify **3.7.11**（MIT）和 @mdi/js **7.4.47**（Apache-2.0）均版本锁定，沿用现有 Vue/TypeScript/Vite/Lucide。引入实际 VApp、VCard、VBtn、VList/VListItem、VChip、VAlert、VAvatar 等；不导入管理模板、图表、远程字体或 CDN。现有原生 select、number/checkbox/file/textarea、语义 form 和 dialog 保留其浏览器行为、标签与焦点边界。详见 [第三方组件说明](../web/THIRD_PARTY_NOTICES.md)。
- 同源 HTTP、共享信箱 composable、hash 路由、各管理面板的业务请求与确认流程不变，不使用演示数据替代实际 API。任何适用的错误、禁用、加载、空态和确认语义必须保留。

| 规则 | 落地标准 |
| --- | --- |
| 浅色 | StyleKit 主蓝 `#1e40af`、canvas `#f8fafc`、surface `#ffffff`、正文 `#0f172a`、focus `#3b82f6`。原次文字 `#64748b` 在浅蓝选中面实测对比不足 4.5:1，正文次文字改为 `#607088`；控件边线 `#76869b`，装饰线 `#e5e7eb`，选中面 `#eff6ff`。单蓝强调、成功/警告/错误提供文本/图标 |
| 深色适配 | CCN 自行做语义映射，非 StyleKit 官方暗色规范：canvas `#131922`、surface `#1c2532`、正文 `#e7edf6`、次文字 `#a4b1c3`、主操作和焦点 `#93b4ff`、选中 `#27364d` |
| 字型 | 本机 CJK 优先及系统回退，不下载字体；标题 30px，章节 20px，正文 16px/1.65，辅助说明 12–14px，控件 14–16px；CJK 400/500/700，按明确配置语言选择排版 locale，不识别或翻译原信；信件保留逐字原文与换行，正文行长约 70ch 且宽度不超过 680px |
| 尺度 | 8px 主节奏、常用 8/16/24/32px；小图标和字型允许 4/12px 微调。64px 桌面应用页头、56px 移动；240px 固定式目录/导航，控制台主区最大 1120px，单列设置表单最大 640px。卡片圆角12px、控件8px、状态胶囊；仅必要表面浅阴影，不套层层卡片 |
| 控件 | 所有主要操作至少 44px，键盘可触达；标准按钮、列表、表单、反馈与状态由 Vuetify 和统一原生控件规则控制。原生文件、选择及数值控件作用不变，select 保留真实箭头。不会凭视觉隐藏已保存凭据或授权边界 |
| 运动 | 仅短反馈，150ms ease-out；按减少运动偏好停用；不采用营销 hero、大卡抬升、渐变、循环动作或无意义插画 |
| 对比与焦点 | 普通文字 ≥4.5:1、重要非文字/焦点 ≥3:1、可见偏移焦点。320 CSS px 重排，真实按钮与链接语义、原生标签，抽屉 Escape/焦点恢复。参照 [WCAG 2.2](https://www.w3.org/TR/WCAG22/)，不是全量合规声明 |

## 各工作区应用

| 界面 | 结构与真实状态 |
| --- | --- |
| 通信 | 桌面固定通讯录 + 当前页信件列表 + 独立滚动阅读，连续表面、细分隔线和选中边标；不将列表/阅读分别包成圆角卡。读取/写信/草稿/复盘优先。较窄时通讯录折叠，760px 以下列表/阅读互斥；旧 URL/标识和阅读返回保留。筛选仅匹配**当前已加载页的预览及投递状态**，不搜索整库、不额外请求正文、不保存筛选词；翻页或切换笔友即清空。 |
| 空库概览 | 单一明确下一步（创建世界、添加笔友）和真实模型/单程投递状态，不把零值放大成统计卡，不复制第二套管理菜单。 |
| 有数据概览 | 真实 catalog 数量及有界的世界/笔友目录、就绪状态；“已配置”不等于服务连通。 |
| 世界与笔友 | 标准连接式列表/详情、单列编辑、明确保存/取消与打开某笔友信箱，管理范围独立。 |
| 模型连接/路由 | 独立连接列表和受限宽度表单、用途分节；原模型版本、密钥不回显、地址变更、路由冻结与显式确认不变。 |
| 创作资源 | 标准预览/确认分节、保留原文与各支持字段/截断提示；不把暂存预览写入别的角色。 |
| 自主与调试 | 配置、授权、事件、计划、日记/记忆/状态按既有分类分节，保留确认/预算/取消/暂停与来源。 |
| 服务与备份 | 活动/下次启动分离，HTTP LAN 明文提示及 TLS 文件上传限制不变；服务口令、证书、非覆盖快照与恢复等行为仍由后端管理。 |
| 学习与复盘 | 学习配置独立；短时复盘对话框保留原信、指导、缓存/关闭及原信范围。写信仍用原生 dialog，确保草稿及焦点语义。 |

## 实际生产渲染

全部来自独立临时合成世界、角色和信件，与试验原型不同，是实际应用接口和真实 Chromium 渲染。截图不含真实凭据、用户信箱与供应商数据，仅文档资源。

| 界面 | 预览 |
| --- | --- |
| 空通信 | ![空通信](ui-preview/01-mail-empty-light.png) |
| 空库控制台 | ![任务导向的空库](ui-preview/02-console-empty-light.png) |
| 桌面通信（浅色） | ![连续三栏](ui-preview/04-mailbox-light.png) |
| 桌面通信（深色） | ![连续三栏深色](ui-preview/04-mailbox-dark.png) |
| 模型连接 | ![连接列表与单列详情](ui-preview/06-models-light.png) |
| 控制台概览 | ![真实目录](ui-preview/19-console-overview-dark.png) |
| 世界与笔友 | ![管理范围](ui-preview/20-console-people-dark.png) |
| 服务设置 | ![服务与备份](ui-preview/12-runtime-light.png) |
| 移动端 | <img src="ui-preview/10-mobile-reading.png" width="220" alt="窄屏通信阅读"> <img src="ui-preview/11-mobile-navigation-dark.png" width="220" alt="独立控制台导航"> |

## 构建和验证

生产依赖新增后请先 `npm ci`，再构建。测试使用隔离临时 SQLite 和本机替身，不调用真实模型。

```sh
.venv/bin/python -m unittest discover -s tests -v
(cd web && npm ci && npm run build)
export CHROMIUM_BIN=/path/to/chromium
for s in drafts creative study agency_panel agency_e2e recovery inbox_pages unslop ui_redesign stylekit; do
  PYTHONPATH=. .venv/bin/python tests/browser_${s}.py || exit 1
done
# 实际私有 IPv4，受限云环境可加 --simulated-listener
PYTHONPATH=. .venv/bin/python tests/browser_lan_http.py --simulated-listener
git diff --check
```

`CCN_UI_SHOTS` 为全工作区实拍路径，`CCN_STYLEKIT_SHOTS` 为新增宽屏/窄屏专项路径。历史 [Unslop 视觉精修](UNSLOP.md) 保留当时的前后图与实测，已由当前规范取代；验收见 [ACCEPTANCE](ACCEPTANCE.md)。不宣称实体手机软键盘、实际目标设备或全量 WCAG 2.2 已验收。
