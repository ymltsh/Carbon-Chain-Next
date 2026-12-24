"""Measure 30 actual HTTP polls at two-second intervals over isolated fixtures."""
import math
import os
import statistics
import tempfile
import time
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import make_app
from app.post import letters

def run(n, rounds=30):
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"NEXT_DATA":tmp,"NEXT_HOST":"127.0.0.1","NEXT_PORT":"8765"},clear=True):
        app=make_app()
        with TestClient(app,base_url="http://127.0.0.1:8765",headers={"Origin":"http://127.0.0.1:8765"}) as c:
            c.headers["X-Mailbox-ID"]=c.get("/api/catalog").json()["mailbox"]
            world=c.post("/api/worlds",json=dict(name="W",lore="Synthetic",language="X",render="English")).json()["id"]
            person=c.post("/api/people",json=dict(world=world,name="P",persona="Synthetic")).json()["id"]
            with app.state.engine.begin() as db:
                if n: db.execute(letters.insert(),[dict(person=person,body="Synthetic fixture "+str(i)+" "+"x"*11000,sent=1,due=1,status="answered") for i in range(n)])
            url=f"/api/letters/{person}/page"
            initial=c.get(url)
            assert initial.status_code==200
            # Conditioned warmup before recording idle intervals.
            etag=initial.headers.get("ETag")
            for _ in range(3):
                r=c.get(url,headers={"If-None-Match":etag});assert r.status_code==304 and not r.content
            lengths=[];times=[]; codes=[];start=time.monotonic()
            for i in range(rounds):
                time.sleep(max(0,start+(i+1)*2-time.monotonic()))
                t=time.perf_counter()
                r=c.get(url,headers={"If-None-Match":etag} if etag else {})
                elapsed=(time.perf_counter()-t)*1000
                assert r.status_code==304 and not r.content,r.status_code
                etag=r.headers.get("ETag",etag)
                lengths.append(len(r.content));times.append(elapsed);codes.append(r.status_code)
            if rounds:
                p95=sorted(times)[math.ceil(.95*len(times))-1]
                print(f"page rows={n} initial={len(initial.content)}B polls={len(lengths)} bytes/min={sum(lengths)} median_ms={statistics.median(times):.2f} p95_ms={p95:.2f} max_ms={max(times):.2f} 304={codes.count(304)}",flush=True)
            with app.state.engine.begin() as db:
                db.execute(letters.insert().values(person=person,body="Synthetic change",sent=2,due=2,status="answered"))
            t=time.perf_counter()
            changed=c.get(url,headers={"If-None-Match":etag})
            elapsed=(time.perf_counter()-t)*1000
            assert changed.status_code==200 and changed.headers["ETag"]!=etag
            assert c.get(url,headers={"If-None-Match":changed.headers["ETag"]}).status_code==304
            print(f"page rows={n} initial={len(initial.content)}B changed={len(changed.content)}B status=200 latency_ms={elapsed:.2f}",flush=True)

if __name__=="__main__":
    import sys
    for n in (0,100,1000):run(n,0 if "--change-only" in sys.argv else 30)
