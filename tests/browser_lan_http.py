"""Real private-IPv4 HTTP startup, Basic auth and console management.

Bind only an address owned by the test machine and use a temporary mailbox,
random password and port. No model or external network requests.
"""
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit
import ipaddress
import os
import secrets
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]

def test_bridge(origin,transport):
    # Restricted test-only HTTP proxy for network namespaces which cannot bind
    # their reported private IPv4. No forwarding outside the test origin.
    class Bridge(BaseHTTPRequestHandler):
        def relay(self):
            parsed=urlsplit(self.path)
            if f"{parsed.scheme}://{parsed.netloc}"!=origin:
                self.send_error(403);return
            path=parsed.path+("?" + parsed.query if parsed.query else "")
            headers={k:v for k,v in self.headers.items() if k.lower() not in
                     {"connection","proxy-connection","proxy-authorization","accept-encoding"}}
            body=self.rfile.read(int(self.headers.get("Content-Length",0)))
            with httpx.Client(trust_env=False,timeout=10) as client:
                response=client.request(self.command,transport+path,headers=headers,content=body)
            self.send_response(response.status_code)
            for k,v in response.headers.items():
                if k.lower() not in {"transfer-encoding","content-length","content-encoding","connection","server","date"}:
                    self.send_header(k,v)
            self.send_header("Content-Length",str(len(response.content)))
            self.end_headers();self.wfile.write(response.content)
        do_GET=do_POST=relay
        def log_message(self,*args):pass
    bridge=ThreadingHTTPServer(("127.0.0.1",0),Bridge)
    Thread(target=bridge.serve_forever,daemon=True).start()
    return bridge


async def main():
    host=os.getenv("CCN_TEST_LAN_HOST") or socket.gethostbyname(socket.gethostname())
    ip=ipaddress.IPv4Address(host)
    assert any(ip in ipaddress.IPv4Network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")), "private local IPv4 required"
    password=secrets.token_urlsafe(24)
    simulated="--simulated-listener" in sys.argv
    with tempfile.TemporaryDirectory() as tmp,socket.socket() as sock:
        root=Path(tmp)
        bind_host="127.0.0.1" if simulated else host
        sock.bind((bind_host,0));port=sock.getsockname()[1];sock.close()
        origin=f"http://{host}:{port}"
        transport=f"http://{bind_host}:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST=host,NEXT_PORT=str(port),NEXT_ALLOW_HTTP="1",NEXT_PASSWORD=password)
        # In simulation only the test listener differs; active runtime and
        # actual app middleware retain the private LAN address/port and policy.
        command=[sys.executable,"-c",f"import uvicorn; from app.main import make_app; uvicorn.run(make_app(), host='127.0.0.1', port={port}, proxy_headers=False)"] if simulated else [sys.executable,"-m","app.main"]
        proc=subprocess.Popen(command,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        bridge=test_bridge(origin,transport) if simulated else None
        try:
            async with httpx.AsyncClient(base_url=transport,headers={"Host":f"{host}:{port}"},trust_env=False,timeout=2) as client:
                for _ in range(160):
                    try:
                        if (await client.get("/api/catalog")).status_code==401:break
                    except httpx.RequestError:pass
                    if proc.poll() is not None:raise RuntimeError("LAN server exited")
                    await asyncio.sleep(.1)
                else:raise TimeoutError("LAN server not ready")
                cat=await client.get("/api/catalog",auth=("carbon",password))
                assert cat.status_code==200
                mailbox=cat.json()["mailbox"]
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"),
                        **({"proxy":{"server":f"http://127.0.0.1:{bridge.server_port}"}} if bridge else {"args":["--no-proxy-server"]}))
                    context=await browser.new_context(http_credentials={"username":"carbon","password":password},
                                                      viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
                    page=await context.new_page()
                    outside=[]
                    writes=[]
                    async def local_only(route):
                        if route.request.url.startswith(origin+"/"):
                            if route.request.method=="POST":
                                writes.append((route.request.url,route.request.post_data_json))
                            await route.continue_()
                        else:outside.append(route.request.url);await route.abort()
                    await page.route("**/*",local_only)
                    page.on("dialog",lambda d:d.accept())
                    await page.goto(origin+"/#/console/runtime/startup")
                    await expect(page.get_by_text("当前为可信局域网 HTTP。",exact=True)).to_be_visible()
                    tls=page.get_by_label("使用 HTTPS（推荐）")
                    await expect(tls).not_to_be_checked()
                    await expect(page.get_by_label("我确认仅在可信隔离网络使用明文 HTTP（口令和信件均不加密）")).to_be_checked()
                    await tls.check()
                    await expect(page.get_by_text("请勿通过明文网络上传 TLS 私钥。",exact=False)).to_be_visible()
                    assert await page.locator('input[type=file]').count()==0
                    await tls.uncheck()
                    await page.get_by_label("单程秒数").fill("3")
                    await page.get_by_role("button",name="保存启动设置").click()
                    await expect(page.get_by_text("已保存。设置在下次手动重启后生效；当前服务没有中断。")).to_be_visible()
                    assert writes[-1][0].endswith("/api/runtime")
                    assert writes[-1][1]["certificate"] is None and writes[-1][1]["private_key"] is None
                    await page.get_by_role("button",name="本地备份").click()
                    await expect(page.get_by_text("还没有本地快照")).to_be_visible()
                    await page.get_by_role("button",name="创建本地快照").click()
                    await expect(page.get_by_text("本地快照：NEXT_DATA/",exact=False)).to_be_visible()
                    await page.get_by_role("button",name="恢复到新目录").click()
                    await expect(page.get_by_text("已恢复至 NEXT_DATA/",exact=False)).to_be_visible()
                    assert len(list((root/"backups").iterdir()))==1
                    assert len(list((root/"recovered").iterdir()))==1
                    assert len(writes)==3 and not outside
                    assert await page.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1")
                    await context.close();await browser.close()
                settings=await client.get("/api/runtime",auth=("carbon",password),headers={"X-Mailbox-ID":mailbox})
                assert settings.status_code==200 and password not in settings.text
                assert settings.json()["active"]["delay"]==1800 and settings.json()["saved"]["delay"]==3
                assert (await client.get("/api/catalog",auth=("carbon",password))).json()["mailbox"]==mailbox
                print("PASS "+("simulated private IPv4 listener (restricted test bridge to real loopback HTTP)" if simulated else "real private IPv4 HTTP")+", Basic auth, opt-in warning, no TLS upload inputs, save pending restart, snapshot and non-overwriting restore, no external forwarding")
        finally:
            proc.terminate();proc.wait(timeout=10)
            if bridge:bridge.shutdown();bridge.server_close()

if __name__=="__main__":asyncio.run(main())
