# Carbon Chain Next · 工作区设计规范

视觉规范沿用第二轮实际参考设计；第三轮已将产品导航拆分为[通信 UI 与独立控制台](UI_SURFACES.md)，所列视觉规则适用于两个界面。设计以实际可用的应用为方向：中性浅/深灰界面、明确的任务导航、紧凑的配置工作区，通信保持舒适阅读排版。不是通用 Agent 控制台，不移植 AstrBot 的产品功能，不改变信箱协议或预置世界、角色、信件。与第一轮相比，移除了拟物邮戳、主题色铺满页面、巨型欢迎卡及堆叠管理弹窗。

## 调研来源与取舍

实际阅读并检出 AstrBot **v4.29.4** （`61335414433db721b3f7ecc93f90deafe0a59d78`），仅借鉴结构、密度和风格，不复制源码或引入其依赖：

- [MainRoutes](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/router/MainRoutes.ts)、[hash router](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/router/index.ts)、[FullLayout](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/FullLayout.vue)：持久应用壳、通信状态与页面切换解耦。CCN 用轻量固定枚举 hash 路由，FastAPI 无需新增 SPA catch-all。
- [sidebarItem](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/vertical-sidebar/sidebarItem.ts)、[VerticalSidebar](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/vertical-sidebar/VerticalSidebar.vue)：分组导航和窄屏抽屉。CCN 只保留真实通信/管理功能。
- [ProviderPage](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/views/ProviderPage.vue) 及其 [provider components](https://github.com/AstrBotDevs/AstrBot/tree/v4.29.4/dashboard/src/components/provider)：来源列表、当前详情、模型用途分区。CCN 用已有连接及分场景绑定，不增加供应商类型或模型能力探测。
- [Settings](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/views/Settings.vue)、[WelcomePage](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/views/WelcomePage.vue)：可独立访问的设置、紧凑分节和渐进引导，跳过引导也不会造数据。
- [Light/Dark theme](https://github.com/AstrBotDevs/AstrBot/tree/v4.29.4/dashboard/src/theme)、[字号与形状](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/scss/_variables.scss)、[仪表壳](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/styles/dashboard-shell.css)、[配置行](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/styles/config-form.css)：原项目使用中性背景、有限蓝色强调、8px 基础圆角、约 14px 正文、24px 标题及 60px 配置行，窄屏配置行堆叠。CCN 自有 token 和组件，不照搬颜色或样式文件。

设计规范依据：[Fluent 2 color](https://fluent2.microsoft.design/color)（中性色与品牌色角色）、[M3 tonal color](https://m3.material.io/styles/color/the-color-system/key-colors-tones)（语义色与表面）、[M3 canonical layouts](https://m3.material.io/foundations/layout/canonical-examples/overview)（列表/详情自适应）、[Carbon spacing](https://www.carbondesignsystem.com/building-blocks/foundations/spacing/overview) 与 [forms](https://www.carbondesignsystem.com/building-blocks/core/patterns/forms)（一致的间距和表单阅读顺序）、[WCAG 2.2](https://www.w3.org/TR/WCAG22/)（可测试可访问目标）。

本轮 [Unslop 视觉质量复核](UNSLOP.md) 保留双壳与中性风格，针对排版、间距和重复元素做轻度精修，下面为当前规范。

## 可检查规范

| 项目 | 实现 |
| --- | --- |
| 表面与语义色 | 浅色 canvas / surface `#f5f6f8 / #ffffff`，深色 `#18191b / #222326`；蓝色仅用于主动作、当前选中、链接和就绪状态，警告/错误独立文本及语义色；没有以颜色作为唯一信息 |
| 字型 | 本机 CJK 优先及平台回退，不从网络加载；真实 400/500/700 权重；页面标题 24px/700，通用章节标题 18px/700，正文与控件 14px，辅助说明 13px；读信正文 16px、1.7 行高、宽度上限 68ch，保留原文换行。显式 CJK 语言配置只作用于排版 locale |
| 间距与形状 | 4/8/12/16/24/32px 为主要级差，工作区页面 24px 边距，组件 8px、普通卡 12px 圆角，壳头部桌面 64px、移动 56px；边框区分表面，阴影仅轻微分层。所有主要按钮至少 44px 高 |
| 配置表单 | 模型来源选择/详情独立，桌面配置行左标签/说明右控件、主要配置行约 60px；分场景路由同卡分节，服务右侧主要输入限宽约 270px。窄屏左右行堆叠且保留原标签/确认/错误 |
| 响应式 | 宽屏通信端仅通讯录与列表详情并排；≤960px 通讯录收起，≤760px 单面列表/详情；控制台独立侧栏在≤760px 收为抽屉。主面板/卷动无正文方向横向溢出目标为 320 CSS px |
| 键盘/颜色 | 3px 可见焦点、真实链接/按钮/表单标签、当前项含语义标识、跳转链接、抽屉 Escape 返回触发控件、原生短时确认/编辑框。对比目标 WCAG 1.4.3 AA 普通文本 4.5:1 / 大字 3:1、1.4.11 AA 重要非文本 3:1、2.4.7 可见焦点、2.4.11 焦点不完全被作者内容遮挡、2.5.8 最小目标 24 CSS px 或符合间距/例外（44px 是本设计要求，不是该 AA 条款数值） |

这是本项目具体设计规则，不是全量 WCAG 合规或移植某个第三方设计系统的声明。

## 信息架构与组件

最新的[独立通信 UI 与控制台规格](UI_SURFACES.md) 包含实际成熟产品架构来源、导航树、每项功能归属、用户旅程、两套独立范围、旧链接迁移、安全边界及回归清单。

通信页面不呈现控制台菜单、开发者准备步骤、角色设定或系统配置。控制台具有自身管理导航和概览，独立管理世界/角色、创作资源、自主、模型、服务及学习设置。两者共享本机主题和单一信箱/API composable。通信状态在控制台导航期间保留；控制台范围选择不会改变通信世界/笔友/页码，明确打开某笔友信箱才切换。UI 分离不是权限隔离。

未读仅当前已加载页实际已到达来信，只有信箱可见阅读区域才标已读。按信箱与笔友保存最多最近 1000 个已读标识。主题、草稿、已读与会话的页码/选中编号仍为本机存储；换浏览器/信箱不同或禁用存储时不保证阅读标记延续。

## 实际浏览器截图

以下为临时合成世界、笔友、信件和本机模型替身的真实渲染，未使用实际用户资料、凭据或供应商；图片在文档中，不打包至生产。

| 界面 | 预览 |
| --- | --- |
| 默认空通信页面（浅色） | ![无笔友及简洁下一步](ui-preview/01-mail-empty-light.png) |
| 独立控制台空库概览（浅色） | ![真实世界/笔友及初始化清单](ui-preview/02-console-empty-light.png) |
| 通信阅读（深色） | ![通讯录、信件和正文，无管理菜单](ui-preview/04-mailbox-dark.png) |
| 控制台概览（深色） | ![控制台真实配置状态](ui-preview/19-console-overview-dark.png) |
| 控制台世界与笔友（深色） | ![管理详情与明确打开信箱](ui-preview/20-console-people-dark.png) |
| 控制台模型连接（深色） | ![独立配置工作区](ui-preview/06-models-dark.png) |
| 移动通信 / 控制台 | <img src="ui-preview/10-mobile-reading.png" width="220" alt="移动通信阅读"> <img src="ui-preview/11-mobile-navigation-dark.png" width="220" alt="移动控制台独立导航"> |

## 重跑与验收范围

独立双壳重构基线 main `1100935aed4607dbd238d40601f364b67ea59cc0`；Unslop 精修基线 `309445d27be8c6e970475e9b51873211a82f6c51`，本轮只有前端、测试入口与文档，未合并其他独立 QA 分支。隔离环境真实 HTTP + Chromium：

```sh
.venv/bin/python -m unittest discover -s tests -v
(cd web && npm ci && npm run build)
export CHROMIUM_BIN=/path/to/chromium
for s in drafts creative study agency_panel agency_e2e recovery inbox_pages; do
  PYTHONPATH=. .venv/bin/python tests/browser_${s}.py || exit 1
done
CCN_UI_SHOTS=/tmp/ccn-surfaces-shots PYTHONPATH=. .venv/bin/python tests/browser_ui_redesign.py
PYTHONPATH=. .venv/bin/python tests/browser_unslop.py
git diff --check
```

完整脚本输出所有主要页面的浅色/深色桌面、移动截图和可重复回归记录。测试验收与限制见 [ACCEPTANCE](ACCEPTANCE.md)；并非实体手机、实际系统输入法、读屏、全部语言字体或 WCAG 完整审计，不代表真实模型质量或部署环境联调。
