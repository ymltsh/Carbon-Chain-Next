"""P1 real UI acceptance on an isolated synthetic interrupted database."""
from browser_navigation import open_setting,return_mail
import asyncio
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import httpx
from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.post import database, letters, worlds, people
from app.agency import actors, events, plans


def seed(folder):
    with patch.dict(os.environ,{},clear=True):
        engine=database(Path(folder)/"post.db")
        try:
            with engine.begin() as db:
                world=db.execute(worlds.insert().values(name="Fixture world",lore="Synthetic",
                    language="Common",render="English")).lastrowid
                person=db.execute(people.insert().values(world=world,name="Fixture pal",
                    persona="Synthetic")).lastrowid
                letter=db.execute(letters.insert().values(person=person,body="Interrupted fixture original",
                    sent=1,due=2,status="deferred")).lastrowid
                db.execute(actors.insert().values(person=person,mode="paused",version="fixture",
                    daily_limit=4,heartbeat_hours=24,next_heartbeat=86400,day=-1,spent=2))
                wait=db.execute(events.insert().values(person=person,kind="letter",token="fixture-wait",
                    letter=letter,state="wait",started=2)).lastrowid
                plan=db.execute(plans.insert().values(person=person,event=wait,letter=letter,
                    due=302,note="Fixture plan",state="consumed")).lastrowid
                db.execute(events.insert().values(person=person,kind="plan",token="fixture-plan",
                    letter=letter,plan=plan,state="running",started=303))
                return person
        finally:
            engine.dispose()


async def main():
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        person=seed(tmp)
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
        origin=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST="127.0.0.1",NEXT_PORT=str(port))
        proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            async with httpx.AsyncClient(base_url=origin,trust_env=False,timeout=2) as client:
                for _ in range(100):
                    try:
                        cat=(await client.get("/api/catalog")).json();break
                    except httpx.RequestError:
                        if proc.poll() is not None:raise RuntimeError("app exited")
                        await asyncio.sleep(.1)
                else:raise TimeoutError("app startup")
                client.headers["X-Mailbox-ID"]=cat["mailbox"]
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
                    page=await browser.new_page()
                    for _ in range(2):
                        await page.goto(origin)
                        await page.locator("nav button").filter(has_text="Interrupted fixture original").click()
                        await expect(page.get_by_text("生成期间投递中断",exact=False)).to_be_visible()
                        await expect(page.get_by_role("button",name="重新投递",exact=True)).to_be_disabled()
                        rows=(await client.get(f"/api/letters/{person}/page")).json()["rows"]
                        assert len(rows)==1 and rows[0]["status"]=="failed" and rows[0]["failure"]=="interrupted"
                        state=(await client.get(f"/api/agency/{person}")).json()
                        assert not state["plans"] and state["events"][0]["state"]=="interrupted"
                        await open_setting(page,"自主笔友")
                        await page.get_by_role("button",name="角色调试",exact=True).click()
                        await expect(page.get_by_text("当前没有计划。")).to_be_visible()
                        await page.get_by_role("button",name="执行记录",exact=True).click()
                        await expect(page.get_by_text("interrupted",exact=True)).to_be_visible()
                        await return_mail(page)
                    print("PASS Chromium",browser.version,"interrupted plan visible as recoverable failure; no model configured or called.")
                    await browser.close()
        finally:
            if proc.poll() is None:proc.terminate();await asyncio.to_thread(proc.wait,10)

if __name__=="__main__":asyncio.run(main())
