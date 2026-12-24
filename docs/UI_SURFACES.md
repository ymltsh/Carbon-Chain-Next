# 产品界面架构：通信与控制台

当前视觉与组件采用 [Corporate Clean UI 规范](UI_DESIGN.md)，本文描述仍保留的任务界面架构和安全边界。

## 设计依据：成熟产品的任务分层

本轮改的是产品任务架构，不只是隐藏一排按钮。查阅以下实际架构及官方设计资料，取其分层、导航与用户旅程，不移植第三方代码：

| 来源 | 实际证据 | CCN 的应用 |
| --- | --- | --- |
| AstrBot v4.29.4 | [FullLayout.vue](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/layouts/full/FullLayout.vue) 对 chat route 不呈现控制台 Sidebar，通信组件状态独立，切换路径关闭移动抽屉；[Chat.vue](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/components/chat/Chat.vue) 的会话/项目/用户偏好拥有自己的导航；[ChatBoxRoutes.ts](https://github.com/AstrBotDevs/AstrBot/blob/v4.29.4/dashboard/src/router/ChatBoxRoutes.ts) 独立 BlankLayout。该 tag 也有局部 provider 快捷能力，不等于完全无管理入口。 | 默认通信界面仅含通讯录、信件、草稿、写信、主题和一个控制台入口；控制台另有完整侧栏。共享通信服务状态，不共享侧栏。 |
| Open WebUI 官方 [Understanding Settings](https://docs.openwebui.com/getting-started/quick-start/settings/) / [Instance Settings](https://docs.openwebui.com/features/administration/) / [URL Parameters](https://docs.openwebui.com/features/chat/url-parameters/) | 实例连接、全局策略与个人界面偏好区分；支持把页面定位信息用于导航；其权限和多用户架构并非 CCN 的模型。 | 模型、服务、角色及学习配置在控制台；通信主题为本机个人偏好。URL 仅导航元数据，不含信体或凭据。 |
| Nextcloud Mail 官方[用户手册](https://docs.nextcloud.com/server/stable/user_manual/en/groupware/mail.html) / [管理员手册](https://docs.nextcloud.com/server/stable/admin_manual/groupware/mail.html) | 用户侧收发、阅读与界面布局；管理员处理全局同步、服务器约束、TLS 等。 | 信件列表/详情及重试是用户任务；服务、备份、连接、诊断是管理任务。 |
| GitLab [Admin area](https://docs.gitlab.com/administration/admin_area/) | 单独 Admin 入口与实例管理区域，不将实例管理菜单铺在日常工作页面。 | 明确从通信进入控制台并可返回，管理页有独立命名空间；不仿造管理员凭据或 RBAC。 |
| GOV.UK [Navigate a service](https://design-system.service.gov.uk/patterns/navigate-a-service/) | 经常反复使用且有多任务的服务需要清晰导航；顺序明确的任务可以用清单，优先简化旅程。 | 通信日常不重复初始化步骤。真实空库只给一个下一步，初始化清单只放控制台概览，状态取自 catalog。 |

视觉与无障碍沿用[基于实际 AstrBot 主题、M3、Fluent 2、Carbon 与 WCAG 2.2 的可检查规范](UI_DESIGN.md)，不是产品功能或源码的复刻。

## 导航树、职责及用户旅程

```text
默认 /  (hash #/mail)
└─ 通信 UI（MailSurface）
   ├─ 通讯录：世界 → 笔友
   ├─ 往来信件：列表 / 分页 / 当前阅读 / 刷新
   ├─ 写信 / 浏览器草稿 / 重新投递 / 回复 / 按需复盘
   ├─ 明暗主题
   └─ 控制台入口 ─────────────────────────────┐
                                             ↓
#/console/overview   控制台（ConsoleSurface）
├─ 概览：真实世界数、笔友数、已配置回信目标及准备清单
├─ 内容与角色
│  ├─ #/console/people      世界与笔友：选择、创建、编辑、明确打开其信箱
│  ├─ #/console/creative    角色卡 / 世界书 / 预设、只读预览、确认、移除
│  └─ #/console/autonomy    自主活动 / 预算 / 计划 / 记忆 / 日记 / 诊断
├─ 系统配置
│  ├─ #/console/models/{connections,routing}  模型连接 / 分场景路由
│  ├─ #/console/runtime/{startup,backups}      服务 / 启动 / 本机备份恢复
│  └─ #/console/study       学习开关 / 独立指导连接
└─ 返回信箱（不改变正在阅读的笔友和信件）
```

| 旅程 | 必须到达的状态 |
| --- | --- |
| 初次启动 | 默认进真实空通信 UI。一句说明+“前往控制台”，不展示配置状态、创建表单、开发者清单或假数据。控制台可独立创建世界及笔友；返回信箱不暗中替换选择，仅明确“打开此笔友信箱”或通讯录选人才改变通信对象。 |
| 日常读写 | 只有通讯录、信件摘要、正文和相关动作，选中笔友尚无来信时可写首封；配置不足可保存草稿，提示不能寄出并去控制台设置。无全局管理菜单、角色编辑或后台调试。复盘仅已寄原信的读信上下文，仍需明确选择与授权。 |
| 管理 | 选择世界、笔友，修改设定、创作导入、自主活动和系统连接，各自主页面。管理范围切换不改变正在阅读的世界/笔友/分页/信件。不从创作导入自动转到新笔友的通信界面。全局模型和服务配置不依赖先选择某位笔友。 |
| 返回与深链接 | 返回原信箱/页码/原信及草稿；“打开此笔友信箱”才切换。浏览器前进、后退、刷新和从新标签打开都解析同一规范路径。旧 `#/models/routing`、`#/runtime/backups`、`#/creative`、`#/autonomy`、`#/study` 等按原功能迁移入 `#/console/...`，不丢原有有效阅读位置。 |

## 技术边界

- `App.vue` 仅协调共用 composable、路由、明确授权的写入以及独立管理 scope。互斥挂载的 `MailSurface.vue` / `ConsoleSurface.vue` 分别拥有自己的页头、边栏、内容、空态与移动导航。
- `useMailbox.ts` 仍是唯一通信状态和 API 实现：mailbox UUID 与 X-Mailbox-ID、分页和 ETag、迟到结果序号、寄出请求 UUID、原信与草稿隔离、恢复和明确重投。共享状态不随切换壳卸载。控制台只需要自己选择的作用域，不调用 `chooseMailbox`；仅显式打开笔友信箱才调用。
- `workspaceRoute.ts` 白名单固定页面/分区；hash 中 `world/person/letter/offset/view` 代表通信位置，`scopeWorld/scopePerson` 代表控制台选择，不复用其值。两个范围分别以 catalog 验证归属。不同 mailbox UUID 则清空两个选择；世界和角色组合非法的范围不会读取错误角色。裸链接的数值不作为可信选择。没有通过 URL 写入角色设定、信件、草稿、密钥或触发模型调用。
- `WorldPeople.vue` 管理列表/详情与就地新建、编辑表单，仍使用原 API 和 `before/value` 乐观冲突检查，保留名称、语言、身份、人物设定、长度限制；未提交表单不跨工作区保留。明确提交的操作不能被普通导航撤回；过期异步响应不改变当前管理范围。创作导入保留原预览和 UUID 确认，成功停留在控制台及相应范围；同范围资产列表刷新。
- `ConsoleOverview.vue` 只使用 catalog 的真实数据，配置状态表示已有可用配置，不代表供应商连通性测试、投递任务健康或付费状态。无虚构 KPI。
- 这是**单用户应用的任务界面分离，不是权限隔离**。两套 UI 仍使用同一身份、信箱、数据库与同源 API 权限。不会新增多用户身份、管理员角色、RBAC 或额外授权假象；遵守活动服务的本机、HTTPS 或显式可信 LAN HTTP 策略，以及服务口令、备份和供应商边界。控制台入口只是任务切换，不是安全门。

## 回归清单

- 空库通信/控制台成对真实截图；不存在对方壳 DOM；空库导航创建/编辑、导入、模型配置、返回与显式打开笔友信箱。
- 当前已选旧信与分页、未寄草稿、模型未配/已配、管理选另一角色、直接 URL、刷新/前进/后退、旧路径迁移；非法 mailbox/跨世界归属不读取错误管理角色。
- 旧七套真实浏览器：草稿跨库/迟到确认/丢回包/存储限制；模型、记忆与服务；创作 preview/apply/remove；复盘及独立连接；自主设置/预算/计划；自主合成端点往返；中断恢复；分页/ETag/迟到信与范围竞态。
- 第八套综合浏览器：1440 桌面、390/360/320 移动、浅/深两套全部工作区、触摸、抽屉键盘焦点、长名字/连续文本、短高度草稿编辑，抽样对比验证。前端构建、后端全集及准确结果见 [ACCEPTANCE](ACCEPTANCE.md)。

实际设备、系统软键盘和读屏以及长期真实通信体验仍需独立测试；不是 WCAG 2.2 全量合规声明。
