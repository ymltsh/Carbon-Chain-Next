"""M2 panel UI regression with controlled agency API responses.

Runs the production frontend through a temporary real mailbox and a browser
route fixture for the agency contract; no live provider or worker calls.
Build web first. The backend's own tests cover real agency transitions.
"""
from browser_navigation import open_setting
import asyncio
import copy
import os
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


async def check_panel(page, person=1):
    target = dict(ref="fixture", revision="fixture-rev", name="Independent fixture",
                  model="synthetic-guidance", base_url="http://127.0.0.1:1/v1", configured=True)
    state = dict(mode="off", version="initial", daily_limit=2, heartbeat_hours=24, spent=0,
        next_heartbeat=None, eligible=False, target=target, needs_rebind=False,
        plans=[dict(id=3,due=1900000000,note="Synthetic future note")],
        notes=[dict(id=4,kind="heard",text="Synthetic hearsay",event=5,letter=6,sources=[6],created=1900000000)],
        events=[dict(id=5,kind="heartbeat",state="done",started=1900000000)])
    writes=[]; model_calls=[]; reads=[]

    async def intercept(route):
        path=route.request.url.split("/api/agency/",1)[1]
        assert path.split("/")[0]==str(person)
        if route.request.method=="GET":
            assert path==str(person)
            reads.append(path)
            return await route.fulfill(json=copy.deepcopy(state))
        payload=route.request.post_data_json
        writes.append((path,payload))
        if path.endswith("/settings"):
            assert payload["version"]==state["version"]
            if payload["mode"]=="on":
                assert payload["ref"]==target["ref"] and payload["revision"]==target["revision"]
            else:
                assert "ref" not in payload and "revision" not in payload
            for key in ("mode","daily_limit","heartbeat_hours"):state[key]=payload[key]
            state["version"]="fixture-version-"+str(len(writes))
        elif path.endswith("/plans/3/cancel"):
            assert payload=={}
            state["plans"]=[]
        else:
            raise AssertionError(path)
        await route.fulfill(json={"ok":True})

    await page.route("**/api/agency/**",intercept)
    async def block_external(route):
        model_calls.append(route.request.url)
        await route.abort()
    await page.route("**/chat/completions",block_external)
    await open_setting(page,"自主笔友")
    panel=page.get_by_role("region",name="自主笔友设置")
    await expect(panel.get_by_text("当前：关闭自主活动",exact=False)).to_be_visible()
    await expect(panel.get_by_text("Synthetic hearsay")).not_to_be_visible()
    await panel.get_by_role("button",name="角色调试",exact=True).click()
    await panel.get_by_role("button",name="记忆",exact=True).click()
    await expect(panel.get_by_text("Synthetic hearsay")).to_be_visible()
    await panel.get_by_role("button",name="活动设置",exact=True).click()
    assert writes==[] and model_calls==[]
    mode=panel.get_by_label("活动模式")
    await mode.select_option("on")
    await panel.get_by_label("每日自主调用上限（UTC）").fill("25")
    save=panel.get_by_role("button",name="保存活动设置")
    await expect(save).to_be_disabled()
    await panel.get_by_label("每日自主调用上限（UTC）").fill("3")
    await panel.get_by_label("心跳间隔（小时）").fill("12")
    confirmations=[]
    async def decline(d):
        confirmations.append(d.message);await d.dismiss()
    page.once("dialog",decline)
    await save.click()
    assert len(confirmations)==1 and "synthetic-guidance" in confirmations[0] and target["base_url"] in confirmations[0]
    assert "UTC" in confirmations[0] and "3" in confirmations[0]
    assert writes==[]
    page.once("dialog",lambda d:d.accept())
    await save.click()
    await expect(panel.get_by_role("status")).to_have_text("已保存。")
    await expect(panel.get_by_text("当前：允许自主来信与计划",exact=False)).to_be_visible()
    assert writes[-1][1]["daily_limit"]==3 and writes[-1][1]["heartbeat_hours"]==12
    await mode.select_option("paused")
    await save.click()
    await expect(panel.get_by_text("当前：暂停",exact=False)).to_be_visible()
    assert writes[-1][1]["mode"]=="paused"
    state["needs_rebind"]=True;target["revision"]="new-version"
    await panel.get_by_role("button",name="刷新状态").click()
    await expect(panel.get_by_text("原授权的模型连接已经变化",exact=False)).to_be_visible()
    await mode.select_option("on")
    page.once("dialog",lambda d:d.accept());await save.click()
    await expect(panel.get_by_role("status")).to_have_text("已保存。")
    assert writes[-1][1]["revision"]=="new-version"
    await mode.select_option("off");await save.click()
    await expect(panel.get_by_text("当前：关闭自主活动",exact=False)).to_be_visible()
    assert writes[-1][1]["mode"]=="off"
    if not await panel.get_by_text("Synthetic future note").is_visible():
        await panel.get_by_role("button",name="角色调试",exact=True).click()
    await panel.get_by_role("button",name="计划",exact=True).click()
    page.once("dialog",lambda d:d.accept());await panel.get_by_role("button",name="取消计划 #3").click()
    await expect(panel.get_by_text("当前没有计划。")).to_be_visible()
    assert writes[-1][1]=={} and model_calls==[] and reads
    print("PASS agency panel: read-only folded inspector, budget bounds, declined/accepted authorization, pause, stale target rebind, off, cancellation (API fixture)")


async def main():
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
        origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST="127.0.0.1",NEXT_PORT=str(port),NEXT_DELAY="86400")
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
                    r=await client.post("/api/"+path,json=body);r.raise_for_status();return r.json()["id"]
                world=await post("worlds",name="World fixture",lore="Synthetic",language="X",render="English")
                person=await post("people",world=world,name="Pal fixture",persona="Synthetic")
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN") or shutil.which("chromium"))
                    page=await browser.new_page();await page.goto(origin)
                    await check_panel(page,person)
                    await browser.close()
        finally:
            if proc.poll() is None:proc.terminate();await asyncio.to_thread(proc.wait,10)

if __name__=="__main__":asyncio.run(main())
