"""Offline UI acceptance: real app + Chromium, temporary data, no provider."""
from browser_navigation import open_setting, return_mail
import asyncio
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import httpx
from playwright.async_api import async_playwright, expect

async def run():
    root=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_HOST="127.0.0.1",NEXT_PORT=str(port),NEXT_DATA=tmp)
        proc=subprocess.Popen([sys.executable,"-m","app.main"],env=env,cwd=root,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False) as c:
                for _ in range(120):
                    try:cat=(await c.get("/api/catalog")).json();break
                    except httpx.RequestError:await asyncio.sleep(.1)
                else: raise TimeoutError("app startup")
                c.headers.update({"Origin":origin,"X-Mailbox-ID":cat["mailbox"]})
                r=await c.post("/api/worlds",json={"name":"Port","language":"Common","render":"English","lore":"Fixture"});r.raise_for_status()
                wid=r.json()["id"]
                r=await c.post("/api/people",json={"world":wid,"name":"Original fixture","persona":"Original reading context"});r.raise_for_status()
                original=r.json()["id"]
                baseline=(await c.get("/api/catalog")).json()["people"]
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN") or shutil.which("chromium"))
                    page=await browser.new_page();page.set_default_timeout(8000)
                    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                    await page.goto(origin)
                    await expect(page.get_by_role("heading",name="Original fixture",level=1)).to_be_visible()

                    await open_setting(page,"创作资源")
                    modal=page.get_by_role("region",name="创作资源",exact=True)
                    src={"spec":"chara_card_v2","data":{"name":"M3 fixture","description":"Lives by the quay",
                        "first_mes":"Not an existing letter","extensions":{"untrusted_script":"Never executed"}}}
                    await modal.get_by_label("选择 JSON 文件").set_input_files({"name":"fixture.json","mimeType":"application/json","buffer":json.dumps(src).encode()})
                    await modal.get_by_role("button",name="预览转换").click()
                    await expect(modal.get_by_text("card.first_mes：未导入")).to_be_visible()
                    assert (await c.get("/api/catalog")).json()["people"]==baseline
                    await modal.get_by_role("button",name="确认导入").click()
                    await expect(page.get_by_label("工作区笔友").locator("option:checked")).to_have_text("M3 fixture")
                    assert "#/console/creative" in page.url
                    ppl=(await c.get("/api/catalog")).json()["people"]
                    imported=next(p["id"] for p in ppl if p["name"]=="M3 fixture")
                    assert len(ppl)==len(baseline)+1 and imported!=original
                    # Confirmed import changes console scope only, not the reading context.
                    await return_mail(page)
                    await expect(page.get_by_role("heading",name="Original fixture",level=1)).to_be_visible()
                    await open_setting(page,"创作资源")
                    await expect(page.get_by_label("工作区笔友")).to_have_value(str(imported))
                    await modal.get_by_label("资源类型").select_option("book")
                    worldbook={"entries":[{"keys":["bell"],"content":"{{char}} heard {{unknown::stay_literal}}"}]}
                    await modal.get_by_label("或粘贴 JSON").fill(json.dumps(worldbook))
                    await modal.get_by_role("button",name="预览转换").click()
                    await expect(modal.get_by_text("未支持宏（保留为纯文本）：{{unknown::stay_literal}}")).to_be_visible()
                    assert (await c.get(f"/api/creative/{imported}")).json()["assets"]==[]
                    await modal.get_by_role("button",name="确认导入").click()
                    await expect(modal.get_by_role("button",name="移除世界书")).to_be_visible()
                    await expect(modal).to_be_visible()
                    assert "#/console/creative" in page.url
                    await page.reload()
                    await expect(page.get_by_label("工作区笔友")).to_have_value(str(imported))
                    await expect(modal.get_by_role("button",name="移除世界书")).to_be_visible()
                    page.once("dialog",lambda dialog:asyncio.create_task(dialog.accept()))
                    await modal.get_by_role("button",name="移除世界书").click()
                    await expect(modal.get_by_role("button",name="移除世界书")).to_have_count(0)
                    assert (await c.get(f"/api/creative/{imported}")).json()["assets"]==[]
                    assert (await c.get(f"/api/creative/{original}")).json()["assets"]==[]
                    await page.get_by_role("button",name="打开此笔友信箱",exact=True).click()
                    await expect(page.get_by_role("heading",name="M3 fixture",level=1)).to_be_visible()
                    for pid in (original, imported):
                        assert (await c.get(f"/api/letters/{pid}/page")).json()["rows"]==[]
                    assert not errors, errors
                    print("PASS Chromium",browser.version,"file preview without writes, explicit import, unsupported macro, reload, unlink; separate admin/reading scope, explicit open mailbox; no model and no mail")
                    await browser.close()
        finally:
            proc.terminate();await asyncio.to_thread(proc.wait,10)

if __name__=="__main__":asyncio.run(run())
