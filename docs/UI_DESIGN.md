# Carbon Chain Next · WebUI 设计体系

当前生产视觉以用户实际使用的 AstrBot **v4.29.4** WebUI 为参考，不混合其他风格；[参考版本、源文件、官方可视证据和逐项组件契约](ASTRBOT_UI.md) 是本项目执行规范。此前 Corporate Clean/Unslop 等保留在历史提交和 [Unslop 历史记录](UNSLOP.md)，不是当前样式指令。

## 单源设计实现

- [uiTheme.ts](../web/src/uiTheme.ts)：真实 Vuetify 和原生 CSS 同一语义 palette。浅色白画布、主蓝 #3c96ca；深色 #1a1a1a 画布、#242424 chrome 与 surface、#5ba4d4 主蓝；只在全局导航、主操作和链接强调，模型/角色来源列表使用中性选中。
- [ui/](../web/src/ui)：实际共享 Vue/Vuetify 组件，而非页面复制 CSS。AppShell、PageTitle、SectionPanel、ConfigRow、ListDetail、SectionTabs、ActionBar、StatusBadge、EmptyState、DialogTitle 负责统一行为与视觉；原生表单和 dialog 保留真正的 labels、输入类型、焦点、安全确认。样式分为基础 adapter、共享组件、应用 shell 和阅读专用布局；禁止每页重复配色/按钮/通用表单规则。
- Vuetify 3.7.11 与 MDI SVG 沿用锁定版本，本轮独立加入 Outfit/Noto Sans OFL 本地字体；不下载运行时外部字体，不复制第三方模板。参见 [第三方依赖/许可](../web/THIRD_PARTY_NOTICES.md)。

| 角色 | 当前规则 |
| --- | --- |
| 应用 frame | 桌面40px紧凑工具栏，245px导航，内容 12px 圆角边框和6px外余量、独立滚动，导航 38px 行/8px圆角；移动56px工具栏和临时导航/通讯录，不要求固定侧栏 |
| 页内层级 | 24px/700 页面标题、19px 分节、14px 正文、12–13px说明；常规内容上限1200px，概览上限1560px但内层主要业务容器有界，服务/设定面按内容适宽；16px分组/卡间距，不反复套卡 |
| 设置行 | 60px最小、12×16px padding；左说明标题14px/700、说明12.5px；右控件≤270px，长地址可360px，长设定/预览独立满宽；720px以下堆叠；装饰分隔线低对比，控件边界和焦点不依赖装饰线 |
| 模型与角色工作台 | 一个16px统一面板、300px源/列表、内部分隔及右详情；窄屏堆叠或原生选择。选中列表中性层，导航蓝强调；保存/状态明确，实际 API 版本/作用域约束不变 |
| 通信 | 独立通信 shell、通讯录、服务端分页当前预览和阅读三栏；正文16px/1.7系统 CJK 栈、原文不改，阅读非配置行；筛选仅本页已加载预览/状态，不额外请求正文，不持久化；翻页/角色切换即清空 |
| 控件/可访问 | 可见键盘偏移焦点、真实 native label/按钮、状态文字/图标，移动主要控件44px、写信/主要提交44px；普通文本≥4.5、重要非文字≥3，对比和320 CSS px 重排抽样，非完整 WCAG 声明 |
| 视觉效果 | 独立明暗、实际静态资产，快速反馈、减少运动偏好，无营销特效、无伪统计、无模态套模态；当前工作区不出现完整控制台管理导航 |

所有功能仍使用实际业务 API、现有安全校验、模型与信箱作用域、原信及草稿、LAN HTTP/TLS约束、非覆盖备份恢复；没有接入 AstrBot 服务、权限或业务功能。完整任务边界见 [UI_SURFACES](UI_SURFACES.md)。

## 实际生产预览

以下为隔离合成临时数据、真实 Chromium 渲染，非 mock 或生成图；不包含真实用户信箱、模型密钥、第三方商标或用户参考图。

| 界面 | 实际图 |
| --- | --- |
| 控制台空库 | ![任务导向概览](ui-preview/02-console-empty-light.png) |
| 通信深色 | ![三栏独立通信](ui-preview/04-mailbox-dark.png) |
| 通信浅色 | ![浅色阅读](ui-preview/04-mailbox-light.png) |
| 模型连接 | ![单一工作台、配置行](ui-preview/06-models-dark.png) |
| 服务设置 | ![统一配置行](ui-preview/12-runtime-dark.png) |
| 世界与笔友 | ![列表详情](ui-preview/20-console-people-dark.png) |
| 自主笔友 | ![自主配置](ui-preview/07-autonomy-dark.png) |
| 创作资源 | ![资源导入](ui-preview/08-import-light.png) |
| 移动端 | <img src="ui-preview/10-mobile-reading.png" width="220" alt="窄屏阅读"> <img src="ui-preview/11-mobile-navigation-dark.png" width="220" alt="控制台菜单"> |

## 复验

```sh
.venv/bin/python -m unittest discover -s tests -v
(cd web && npm ci && npm run build)
export CHROMIUM_BIN=/path/to/chromium
for s in drafts creative study agency_panel agency_e2e recovery inbox_pages unslop ui_redesign stylekit astrbot_design; do
  PYTHONPATH=. .venv/bin/python tests/browser_${s}.py || exit 1
done
PYTHONPATH=. .venv/bin/python tests/browser_lan_http.py --simulated-listener
git diff --check
```

历史命名 `browser_stylekit.py` 保留实际分页范围/预览筛选与工作流，但视觉断言按当前规范。新 `browser_astrbot_design.py` 检验实际共享组件与桌面/移动几何、原版式frame、模型工作台、左右配置行及实际本机托管字体；`CCN_UI_SHOTS`、`CCN_ASTRBOT_SHOTS` 可输出合成实图。具体结果和未验范围见 [ACCEPTANCE](ACCEPTANCE.md)。
