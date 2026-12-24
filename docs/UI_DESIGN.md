# 私人邮局 · UI 重构设计与验收

适用于 Carbon Chain Next，不采用通用 Agent 控制台的信息架构。用户的核心任务是**认识另一个世界的人、写下一封信，以及在回信到达时安静阅读**。管理模型、部署和角色内部状态是支持任务，不应与通信争夺首屏。新界面不增加后端 API 或模型调用，不预置角色、世界、信件或假模型。

## 设计依据与落实

- Material Design 3 [Canonical layouts](https://m3.material.io/foundations/layout/canonical-examples/overview) 与官方可读的 [list-detail 指南](https://developer.android.com/develop/adaptive-apps/guides/canonical-layouts)：扩展宽度同时呈现目录、列表与详情，窄宽度保留当前选中对象并在列表、详情之间导航。借鉴 [M3 List Accessibility](https://m3.material.io/components/lists/accessibility) 的非纯颜色选中指示、明确选择与焦点；不复制 Android 专用组件。
- [M3 Design for desktop](https://m3.material.io/foundations/desktop/components)：工具和支持任务分离成独立面板，保留合适的交互尺寸。这里使用浏览器原生 dialog 及本地应用布局，不引入 Android 组件或新 UI 框架。
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/) 作为可测试目标：1.4.3 AA 普通文本 4.5:1、大字 3:1；1.4.11 关键图形或控件辨识 3:1；1.4.10 在 320 CSS px 重排而不要求横向滚动；2.4.7 可见焦点、2.4.11 AA 焦点不被作者内容完全遮住；2.5.8 AA 指针目标最小 24×24 CSS px 或满足间距/规定例外。此设计优先 44×44 CSS px 按钮与全宽可点标签，44×44 不是 2.5.8 AA 的数值。使用真实按钮、标签、标题、当前项标识、原生对话框和非纯颜色状态。测试覆盖下文场景，**不是 WCAG 全量合规审计**。

## 信息架构

| 区域 | 任务 |
|---|---|
| 顶栏 | 邮局身份、当前模型状态、主题切换、统一设置；移除多个并列管理入口 |
| 通讯录 | 世界下的笔友，明确当前选中对象；直接新增、编辑世界，在笔友工作台编辑笔友 |
| 往来信件 | 50 条页、手动刷新、投递状态、日期、可读预览、当前页本机未读 |
| 信纸阅读 | 发信者、时间、状态、原文；按需要回信、重投或复盘。正文充分留白且使用衬线阅读字体 |
| 设置中心 | 全局：模型配置（对话、记忆）、服务/备份、学习设置；当前世界及笔友：创作资源、自主笔友及折叠的角色调试 |
| 初次打开 | 先建世界、再认识笔友、按需配置投递模型。可先写草稿；引导可跳过并重新打开，空信箱仍真实空白 |

移动宽度（≤760px）使用单面列表/阅读和可展开通讯录，列表返回保留选中状态，不自动跳转阅读未选中的信。中等宽度（≤1023px）通讯录收为折叠区域，扩展宽度并排三栏。大屏长列表独立滚动保留阅读区域。原信、回信到达时间、页外选中信件、UUID 防重、草稿恢复和重投确认的已有协议不改。

未读**仅限已加载的当前页、实际已经到达的来信**，不是服务端全局状态：进入可见阅读页才标记当前浏览器已读。按信箱 UUID 及笔友编号保存最多最近 1000 个已读标识，不保存原文、不新增轮询；若存储不可用、换浏览器或很旧标识超出保存量，本地标记可能重新显示未读。

## 视觉系统与组件边界

在 `web/src/style.css` 统一色彩/边框、间距、圆角、阴影及焦点：浅色米白纸张、墨绿操作、棕色邮戳；深色绿黑背景、低眩光信纸与浅薄荷操作。系统字体承担导航和表单，正文和文学标题选用本地衬线字体回退；不请求远程字体或素材。间距按 4/8/12/16/24/32 CSS px，主要按钮至少 44px 高。遵循系统主题，可在浏览器切换并保存本地偏好；存储不可用则仍可使用。加载、空态、未配置、错误、旧信箱锁定使用不同文本反馈。

- `useMailbox.ts`：信箱会话、API/mailbox header 锁、异步请求序号及 ETag、分页/选中正文、独立草稿与寄出确认、刷新、状态。
- `appearance.ts`：系统及本地主题偏好、当前页已到达信件的本地已读标识。
- `Welcome.vue`：可跳过的开始指南和真实空信箱；没有预置数据。
- `SettingsHub.vue`：按作用域组织独立原生对话框导航。已有 ModelSettings、RuntimeSettings、CreativeImport、LetterStudy、AutonomySettings 保持各自的业务职责。
- `App.vue`：呈现通讯录、阅读/列表布局，编辑表单与组件间协调。移除原仅用于 VBtn 的 Vuetify 运行时依赖，保留 Vue、Vite、TypeScript 及本地 Lucide 图标。

## 实际浏览器截图

以下图片均来自本轮 Chromium 158 实际运行的独立临时合成信箱和本机模型替身。虚构世界、笔友、信件仅为测试资料，不会被生产启动预载。图片位于文档目录，不打包到应用。

| 页面 | 预览 |
| --- | --- |
| 初次打开（浅色桌面） | ![空库引导](ui-preview/01-onboarding-light.png) |
| 通信工作台（深色桌面） | ![通信工作台](ui-preview/04-mailbox-dark.png) |
| 分组设置（深色桌面） | ![设置中心](ui-preview/05-settings-dark.png) |
| 移动端阅读（390×844） | <img src="ui-preview/10-mobile-reading.png" width="280" alt="移动端阅读与返回信件列表"> |

完整复测脚本可另外产出浅色通信、写信表单、模型、服务、学习、创作、自主设置、深色移动阅读和移动设置等截图。

## 本轮验收

基线为 main `ceb804ae3ab09bdff2bb9be1215aa8f421260e50`。独立分支重新实现响应式样式，不合入其他未合并 QA 分支，也不改变服务器数据或后端。Python 3.12.16 / Node 24.24.0 / Debian 13 / Chromium 158.0.8127.0，全部在临时库测试。

- **后端**：61/61 unittest 通过。
- **前端**：vue-tsc 和 Vite 生产构建通过（CSS 20.88 kB、JS 145.72 kB，Vite 输出未压缩体积；原 Vuetify 样式及运行时不再进入产物）。
- **真实 Chromium 既有工作流**：drafts（含 browser_config）、creative、study、agency_panel、agency_e2e、recovery、inbox_pages 七套均退出 0。设置导航脚本改由实际统一入口进入；原有功能断言保留。验证草稿跨信箱、晚回包、丢响应、存储限制、模型三路分场景、局部编辑、备份、创作预览、独立复盘、自主与中断恢复及分页。
- **新 UI**：实际 HTTP 应用、两次本机合成模型调用；1440×900 空库引导/跳过/恢复、配置前暂存、寄出收信、当前页未读读后变化、主题保存与刷新、真实打开各管理面板；390×844、360×800、320×640 模拟触摸、名单切换、列表/阅读、长姓名及连续长词、对话框缩短高度、草稿恢复、设置。检查页面/对话框无横向溢出和按钮横向越界。本轮正文读入两封对应回信，另一位笔友无信件，也未产生额外调用。
- **可访问性检查**：Tab 可达跳转链接、3px 可见焦点、Enter 到通信工作台、Esc 关闭设置后返回触发按钮。通过程序依据 WCAG 相对亮度计算实际 CSS token 的 12 组配对；浅色普通文字最低 5.25:1，深色最低 5.36:1，焦点最低 6.71:1；控件边框相对纸张或面板最低 4.21:1。未测试所有状态、辅助技术、所有语言字体/缩放组合、实体手机软键盘或系统读屏。不能宣称完整 WCAG 2.2 合规。

### 重跑

```sh
.venv/bin/python -m unittest discover -s tests -v
(cd web && npm ci && npm run build)
export CHROMIUM_BIN=/path/to/chromium
for s in drafts creative study agency_panel agency_e2e recovery inbox_pages; do
  PYTHONPATH=. .venv/bin/python tests/browser_${s}.py || exit 1
done
CCN_UI_SHOTS=/tmp/ccn-ui-preview PYTHONPATH=. .venv/bin/python tests/browser_ui_redesign.py
git diff --check
```

未使用真实模型或私人信箱做界面测试；实体设备和实际部署上的长期使用、视觉偏好与无障碍全量审计仍需各自验收。
