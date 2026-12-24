# AstrBot WebUI 参考 → CCN 应用设计体系

## 参考版本与可核验依据

本轮目标是用户提供实际 WebUI 截图所对应的 **AstrBot v4.29.4**。已检出真实公开 tag，commit `61335414433db721b3f7ecc93f90deafe0a59d78`。截至本轮 2026-12-24，[官方最新稳定发布](https://github.com/AstrBotDevs/AstrBot/releases/latest) 为 v4.30.5（2026-12-16，`153d3f1`）；因用户比较的是 4.29.4，刻意使用同一快照，不将后续版本或其他样式体系混搭。

实际审阅文件及可视证据：

| 来源 | 可执行结论 |
| --- | --- |
| [AGENTS.md](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/AGENTS.md)、[贡献指引](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/CONTRIBUTING.md) | 编写可复用组件、避免重复实现；对话框标题、text/tonal 动作风格保持一致；评审同步导航文档和相关截图。将同类约定落实为下面的共享组件契约与实际截图验收。 |
| [LightTheme](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/theme/LightTheme.ts)、[DarkTheme](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/theme/DarkTheme.ts) | 白色浅主题；深色 #1a1a1a 画布、#242424 surface；主蓝浅 #3c96ca、深 #5ba4d4；中性分隔、边框与语义反馈独立 |
| [字号/圆角](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/scss/_variables.scss)、[全局组件入口](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/plugins/vuetify.ts) | Outfit + Noto Sans 和 CJK 系统 fallback；14px 正文、12px 辅助、24px 页面标题，8px 基础圆角，真实 Vuetify 全局 defaults |
| [FullLayout](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/FullLayout.vue)、[侧栏](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/vertical-sidebar/VerticalSidebar.vue)、[顶栏](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/vertical-header/VerticalHeader.vue) | 40px 桌面工具栏，245px 固定导航（原版另有 56px 收起轨）；应用 chrome 连续、12px 内容 frame、6px 窗口余量，内容独立滚动；导航行约 36–38px，8px选中层；ChatUI 不显示完整控制台导航 |
| [dashboard-shell.css](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/styles/dashboard-shell.css) | 页面标题24px、说明14px、间距24px；常规仪表页面 max1560px、网格16px、卡片16px；不因参考展示统计而制造 CCN 不存在的数据 |
| [config-form.css](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/styles/config-form.css)、[通用配置组件](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/components/shared/AstrBotConfig.vue) | 配置行最小60px、12×16 padding；左侧14/12.5px 名称/解释，右侧控件 max270px，行分隔；≤720px 堆叠；字段圆角10px |
| [ProviderPage](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/views/ProviderPage.vue)、[ProviderSourcesPanel](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/components/provider/ProviderSourcesPanel.vue) | 1200px 限宽、**一个**16px 圆角工作台；280–320px 连接列表与1px分隔、右侧操作标题/URL/配置分组；中性紧凑 tabs、条目图标、14px 名称/12px 说明 |
| [ChatUI](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/components/chat/Chat.vue)、[官方 WebUI 文档](https://docs.astrbot.app/use/webui.html) | 同应用视觉语言，日常通信入口与管理任务分开；CCN 保留自身书信分页、阅读原文、草稿及复盘 |
| [官方 v4.29.4 配置截图](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/docs/zh/use/images/config-model-settings-zh.jpg) | 实图核对左标题/副说明、右字段、内部分隔、小型选中 tabs、白色连续表面；还对照用户提供的实机控制台/模型/ChatUI 截图（不入仓、不转发原图或其中数据） |

在独立临时目录阅读 AstrBot 本身，不复制 AGPL 源文件、商标、图标素材或用户的配置/聊天记录。这里是 CCN 自己的设计与 Vue 组件实现，以原有真实 API/功能为边界。

## 统一组件，不在页面重复实现样式

`web/src/uiTheme.ts` 是实际 Vuetify theme 与 CSS 根语义色的唯一来源，`web/src/style.css` 为标准 HTML/Vuetify 控件适配及共用基础，`web/src/ui/{design,shell,mail}.css` 分别负责可复用组件、应用 frame、通信专用布局。新页面不能自行定义一套色板、按钮尺寸或选择态。

| 可复用组件 | 用途/契约 |
| --- | --- |
| AppShell | 共享40px 桌面 / 56px触屏工具栏、245px 导航、独立 frame；slot 分离 brand/tools/sidebar/主内容，不混合通信与管理 navigation |
| PageTitle | title/description/actions，24px 标题和24px页间节奏 |
| SectionPanel | 真实 VCard 统一16px分组表面、标题说明及动作，compact 可容纳标准配置行 |
| ConfigRow | label/hint/controlId；桌面右侧270px，`wide` 对长 URL 360px，`stack` 对长文本；独立原生 label，60px行、14/12.5字号、720px以下堆叠 |
| ListDetail | 一个真实 VCard 的 300px列表、内部分隔、右详情；窄屏堆叠，必要时用原生 scope select |
| SectionTabs | 同一中性高亮、标准 VBtn 标签和可键盘操作 |
| ActionBar / StatusBadge | 统一紧凑动作与可读状态（文字+图标）；保存/重试/取消/删除受真实 disabled 与业务确认约束 |
| EmptyState / DialogTitle | 空态只给实际下一步、原生 dialog 标题与焦点，不造示例或用大模态代替工作区 |

视觉适配：浅色链接与控件焦点加深以满足抽样对比；主操作蓝保留 AstrBot 参考色，配可读文字。Outfit 与 Noto Sans 的独立 OFL 字体包本地构建，避免原站 CDN 字体方式；CJK 使用本机 fallback，信件阅读仍使用原有系统 CJK 栈与原文。桌面紧凑导航/toolbar 36–40px，主要提交与写信保持44px，移动控件加大；WCAG 2.2 中最小24px与这里产品默认目标不同。无 marketing hero、伪造指标或额外后台权限结构。

原生 `select`/`checkbox`/`file` 和输入类型保留真实浏览器语义，便于标签、数值转换、文件限制、对话框焦点与已有用户操作；信件正文排版与分页、长设定/导入预览是明确例外，不能强塞进270px设置行。通信与控制台分离是任务界面分离，不改变单用户同源权限。所有敏感 API、信箱 UUID、Host/Origin、版本与授权、LAN HTTP/TLS、防草稿串库、快照/恢复及真实模型请求边界不变。
