"""Real settings UI against a disposable loopback-only compatible endpoint."""
from browser_navigation import open_setting, return_mail
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.async_api import expect


async def check_config(page, origin, client, headers):
    requests=[]
    class Probe(BaseHTTPRequestHandler):
        def do_POST(self):
            payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            requests.append((self.path,payload))
            reply="OK" if len(payload["messages"])==1 else "Synthetic reply to fixture."
            body=json.dumps({"id":"fixture","object":"chat.completion","created":0,"model":"synthetic",
                             "choices":[{"index":0,"message":{"role":"assistant","content":reply},"finish_reason":"stop"}]}).encode()
            self.send_response(200);self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Probe)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    endpoint=f'http://127.0.0.1:{server.server_port}/v1'
    try:
        await page.goto(origin)
        await open_setting(page,"模型配置")
        modal=page.get_by_role('region',name='模型配置')
        await modal.get_by_label('配置名称').fill('Local fixture')
        await modal.get_by_label('接口地址').fill(endpoint)
        await modal.get_by_label('模型名称').fill('synthetic')
        await modal.get_by_label('新密钥').fill('test-only-not-real')
        await modal.get_by_role('button',name='保存连接',exact=True).click()
        await expect(modal.get_by_role('status')).to_contain_text('已保存')
        await expect(modal.get_by_label('新密钥')).to_have_value('')
        settings=(await client.get('/api/settings',headers=headers)).json()
        profile=next(p for p in settings['providers'] if p['name']=='Local fixture')
        assert profile['has_key'] and 'test-only-not-real' not in str(settings)
        await modal.get_by_role('button',name='分场景路由').click()
        await modal.get_by_label('使用配置').select_option(profile['ref'])
        await modal.get_by_role('button',name='保存投递目标').click()
        await expect(modal.get_by_role('status')).to_contain_text('已更新')
        await modal.get_by_label('记忆模型').select_option(profile['ref'])
        page.once('dialog',lambda d:d.accept())
        await modal.get_by_role('button',name='保存记忆模型').click()
        await expect(modal.get_by_role('status')).to_contain_text('已保存记忆模型')
        cfg=(await client.get('/api/settings',headers=headers)).json()
        assert cfg['memory']['default']['ref']==profile['ref']
        await modal.get_by_label('记忆模型').select_option('off')
        await modal.get_by_role('button',name='保存记忆模型').click()
        await expect(modal.get_by_text('当前生效 · 默认处理（无额外请求）')).to_be_visible()
        assert requests==[]
        await modal.get_by_role('button',name='模型连接').click()
        page.once('dialog',lambda d:d.accept())
        await modal.get_by_role('button',name='测试已保存连接').click()
        await expect(modal.get_by_role('status')).to_contain_text('连接通过')
        assert len(requests)==1 and requests[0][0]=='/v1/chat/completions'
        assert requests[0][1]['messages']==[{'role':'user','content':'Connection test. Reply OK.'}]
        await return_mail(page)
        await page.get_by_role('button',name=re.compile('^(继续)?写信$')).click()
        await expect(page.get_by_role('button',name='寄出信件')).to_be_enabled()
        await page.get_by_role('textbox',name='正文').fill('Synthetic first letter.')
        await page.get_by_role('button',name='寄出信件').click()
        row=page.locator('nav button').filter(has_text='Synthetic reply to fixture.')
        await expect(row).to_be_visible(timeout=15000)
        await row.click()
        await expect(page.locator('article p').first).to_have_text('Synthetic reply to fixture.')
        assert len(requests)==2 and requests[1][1]['messages'][-1]=={'role':'user','content':'Synthetic first letter.'}
        assert (await client.get('/api/letters/2/page',headers=headers)).json()["rows"]==[]
        await open_setting(page,"模型配置")
        await modal.locator('.source-row').filter(has_text='Local fixture').click()
        await modal.get_by_label('接口地址').fill(endpoint+'/other')
        await expect(modal.get_by_text(re.compile('旧密钥不会转移'))).to_be_visible()
        await modal.get_by_role('button',name='保存连接',exact=True).click()
        await expect(modal.get_by_role('status')).to_contain_text('已保存')
        assert not next(p for p in (await client.get('/api/settings',headers=headers)).json()['providers'] if p['ref']==profile['ref'])['has_key']
        await return_mail(page)
        await page.get_by_role('button',name=re.compile('^(继续)?写信$')).click()
        await expect(page.get_by_role('button',name='寄出信件')).to_be_disabled()
        assert requests[0][1]['model']=='synthetic' and len(requests)==2
        print('PASS real app round trip through local synthetic endpoint; settings UI: provider, default, explicit synthetic probe, endpoint change drops key')
        await page.get_by_role('button', name='稍后再写').click()
        await open_setting(page,"世界与笔友")
        modal=page.get_by_role('region',name='世界与笔友',exact=True)
        await modal.get_by_role('button', name='编辑世界').click()
        await modal.get_by_label('名称',exact=True).fill('Edited world')
        await modal.get_by_label('我在此世界的公开身份（可选）').fill('Synthetic visitor')
        await modal.get_by_role('button',name='保存',exact=True).click()
        await expect(modal.get_by_label('工作区世界')).to_contain_text('Edited world')
        await modal.get_by_role('button', name='编辑笔友').click()
        await modal.get_by_label('名称',exact=True).fill('Edited pal')
        await modal.get_by_label('人物设定').fill('Updated fixture persona')
        await modal.get_by_role('button',name='保存',exact=True).click()
        await expect(modal.get_by_role('heading',name='Edited pal',exact=True)).to_be_visible()
        await page.reload()
        await expect(modal.get_by_role('heading',name='Edited pal',exact=True)).to_be_visible()
        await modal.get_by_role('button', name='编辑世界').click()
        await expect(modal.get_by_label('我在此世界的公开身份（可选）')).to_have_value('Synthetic visitor')
        await modal.get_by_role('button',name='取消').click()
        # Administration scope is not communication scope; returning to mail must
        # keep the original recipient and original sent body despite selecting Two.
        await modal.get_by_role('button',name='Two',exact=True).click()
        await expect(modal.get_by_role('heading',name='Two',exact=True)).to_be_visible()
        await return_mail(page)
        await expect(page.get_by_role('heading',name='Edited pal',level=1)).to_be_visible()
        await page.locator('nav button').filter(has_text='Synthetic first letter.').click()
        await expect(page.locator('article p').first).to_have_text('Synthetic first letter.')
        print('PASS console edit world, public identity and pen pal; original survives edit and reload; unrelated admin selection preserves correspondence')
        await open_setting(page,"服务设置")
        modal=page.get_by_role("region",name="服务设置与备份")
        await expect(modal.get_by_label('使用 HTTPS（推荐）')).to_be_checked()
        await modal.get_by_label('使用 HTTPS（推荐）').uncheck()
        await modal.get_by_label('单程秒数').fill('7')
        await modal.get_by_role('button',name='保存启动设置').click()
        await expect(modal.get_by_role('status')).to_contain_text('下次手动重启')
        await modal.get_by_role('button',name='本地备份').click()
        page.once('dialog',lambda d:d.accept())
        await modal.get_by_role('button',name='创建本地快照').click()
        await expect(modal.get_by_role('status')).to_contain_text('NEXT_DATA/backups/')
        page.once('dialog',lambda d:d.accept())
        await modal.get_by_role('button',name='恢复到新目录').click()
        await expect(modal.get_by_role('status')).to_contain_text('NEXT_DATA/recovered/')
        print('PASS startup settings, private local snapshot and non-overwriting restore through browser')
    finally:
        server.shutdown();server.server_close();thread.join()
