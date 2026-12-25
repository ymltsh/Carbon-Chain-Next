<h1 align="center">Carbon Chain Next</h1>

<p align="center">
  <strong>给另一个世界的人写封信。</strong><br>
  你的分支，你的番外。
</p>

<p align="center">
  <a href="#寄出第一封信">寄出第一封信</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="docs/DEPLOYMENT.md">部署与模型</a> ·
  <a href="PHILOSOPHY.md">设计哲学</a> ·
  <a href="docs/README.md">项目文档</a>
</p>

Carbon Chain Next 是一款可以自己部署的 AI 角色扮演应用。你可以为喜欢的角色设定一个生活的世界，以地球笔友的身份，和他们一对一通信。

你决定那里的「大陆通用语」读起来是英语、日语，还是自己的母语。写信时，可以问一句港口的雾散了没有，也可以讲讲你今天在地球上遇到的事。

<p align="center">
  <img src="docs/ui-preview/04-mailbox-dark.png" width="880" alt="Carbon Chain Next 通讯录、信件列表和深色阅读界面（合成测试资料）">
</p>

[查看工作区设计规范、实际界面和验收](docs/UI_DESIGN.md)。上图为隔离测试合成资料。

## 寄出第一封信

想象有座常年起雾的港口。每天傍晚，最后一班渡船离岸时，钟声会穿过街巷，传进音乐学院的琴房。

进入「控制台 → 世界与笔友」管理设定。完成后，明确选择「打开此笔友信箱」，即可回到独立通信界面。

1. **新建世界。** 把这座港口取名为「阿斯特拉」，将上面的描述填入世界背景。当地人说「大陆通用语」，你选择用英语读写。
2. **添加笔友。** Eleanor 在音乐学院学作曲。她喜欢用钢琴模仿窗外的声音，最近却怎么也弹不准渡船的钟声。
3. **写信。** 选中 Eleanor，点「写信」。你也许会想起自己窗外的声音，问她一个只有生活在那里的人才会留意的问题。

> Dear Eleanor,
>
> My neighbor practices the cello every evening. I used to wish he'd stop. Last week he went away, and the whole street sounded empty.
>
> What can you hear from your practice room?
>
> Lin

这是你可以写给她的第一封信。世界、笔友和信件都由你创建。寄出后，信件先送往对方的世界，送达时才调用你配置的模型。回信也要走完相同的路程。

## 目前能做什么

| 功能 | 使用方式 |
| --- | --- |
| 多个世界 | 分别设置背景、世界内语言和实际书写语言 |
| 多位笔友 | 设定每个人的经历、性格和说话习惯。同名笔友也各自保有通信记录 |
| 一对一书信 | 按笔友阅读往来、暂存草稿、查看投递状态，生成失败后可手动重试 |
| 自托管 | 单用户、单端口，浏览器访问。信件保存在本机 SQLite，可接入 OpenAI 兼容服务 |
| 分场景模型 | 对话和记忆可分别选用 OpenAI 兼容连接，支持单个笔友覆盖全局设置。历史复盘单独选择指导模型。见[配置方法](docs/DEPLOYMENT.md#按场景选择模型) |
| 自主笔友 | 默认关闭。为一位笔友确认模型与每日预算，可主动寄信、延后或沉默；可查看来源记忆与取消计划 |
| 创作与复盘 | 预览并导入[创作资源](docs/CREATIVE_IMPORT.md)；单独启用[历史信件复盘](docs/STUDY.md) |

**当前是开发版。** 见[验收与重跑](docs/ACCEPTANCE.md)。离线测试及真实 DeepSeek Flash 有限样本联调均已通过；长期交流质量、其他模型与实际部署设备仍待验收。

## 快速开始

准备 Python 3.12 或 3.13、Node.js 22.12+ 或 24、npm 和 Git。以下命令适用于 Linux 的 Bash 终端。

```bash
git clone https://github.com/ymltsh/Carbon-Chain-Next.git
cd Carbon-Chain-Next
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
(cd web && npm ci && npm run build)

.venv/bin/python -m app.main
```

打开 [本机信箱](http://127.0.0.1:8765)。进入「控制台 → 模型配置 → 模型连接」新增连接，并在「分场景路由」设置全局默认或为笔友单独绑定；也可使用[启动环境](docs/DEPLOYMENT.md#模型配置)。**寄信需要模型名称和密钥。** 未配置时仍能在控制台创建世界与笔友，在通信界面读旧信、写草稿。默认单程 30 分钟，往返至少一小时。想缩短等待时间，可在启动前设置 `export NEXT_DELAY=30`，单位为秒。

[模型地址与密钥](docs/DEPLOYMENT.md#模型配置) · [局域网访问](docs/DEPLOYMENT.md#局域网访问) · [信件迟迟未到](docs/LETTERS.md#回信为什么还没到)

## 数据与隐私

- 模型服务会收到当前笔友的人物设定、世界背景、语言设定与近期可见的通信内容。具体费用和数据留存取决于服务商。
- 信件和通过界面设置的模型凭据以明文保存在服务器。草稿只保存在当前浏览器，换设备或访问地址不会同步。
- 所有登录设备共享同一个人的全部权限。局域网请优先使用 HTTPS，不要将服务直接暴露到公网。

## 项目文档

| 想了解什么 | 从这里开始 |
| --- | --- |
| 怎么创建世界、写信和等待回信 | [笔友与书信](docs/LETTERS.md) |
| 如何部署、接入模型和备份 | [部署与配置](docs/DEPLOYMENT.md) |
| 项目要做成什么样，为什么选择书信 | [产品设计](DESIGN.md) · [设计哲学](PHILOSOPHY.md) |
| 一封信如何经过系统 | [技术架构](ARCHITECTURE.md) |
| 前端采用什么风格，怎样保持一致 | [WebUI 设计体系](docs/UI_DESIGN.md) · [AstrBot 参考与组件规范](docs/ASTRBOT_UI.md) · [仓库维护指南](AGENTS.md) |
| 接下来做什么，如何参与开发 | [开发路线](ROADMAP.md) · [开发与验证](CONTRIBUTING.md) |
