"""Actual production visual and scope regression (legacy StyleKit filename), no models or private data.

Verifies the currently adopted layout/semantic tokens and page-local preview filter in real
Chromium. Existing browser_ui_redesign covers the full set of workflows.
"""
import asyncio
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect
from sqlalchemy import create_engine

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.post import letters
from browser_navigation import open_setting,return_mail
from browser_ui_redesign import layout_check,check_contrast,assert_mail,assert_console

BODY="亲爱的笔友，\n\n你的信赶在晚潮之前抵达。我把它放在窗边，海风翻过了第一页。\n灯塔下面开了一间小书店，老板总喜欢在每本书里夹一枚干花。若有机会，我想给你寄去一本。\n\n愿下一次来信，能带着你那边的春天。\n艾琳"
MARKER="本页唯一筛选标志"
OLD="仅在下一页的旧预览"
async def main():
    output=os.getenv("CCN_STYLEKIT_SHOTS")
    out=Path(output) if output else None
    if out:out.mkdir(parents=True,exist_ok=True)
    async def shot(page,name):
        if out:
            await page.evaluate("document.fonts.ready")
            await page.mouse.move(0,0)
            await page.screenshot(path=str(out/(name+".png")),animations="disabled")
    with tempfile.TemporaryDirectory() as tmp,socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
        origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST="127.0.0.1",NEXT_PORT=str(port))
        proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=4) as client:
                for _ in range(180):
                    try:cat=(await client.get("/api/catalog")).json();break
                    except httpx.RequestError:
                        if proc.poll() is not None:raise RuntimeError("app exited")
                        await asyncio.sleep(.1)
                else:raise TimeoutError("app")
                assert not cat["worlds"] and not cat["people"]
                client.headers.update({"Origin":origin,"X-Mailbox-ID":cat["mailbox"]})
                async def post(path,**data):
                    res=await client.post("/api/"+path,json=data);res.raise_for_status();return res.json()
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
                    context=await browser.new_context(viewport={"width":2048,"height":1219},color_scheme="light")
                    page=await context.new_page()
                    await page.goto(origin);await expect(page.get_by_role("heading",name="还没有笔友")).to_be_visible()
                    await page.get_by_role("link",name="控制台",exact=True).click()
                    await assert_console(page);await expect(page.get_by_role("heading",name="通信准备")).to_be_visible()
                    await expect(page.locator(".overview-metrics,.overview-shortcuts")).to_have_count(0)
                    await expect(page.locator(".nav-toggle")).to_be_hidden()
                    await expect(page.get_by_role("button",name="创建世界")).to_be_visible()
                    await shot(page,"2048-light-empty")
                    await page.get_by_role("button",name="切换深色主题").click();await check_contrast(page)
                    await shot(page,"2048-dark-empty")
                    await context.close()

                    wid=(await post("worlds",name="潮汐群岛",language="大陆通用语",render="英语",lore="合成世界。"))["id"]
                    pid=(await post("people",world=wid,name="艾琳",persona="合成角色。"))["id"]
                    other=(await post("people",world=wid,name="诺拉",persona="合成另一角色。"))["id"]
                    await post("providers",name="深海写信",model="test-model",base_url="http://127.0.0.1:1",key="synthetic-not-a-key")
                    providers=(await client.get("/api/settings")).json()["providers"]
                    provider=next(p for p in providers if p["name"]=="深海写信")
                    await post("bindings",ref=provider["ref"],person=None)
                    db=create_engine("sqlite:///"+str(Path(tmp)/"post.db"))
                    try:
                        with db.begin() as conn:
                            base=int(time.time())-6000
                            conn.execute(letters.insert().values(person=pid,body=OLD,status="incoming",sent=base+1,due=base+1))
                            conn.execute(letters.insert(),[dict(person=pid,body=f"合成旧信 {i}",status="answered",sent=base+i+2,due=base+i+2) for i in range(49)])
                            conn.execute(letters.insert().values(person=pid,body=MARKER,status="answered",sent=base+100,due=base+100))
                            conn.execute(letters.insert().values(person=pid,body=BODY,status="incoming",sent=base+101,due=base+101))
                            conn.execute(letters.insert().values(person=other,body="诺拉的单独来信",status="incoming",sent=base+101,due=base+101))
                    finally:db.dispose()

                    for width,height in ((2048,1219),(1440,900),(390,844),(320,640)):
                        ctx=await browser.new_context(viewport={"width":width,"height":height},color_scheme="light",is_mobile=width<500,has_touch=width<500)
                        p=await ctx.new_page();outside=[];requests=[]
                        async def only_local(route):
                            if route.request.url.startswith(origin+"/"):await route.continue_()
                            else:outside.append(route.request.url);await route.abort()
                        await p.route("**/*",only_local)
                        p.on("request",lambda r:requests.append(r.url) if "/api/letters/" in r.url else None)
                        await p.goto(origin)
                        await expect(p.locator("nav .letter-row")).to_have_count(50)
                        await assert_mail(p)
                        assert await p.locator(".write-btn").evaluate("el=>el.getBoundingClientRect().height")>=44
                        if width>=1440:
                            await expect(p.locator(".mobile-address-toggle")).to_be_hidden()
                            geometry=await p.evaluate("""()=>{
                              const get=s=>{const e=document.querySelector(s),r=e.getBoundingClientRect(),c=getComputedStyle(e);return {x:r.x,right:r.right,w:r.width,h:r.height,border:c.borderRadius,shadow:c.boxShadow,overflow:c.overflowY}};
                              return {directory:get('.address-book'),list:get('.letter-list'),reader:get('.reader'),workspace:get('.mail-workbench'),theme:document.querySelector('.v-application').className,filterBorder:getComputedStyle(document.querySelector('.inbox-filter input')).borderTopWidth}
                            }""")
                            assert geometry["directory"]["w"]==245 and geometry["reader"]["x"]-geometry["list"]["right"]<1,geometry
                            assert geometry["reader"]["border"]=="0px" and geometry["reader"]["shadow"]=="none",geometry
                            assert geometry["reader"]["overflow"]=="auto" and geometry["list"]["overflow"]=="auto"
                            assert geometry["filterBorder"]=="0px",geometry
                            assert await p.locator(".world-select select").evaluate("e=>getComputedStyle(e).appearance")!="none"
                            assert await p.locator(".delay-meta").evaluate("e=>getComputedStyle(e).whiteSpace")=="nowrap"
                        else:await p.locator(".letter-row").first.click()
                        await expect(p.locator(".letter-body")).to_have_text(BODY)
                        for theme in ("light","dark"):
                            if theme=="dark":await p.get_by_role("button",name="切换深色主题").click()
                            assert await p.locator(".v-application").evaluate("el=>el.classList.contains('v-theme--ccn'+(document.documentElement.dataset.theme==='dark'?'Dark':'Light'))")
                            await layout_check(p,f"{width}-{theme}-mail")
                            await shot(p,f"{width}-{theme}-mail")
                        if width<500:await p.get_by_role("button",name="返回信件列表").click()
                        finder=p.get_by_label("筛选本页信件预览")
                        await finder.fill(OLD)
                        await expect(p.locator(".letter-row")).to_have_count(0)
                        await expect(p.get_by_text("本页没有符合的信件预览。")).to_be_visible()
                        await finder.fill(MARKER)
                        await expect(p.locator(".letter-row")).to_have_count(1)
                        assert MARKER not in p.url and OLD not in p.url
                        await p.locator(".letter-row").first.click()
                        await expect(p.locator(".letter-body")).to_have_text(MARKER)
                        await expect(p.locator(".reader-address h2")).to_have_text("我")
                        if width<500:await p.get_by_role("button",name="返回信件列表").click()
                        await finder.fill(OLD)
                        await p.get_by_role("button",name="下一页").click()
                        await expect(finder).to_have_value("")
                        await expect(p.locator(".letter-row").filter(has_text=OLD)).to_be_visible()
                        await finder.fill(OLD)
                        if width<500:await p.get_by_role("button",name="通讯录",exact=False).click()
                        await p.get_by_role("button",name="诺拉",exact=True).click()
                        await expect(finder).to_have_value("")
                        await expect(p.locator(".letter-row").filter(has_text="诺拉的单独来信")).to_be_visible()
                        assert not any(MARKER in u or OLD in u for u in requests),requests
                        await open_setting(p,"概览");await assert_console(p)
                        await expect(p.get_by_text("1 个世界",exact=True)).to_be_visible()
                        await layout_check(p,f"{width}-dark-overview");await shot(p,f"{width}-dark-overview")
                        await open_setting(p,"模型配置")
                        if width>=1440:await p.locator(".source-row").filter(has_text="深海写信").click()
                        else:await p.get_by_label("选择配置").select_option(provider["ref"])
                        await expect(p.get_by_role("region",name="连接详情")).to_be_visible()
                        if width in (1440,2048):
                            assert await p.get_by_role("button",name="保存连接",exact=True).evaluate("e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight&&r.height>=44}"),"model form action clipped"
                            assert await p.locator(".source-row").filter(has_text="深海写信").locator(".v-list-item-title").evaluate("e=>getComputedStyle(e).fontSize")=="14px"
                        await layout_check(p,f"{width}-dark-models");await shot(p,f"{width}-dark-models")
                        await p.get_by_role("button",name="切换浅色主题").click();await layout_check(p,f"{width}-light-models");await shot(p,f"{width}-light-models")
                        assert not outside,outside
                        await ctx.close()
                        print(f"PASS {width} AstrBot-based layout, themes, preview-filter scope, correct outgoing author, no external requests",flush=True)
                    await browser.close()
        finally:proc.terminate();proc.wait(timeout=10)
if __name__=="__main__":asyncio.run(main())
