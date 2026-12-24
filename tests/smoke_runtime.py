"""60-second offline smoke exercising actual HTTP and local fake-provider transport.

Every run uses an independent temporary mailbox; no real external endpoint.
A longer duration is opt-in; this is not a 24-hour soak.
"""
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import uuid4

import httpx

ROOT=Path(__file__).resolve().parents[1]


def main(seconds=60):
    calls=[]
    class Provider(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            calls.append(time.monotonic())
            if len(calls)==3:
                # The server actually drops the connection without an HTTP response.
                self.close_connection=True
                return
            decision={"action":"write","body":"Synthetic answer","plan":{"note":"Synthetic plan","after_seconds":300},
                      "memories":[{"kind":"heard","text":"Synthetic history"}]}
            body=json.dumps({"id":"synthetic","object":"chat.completion","created":0,"model":"fixture",
                             "choices":[{"index":0,"message":{"role":"assistant","content":json.dumps(decision)},"finish_reason":"stop"}]}).encode()
            self.send_response(200);self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*args):pass
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1",0),Provider) as model:
        threading.Thread(target=model.serve_forever,daemon=True).start()
        with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
        origin=f"http://127.0.0.1:{port}";auth=("carbon","synthetic-smoke-only")
        env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")}
        env.update(NEXT_DATA=tmp,NEXT_HOST="127.0.0.1",NEXT_PORT=str(port),NEXT_DELAY="2",
                   NEXT_MODEL="fixture",NEXT_API_KEY="fictional-local-key",NEXT_PASSWORD=auth[1],
                   NEXT_BASE_URL=f"http://127.0.0.1:{model.server_port}/v1")
        proc=None
        with httpx.Client(base_url=origin,trust_env=False,timeout=5,auth=auth,headers={"Origin":origin}) as c:
            def start():
                nonlocal proc
                started=time.monotonic()
                proc=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,
                                      stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                for _ in range(150):
                    try:
                        r=c.get("/api/catalog")
                        if r.status_code==200: return r.json(),round(time.monotonic()-started,3)
                    except httpx.RequestError:pass
                    if proc.poll() is not None:raise RuntimeError("app exited")
                    time.sleep(.05)
                raise TimeoutError("startup")
            def stop():
                nonlocal proc
                proc.terminate();proc.wait(10);proc=None
            def post(path,body):
                r=c.post("/api/"+path,json=body)
                assert r.status_code==200,(path,r.status_code)
                return r.json()
            def rss():
                for line in Path(f"/proc/{proc.pid}/status").read_text().splitlines():
                    if line.startswith("VmRSS:"):return int(line.split()[1])
                return None
            def wait_for_letter(i,expected):
                t=time.monotonic()
                for _ in range(100):
                    rows=c.get("/api/letters/1/page").json()["rows"]
                    if any(r["id"]==i and r["status"]==expected for r in rows):
                        return round(time.monotonic()-t,3)
                    time.sleep(.1)
                raise AssertionError(("queue timeout",i,expected))
            try:
                cat,boot=start();c.headers["X-Mailbox-ID"]=cat["mailbox"]
                assert c.get("/api/catalog",auth=("carbon","wrong")).status_code==401
                assert c.get("/api/catalog",headers={"Host":"localhost"}).status_code==403
                assert c.post("/api/worlds",headers={"Origin":"http://wrong.invalid"},json={}).status_code==403
                world=post("worlds",dict(name="W",lore="Synthetic",language="Common",render="English"))["id"]
                person=post("people",dict(world=world,name="P",persona="Synthetic"))["id"]
                a=c.get(f"/api/agency/{person}").json()
                target=a["target"]
                post(f"agency/{person}/settings",dict(version=a["version"],mode="on",daily_limit=12,heartbeat_hours=24,
                                                      ref=target["ref"],revision=target["revision"]))
                begin=time.monotonic();memory=[rss()];waits=[];reboot=None
                for i in range(6):
                    time.sleep(max(0,begin+i*10-time.monotonic()))
                    letter=post("letters",dict(person=person,body=f"Synthetic mail {i}",request=str(uuid4())))["id"]
                    if i==3:
                        stop()
                        cat2,reboot=start()
                        assert cat2["mailbox"]==cat["mailbox"]
                    waits.append(wait_for_letter(letter,"failed" if i==2 else "answered"))
                    memory.append(rss())
                time.sleep(max(0,begin+seconds-time.monotonic()))
                rows=c.get("/api/letters/1/page").json()["rows"]
                assert len(rows)==11 and len(calls)==6
                stop()
                with sqlite3.connect(Path(tmp)/"post.db") as db:
                    events=db.execute("select state,count(*) from actor_events group by state").fetchall()
                    plans=db.execute("select state,count(*) from actor_plans group by state").fetchall()
                    spent=db.execute("select spent from actor_settings").fetchone()[0]
                    letters=db.execute("select status,count(*) from letters group by status").fetchall()
                    notes=db.execute("select count(*) from actor_notes").fetchone()[0]
                    assert spent==6 and notes==5 and sum(n for _,n in events)==6 and sum(n for _,n in plans)==5
                print(json.dumps(dict(seconds=round(time.monotonic()-begin,3),boot_seconds=boot,
                  restart_seconds=reboot,wait_seconds=waits,rss_kib=memory,provider_calls=len(calls),
                  spent=spent,events=events,plans=plans,letters=letters,notes=notes)),flush=True)
            finally:
                if proc is not None:stop()
                model.shutdown()

if __name__=="__main__":main(max(60,int(sys.argv[1])) if len(sys.argv)>1 else 60)
