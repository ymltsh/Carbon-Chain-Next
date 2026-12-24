"""Offline M4 acceptance against the actual app, production frontend and loopback endpoint."""
from browser_navigation import open_setting
import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

import httpx
from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]


async def main():
    calls=[]
    class Guide(BaseHTTPRequestHandler):
        def do_POST(self):
            calls.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body=json.dumps({"id":"fixture","object":"chat.completion","created":0,"model":"guide-fixture",
                "choices":[{"index":0,"message":{"role":"assistant","content":"Synthetic grammar note: use ‘was’."},"finish_reason":"stop"}]}).encode()
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*args): pass

    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock, ThreadingHTTPServer(("127.0.0.1",0),Guide) as guide:
        threading.Thread(target=guide.serve_forever,daemon=True).start()
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
        origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_HOST="127.0.0.1",NEXT_PORT=str(port),NEXT_DATA=tmp,NEXT_DELAY="86400",
                   NEXT_MODEL="rp-fixture",NEXT_API_KEY="synthetic",NEXT_BASE_URL="http://127.0.0.1:1/v1")
        proc=subprocess.Popen([sys.executable,"-m","app.main"],env=env,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=3) as c:
                for _ in range(150):
                    try:
                        cat=(await c.get("/api/catalog")).json();break
                    except httpx.RequestError:
                        if proc.poll() is not None:raise RuntimeError("server exited")
                        await asyncio.sleep(.1)
                else: raise TimeoutError("server")
                c.headers.update({"Origin":origin,"X-Mailbox-ID":cat["mailbox"]})
                async def post(path,**data):
                    r=await c.post("/api/"+path,json=data);r.raise_for_status();return r.json()
                world=(await post("worlds",name="Private fixture world",language="X",render="English",lore="Private lore"))["id"]
                pal=(await post("people",world=world,name="Fixture",persona="Private persona"))["id"]
                other="Do not share this other letter."
                original="Yesterday the bell were quiet."
                for body in (other,original):
                    await post("letters",person=pal,body=body,request=str(uuid4()))
                profile=(await post("providers",name="Test guide",model="guide-fixture",key="fixture-not-real",
                               base_url=f"http://127.0.0.1:{guide.server_port}/v1"))["ref"]
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN") or shutil.which("chromium"))
                    page=await browser.new_page()
                    page.set_default_timeout(10000)
                    await page.goto(origin)
                    await page.locator("nav button").filter(has_text=original).click()
                    await expect(page.get_by_role("button",name="复盘这封信")).to_have_count(0)
                    await open_setting(page,"学习设置")
                    modal=page.get_by_role("dialog",name="学习设置")
                    await modal.get_by_label("启用学习复盘").check()
                    await modal.get_by_label("指导连接").select_option(profile)
                    await modal.get_by_role("button",name="保存学习设置").click()
                    await expect(modal.get_by_role("status")).to_contain_text("已开启")
                    await modal.get_by_role("button",name="关闭").click()
                    review=page.get_by_role("button",name="复盘这封信")
                    await review.click()
                    dialog=page.get_by_role("dialog",name="历史信件复盘")
                    await expect(dialog.get_by_role("button",name="分析这封原信")).to_be_enabled()
                    await expect(dialog.locator(".original")).to_have_text(original)
                    assert not calls
                    page.once("dialog",lambda d:d.dismiss()); await dialog.get_by_role("button",name="分析这封原信").click()
                    assert not calls
                    page.once("dialog",lambda d:d.accept());await dialog.get_by_role("button",name="分析这封原信").click()
                    await expect(dialog.get_by_text("Synthetic grammar note:",exact=False)).to_be_visible()
                    assert len(calls)==1
                    req=calls[0];assert req["model"]=="guide-fixture" and len(req["messages"])==2
                    assert req["messages"][1]=={"role":"user","content":original} and other not in str(req) and "Private lore" not in str(req)
                    await dialog.get_by_role("button",name="关闭").click()
                    await page.reload();await page.locator("nav button").filter(has_text=original).click()
                    await review.click()
                    await expect(dialog.get_by_text("Synthetic grammar note:",exact=False)).to_be_visible()
                    await expect(dialog.get_by_role("button",name="分析这封原信")).to_have_count(0)
                    await dialog.get_by_role("button",name="关闭").click()
                    await open_setting(page,"学习设置")
                    await modal.get_by_label("启用学习复盘").uncheck()
                    await modal.get_by_role("button",name="保存学习设置").click()
                    await expect(modal.get_by_role("status")).to_contain_text("已关闭")
                    await modal.get_by_role("button",name="关闭").click()
                    await expect(review).to_have_count(0)
                    assert [r["preview"] for r in (await c.get(f"/api/letters/{pal}/page")).json()["rows"]]==[original,other]
                    assert len(calls)==1
                    print("PASS Chromium",browser.version,"M4 default off, separate route, explicit confirmation, source scope, saved review and disable; no external services.")
                    await browser.close()
        finally:
            if proc.poll() is None:proc.terminate();await asyncio.to_thread(proc.wait,10)
            guide.shutdown()

if __name__=="__main__":asyncio.run(main())
