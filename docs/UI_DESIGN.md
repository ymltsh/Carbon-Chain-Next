# Carbon Chain Next · 工作区设计规范

本轮以实际可用的桌面应用为方向：中性浅/深灰界面、明确的任务导航、紧凑的配置工作区，通信保持舒适阅读排版。不是通用 Agent 控制台，不移植 AstrBot 的产品功能，不改变信箱协议或预置世界、角色、信件。与第一轮相比，移除了拟物邮戳、主题色铺满页面、巨型欢迎卡及堆叠管理弹窗。

## 调研来源与取舍

实际阅读并检出 AstrBot **v4.29.4** （`61335414433db721b3f7ecc93f90deafe0a59d78`），仅借鉴结构、密度和风格，不复制源码或引入其依赖：

- [MainRoutes](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/router/MainRoutes.ts)、[hash router](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/router/index.ts)、[FullLayout](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/FullLayout.vue)：持久应用壳、通信状态与页面切换解耦。CCN 用轻量固定枚举 hash 路由，FastAPI 无需新增 SPA catch-all。
- [sidebarItem](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/vertical-sidebar/sidebarItem.ts)、[VerticalSidebar](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/vertical-sidebar/VerticalSidebar.vue)：分组导航和窄屏抽屉。CCN 只保留真实通信/管理功能。
- [ProviderPage](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/views/ProviderPage.vue) 及其 [provider components](https://github.com/AstrBotDevs/AstrBot/tree/v4.29.4/dashboard/src/components/provider)：来源列表、当前详情、模型用途分区。CCN 用已有连接及分场景绑定，不增加供应商类型或模型能力探测。
- [Settings](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/views/Settings.vue)、[WelcomePage](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/views/WelcomePage.vue)：可独立访问的设置、紧凑分节和渐进引导，跳过引导也不会造数据。
- [Light/Dark theme](https://github.com/AstrBotDevs/AstrBot/tree/v4.29.4/dashboard/src/theme)、[字号与形状](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/scss/_variables.scss)、[仪表壳](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/styles/dashboard-shell.css)、[配置行](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/styles/config-form.css)：原项目使用中性背景、有限蓝色强调、8px 基础圆角、约 14px 正文、24px 标题及 60px 配置行，窄屏配置行堆叠。CCN 自有 token 和组件，不照搬颜色或样式文件。

设计规范依据：[Fluent 2 color](https://fluent2.microsoft.design/color)（中性色与品牌色角色）、[M3 tonal color](https://m3.material.io/styles/color/the-color-system/key-colors-tones)（语义色与表面）、[M3 canonical layouts](https://m3.material.io/foundations/layout/canonical-examples/overview)（列表/详情自适应）、[Carbon spacing](https://www.carbondesignsystem.com/building-blocks/foundations/spacing/overview) 与 [forms](https://www.carbondesignsystem.com/building-blocks/core/patterns/forms)（一致的间距和表单阅读顺序）、[WCAG 2.2](https://www.w3.org/TR/WCAG22/)（可测试可访问目标）。

## 可检查规范

| 项目 | 实现 |
| --- | --- |
| 表面与语义色 | 浅色 canvas / surface `#f5f6f8 / #ffffff`，深色 `#18191b / #222326`；蓝色仅用于主动作、当前选中、链接和就绪状态，警告/错误独立文本及语义色；没有以颜色作为唯一信息 |
| 字型 | 本机系统字体及 CJK 回退，不从网络加载；页面标题 24px/700，通用章节标题 18px/680，正文与控件 14px，辅助说明 13px；读信正文 16px、1.85 行高、保留原文换行。控件输入值正常字重 |
| 间距与形状 | 4/8/12/16/24/32px 为主要级差，工作区页面 24px 边距，组件 8px、普通卡 12px 圆角；边框区分表面，阴影仅轻微分层。所有主要按钮至少 44px 高 |
| 配置表单 | 模型来源选择/详情独立，桌面配置行左标签/说明右控件、主要配置行约 60px；分场景路由同卡分节，服务右侧主要输入限宽约 270px。窄屏左右行堆叠且保留原标签/确认/错误 |
| 响应式 | 宽屏全局侧栏与通讯录、列表详情并行；≤1120px 通讯录收起，≤760px 全局导航抽屉和单面列表/详情。主面板/卷动无正文方向横向溢出目标为 320 CSS px |
| 键盘/颜色 | 3px 可见焦点、真实链接/按钮/表单标签、当前项含语义标识、跳转链接、抽屉 Escape 返回触发控件、原生短时确认/编辑框。对比目标 WCAG 1.4.3 AA 普通文本 4.5:1 / 大字 3:1、1.4.11 AA 重要非文本 3:1、2.4.7 可见焦点、2.4.11 焦点不完全被作者内容遮挡、2.5.8 最小目标 24 CSS px 或符合间距/例外（44px 是本设计要求，不是该 AA 条款数值） |

这是本项目具体设计规则，不是全量 WCAG 合规或移植某个第三方设计系统的声明。

## 信息架构与组件

| 页面 | 任务 |
| --- | --- |
| 信箱 | 通讯录、按角色通信、50 条分页、已寄/来信状态和正文，原有写信/草稿/重试/阅读中复盘保留 |
| 模型配置 | 模型连接（来源列表、详情、固定测试）、分场景路由（全局或笔友、对话/决策、独立记忆，链接到复盘设置） |
| 服务设置与备份 | 当前运行/下次启动、网络传输与口令；快照列表、创建与非覆盖恢复；保存不自动重启 |
| 学习设置 | 全局独立指导连接与开关；具体已寄信件的复盘仍在阅读上下文中明确授权 |
| 创作资源 | 明确世界/笔友作用域；已启用资源，JSON 导入和只读预览并排、移动堆叠；确认写入、移除 |
| 自主笔友 | 当前角色与状态、活动设置和授权、单独调试页内区；计划、记忆、日记与状态、执行记录分开浏览，默认不展开内部状态 |
| 开始通信 | 真实空库的三步清单，可跳过、恢复；不制作演示数据 |

`WorkspaceNavigation.vue` 是持久壳的分组导航；`workspaceRoute.ts` 只编码白名单页面/分区及信箱 UUID、世界/笔友/信件 ID、页码和移动阅读状态。深链接、刷新与前进/后退通过相同校验进入；不同信箱 UUID 拒绝旧 ID，错误的世界与笔友组合不会选中角色；真实 API 仍用 X-Mailbox-ID。URL 不包含正文、配置名称、草稿、设定或密钥。目标是恢复通信状态，管理表单的未保存输入不会跨页面、刷新或不同作用域保存；管理页内部分区切换不需要重新注册整套模型连接。

`useMailbox.ts` 保持信箱状态单一来源及请求序号、ETag、晚回包/寄出确认隔离；`appearance.ts` 保存主题和当前页本地已读标识；`App.vue` 协调视图与编辑表单，管理页不再嵌套 dialog。只有新建/编辑、写信、选中原信的复盘与实际确认保留短时对话上下文。API 与服务器没有增加新功能。创作预览按世界和角色复位，异步预览晚回包不能复活旧作用域；已提交的写请求不是被导航取消的事务。

未读仅当前已加载页实际已到达来信，只有信箱可见阅读区域才标已读。按信箱与笔友保存最多最近 1000 个已读标识。主题、草稿、已读与会话的页码/选中编号仍为本机存储；换浏览器/信箱不同或禁用存储时不保证阅读标记延续。

## 实际浏览器截图

以下为临时合成世界、笔友、信件和本机模型替身的真实渲染，未使用实际用户资料、凭据或供应商；图片在文档中，不打包至生产。

| 页面 | 预览 |
| --- | --- |
| 信件阅读（深色桌面） | ![通信工作区](ui-preview/04-mailbox-dark.png) |
| 模型连接（深色桌面） | ![模型来源与详情](ui-preview/06-models-dark.png) |
| 分场景路由（深色桌面） | ![分场景模型](ui-preview/15-routing-dark.png) |
| 服务启动配置（浅色桌面） | ![服务设置](ui-preview/12-runtime-light.png) |
| 创作资源（深色桌面） | ![作用域、导入和预览](ui-preview/08-import-dark.png) |
| 移动端阅读（390×844） | <img src="ui-preview/10-mobile-reading.png" width="280" alt="移动端阅读与返回信件列表"> |

## 重跑与验收范围

基线 main `ac402aab250cadbda74769a5701e0739d16610da`，本轮只有前端、测试入口与文档，未合并其他独立 QA 分支。隔离环境真实 HTTP + Chromium：

```sh
.venv/bin/python -m unittest discover -s tests -v
(cd web && npm ci && npm run build)
export CHROMIUM_BIN=/path/to/chromium
for s in drafts creative study agency_panel agency_e2e recovery inbox_pages; do
  PYTHONPATH=. .venv/bin/python tests/browser_${s}.py || exit 1
done
CCN_UI_SHOTS=/tmp/ccn-workspaces-shots PYTHONPATH=. .venv/bin/python tests/browser_ui_redesign.py
git diff --check
```

完整脚本输出所有主要页面的浅色/深色桌面、移动截图和可重复回归记录。测试验收与限制见 [ACCEPTANCE](ACCEPTANCE.md)；并非实体手机、实际系统输入法、读屏、全部语言字体或 WCAG 完整审计，不代表真实模型质量或部署环境联调。
