"""Independent mail/console acceptance with actual HTTP app/model fixture and optional screenshots.
No actual credentials, private DB, or external model calls.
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
from uuid import uuid4
from urllib.parse import urlencode,parse_qs,urlsplit

import httpx
from playwright.async_api import async_playwright, expect
from browser_navigation import open_setting,return_mail

ROOT=Path(__file__).resolve().parents[1]
NAME="林间灯塔 · 艾琳"
LONG_NAME="旅人" + "OneUnbrokenVeryLongSyntheticName"*2
LETTER="亲爱的艾琳，\n今天港口起雾，想到你在灯塔写下的信。想知道海那边是否也有一间书店。\n\n祝你平安。"
REPLY="亲爱的笔友，\n\n你的信赶在晚潮之前抵达。我把它放在窗边，海风翻过了第一页。\n灯塔下面开了一间小书店，老板总喜欢在每本书里夹一枚干花。若有机会，我想给你寄去一本。\n\n愿下一次来信，能带着你那边的春天。\n艾琳"
LONG_REPLY="灯塔仍亮着。\n\n" + ("一段远方的故事和漫长的海岸线。 A distant shore and a quiet evening. "*12) + "\n\n" + "VeryLongUnbrokenSyntheticWord"*18

def contrast(a,b):
    def lum(hex):
        if len(hex)==4:hex="#"+ "".join(c*2 for c in hex[1:])
        channel=[int(hex[i:i+2],16)/255 for i in (1,3,5)]
        channel=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in channel]
        return sum(x*y for x,y in zip(channel,(.2126,.7152,.0722)))
    a,b=sorted((lum(a),lum(b)))
    return (b+.05)/(a+.05)

async def layout_check(page, label):
    result=await page.evaluate("""()=>{
      const root=document.documentElement,dlg=document.querySelector('dialog[open]');
      const active=dlg||root;return {width:root.clientWidth,scroll:root.scrollWidth,
        dialog:dlg?[dlg.clientWidth,dlg.scrollWidth]:null,
        bounds:[...active.querySelectorAll('button,a.surface-switch,nav a')].filter(b=>b.getClientRects().length&&getComputedStyle(b).visibility!=='hidden')
        .map(b=>({name:b.getAttribute('aria-label')||b.innerText,r:b.getBoundingClientRect()}))
        .filter(({r})=>r.left < -2 || r.right>root.clientWidth+2).map(({name})=>name)}
    }""")
    assert result["scroll"]<=result["width"]+1 and not result["bounds"], (label,result)
    if result["dialog"]:assert result["dialog"][1]<=result["dialog"][0]+1,(label,result)

async def check_contrast(page):
    tokens=await page.evaluate("""()=>Object.fromEntries(['text','muted','canvas','surface','paper','primary','primary-text','selected','selected-ink','focus','danger','danger-surface','control-line','panel'].map(k=>[k,getComputedStyle(document.documentElement).getPropertyValue('--'+k).trim()]))""")
    pairs=[('text','canvas',4.5),('text','paper',4.5),('muted','surface',4.5),('muted','canvas',4.5),('muted','selected',4.5),('primary-text','primary',4.5),('selected-ink','selected',4.5),('focus','surface',3),('focus','paper',3),('danger','danger-surface',4.5),('control-line','paper',3),('control-line','panel',3)]
    scores={a+"/"+b:round(contrast(tokens[a],tokens[b]),2) for a,b,_ in pairs}
    for a,b,threshold in pairs:assert scores[a+"/"+b]>=threshold,(a,b,scores)
    print("PASS token contrast",await page.locator("html").get_attribute("data-theme"),scores,flush=True)

async def assert_mail(page):
    await expect(page.locator(".mail-header")).to_be_visible()
    await expect(page.locator(".console-surface")).to_have_count(0)
    await expect(page.get_by_role("navigation",name="应用导航")).to_have_count(0)
    await expect(page.locator(".network-status")).to_have_count(0)
    for name in ("新建世界","添加笔友","编辑世界","编辑笔友","模型配置","服务设置","自主笔友","创作资源","学习设置"):
        await expect(page.get_by_role("button",name=name,exact=True)).to_have_count(0)
    await expect(page.get_by_text("通信准备",exact=True)).to_have_count(0)
    assert "/mail" in page.url

async def assert_console(page):
    await expect(page.locator(".console-surface")).to_be_visible()
    await expect(page.locator(".mail-header,.mail-shell,.editor-dialog,#letter-reader")).to_have_count(0)
    await expect(page.get_by_role("button",name="写信",exact=True)).to_have_count(0)
    assert "/console/" in page.url

def route_query(page):
    return parse_qs(urlsplit(page.url).fragment.partition("?")[2])

async def main():
    shots=os.getenv("CCN_UI_SHOTS")
    out=Path(shots) if shots else None
    if out:out.mkdir(parents=True,exist_ok=True)
    async def shot(page,name):
        if out:
            await page.wait_for_timeout(100)
            await page.evaluate("() => window.getSelection()?.removeAllRanges()")
            await page.screenshot(path=str(out/(name+".png")),animations="disabled")
    calls=[]
    class Provider(BaseHTTPRequestHandler):
        def do_POST(self):
            payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append(payload)
            last=payload["messages"][-1]["content"]
            answer=LONG_REPLY if "长信" in last else REPLY
            data=json.dumps({"id":"fixture","object":"chat.completion","model":"fixture",
                "choices":[{"index":0,"message":{"role":"assistant","content":answer},"finish_reason":"stop"}]}).encode()
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
        def log_message(self,*args):pass
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock, ThreadingHTTPServer(("127.0.0.1",0),Provider) as model:
        threading.Thread(target=model.serve_forever,daemon=True).start()
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close();origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST="127.0.0.1",NEXT_PORT=str(port),NEXT_DELAY="0")
        proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=4) as c:
                for _ in range(150):
                    try:cat=(await c.get("/api/catalog")).json();break
                    except httpx.RequestError:await asyncio.sleep(.1)
                else:raise TimeoutError("app")
                assert not cat["worlds"] and not cat["people"]
                c.headers.update({"Origin":origin,"X-Mailbox-ID":cat["mailbox"]})
                async def post(path,**data):
                    r=await c.post("/api/"+path,json=data);r.raise_for_status();return r.json()
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
                    desktop=await browser.new_context(viewport={"width":1440,"height":900},color_scheme="light")
                    page=await desktop.new_page()
                    await page.goto(origin);await expect(page.get_by_role("heading",name="还没有笔友")).to_be_visible()
                    await assert_mail(page);await check_contrast(page);await layout_check(page,"desktop empty");await shot(page,"01-mail-empty-light")
                    await expect(page.get_by_role("link",name="前往控制台",exact=True)).to_be_visible()
                    await page.keyboard.press("Tab")
                    await expect(page.get_by_role("link",name="跳至通信工作台")).to_be_focused()
                    assert await page.locator(":focus").evaluate("el=>getComputedStyle(el).outlineWidth")=="3px"
                    await page.keyboard.press("Enter");await expect(page.locator("#workbench")).to_be_focused()
                    assert not (await c.get("/api/catalog")).json()["worlds"]
                    await page.get_by_role("link",name="控制台",exact=True).click()
                    await assert_console(page);await expect(page.get_by_role("heading",name="概览")).to_be_visible()
                    await expect(page.get_by_text("通信准备",exact=True)).to_be_visible()
                    await shot(page,"02-console-empty-light")
                    await page.get_by_role("navigation",name="应用导航").get_by_role("link",name="世界与笔友").click()
                    manager=page.get_by_role("region",name="世界与笔友")
                    await manager.get_by_role("button",name="新建世界").click()
                    await manager.get_by_label("名称",exact=True).fill("潮汐群岛")
                    await manager.get_by_label("世界背景").fill("群岛的夜晚由灯塔守护，书信乘渡轮来去。")
                    await manager.get_by_role("button",name="保存",exact=True).click()
                    await expect(manager.get_by_role("heading",name="潮汐群岛",exact=True)).to_be_visible()
                    await manager.get_by_role("button",name="添加笔友").click()
                    await manager.get_by_label("名称",exact=True).fill(NAME);await manager.get_by_label("人物设定").fill("虚构灯塔守夜人，喜欢书与海风。")
                    await manager.get_by_role("button",name="保存",exact=True).click()
                    await expect(manager.get_by_role("heading",name=NAME,exact=True)).to_be_visible()
                    cat=(await c.get("/api/catalog")).json();p=cat["people"][0]["id"];w=cat["worlds"][0]["id"]
                    # Newly created management scope is NOT the active reading scope.
                    assert route_query(page)["scopePerson"]==[str(p)] and "person" not in route_query(page)
                    await shot(page,"03-console-people-light")
                    await return_mail(page);await assert_mail(page)
                    await expect(page.get_by_role("heading",name="选择一位笔友")).to_be_visible()
                    await open_setting(page,"世界与笔友")
                    await expect(manager.get_by_role("heading",name=NAME,exact=True)).to_be_visible()
                    await manager.get_by_role("button",name="打开此笔友信箱").click()
                    await expect(page.get_by_role("heading",name=NAME,exact=True,level=1)).to_be_visible()
                    await assert_mail(page)
                    await page.get_by_role("button",name="写信",exact=True).click()
                    await expect(page.get_by_role("button",name="寄出信件",exact=True)).to_be_disabled()
                    await page.get_by_role("textbox",name="正文").fill(LETTER)
                    await page.get_by_role("button",name="稍后再写").click()
                    await open_setting(page,"模型配置");await assert_console(page)
                    models=page.get_by_role("region",name="模型配置",exact=True)
                    await models.get_by_label("配置名称").fill("本机合成测试")
                    await models.get_by_label("接口地址").fill(f"http://127.0.0.1:{model.server_port}/v1")
                    await models.get_by_label("模型名称").fill("fixture")
                    await models.get_by_label("新密钥").fill("test-only-not-real")
                    await models.get_by_role("button",name="保存连接").click()
                    await expect(models.get_by_role("status")).to_contain_text("已保存")
                    provider=next(x["ref"] for x in (await c.get("/api/settings")).json()["providers"] if x["name"]=="本机合成测试")
                    await models.get_by_role("button",name="分场景路由").click()
                    await models.get_by_label("使用配置").select_option(provider)
                    await models.get_by_role("button",name="保存投递目标").click()
                    await expect(models.get_by_role("status")).to_contain_text("已更新")
                    assert calls==[]
                    other_pal=(await post("people",world=w,name="渡鸦邮差 · 诺拉",persona="Synthetic fixture"))["id"]
                    await return_mail(page);await assert_mail(page)
                    await page.reload();await expect(page.get_by_role("button",name="继续写信",exact=True)).to_be_visible()
                    await page.get_by_role("button",name="继续写信",exact=True).click()
                    await expect(page.get_by_role("textbox",name="正文")).to_have_value(LETTER)
                    await expect(page.get_by_role("button",name="寄出信件")).to_be_enabled()
                    await shot(page,"05-compose-light")
                    await page.get_by_role("button",name="寄出信件",exact=True).click()
                    row=page.locator("nav button").filter(has_text=REPLY[:16])
                    await expect(row).to_be_visible(timeout=15000);await row.click()
                    await expect(page.locator(".letter-body")).to_have_text(REPLY)
                    await post("letters",person=p,body="另一封合成长信",request=str(uuid4()))
                    longrow=page.locator("nav button").filter(has_text="灯塔仍亮着。")
                    await expect(longrow).to_be_visible(timeout=15000)
                    await expect(longrow.get_by_text("未读",exact=True)).to_be_visible()
                    await shot(page,"04-mailbox-light")
                    await page.get_by_role("button",name="切换深色主题").click()
                    await check_contrast(page);await shot(page,"04-mailbox-dark")
                    await page.reload();await expect(page.locator("html")).to_have_attribute("data-theme","dark")
                    await expect(page.locator(".letter-body")).to_have_text(REPLY)
                    mail_url=page.url
                    for theme in ("dark","light"):
                        if await page.locator("html").get_attribute("data-theme")!=theme:
                            await page.get_by_role("button",name="切换浅色主题" if theme=="light" else "切换深色主题").click()
                        await open_setting(page,"模型配置")
                        await assert_console(page)
                        await expect(page.get_by_role("heading",name="模型配置",level=1)).to_be_visible()
                        await page.locator(".source-row").filter(has_text="本机合成测试").click()
                        await layout_check(page,"desktop connections "+theme);await shot(page,"06-models-"+theme)
                        await page.get_by_role("button",name="分场景路由").click()
                        await expect(page.get_by_role("region",name="分场景路由管理")).to_be_visible()
                        await layout_check(page,"desktop routing "+theme);await shot(page,"15-routing-"+theme)
                        assert "/models/routing" in page.url
                        await page.go_back();await expect(page.get_by_role("region",name="连接管理")).to_be_visible()
                        await page.go_forward();await expect(page.get_by_role("region",name="分场景路由管理")).to_be_visible()
                        await page.reload();await expect(page.get_by_role("region",name="分场景路由管理")).to_be_visible()
                        await return_mail(page);await assert_mail(page);await expect(page.locator(".letter-body")).to_have_text(REPLY)
                        assert "letter=" in page.url
                        await open_setting(page,"概览")
                        await expect(page.get_by_role("heading",name="概览")).to_be_visible()
                        await shot(page,"19-console-overview-"+theme)
                        await open_setting(page,"世界与笔友")
                        await expect(page.get_by_role("region",name="世界与笔友")).to_be_visible()
                        await shot(page,"20-console-people-"+theme)
                        # Change administrative role while reading remains fixed.
                        await manager.get_by_role("button",name="渡鸦邮差 · 诺拉",exact=True).click()
                        await expect(manager.get_by_role("heading",name="渡鸦邮差 · 诺拉",exact=True)).to_be_visible()
                        q=route_query(page);assert q["person"]==[str(p)] and q["scopePerson"]==[str(other_pal)]
                        await page.reload()
                        await expect(manager.get_by_role("heading",name="渡鸦邮差 · 诺拉",exact=True)).to_be_visible()
                        q=route_query(page);assert q["person"]==[str(p)] and q["scopePerson"]==[str(other_pal)]
                        await return_mail(page);await expect(page.locator(".letter-body")).to_have_text(REPLY)
                        # Back/forward across the two shells, not just admin tabs.
                        await page.go_back();await assert_console(page)
                        await expect(manager.get_by_role("heading",name="渡鸦邮差 · 诺拉",exact=True)).to_be_visible()
                        await page.go_forward();await assert_mail(page)
                        await expect(page.locator(".letter-body")).to_have_text(REPLY)
                        await open_setting(page,"自主笔友")
                        await page.get_by_label("工作区笔友").select_option(str(p))
                        await expect(page.get_by_role("region",name="自主笔友设置").get_by_text("当前：关闭自主活动",exact=False)).to_be_visible()
                        await layout_check(page,"desktop autonomy "+theme);await shot(page,"07-autonomy-"+theme)
                        await page.get_by_role("button",name="角色调试 · 记忆、日记、计划与事件").click()
                        await expect(page.get_by_text("当前没有计划。")).to_be_visible()
                        await shot(page,"16-diagnostics-"+theme)
                        await open_setting(page,"创作资源")
                        await expect(page.get_by_role("region",name="创作资源",exact=True)).to_be_visible()
                        await layout_check(page,"desktop import "+theme);await shot(page,"08-import-"+theme)
                        await page.get_by_label("或粘贴 JSON").fill(json.dumps({"spec":"chara_card_v2","data":{"name":"合成角色","description":"用于预览的虚构人物"}}))
                        await page.get_by_role("button",name="预览转换").click()
                        await expect(page.get_by_text("新笔友：合成角色",exact=False)).to_be_visible()
                        await shot(page,"17-preview-"+theme)
                        # Change scope: preview and source must not carry to another person.
                        await page.get_by_label("工作区笔友").select_option(str(other_pal))
                        await expect(page.get_by_label("或粘贴 JSON")).to_have_value("")
                        await expect(page.get_by_role("button",name="确认导入")).to_have_count(0)
                        await page.go_back();await expect(page.get_by_label("工作区笔友")).to_have_value(str(p))
                        if theme=="dark":
                            gate=asyncio.Event();captured=asyncio.Event()
                            async def hold_preview(route):
                                response=await route.fetch();assert response.ok
                                captured.set();await gate.wait();await route.fulfill(response=response)
                            await page.route("**/api/creative/preview",hold_preview)
                            await page.get_by_label("或粘贴 JSON").fill(json.dumps({"spec":"chara_card_v2","data":{"name":"不应跨作用域的预览","description":"合成测试"}}))
                            await page.get_by_role("button",name="预览转换").click()
                            await asyncio.wait_for(captured.wait(),5)
                            await page.get_by_label("工作区笔友").select_option(str(other_pal))
                            gate.set();await page.wait_for_timeout(200)
                            await expect(page.get_by_text("不应跨作用域的预览",exact=False)).to_have_count(0)
                            await expect(page.get_by_role("button",name="确认导入")).to_have_count(0)
                            await expect(page.get_by_label("或粘贴 JSON")).to_have_value("")
                            await page.unroute("**/api/creative/preview",hold_preview)
                            await page.go_back();await expect(page.get_by_label("工作区笔友")).to_have_value(str(p))

                        await open_setting(page,"服务设置")
                        await expect(page.get_by_role("heading",name="服务设置与备份")).to_be_visible()
                        await layout_check(page,"desktop service "+theme);await shot(page,"12-runtime-"+theme)
                        await page.get_by_role("button",name="本地备份").click();await layout_check(page,"desktop backups "+theme);await shot(page,"18-backups-"+theme)
                        await open_setting(page,"学习设置")
                        await expect(page.get_by_role("region",name="学习设置")).to_be_visible()
                        await layout_check(page,"desktop study "+theme);await shot(page,"13-study-"+theme)
                        await expect(page.locator("dialog[open]")).to_have_count(0)
                        await return_mail(page);await assert_mail(page);await expect(page.locator(".letter-body")).to_have_text(REPLY)
                    assert LETTER not in page.url and REPLY not in page.url and "test-only-not-real" not in page.url
                    # Explicit deep link in a fresh tab restores selected letter.
                    deep=await desktop.new_page();await deep.goto(mail_url);await expect(deep.locator(".letter-body")).to_have_text(REPLY);await deep.close()
                    # Unknown mailbox id must never adopt equal row ids, even in same origin.
                    deep=await desktop.new_page()
                    await deep.goto(mail_url.replace(cat["mailbox"],"not-this-mailbox"))
                    await expect(deep.get_by_text("此链接属于另一个信箱",exact=False)).to_be_visible()
                    await expect(deep.locator(".letter-body")).to_have_count(0);await deep.close()
                    other_world=(await post("worlds",name="另一个合成世界",lore="Fixture",language="X",render="English"))["id"]
                    deep=await desktop.new_page()
                    mismatched=origin+"/#/autonomy?"+urlencode({"box":cat["mailbox"],"world":other_world,"person":p})
                    observed=[]
                    deep.on("request",lambda r:observed.append(r.url) if "/api/agency/" in r.url else None)
                    await deep.goto(mismatched)
                    await expect(deep.get_by_text("此链接的世界或笔友不存在",exact=False)).to_be_visible()
                    await expect(deep.get_by_label("工作区笔友")).to_have_value("0")
                    await expect(deep.get_by_role("region",name="自主笔友设置")).to_have_count(0)
                    assert "/console/autonomy" in deep.url and not observed,observed
                    await deep.close()
                    # Legacy model and service paths migrate without losing reader.
                    for legacy,canonical in (("models/routing","models/routing"),("runtime/backups","runtime/backups"),("creative","creative"),("study","study")):
                        deep=await desktop.new_page()
                        query=urlsplit(mail_url).fragment.partition("?")[2]
                        await deep.goto(origin+"/#/"+legacy+"?"+query)
                        await expect(deep.locator(".console-surface")).to_be_visible()
                        await expect(deep).to_have_url(re.compile("/#/console/"+canonical+r"\?"))
                        await deep.reload();await return_mail(deep)
                        await expect(deep.locator(".letter-body")).to_have_text(REPLY)
                        await deep.close()
                    # Valid reader and invalid console scope are separate.
                    deep=await desktop.new_page()
                    query=urlsplit(mail_url).fragment.partition("?")[2]
                    wrong=origin+"/#/console/autonomy?"+query+"&scopeWorld="+str(other_world)+"&scopePerson="+str(p)
                    observed=[]
                    deep.on("request",lambda r:observed.append(r.url) if "/api/agency/" in r.url else None)
                    await deep.goto(wrong)
                    await expect(deep.get_by_text("此链接的世界或笔友不存在",exact=False)).to_be_visible()
                    await expect(deep.get_by_label("工作区笔友")).to_have_value("0")
                    await expect(deep.get_by_role("region",name="自主笔友设置")).to_have_count(0)
                    await return_mail(deep);await expect(deep.locator(".letter-body")).to_have_text(REPLY)
                    assert not observed
                    await deep.close()
                    assert len(calls)==2
                    other=(await post("people",world=w,name=LONG_NAME,persona="Synthetic long-name fixture"))["id"]
                    for width,height in ((390,844),(360,800),(320,640)):
                        mobile=await browser.new_context(viewport={"width":width,"height":height},is_mobile=True,has_touch=True,color_scheme="light")
                        m=await mobile.new_page();await m.goto(origin)
                        await expect(m.locator("nav button").filter(has_text="灯塔仍亮着。")).to_be_visible()
                        await assert_mail(m);await layout_check(m,f"{width} list")
                        if width==390:
                            await shot(m,"09-mobile-list")
                            await m.locator("nav button").filter(has_text=REPLY[:16]).tap()
                            await expect(m.locator(".letter-body")).to_have_text(REPLY)
                            await shot(m,"10-mobile-reading")
                            await m.get_by_role("button",name="切换深色主题").tap()
                            await expect(m.locator("html")).to_have_attribute("data-theme","dark")
                            await m.locator("#letter-reader").focus()
                            await shot(m,"14-mobile-reading-dark")
                            await m.get_by_role("button",name="切换浅色主题").tap()
                            await m.get_by_role("button",name="返回信件列表").tap()
                        await m.locator("nav button").filter(has_text="灯塔仍亮着。").tap()
                        await expect(m.locator(".letter-body")).to_have_text(LONG_REPLY)
                        await layout_check(m,f"{width} reader")
                        await m.go_back();await expect(m.locator("nav button").filter(has_text="灯塔仍亮着。")).to_be_visible()
                        await m.go_forward();await expect(m.locator(".letter-body")).to_have_text(LONG_REPLY)
                        await m.get_by_role("button",name="返回信件列表").tap()
                        await expect(m.locator("nav button").filter(has_text="灯塔仍亮着。")).to_be_visible()
                        await m.get_by_role("button",name="通讯录",exact=False).tap()
                        await m.get_by_role("button",name=LONG_NAME,exact=True).tap()
                        await expect(m.get_by_role("heading",name=LONG_NAME,exact=True,level=1)).to_be_visible()
                        await layout_check(m,f"{width} long pal")
                        await m.get_by_role("button",name="写信",exact=True).tap()
                        await m.get_by_role("textbox",name="正文").fill("未寄出的移动草稿")
                        await m.set_viewport_size({"width":width,"height":420})
                        await layout_check(m,f"{width} keyboard-height simulation")
                        await m.get_by_role("button",name="稍后再写").tap()
                        await m.set_viewport_size({"width":width,"height":height})
                        await m.get_by_role("button",name="继续写信",exact=True).tap()
                        await expect(m.get_by_role("textbox",name="正文")).to_have_value("未寄出的移动草稿")
                        await m.get_by_role("button",name="稍后再写").tap()
                        for theme in ("light","dark"):
                            await assert_mail(m)
                            if await m.locator("html").get_attribute("data-theme")!=theme:
                                await m.get_by_role("button",name="切换浅色主题" if theme=="light" else "切换深色主题").tap()
                            for label,extra in (("概览",None),("世界与笔友",None),("模型配置","分场景路由"),("服务设置","本地备份"),("学习设置",None),("创作资源",None),("自主笔友","角色调试 · 记忆、日记、计划与事件")):
                                await m.get_by_role("link",name="控制台",exact=True).tap()
                                await assert_console(m)
                                await m.get_by_role("button",name="打开导航").tap()
                                await expect(m.get_by_role("navigation",name="应用导航")).to_be_visible()
                                if width==390 and theme=="dark" and label=="模型配置":
                                    await expect(m.get_by_role("navigation",name="应用导航").get_by_role("link",name="概览")).to_be_focused()
                                    await shot(m,"11-mobile-navigation-dark")
                                    await m.keyboard.press("Escape")
                                    await expect(m.get_by_role("button",name="打开导航")).to_be_focused()
                                    await m.get_by_role("button",name="打开导航").tap()
                                await m.get_by_role("navigation",name="应用导航").get_by_role("link",name=label,exact=True).tap()
                                await expect(m.get_by_role("heading",name=label if label!="服务设置" else "服务设置与备份",level=1)).to_be_visible()
                                await layout_check(m,f"{width} {theme} {label}")
                                if width==390:await shot(m,"mobile-"+theme+"-"+label)
                                if extra:
                                    await m.get_by_role("button",name=extra,exact=True).tap()
                                    await layout_check(m,f"{width} {theme} {extra}")
                                    if width==390:await shot(m,"mobile-"+theme+"-"+extra.split(" · ")[0])
                                await return_mail(m);await assert_mail(m)
                                await expect(m.get_by_role("heading",name=LONG_NAME,exact=True,level=1)).to_be_visible()
                                await expect(m.locator("dialog[open]")).to_have_count(0)
                        await m.get_by_role("button",name="继续写信",exact=True).tap()
                        await expect(m.get_by_role("textbox",name="正文")).to_have_value("未寄出的移动草稿")
                        await m.get_by_role("button",name="稍后再写").tap()
                        await mobile.close()
                        print("PASS viewport",width,height,"list/detail/back, long name/long text, touch, short modal, drafts and settings",flush=True)
                    assert len(calls)==2
                    assert not (await c.get(f"/api/letters/{other}/page")).json()["rows"]
                    print("PASS desktop separate mail and console, empty->console creation->explicit mailbox, draft before setup->configure->return and send, admin scope independent, browser Back/Forward, legacy/deep links, stale mailbox, cross-world mismatch, late preview scope isolation, theme/focus/local unread/scoped draft; synthetic model calls=2",flush=True)
                    await browser.close()
        finally:
            if proc.poll() is None:proc.terminate();await asyncio.to_thread(proc.wait,10)
            model.shutdown()
if __name__=="__main__":asyncio.run(main())
