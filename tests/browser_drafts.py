"""Offline acceptance. Build web first; requires Python Playwright and Chromium."""
import asyncio
import os
import re
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


async def main():
    # All test mail and transient browser state live under throwaway directories.
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
        sock.close()
        origin = f'http://127.0.0.1:{port}'
        proc = None
        async with httpx.AsyncClient(base_url=origin, trust_env=False, timeout=2) as client:
            async def start(folder, configured=False, delay=86400):
                nonlocal proc
                if proc:
                    proc.terminate()
                    await asyncio.to_thread(proc.wait, 10)
                env = {k:v for k,v in os.environ.items() if not k.startswith('NEXT_')}
                env.update(NEXT_DATA=str(Path(tmp) / folder), NEXT_HOST='127.0.0.1',
                           NEXT_PORT=str(port), NEXT_DELAY=str(delay))
                if configured:
                    # Exercise the queue, never call a real model. Nothing is due in this run.
                    env.update(NEXT_MODEL='test-only', NEXT_API_KEY='test-only', NEXT_BASE_URL='http://127.0.0.1:1/v1')
                proc = subprocess.Popen([sys.executable,'-m','app.main'],cwd=ROOT,env=env,
                                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                for _ in range(200):
                    if proc.poll() is not None:
                        raise RuntimeError('test server exited')
                    try:
                        response=await client.get('/api/catalog')
                        response.raise_for_status()
                        cat=response.json()
                        break
                    except httpx.RequestError:
                        await asyncio.sleep(.1)
                else:
                    raise TimeoutError('test server')
                headers={'Origin':origin,'X-Mailbox-ID':cat['mailbox']}
                if not cat['worlds']:
                    w=await client.post('/api/worlds',json=dict(name=folder,lore='Fixture',language='X',render='English'),headers=headers)
                    w.raise_for_status()
                    for name in ('One','Two'):
                        r=await client.post('/api/people',json=dict(world=w.json()['id'],name=name,persona='Fixture'),headers=headers)
                        r.raise_for_status()
                return headers

            try:
                a=await start('A')
                async with async_playwright() as pw:
                    browser=await pw.chromium.launch(executable_path=os.getenv('CHROMIUM_BIN'))
                    print('Chromium',browser.version,flush=True)
                    page=await browser.new_page()
                    page.set_default_timeout(10000)
                    errors=[]
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    async def open_letter():
                        await page.get_by_role('button',name=re.compile('^(继续)?写信$')).click()
                    body=page.get_by_role('textbox',name='正文')
                    send=page.get_by_role('button',name='寄出信件')
                    key='draft:v2:'+a['X-Mailbox-ID']+':1'
                    await page.goto(origin)
                    await open_letter()
                    await expect(send).to_be_disabled()
                    await body.fill('Synthetic A')
                    saved=await page.evaluate('k=>localStorage.getItem(k)',key)
                    assert saved
                    b=await start('B')
                    assert a!=b
                    await expect(page.locator('dialog').get_by_text(re.compile('此地址已切换信箱'))).to_be_visible()
                    await expect(body).to_have_value('Synthetic A')
                    await expect(send).to_be_disabled()
                    await page.reload();await expect(page.get_by_text('此链接属于另一个信箱',exact=False)).to_be_visible();await page.get_by_label('选择世界').select_option('1');await open_letter();await expect(body).to_have_value('')
                    await body.fill('Synthetic B')
                    assert await start('A', True)==a
                    await page.reload();await expect(page.get_by_text('此链接属于另一个信箱',exact=False)).to_be_visible();await page.get_by_label('选择世界').select_option('1');await open_letter();await expect(body).to_have_value('Synthetic A')
                    assert await page.evaluate('k=>localStorage.getItem(k)',key)==saved
                    print('PASS A/B/A same origin, UUID survives, old tab can copy; no-model write only')
                    # Hold a confirmed POST response while typing in a new revision.
                    posted=asyncio.Event(); release=asyncio.Event()
                    async def late(route):
                        resp=await route.fetch()
                        assert resp.ok
                        posted.set()
                        await release.wait()
                        await route.fulfill(response=resp)
                    await page.route('**/api/letters',late)
                    await send.click()
                    await asyncio.wait_for(posted.wait(),5)
                    await body.fill('Synthetic newer')
                    release.set()
                    await expect(send).to_be_enabled()
                    await expect(body).to_have_value('Synthetic newer')
                    await page.unroute('**/api/letters',late)
                    await page.get_by_text('稍后再写').click()
                    await page.get_by_role('button',name='Two').click();await open_letter()
                    await expect(body).to_have_value('')
                    await body.fill('Synthetic second pal')
                    await page.get_by_text('稍后再写').click()
                    await page.get_by_role('button',name='One').click();await open_letter()
                    await expect(body).to_have_value('Synthetic newer')
                    print('PASS late confirmation preserves new revision and other pen pal')
                    # Lost response after server accepted: retry must reuse original UUID.
                    ids=[]
                    async def lost(route):
                        ids.append(route.request.post_data_json['request'])
                        resp=await route.fetch()
                        assert resp.ok
                        await route.abort()
                    await page.route('**/api/letters',lost)
                    await send.click()
                    await expect(send).to_be_enabled()
                    await page.unroute('**/api/letters',lost)
                    await page.reload();await open_letter()
                    await expect(body).to_have_value('Synthetic newer')
                    async with page.expect_request(lambda r:r.method=='POST' and r.url.endswith('/api/letters')) as req:
                        await send.click()
                    assert (await req.value).post_data_json['request']==ids[0]
                    await expect(page.locator('dialog[open]')).to_have_count(0)
                    rows=(await client.get('/api/letters/1/page',headers=a)).json()["rows"]
                    assert [r['preview'] for r in rows]==['Synthetic newer','Synthetic A']
                    assert (await client.get('/api/letters/2/page',headers=a)).json()["rows"]==[]
                    assert await page.evaluate('k=>localStorage.getItem(k)',key) is None
                    await page.get_by_role('button',name='Two').click();await open_letter()
                    await expect(body).to_have_value('Synthetic second pal')
                    print('PASS dropped response / reload / idempotent retry; clear only confirmed draft')
                    # Corrupt and legacy data must survive; quota/denial have explicit status.
                    await page.evaluate("k=>{localStorage.setItem(k,'{broken');localStorage.setItem('draft:1','legacy fixture')}",key)
                    await page.reload();await page.get_by_role('button',name='One').click();await open_letter()
                    await expect(body).to_have_value('')
                    await body.fill('Still copyable')
                    await expect(page.get_by_text(re.compile('已存草稿无法读取'))).to_be_visible()
                    assert await page.evaluate('k=>localStorage.getItem(k)',key)=='{broken'
                    assert await page.evaluate("localStorage.getItem('draft:1')")=='legacy fixture'
                    await page.get_by_text('稍后再写').click()
                    await page.get_by_role('button',name='Two').click();await open_letter()
                    await page.evaluate("()=>{Storage.prototype.setItem=()=>{throw new DOMException('fixture','QuotaExceededError')}}")
                    await body.fill('Unsaved quota fixture')
                    await expect(page.get_by_text(re.compile('草稿未保存在浏览器'))).to_be_visible()
                    await expect(body).to_have_value('Unsaved quota fixture')
                    await page.add_init_script("Storage.prototype.getItem=()=>{throw new DOMException('fixture','SecurityError')};Storage.prototype.setItem=Storage.prototype.getItem")
                    await page.reload();await open_letter();await body.fill('Unsaved blocked fixture')
                    await expect(page.get_by_text(re.compile('草稿未保存在浏览器'))).to_be_visible()
                    await expect(body).to_have_value('Unsaved blocked fixture')
                    assert errors==[], errors
                    print('PASS corrupt JSON, legacy preservation, quota and disabled storage')
                    from browser_config import check_config
                    cfg_headers=await start('C', delay=0)
                    cfg_page=await browser.new_page()
                    await check_config(cfg_page,origin,client,cfg_headers)
                    await browser.close()
            finally:
                if proc and proc.poll() is None:
                    proc.terminate();await asyncio.to_thread(proc.wait, 10)

if __name__=='__main__':
    asyncio.run(main())
