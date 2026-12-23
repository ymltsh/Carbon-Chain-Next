# 部署与配置

[项目首页](../README.md) · [从源码安装](../README.md#快速开始) · [文档索引](README.md)

一个 Python 进程托管网页、API 和投递任务。以下命令均从仓库根目录执行。使用普通系统用户启动；不要对同一数据库同时启动多个实例。

## 模型配置

所有笔友共用一组 OpenAI 兼容的 Chat Completions 配置。变量在启动服务前设置，应用不自动读取 .env 文件。

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| NEXT_MODEL | 空 | 服务商实际提供的模型 ID |
| NEXT_API_KEY | 空 | 服务端使用的密钥，不要写入仓库 |
| NEXT_BASE_URL | https://api.openai.com/v1 | SDK 基础地址，按供应商文档填写，勿重复追加 /chat/completions |
| NEXT_DELAY | 1800 | 单程运输秒数，非负整数 |
| NEXT_DATA | data | 数据目录，建议长期使用固定绝对路径 |

在 Bash 中输入配置。密钥不会显示在终端或命令历史中。

```bash
read -rp 'Base URL（直接回车使用默认地址）: ' NEXT_BASE_URL
read -rp '模型 ID: ' NEXT_MODEL
read -rsp 'API Key: ' NEXT_API_KEY
echo
export NEXT_BASE_URL NEXT_MODEL NEXT_API_KEY
export NEXT_DELAY=30
.venv/bin/python -m app.main
```

变量只在当前终端及其子进程有效。更改后按 Ctrl+C 停止旧服务，再从设置变量的终端启动。模型名称或密钥缺失时，投递任务暂停，不能寄信或重试。界面显示已配置仅说明两个变量有值，不代表供应商已验证通过。

模型服务将收到生成回信所需的上下文。更换供应商前请检查积压信件，重启后待处理的正文会随请求发给新的供应商。

## 局域网访问

默认访问地址为 http://127.0.0.1:8765 。本机模式可通过 NEXT_PASSWORD 启用口令。局域网模式请将下方示例地址换成服务器实际的私有 IPv4，使用至少 12 个字符的独立口令。所有设备用同一个账号 carbon 登录。

```bash
export NEXT_HOST=192.168.1.42
export NEXT_PORT=8765
read -rsp '访问密码: ' NEXT_PASSWORD
echo
export NEXT_PASSWORD
```

**优先使用 HTTPS。** 准备与访问地址匹配、客户端信任的证书，替换下方路径后启动服务。

```bash
export NEXT_CERT=/path/to/server.crt
export NEXT_KEY=/path/to/server.key
.venv/bin/python -m app.main
```

打开 https://192.168.1.42:8765 。两个路径必须同时设置。仅在可信隔离网络临时使用 HTTP 时，可取消这两个变量再启动，使用 http://192.168.1.42:8765 。HTTP 不加密密码与信件。不要把服务直接暴露到公网。

## 数据与恢复

1. 记录 NEXT_DATA 的实际目录，未设置时为启动目录下的 data。
2. 先停止服务，再复制整个目录到受保护的位置。数据库 post.db 以明文保存世界、角色与信件。
3. 恢复时将 NEXT_DATA 指向备份的工作副本，在启动之前重新设置模型与网络变量。
4. 浏览器草稿不在服务器备份内。迁移地址或清除站点数据前，请另存重要草稿。

Carbon Chain Next 使用独立的数据结构，请勿复用其他项目的数据库。
