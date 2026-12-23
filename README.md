# Carbon Chain Next

通过语言，和另一个世界的人建立联系。

当前为可运行的首个开发版本。创建多个世界，分别设置世界背景和语言映射，再为每个世界创建多位笔友。每封信只寄给一位笔友。未配置模型时，演示模式会返回固定的英文示例。

## Debian 本机启动

需要 Python 3.12 或 3.13（含 venv）、Node.js 22.12+ 或 24 和 npm。请在项目根目录以普通用户运行。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
(cd web && npm ci && npm run build)
.venv/bin/python -m app.main
```

打开 http://127.0.0.1:8765 ，新建世界，添加笔友，写信并寄出。演示每程默认 2 秒。按 Ctrl+C 停止。再次启动只需最后一行。

## 局域网测试

在服务器的 Bash 终端中将示例地址替换为服务器的私有 IPv4，交互输入至少 12 个字符的独立密码。登录名为 carbon。HTTP 下密码和信件未经加密，仅使用隔离网络和测试数据。提供 NEXT_CERT 和 NEXT_KEY 两个证书与私钥路径即可启用 HTTPS。

```bash
export NEXT_HOST=192.168.1.42
read -rsp 'Password: ' NEXT_PASSWORD
export NEXT_PASSWORD
.venv/bin/python -m app.main
```

另一台设备访问 http://192.168.1.42:8765 。如需自定义端口可设置 NEXT_PORT。单用户完整权限，勿暴露到公网。

## 启用真实回信

在启动前设置 NEXT_MODEL、NEXT_API_KEY 和可选 NEXT_BASE_URL（OpenAI 兼容地址，含 /v1）。默认每程 1800 秒，可用 NEXT_DELAY 指定秒数。服务端将笔友设定、世界背景及可见的近期通信发送给供应商，可能产生费用。此版本以环境变量统一配置角色模型。

NEXT_DATA 默认为 data。保持单进程，停服后复制整个目录备份。草稿保留在当前浏览器。原项目的配置和数据库不能直接使用。切换模型或演示模式前请投递完积压信件，或改用独立数据目录。

## 开发

```sh
.venv/bin/python -m unittest discover -s tests
```

[产品设计](DESIGN.md) · [设计哲学](PHILOSOPHY.md) · [技术架构](ARCHITECTURE.md) · [开发路线](ROADMAP.md) · [参考索引](REFERENCE.md)
