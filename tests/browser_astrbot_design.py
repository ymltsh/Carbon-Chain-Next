"""Real production component/geometry acceptance of AstrBot-referenced UI.

All data are synthetic and all requests stay on a random loopback server.
This complements behavioral tests; it does not claim full accessibility.
"""
import asyncio
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from browser_navigation import open_setting
from browser_ui_redesign import layout_check, check_contrast

async def row_geometry(page,control,compact):
    row=page.locator(control).locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' ui-config-row ')][1]")
    await expect(row).to_be_visible()
    g=await row.evaluate("""e=>{
     const info=e.querySelector('.ui-config-row__info').getBoundingClientRect(),c=e.querySelector('.ui-config-row__control').getBoundingClientRect();
     const r=e.getBoundingClientRect();return {infoRight:info.right,infoBottom:info.bottom,controlLeft:c.left,controlTop:c.top,controlWidth:c.width,rowHeight:r.height}
    }""")
    assert g["rowHeight"]>=60,g
    if compact:assert g["controlTop"]>=g["infoBottom"]-1,g
    else:assert g["controlLeft"]>=g["infoRight"] and g["controlWidth"]<=271,g
    return g

async def glyph_fonts(page,context,selector):
    await page.evaluate("document.fonts.ready")
    session=await context.new_cdp_session(page)
    try:
        await session.send("DOM.enable");await session.send("CSS.enable")
        doc=(await session.send("DOM.getDocument"))["root"]["nodeId"]
        node=(await session.send("DOM.querySelector",{"nodeId":doc,"selector":selector}))["nodeId"]
        return (await session.send("CSS.getPlatformFontsForNode",{"nodeId":node}))["fonts"]
    finally:await session.detach()

async def main():
    shots=os.getenv("CCN_ASTRBOT_SHOTS")
    out=Path(shots) if shots else None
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
                client.headers.update({"Origin":origin,"X-Mailbox-ID":cat["mailbox"]})
                async def post(path,**data):
                    r=await client.post("/api/"+path,json=data);r.raise_for_status();return r.json()
                world=(await post("worlds",name="潮汐群岛",language="大陆通用语",render="英语",lore="合成世界。"))["id"]
                await post("people",world=world,name="艾琳",persona="合成笔友。")
                await post("providers",name="Synthetic provider",model="fixture",base_url="http://127.0.0.1:1",key="synthetic-key")
                providers=(await client.get("/api/settings")).json()["providers"]
                provider=next(p for p in providers if p["name"]=="Synthetic provider")
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
                    for width,height in ((2048,1219),(1440,900),(390,844),(320,640)):
                        ctx=await browser.new_context(viewport={"width":width,"height":height},color_scheme="dark",is_mobile=width<500,has_touch=width<500)
                        page=await ctx.new_page();outside=[];errors=[]
                        async def local(route):
                            if route.request.url.startswith(origin+"/"):await route.continue_()
                            else:outside.append(route.request.url);await route.abort()
                        await page.route("**/*",local)
                        page.on("pageerror",lambda e:errors.append(str(e)))
                        await page.goto(origin)
                        await expect(page.get_by_role("heading",name="艾琳",exact=True)).to_be_visible()
                        await open_setting(page,"模型配置")
                        if width>=1440:
                            await page.locator(".source-row").filter(has_text="Synthetic provider").click()
                        else:
                            await page.get_by_label("选择配置").select_option(provider["ref"])
                        await expect(page.locator("#connection-name")).to_have_value("Synthetic provider")
                        await expect(page.locator(".ui-list-detail")).to_have_count(1)
                        await page.mouse.move(0,0)
                        geometry=await row_geometry(page,"#connection-name",width<500)
                        if width>=1440:
                            panel=await page.evaluate("""()=>{const p=document.createElement('div');p.style.background='var(--panel)';document.body.append(p);const c=getComputedStyle(p).backgroundColor;p.remove();return c}""")
                            await expect(page.locator('.source-row.v-list-item--active')).to_have_css('background-color',panel)
                            shell=await page.evaluate("""()=>{
                                const d=s=>{const e=document.querySelector(s),r=e.getBoundingClientRect(),c=getComputedStyle(e);return {w:r.width,h:r.height,radius:c.borderRadius,overflow:c.overflowY,border:c.borderRightWidth}};
                                const sidebar=d('.console-sidebar'), frame=d('.ui-content-frame'), header=d('.ui-toolbar'), list=d('.ui-list-detail__list');
                                const selected=document.querySelector('.source-row.v-list-item--active'),probe=document.createElement('div');probe.style.background='var(--panel)';document.body.append(probe);
                                const value={sidebar,frame,header,list,active:getComputedStyle(selected).backgroundColor,panel:getComputedStyle(probe).backgroundColor,overlay:getComputedStyle(selected.querySelector('.v-list-item__overlay')).opacity};probe.remove();return value
                            }""")
                            assert shell["header"]["h"]==40 and shell["sidebar"]["w"]==245,shell
                            assert shell["frame"]["radius"]=="12px" and shell["frame"]["overflow"]=="auto",shell
                            assert 280<=shell["list"]["w"]<=320 and shell["list"]["border"]=="1px",shell
                            assert shell["active"]==shell["panel"] and shell["overlay"]=="0",shell
                            fonts=await glyph_fonts(page,ctx,".brand-name")
                            assert any(f["isCustomFont"] and "Outfit" in f["familyName"] for f in fonts),fonts
                            print("actual logo font",width,fonts,flush=True)
                        await layout_check(page,f"{width}-dark-model");await shot(page,f"{width}-dark-models")
                        await check_contrast(page)
                        await page.get_by_role("button",name="切换浅色主题").click();await check_contrast(page)
                        await layout_check(page,f"{width}-light-model");await shot(page,f"{width}-light-models")
                        await open_setting(page,"服务设置")
                        await expect(page.locator("#runtime-host")).to_be_visible()
                        await row_geometry(page,"#runtime-host",width<500)
                        assert await page.locator(".ui-config-row").count()>=6
                        await layout_check(page,f"{width}-service");await shot(page,f"{width}-light-runtime")
                        runtime=await page.locator('.runtime-settings').bounding_box()
                        await page.get_by_role('button',name='本地备份').click()
                        await expect(page.get_by_role('heading',name='本地快照',exact=True)).to_be_visible()
                        backups=await page.locator('.runtime-settings').bounding_box()
                        assert abs(runtime['x']-backups['x'])<1 and abs(runtime['width']-backups['width'])<1,(runtime,backups)
                        await open_setting(page,"世界与笔友")
                        await expect(page.locator(".ui-list-detail")).to_be_visible()
                        await layout_check(page,f"{width}-people");await shot(page,f"{width}-light-people")
                        await open_setting(page,"创作资源")
                        await expect(page.locator(".ui-panel").first).to_be_visible()
                        await layout_check(page,f"{width}-creative")
                        await open_setting(page,"自主笔友")
                        await expect(page.locator(".ui-section-tabs")).to_be_visible()
                        await layout_check(page,f"{width}-agency")
                        await open_setting(page,"学习设置")
                        await expect(page.locator(".ui-panel").first).to_be_visible()
                        await layout_check(page,f"{width}-study")
                        assert not outside and not errors,(outside,errors)
                        print("PASS actual reusable config-row geometry, shell, model list/detail, six managed routes",width,geometry,flush=True)
                        await ctx.close()
                    await browser.close()
        finally:proc.terminate();proc.wait(timeout=10)
if __name__=="__main__":asyncio.run(main())
