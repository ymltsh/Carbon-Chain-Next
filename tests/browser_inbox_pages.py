"""Actual browser/API regression for paged, conditional mailbox reads."""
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
from browser_navigation import open_setting,return_mail
from sqlalchemy import create_engine
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.post import letters, failures

async def main():
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close();origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST="127.0.0.1",NEXT_PORT=str(port))
        proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2) as c:
                for _ in range(150):
                    try:cat=(await c.get("/api/catalog")).json();break
                    except httpx.RequestError:
                        if proc.poll() is not None:raise RuntimeError("app exited")
                        await asyncio.sleep(.1)
                else:raise TimeoutError("app")
                c.headers.update({"Origin":origin,"X-Mailbox-ID":cat["mailbox"]})
                async def post(path,body):
                    r=await c.post("/api/"+path,json=body);r.raise_for_status();return r.json()["id"]
                w=await post("worlds",dict(name="W",lore="Synthetic",language="X",render="English"))
                a=await post("people",dict(world=w,name="Pal A",persona="Synthetic"))
                b=await post("people",dict(world=w,name="Pal B",persona="Synthetic"))
                db=create_engine("sqlite:///"+str(Path(tmp)/"post.db"))
                old="Old original "+'x'*200
                with db.begin() as conn:
                    old_id=conn.execute(letters.insert().values(person=a,body=old,status="queued",sent=1,due=1)).lastrowid
                    late=conn.execute(letters.insert().values(person=a,body="Late lower-ID incoming",status="incoming",sent=2,due=2**31)).lastrowid
                    conn.execute(letters.insert(),[dict(person=a,body=f"Newer original {i} "+'Y'*1000,status="answered",sent=3,due=3) for i in range(75)])
                    conn.execute(letters.insert().values(person=b,body="Only B's letter",status="answered",sent=1,due=1))
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
                    page=await browser.new_page();page.set_default_timeout(10000)
                    responses=[];page.on("response",lambda r:responses.append((r.url,r.status)) if "/api/letters/" in r.url else None)
                    await page.goto(origin)
                    body=page.locator("article p").first
                    await expect(body).to_contain_text("Newer original 74")
                    await expect(page.locator("nav button").filter(has_text="Newer original")).to_have_count(50)
                    await page.get_by_role("button",name="下一页").click()
                    await expect(page.locator("nav button").filter(has_text="Old original")).to_be_visible()
                    # Browsing older page must not reset current reading.
                    await expect(body).to_contain_text("Newer original 74")
                    await page.locator("nav button").filter(has_text="Old original").click()
                    await expect(body).to_have_text(old)
                    # Console selection must not replace the reading identifier, offset or draft.
                    before=page.url
                    await open_setting(page,"世界与笔友")
                    await page.get_by_role("region",name="世界与笔友").get_by_role("button",name="Pal B",exact=True).click()
                    await expect(page.get_by_role("region",name="世界与笔友").get_by_role("heading",name="Pal B",exact=True)).to_be_visible()
                    await return_mail(page)
                    await expect(body).to_have_text(old)
                    await expect(page.locator("nav button").filter(has_text="Old original")).to_be_visible()
                    assert page.url==before,(page.url,before)
                    await page.get_by_role("button",name="上一页").click()
                    await expect(body).to_have_text(old)
                    await page.wait_for_timeout(4500)
                    assert any(status==304 and "/page" in url for url,status in responses),responses
                    detail_url=f"/api/letters/{a}/{old_id}"
                    assert sum(url.endswith(detail_url) for url,status in responses)==1,responses
                    # Mutate only metadata of selected old row, while it is outside current page.
                    with db.begin() as conn:
                        conn.execute(letters.update().where(letters.c.id==old_id).values(status="failed"))
                        conn.execute(failures.insert().values(letter=old_id,category="interrupted"))
                        conn.execute(letters.update().where(letters.c.id==late).values(due=int(time.time())-1))
                    await expect(page.get_by_role("button",name="重新投递",exact=True)).to_be_visible()
                    await expect(body).to_have_text(old)
                    await page.get_by_role("button",name="下一页").click()
                    await expect(page.locator("nav button").filter(has_text="Late lower-ID incoming")).to_be_visible()
                    await page.locator("nav button").filter(has_text="Late lower-ID incoming").click()
                    await expect(body).to_have_text("Late lower-ID incoming")
                    await page.reload();await expect(body).to_have_text("Late lower-ID incoming")
                    await page.get_by_role("button",name="写信",exact=True).click()
                    await page.get_by_role("textbox",name="正文").fill("A unsent draft")
                    await page.get_by_role("button",name="稍后再写").click()
                    await page.get_by_role("button",name="Pal B").click()
                    await expect(body).to_have_text("Only B's letter")
                    # Delay A fetch and switch to B before A's old response.
                    gate=asyncio.Event();captured=asyncio.Event()
                    async def slow(route):
                        captured.set();await gate.wait();await route.continue_()
                    await page.route(f"**/api/letters/{a}/page?*",slow)
                    await page.get_by_role("button",name="Pal A").click()
                    await asyncio.wait_for(captured.wait(),5)
                    await page.get_by_role("button",name="Pal B").click()
                    await expect(body).to_have_text("Only B's letter")
                    gate.set();await page.wait_for_timeout(500)
                    await expect(body).to_have_text("Only B's letter")
                    await page.unroute(f"**/api/letters/{a}/page?*",slow)
                    await page.get_by_role("button",name="Pal A").click()
                    await page.get_by_role("button",name="继续写信").click()
                    await expect(page.get_by_role("textbox",name="正文")).to_have_value("A unsent draft")
                    await page.get_by_role("button",name="稍后再写").click()
                    assert not any(url.endswith(f"/api/letters/{a}") for url,status in responses)
                    print("PASS Chromium",browser.version,"bounded pages, idle 304, old selected status update, late low-ID reply, A/B races, draft isolation")
                    await browser.close()
                db.dispose()
        finally:
            if proc.poll() is None:proc.terminate();await asyncio.to_thread(proc.wait,10)

if __name__=="__main__":asyncio.run(main())
