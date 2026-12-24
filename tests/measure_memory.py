"""Reproducible offline memory benchmark; each size in a fresh process.

All mailboxes are temporary. No model requests: sends are queued for the next day.
Times include Python/SQLAlchemy; concurrent mail measures ASGI HTTP handler latency.
"""
import concurrent.futures
import json
import math
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from app.agency import events
from app.main import make_app
from app.memory import index_note, keywords, notes, recall
from app.post import database, people, worlds

ROUNDS=30
ORIGIN="http://127.0.0.1:8765"


def sample(fn):
    t=time.perf_counter()
    value=fn()
    return (time.perf_counter()-t)*1000,value


def stats(times):
    return {"p50_ms":round(statistics.median(times),3),
            "p95_ms":round(sorted(times)[math.ceil(.95*len(times))-1],3),
            "n":len(times)}


def timed(fn, warmup=3):
    for _ in range(warmup):fn()
    return stats([sample(fn)[0] for _ in range(ROUNDS)])


def run(n):
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
         "NEXT_DATA":tmp,"NEXT_HOST":"127.0.0.1","NEXT_PORT":"8765","NEXT_DELAY":"86400",
         "NEXT_MODEL":"offline-fixture","NEXT_API_KEY":"offline-fixture",
         "NEXT_BASE_URL":"http://127.0.0.1:1/v1"},clear=True):
        path=Path(tmp)/"post.db"
        engine=database(path)
        with engine.begin() as db:
            db.execute(worlds.insert().values(name="Fixture",lore="Synthetic",language="Common",render="English"))
            db.execute(people.insert().values(world=1,name="Fixture",persona="Synthetic"))
            db.execute(events.insert().values(person=1,kind="heartbeat",token="fixture",state="silence",started=1))
            # Older rare occurrence; latest three are ordinary, never a rare match.
            db.execute(notes.insert(),[dict(person=1,event=1,kind="experienced",created=i,sources="[]",
                text=f"Rain weather garden fixture {i}" + (" violetviolin" if i==0 else "")) for i in range(n)])
        engine.dispose()
        before=path.stat().st_size
        first,engine=sample(lambda:database(path))
        with engine.connect() as db:
            count=db.scalar(select(func.count()).select_from(keywords))
            assert n>0 and count>=n
            assert 1 in [r.id for r in recall(db,1,"violetviolin")]
        after=path.stat().st_size
        engine.dispose()
        def reopen():
            e=database(path)
            e.dispose()
        restarts=timed(reopen)
        engine=database(path)
        with engine.connect() as db: assert db.scalar(select(func.count()).select_from(keywords))==count
        written=0
        def write():
            nonlocal written
            written+=1
            text="sunshine individual new record "+str(written)
            with engine.begin() as db:
                ident=db.execute(notes.insert().values(person=1,event=1,kind="heard",created=n,sources="[]",
                    text=text)).lastrowid
                index_note(db,1,ident,"heard",text)
        writes=timed(write)
        def query(q):
            with engine.connect() as db:return [r.id for r in recall(db,1,q)]
        queries={"common":"weather","rare":"violetviolin","no_match":"nonexistentsyntheticterm","empty":""}
        assert 1 in query(queries["rare"])
        assert query(queries["no_match"])==query("")
        results={k:timed(lambda q=q:query(q)) for k,q in queries.items()}
        engine.dispose()
        with TestClient(make_app(),base_url=ORIGIN,headers={"Origin":ORIGIN}) as c:
            mailbox=c.get("/api/catalog").json()["mailbox"]
            c.headers["X-Mailbox-ID"]=mailbox
            # These are real handlers; worker cannot send because every letter has a 24h route delay.
            url="/api/letters/1/page"
            def send():
                r=c.post("/api/letters",json={"person":1,"body":"Synthetic benchmark","request":str(uuid4())})
                assert r.status_code==200,r.status_code
            def read():
                assert c.get(url).status_code==200
            def recall_common():
                with c.app.state.engine.connect() as db:
                    return recall(db,1,"weather")
            alone={"send":timed(send),"read":timed(read)}
            barrier=threading.Barrier(3)
            def loop(fn):
                durations=[]
                for _ in range(ROUNDS):
                    barrier.wait(timeout=30)
                    durations.append(sample(fn)[0])
                return stats(durations)
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                tasks={k:pool.submit(loop,fn) for k,fn in (("send",send),("read",read),("recall",recall_common))}
                together={k:v.result() for k,v in tasks.items()}
        print(json.dumps({"rows":n,"first_index_ms":round(first,3),"restart":restarts,"single_write":writes,
            "queries":results,"db_before_index_bytes":before,"db_after_index_bytes":after,
            "db_final_bytes":path.stat().st_size,"terms":count,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "http_alone":alone,"http_parallel":together},ensure_ascii=False),flush=True)


if __name__=="__main__":
    if len(sys.argv)>1:run(int(sys.argv[1]))
    else:
        for count in (100,1000,10000):
            subprocess.run([sys.executable,__file__,str(count)],check=True)
