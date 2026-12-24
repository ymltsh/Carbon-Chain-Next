"""Actual M2 API and browser against a synthetic, loopback-only model server."""
from browser_navigation import open_setting,return_mail
import asyncio
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]


async def main():
    calls=[]
    original="Synthetic letter: I heard a bell today."
    reply="Synthetic reply: The bell must sound beautiful."
    plan="Synthetic plan to ask about the bell"
    memory="The sender said they heard a bell."
    diary="I enjoyed hearing about the bell."
    status="Thinking about bells"
    hidden="Another character's private fixture."
    decision=dict(action="write",body=reply,plan=dict(after_seconds=300,note=plan),
                  memories=[dict(kind="heard",text=memory)],diary=diary,state=status,summary={"fixture":"discarded-optional-response"})
    class Provider(BaseHTTPRequestHandler):
        def do_POST(self):
            calls.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body=json.dumps({"id":"synthetic","object":"chat.completion","created":0,"model":"agency-fixture",
                             "choices":[{"index":0,"message":{"role":"assistant","content":json.dumps(decision)},
                                         "finish_reason":"stop"}]}).encode()
            self.send_response(200);self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*args):pass
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock, ThreadingHTTPServer(("127.0.0.1",0), Provider) as model:
        threading.Thread(target=model.serve_forever,daemon=True).start()
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close();origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_HOST="127.0.0.1",NEXT_PORT=str(port),NEXT_DATA=tmp,NEXT_DELAY="0",
                   NEXT_MODEL="agency-fixture",NEXT_API_KEY="synthetic-not-real",
                   NEXT_BASE_URL=f"http://127.0.0.1:{model.server_port}/v1")
        proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2) as client:
                for _ in range(150):
                    try:
                        cat=(await client.get("/api/catalog")).json();break
                    except httpx.RequestError:
                        if proc.poll() is not None:raise RuntimeError("app exited")
                        await asyncio.sleep(.1)
                else:raise TimeoutError("app")
                client.headers.update({"Origin":origin,"X-Mailbox-ID":cat["mailbox"]})
                async def post(path,**body):
                    r=await client.post("/api/"+path,json=body);r.raise_for_status();return r.json()
                world=(await post("worlds",name="World fixture",lore="Synthetic world",language="X",render="English"))["id"]
                person=(await post("people",world=world,name="Pal fixture",persona="Synthetic persona"))["id"]
                other=(await post("people",world=world,name="Other fixture",persona=hidden))["id"]
                async def get_state():
                    r=await client.get(f"/api/agency/{person}");r.raise_for_status();return r.json()
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN") or shutil.which("chromium"))
                    page=await browser.new_page();await page.goto(origin)
                    panel=page.get_by_role("region",name="自主笔友设置")

                    await open_setting(page,"自主笔友")
                    await expect(panel.get_by_text("当前：关闭自主活动",exact=False)).to_be_visible()
                    await panel.get_by_label("活动模式").select_option("on")
                    page.once("dialog",lambda d:d.accept())
                    await panel.get_by_role("button",name="保存活动设置").click()
                    await expect(panel.get_by_role("status")).to_have_text("已保存。")
                    assert (await get_state())["mode"]=="on" and calls==[]
                    await return_mail(page)
                    await page.get_by_role("button",name=re.compile("^(继续)?写信$")).click()
                    await page.get_by_role("textbox",name="正文").fill(original)
                    await page.get_by_role("button",name="寄出信件").click()
                    incoming=page.locator("nav button").filter(has_text=reply)
                    await expect(incoming).to_be_visible(timeout=15000)
                    await incoming.click()
                    await expect(page.locator("article p").first).to_have_text(reply)
                    assert len(calls)==1 and calls[0]["model"]=="agency-fixture"
                    messages=calls[0]["messages"]
                    assert original in [m["content"] for m in messages if m["role"]=="user"]
                    assert "本次触发：letter" in str(messages) and hidden not in str(messages)
                    assert (await client.get(f"/api/letters/{other}/page")).json()["rows"]==[]
                    await open_setting(page,"自主笔友")
                    await expect(panel.get_by_text(memory)).not_to_be_visible()
                    await panel.get_by_role("button",name="角色调试",exact=True).click()
                    await expect(panel.get_by_text(plan,exact=True)).to_be_visible()
                    await panel.get_by_role("button",name="记忆",exact=True).click()
                    await expect(panel.get_by_text(memory,exact=True)).to_be_visible()
                    await panel.get_by_role("button",name="日记与状态",exact=True).click()
                    for record in (diary,status):await expect(panel.get_by_text(record,exact=True)).to_be_visible()
                    await panel.get_by_role("button",name="执行记录",exact=True).click()
                    await expect(panel.get_by_text("已忽略格式不符的可选记录：summary")).to_be_visible()
                    await expect(panel.get_by_text("discarded-optional-response",exact=False)).not_to_be_visible()
                    current=await get_state();assert current["spent"]==1 and len(current["plans"])==1
                    assert current["events"][0]["discarded_optional"]==["summary"]
                    assert "discarded-optional-response" not in str(current)
                    assert all(n["letter"] and n["event"] for n in current["notes"])
                    await panel.get_by_role("button",name="计划",exact=True).click()
                    page.once("dialog",lambda d:d.accept())
                    await panel.get_by_role("button",name=f"取消计划 #{current['plans'][0]['id']}").click()
                    await expect(panel.get_by_text("当前没有计划。")).to_be_visible()
                    assert not (await get_state())["plans"]
                    await panel.get_by_role("button",name="活动设置",exact=True).click()
                    await panel.get_by_label("活动模式").select_option("paused")
                    await panel.get_by_role("button",name="保存活动设置").click()
                    await expect(panel.get_by_text("当前：暂停",exact=False)).to_be_visible()
                    await return_mail(page)
                    await page.get_by_role("button",name=re.compile("^(继续)?写信$")).click()
                    await page.get_by_role("textbox",name="正文").fill("Another synthetic original held during pause.")
                    await page.get_by_role("button",name="寄出信件").click()
                    for _ in range(30):
                        rows=(await client.get(f"/api/letters/{person}/page")).json()["rows"]
                        if any(r["status"]=="waiting_actor" for r in rows):break
                        await asyncio.sleep(.2)
                    else:raise AssertionError("second original did not wait when paused")
                    assert (await get_state())["mode"]=="paused" and len(calls)==1
                    print("PASS actual M2 app / Chromium",browser.version,": enabled via confirmed target, one synthetic model decision, incoming reply, notes and plan, cancellation, pause preserves subsequent letter; no extra model calls.")
                    await browser.close()
        finally:
            if proc.poll() is None:proc.terminate();await asyncio.to_thread(proc.wait,10)
            model.shutdown()

if __name__=="__main__":asyncio.run(main())
