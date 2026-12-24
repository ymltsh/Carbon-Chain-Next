"""Unslop UI measurements on a real temporary app (no model configured/called).

Run before with --baseline to record geometry/platform glyph fonts without
asserting the new polish tokens. Default mode enforces the new visual rules.
"""
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.post import database,letters,worlds,people,failures
from sqlalchemy import create_engine

BODY="亲爱的笔友，\n\n在潮汐群岛读信。日本語の手紙、한국어 편지。A quiet evening.\n\n"+("这是一段需要自然换行的中文书信，保持原样。"*12)+"\n\n"+"LongUnbrokenSyntheticWord"*12
BASELINE="--baseline" in sys.argv

def seed(folder):
    with patch.dict(os.environ,{},clear=True):
        engine=database(Path(folder)/"post.db")
        try:
            with engine.begin() as db:
                world=db.execute(worlds.insert().values(name="潮汐群岛",lore="合成世界",language="大陆通用语",render="简体中文")).lastrowid
                pal=db.execute(people.insert().values(world=world,name="艾琳",persona="合成角色")).lastrowid
                db.execute(letters.insert().values(person=pal,body=BODY,sent=1,due=2,status="incoming"))
                for name,render in (("日本語世界","日本語"),("한국어 세계","한국어"),("繁體中文世界","繁體中文")):
                    w=db.execute(worlds.insert().values(name=name,lore="合成世界",language="合成語言",render=render)).lastrowid
                    p=db.execute(people.insert().values(world=w,name="合成筆友",persona="合成角色")).lastrowid
                    db.execute(letters.insert().values(person=p,body=BODY,sent=1,due=2,status="incoming"))
        finally:engine.dispose()

async def typography(page, context, selector):
    await page.evaluate("document.fonts.ready")
    session=await context.new_cdp_session(page)
    try:
        await session.send("DOM.enable")
        await session.send("CSS.enable")
        root=(await session.send("DOM.getDocument"))["root"]["nodeId"]
        node=(await session.send("DOM.querySelector",{"nodeId":root,"selector":selector}))["nodeId"]
        fonts=(await session.send("CSS.getPlatformFontsForNode",{"nodeId":node}))["fonts"]
        css=await page.locator(selector).evaluate("""e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return {family:s.fontFamily,weight:s.fontWeight,lineHeight:s.lineHeight,size:s.fontSize,whiteSpace:s.whiteSpace,lineBreak:s.lineBreak,overflowWrap:s.overflowWrap,wordBreak:s.wordBreak,width:r.width,height:r.height}}""")
        return {"css":css,"fonts":fonts}
    finally:await session.detach()

async def main():
    with tempfile.TemporaryDirectory() as tmp,socket.socket() as sock:
        seed(tmp)
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
        origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST="127.0.0.1",NEXT_PORT=str(port))
        proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2) as client:
                for _ in range(120):
                    try:cat=(await client.get("/api/catalog")).json();break
                    except httpx.RequestError:
                        if proc.poll() is not None:raise RuntimeError("app exited")
                        await asyncio.sleep(.1)
                else:raise TimeoutError("app")
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
                    for width,height in ((1440,900),(390,844)):
                        context=await browser.new_context(viewport={"width":width,"height":height},color_scheme="light",is_mobile=width<500,has_touch=width<500)
                        page=await context.new_page()
                        blocked=[]
                        async def local_only(route):
                            if route.request.url.startswith(origin+"/"):await route.continue_()
                            else:blocked.append(route.request.url);await route.abort()
                        await page.route("**/*",local_only)
                        await page.goto(origin)
                        await expect(page.get_by_role("heading",name="艾琳",level=1)).to_be_visible()
                        await page.locator(".letter-row").first.click()
                        body=page.locator(".letter-body")
                        await expect(body).to_be_visible()
                        assert await body.text_content()==BODY,"raw letter differs"
                        for theme in ("light","dark"):
                            if theme=="dark":await page.get_by_role("button",name="切换深色主题").click()
                            data={k:await typography(page,context,k) for k in (".heading-main h1",".letter-body",".write-btn")}
                            geometry=await page.evaluate("""()=>{const dims=q=>{const r=document.querySelector(q).getBoundingClientRect();return {width:r.width,height:r.height}};return {header:dims('.mail-header'),reader:dims('.reader'),row:dims('.letter-row'),shell:dims('.mail-shell'),target:dims('.write-btn'),root:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,lang:document.documentElement.lang,readerDirection:[...document.querySelectorAll('.reader-head span,.letter-status span')].map(x=>x.textContent.trim())}}""")
                            print(json.dumps({"theme":theme,"width":width,"geometry":geometry,"typography":data},ensure_ascii=False),flush=True)
                            if not BASELINE:
                                assert geometry["lang"]=="zh-Hans"
                                assert geometry["header"]["height"]==(64 if width>760 else 56),geometry
                                assert geometry["scroll"]<=geometry["root"]+1
                                assert geometry["target"]["height"]>=44
                                assert geometry["readerDirection"].count("来信")==1,geometry
                                assert data[".heading-main h1"]["css"]["weight"]=="700"
                                assert data[".write-btn"]["css"]["weight"]=="500"
                                css=data[".letter-body"]["css"]
                                assert css["weight"]=="400" and css["whiteSpace"]=="pre-wrap" and css["lineBreak"]=="strict",css
                                assert css["size"]=="16px" and 1.5<=float(css["lineHeight"][:-2])/16<=1.7+0.01,css
                                assert css["width"]<=680,css
                                assert "Noto Sans CJK SC" in css["family"]
                                assert any(f["glyphCount"]>0 for f in data[".letter-body"]["fonts"]),data
                                # Local font availability varies by OS. Record the actual
                                # family/PostScript names rather than require a webfont.
                                assert any(f["glyphCount"]>0 and not f["isCustomFont"] for f in data[".letter-body"]["fonts"]),data
                                assert not any(f["isCustomFont"] for f in data[".letter-body"]["fonts"]),data
                        assert not blocked,blocked
                        await context.close()
                    if not BASELINE:
                        # Explicit user-configured CJK locale controls typesetting only.
                        # The same unmodified mixed-language body is read in each world.
                        context=await browser.new_context(viewport={"width":1440,"height":900})
                        page=await context.new_page()
                        await page.goto(origin)
                        for wid,tag,family in ((2,"ja","Noto Sans CJK JP"),(3,"ko","Noto Sans CJK KR"),(4,"zh-Hant","Noto Sans CJK TC")):
                            await page.get_by_label("选择世界").select_option(str(wid))
                            await expect(page.locator(".letter-body")).to_have_attribute("lang",tag)
                            assert await page.locator(".letter-body").text_content()==BODY
                            data=await typography(page,context,".letter-body")
                            assert family in data["css"]["family"] and data["css"]["lineBreak"]=="strict",data
                            if tag=="ko":assert data["css"]["wordBreak"]=="keep-all",data
                            assert any(f["glyphCount"]>0 for f in data["fonts"]) and not any(f["isCustomFont"] for f in data["fonts"]),data
                            print(json.dumps({"locale":tag,"typography":data},ensure_ascii=False),flush=True)
                        # Seed every existing outgoing state *after* startup so recovery
                        # does not intentionally rewrite in-flight fixtures. There is
                        # no provider, worker cannot call a model; actual API/reader.
                        db=create_engine("sqlite:///"+str(Path(tmp)/"post.db"))
                        variants={"queued":"等待重新投递","paused_provider":"等待重新投递","failed":"等待重新投递","deferred":"笔友暂缓回信","waiting_budget":"等待回信额度","waiting_actor":"回信已暂停","generating":"正在写回信","no_reply":"笔友未回信","answered":"已送达"}
                        with db.begin() as c:
                            for i,status in enumerate(variants):
                                lid=c.execute(letters.insert().values(person=1,body="合成状态 "+status,sent=10+i,due=2 if status=="answered" else 2**31,status=status)).lastrowid
                                if status=="failed":c.execute(failures.insert().values(letter=lid,category="interrupted"))
                        db.dispose()
                        await page.get_by_label("选择世界").select_option("1")
                        for status,label in variants.items():
                            await page.locator(".letter-row").filter(has_text="合成状态 "+status).click()
                            await expect(page.locator(".letter-body")).to_have_text("合成状态 "+status)
                            await expect(page.locator(".reader-direction")).to_have_text("去信")
                            await expect(page.locator(".letter-state")).to_have_text(label)
                            if status=="failed":await expect(page.get_by_text("生成期间投递中断",exact=False)).to_be_visible()
                        await context.close()
                        print("PASS all outgoing state labels, failure detail, known Japanese/Korean/Traditional Chinese typesetting and unmodified mixed text.",flush=True)
                    print("PASS raw multilingual source, real platform glyph reporting, 1440/390 light/dark; no external browser requests or model configured.",flush=True)
                    await browser.close()
        finally:
            if proc.poll() is None:proc.terminate();await asyncio.to_thread(proc.wait,10)

if __name__=="__main__":asyncio.run(main())
