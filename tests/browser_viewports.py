"""Viewport / touch-emulation acceptance, synthetic loopback model only.
A resized viewport and CDP composition do not simulate a real mobile keyboard.
"""
import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright, expect
import httpx

ROOT=Path(__file__).resolve().parents[1]
LONG_NAME="架空角色名字"+("SyntheticLongNameWithoutBreaks"*2)+" アオ"
WORLD="合成独立世界 / Fictional world"
ORIGINAL="안녕하세요 / Hello / こんにちは / 你好。\n\n"+("这是一段离线测试的长信。 The fictional bell rings. "*28)+"\n\n"+("VeryLongUnbrokenSyntheticWord"*14)+"\n\n最终段落 End of synthetic letter."
REPLY="合成回复。 Fictional reply.\n\n"+("再读这一段。 "*80)+"\n\n"+"End of reply."
DRAFT_MARKER="Unsent second-pen-pal draft marker, never submit"
REPORT="Synthetic guidance: keep the original.\n\n"+("Use a natural phrase. "*40)

async def check_layout(page,scope,problems,label):
    # Test layout overflow. Vertical scroll is legitimate, horizontal scroll isn't.
    values=await page.evaluate("""(scope)=>{
      const el=document.querySelector(scope);if(!el)return null;
      const root=document.documentElement,b=el.getBoundingClientRect(),w=root.clientWidth;
      const buttons=[...el.querySelectorAll('button')].filter(e=>e.getClientRects().length).map(e=>({text:e.textContent.trim().slice(0,40),r:e.getBoundingClientRect()}));
      return {w,rootScroll:root.scrollWidth,scopeWidth:b.width,scopeScroll:el.scrollWidth,scopeClient:el.clientWidth,offscreen:buttons.filter(({r})=>r.left< -2||r.right>w+2).map(({text,r})=>[text,Math.round(r.left),Math.round(r.right)])}
    }""",scope)
    if values and (values["rootScroll"]>values["w"]+2 or values["scopeScroll"]>values["scopeClient"]+2 or values["offscreen"]):
        problems.append((label,values))

async def flow(browser,width,height,port_for_model,model_calls):
    problems=[]
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
        origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST="127.0.0.1",NEXT_PORT=str(port),NEXT_DELAY="0")
        proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        ctx=await browser.new_context(viewport={"width":width,"height":height},is_mobile=width<500,has_touch=width<500,device_scale_factor=1)
        page=await ctx.new_page();page.set_default_timeout(12000)
        initial_calls=len(model_calls)
        async def click(locator):
            await locator.scroll_into_view_if_needed()
            if width<500:await locator.tap()
            else:await locator.click()
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2) as client:
                for _ in range(150):
                    try:cat=(await client.get("/api/catalog")).json();break
                    except httpx.RequestError:
                        if proc.poll() is not None:raise RuntimeError("app exited")
                        await asyncio.sleep(.1)
                else:raise TimeoutError("app")
                assert cat["worlds"]==[] and cat["people"]==[]
                await page.goto(origin)
                # All workflow writes use the real visible UI.
                await click(page.get_by_role("button",name="新建世界",exact=True).first)
                editor=page.locator("dialog[open]")
                await editor.get_by_label("名称").fill(WORLD)
                await editor.get_by_label("世界背景").fill("Synthetic place with fictional bells.")
                await editor.get_by_label("实际书写语言").fill("English")
                await click(editor.get_by_role("button",name="保存",exact=True))
                await click(page.get_by_role("button",name="添加笔友",exact=True).first)
                await editor.get_by_label("名称").fill(LONG_NAME)
                await editor.get_by_label("人物设定").fill("Synthetic persona.")
                await click(editor.get_by_role("button",name="保存",exact=True))
                await expect(page.locator("main h1")).to_have_text(LONG_NAME)
                await check_layout(page,"main",problems,"long name")
                if problems:
                    await page.screenshot(path=f"/tmp/carbon-viewport-{width}-longname.png",full_page=True)
                await click(page.get_by_role("button",name="写信",exact=True))
                body=editor.get_by_role("textbox",name="正文")
                send=editor.get_by_role("button",name="寄出信件")
                await expect(send).to_be_disabled()
                await body.fill(ORIGINAL)
                # Chrome composition command exercises IME event flow; not a real OS keyboard.
                cdp=await ctx.new_cdp_session(page)
                await body.focus();await body.press("Control+End")
                await cdp.send("Input.imeSetComposition",{"text":"测试","selectionStart":2,"selectionEnd":2})
                await cdp.send("Input.insertText",{"text":"测试"})
                expected=ORIGINAL+"测试"
                await expect(body).to_have_value(expected)
                await check_layout(page,"dialog[open]",problems,"long draft dialog")
                # Reduced visual area as a keyboard-height proxy; physical IME is out of scope.
                if width<500:
                    await page.set_viewport_size({"width":width,"height":420})
                    await body.scroll_into_view_if_needed()
                    await expect(body).to_be_in_viewport()
                    await check_layout(page,"dialog[open]",problems,"reduced viewport")
                    await click(editor.get_by_role("button",name="稍后再写"))
                    await page.set_viewport_size({"width":width,"height":height})
                else:await click(editor.get_by_role("button",name="稍后再写"))
                await page.reload()
                await click(page.get_by_role("button",name="继续写信"))
                await expect(body).to_have_value(expected)
                await click(editor.get_by_role("button",name="稍后再写"))
                await click(page.get_by_role("button",name="添加笔友",exact=True).first)
                await editor.get_by_label("名称").fill("Second fixture")
                await editor.get_by_label("人物设定").fill("Another synthetic persona.")
                await click(editor.get_by_role("button",name="保存",exact=True))
                await expect(page.locator("main h1")).to_have_text("Second fixture")
                await click(page.get_by_role("button",name="写信",exact=True))
                await body.fill(DRAFT_MARKER)
                await click(editor.get_by_role("button",name="稍后再写"))
                await click(page.locator("aside button.pal").filter(has_text=LONG_NAME))
                await click(page.get_by_role("button",name="继续写信"))
                await expect(body).to_have_value(expected)
                await click(editor.get_by_role("button",name="稍后再写"))
                await click(page.get_by_role("button",name="模型配置"))
                modal=page.get_by_role("dialog")
                await modal.get_by_label("配置名称").fill("Synthetic connection")
                await modal.get_by_label("接口地址").fill(f"http://127.0.0.1:{port_for_model}/v1")
                await modal.get_by_label("模型名称").fill("fixture")
                await modal.get_by_label("新密钥").fill("synthetic-not-real")
                await click(modal.get_by_role("button",name="保存连接",exact=True))
                await expect(modal.get_by_role("status")).to_contain_text("已保存")
                options=modal.get_by_label("使用配置").locator("option")
                profile=await options.filter(has_text="Synthetic connection").get_attribute("value")
                await modal.get_by_label("使用配置").select_option(profile)
                await click(modal.get_by_role("button",name="保存投递目标"))
                await expect(modal.get_by_role("status")).to_contain_text("已更新")
                await click(modal.get_by_role("button",name="关闭"))
                await click(page.get_by_role("button",name="继续写信"))
                await expect(body).to_have_value(expected)
                await expect(send).to_be_enabled()
                await check_layout(page,"dialog[open]",problems,"send dialog")
                await click(send)
                incoming=page.locator("nav button").filter(has_text="合成回复")
                await expect(incoming).to_be_visible(timeout=15000)
                await click(incoming)
                await expect(page.locator("article p").first).to_have_text(REPLY)
                await check_layout(page,"main",problems,"incoming")
                await page.reload()
                await expect(page.locator("article p").first).to_have_text(REPLY)
                await page.goto("about:blank");await page.go_back()
                await expect(page.locator("article p").first).to_have_text(REPLY)
                await click(page.get_by_role("button",name="学习设置"))
                study=page.get_by_role("dialog",name="学习设置")
                await study.get_by_label("启用学习复盘").check()
                await study.get_by_label("指导连接").select_option(profile)
                await click(study.get_by_role("button",name="保存学习设置"))
                await expect(study.get_by_role("status")).to_contain_text("已开启")
                await click(study.get_by_role("button",name="关闭"))
                await click(page.locator("nav button").filter(has_text="안녕하세요"))
                await expect(page.locator("article p").first).to_have_text(expected)
                await click(page.get_by_role("button",name="复盘这封信"))
                review=page.get_by_role("dialog",name="历史信件复盘")
                await expect(review.locator(".original")).to_have_text(expected)
                page.once("dialog",lambda d:d.accept())
                await click(review.get_by_role("button",name="分析这封原信"))
                await expect(review.locator(".notes")).to_have_text(REPORT)
                await check_layout(page,"dialog[open]",problems,"review long content")
                await click(review.get_by_role("button",name="关闭"))
                assert len(model_calls)-initial_calls==2, len(model_calls)-initial_calls
                assert DRAFT_MARKER not in str(model_calls[initial_calls:])
                assert [m["content"] for m in model_calls[-1]["messages"] if m["role"]=="user"]==[expected]
                await expect(page.locator("article p").first).to_have_text(expected)
                if width==360:
                    from app.backup import new_snapshot, restore_snapshot
                    snap=Path(tmp)/"snapshot";restored=Path(tmp)/"restored"
                    new_snapshot(Path(tmp),snap);restore_snapshot(snap,restored)
                    proc.terminate();await asyncio.to_thread(proc.wait,10)
                    env["NEXT_DATA"]=str(restored)
                    proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    for _ in range(150):
                        try:
                            duplicate=(await client.get("/api/catalog")).json();break
                        except httpx.RequestError:await asyncio.sleep(.1)
                    else:raise TimeoutError("restore")
                    assert duplicate["mailbox"]==cat["mailbox"]
                    isolated=await browser.new_context(viewport={"width":width,"height":height},has_touch=True,is_mobile=True)
                    try:
                        restored_page=await isolated.new_page();await restored_page.goto(origin)
                        await restored_page.get_by_role("button",name="Second fixture").tap()
                        await restored_page.get_by_role("button",name="写信",exact=True).tap()
                        await expect(restored_page.get_by_role("textbox",name="正文")).to_have_value("")
                        assert DRAFT_MARKER in await page.evaluate("JSON.stringify(localStorage)")
                        assert len(model_calls)-initial_calls==2
                        print("PASS M07 snapshot same mailbox UUID, isolated Chromium context no browser draft; M08 unsent marker never sent",flush=True)
                    finally:await isolated.close()
        finally:
            if problems:print(f"{width}x{height} layout failures {problems}",flush=True)
            await ctx.close()
            if proc.poll() is None:proc.terminate();await asyncio.to_thread(proc.wait,10)
    assert not problems,problems
    print(f"PASS {width}x{height}: empty mailbox through sent/received/review, composition, resize, return, reload, pen-pal isolation, horizontal bounds",flush=True)

async def main():
    calls=[]
    class Probe(BaseHTTPRequestHandler):
        def do_POST(self):
            payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append(payload)
            is_study=len(payload["messages"])==2 and "独立的书信语言指导" in payload["messages"][0]["content"]
            answer=REPORT if is_study else REPLY
            body=json.dumps({"id":"fixture","object":"chat.completion","created":0,"model":"fixture",
                "choices":[{"index":0,"message":{"role":"assistant","content":answer},"finish_reason":"stop"}]}).encode()
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*_):pass
    with ThreadingHTTPServer(("127.0.0.1",0),Probe) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        failed=[]
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
            print("Chromium",browser.version,flush=True)
            for w,h in [(360,800),(390,844),(1440,900)]:
                try:await flow(browser,w,h,server.server_port,calls)
                except Exception as e:
                    print(f"FAIL {w}x{h}: {type(e).__name__}: {e}",flush=True)
                    failed.append((w,h))
            await browser.close()
        server.shutdown()
    assert not failed,failed

if __name__=="__main__":asyncio.run(main())
