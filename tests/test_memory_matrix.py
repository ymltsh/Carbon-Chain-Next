"""M01–M08 cross-layer acceptance. Fresh synthetic mailboxes; no network model."""
import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select, func
from sqlalchemy.exc import OperationalError
from app.main import make_app
from app.post import database, letters, mailbox, failures, step
from app.agency import actors, events, plans
from app.memory import notes, keywords, index_note, recall, normalized, terms
from app.backup import new_snapshot, restore_snapshot

ORIGIN="http://127.0.0.1:8765"
NOW=86400*100
SECRET=["orchidalpha","orchidbeta","orchidgamma"]
MARKER="本角色有来源的内部资料（按记录时间排列，旧印象可能已改变，不必刻意提起）："


class MemoryMatrix(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.path=self.root/"A"
        env=patch.dict(os.environ,{"NEXT_DATA":str(self.path),"NEXT_DELAY":"0","NEXT_MODEL":"fixture",
            "NEXT_API_KEY":"fixture-only","NEXT_BASE_URL":"http://127.0.0.1:1/v1"},clear=True)
        env.start();self.addCleanup(env.stop)
        async def idle(*args):await asyncio.Event().wait()
        muted=patch("app.main.worker",idle);muted.start();self.addCleanup(muted.stop)
        self.app=make_app()
        self.c=TestClient(self.app,base_url=ORIGIN,headers={"Origin":ORIGIN})
        self.c.__enter__();self.addCleanup(self.c.__exit__,None,None,None)
        self.c.headers["X-Mailbox-ID"]=self.c.get("/api/catalog").json()["mailbox"]
        self.engine=self.app.state.engine;self.clock=NOW
        self.ids=self.populate(self.c)

    def post(self,path,**data):
        with patch("app.agency.time.time",return_value=self.clock):
            r=self.c.post("/api/"+path,json=data)
        self.assertEqual(r.status_code,200);return r.json()

    def populate(self,client):
        def create(path,**data):
            r=client.post("/api/"+path,json=data);self.assertEqual(r.status_code,200);return r.json()["id"]
        w1=create("worlds",name="East fixture",lore="Fixture",language="Common",render="English")
        w2=create("worlds",name="West fixture",lore="Fixture",language="Common",render="English")
        return [create("people",world=w,name="Same Name" if i<2 else "Other",persona="Synthetic fixture")
                for i,w in enumerate((w1,w2,w1))]

    def info(self,p):return self.c.get(f"/api/agency/{p}").json()
    def configure(self,p,mode="on",budget=24):
        cfg=self.info(p);target=cfg["target"]
        self.post(f"agency/{p}/settings",version=cfg["version"],mode=mode,daily_limit=budget,
            heartbeat_hours=168,ref=target["ref"],revision=target["revision"])

    def add(self,p,text,kind="heard",indexed=True,created=None):
        with self.engine.begin() as db:
            ident=db.execute(events.insert().values(person=p,kind="heartbeat",token=str(uuid4()),
                state="silence",started=self.clock)).lastrowid
            note=db.execute(notes.insert().values(person=p,event=ident,kind=kind,text=text,sources="[]",
                created=created if created is not None else self.clock)).lastrowid
            if indexed:index_note(db,p,note,kind,text)
            return note

    def send(self,p,text):return self.post("letters",person=p,body=text,request=str(uuid4()))["id"]
    def run_step(self,model):
        with patch("app.post.compose",model),patch("app.agency.time.time",return_value=self.clock):
            return asyncio.run(step(self.engine,0))
    def decide(self,p,text,**decision):
        self.send(p,text);model=AsyncMock(return_value=json.dumps({"action":"silence",**decision}))
        self.assertTrue(self.run_step(model));model.assert_awaited_once()
        return model.await_args.args[0]
    def recalled(self,p,query=""):
        with self.engine.connect() as db:return list(recall(db,p,query))
    def details(self,msgs):return json.loads(msgs[-1]["content"].split(MARKER,1)[1])
    def wake(self,p,kind,query=""):
        # Select one due actor without generating competing work.
        self.clock+=61
        with self.engine.begin() as db:
            db.execute(actors.update().values(next_heartbeat=self.clock+60000))
            if kind=="heartbeat":
                db.execute(actors.update().where(actors.c.person==p).values(next_heartbeat=self.clock))
            else:
                db.execute(plans.insert().values(person=p,event=None,letter=None,due=self.clock,note=query,state="pending"))
        model=AsyncMock(return_value='{"action":"silence"}')
        self.assertTrue(self.run_step(model));model.assert_awaited_once()
        return model.await_args.args[0]

    def test_M01_cross_world_same_name_same_world_and_new_mailbox(self):
        old_ids=[]
        for p,secret in zip(self.ids,SECRET):
            self.configure(p)
            self.decide(p,"common topic",memories=[{"kind":"heard","text":"violin "+secret}])
            old_ids.append(self.recalled(p,"violin")[0].id)
        for p,secret in zip(self.ids,SECRET):
            for msgs in (self.decide(p,"violin",summary="Fixture summary"),
                         self.wake(p,"plan","violin"),self.wake(p,"heartbeat")):
                self.assertIn(secret,str(msgs))
                for foreign in set(SECRET)-{secret}:self.assertNotIn(foreign,str(msgs))
                self.assertTrue(all(d["event"] for d in self.details(msgs)))
            info=self.info(p);summary=next(n for n in info["notes"] if n["kind"]=="summary")
            self.assertEqual(summary["sources"],[old_ids[p-1]])
            for foreign in set(SECRET)-{secret}:self.assertNotIn(foreign,str(info))
        # B reuses the exact numeric IDs, but a stale A header is rejected.
        with patch.dict(os.environ,{"NEXT_DATA":str(self.root/"B")}):
            with TestClient(make_app(),base_url=ORIGIN,headers={"Origin":ORIGIN}) as b:
                bid=b.get("/api/catalog").json()["mailbox"];self.assertNotEqual(bid,self.c.headers["X-Mailbox-ID"])
                b.headers["X-Mailbox-ID"]=bid;self.assertEqual(self.populate(b),self.ids)
                self.assertEqual(b.get("/api/agency/1",headers={"X-Mailbox-ID":self.c.headers["X-Mailbox-ID"]}).status_code,409)
                with b.app.state.engine.connect() as db:
                    self.assertEqual(recall(db,1,"violin"),[])
                self.assertEqual(b.get("/api/agency/1").json()["notes"],[])
                target=b.get("/api/agency/1").json()
                with patch("app.agency.time.time",return_value=self.clock):
                    cfg=b.post("/api/agency/1/settings",json={"version":target["version"],"mode":"on",
                        "ref":target["target"]["ref"],"revision":target["target"]["revision"],
                        "daily_limit":4,"heartbeat_hours":168})
                    self.assertEqual(cfg.status_code,200)
                    model=AsyncMock(side_effect=[json.dumps({"action":"silence","memories":[
                        {"kind":"heard","text":"violin independentBmarker"}]}),'{"action":"silence"}'])
                    with patch("app.post.compose",model):
                        for _ in range(2):
                            self.assertEqual(b.post("/api/letters",json={"person":1,"body":"violin",
                                "request":str(uuid4())}).status_code,200)
                            self.assertTrue(asyncio.run(step(b.app.state.engine,0)))
                    self.assertEqual(model.await_count,2)
                    self.assertIn("independentBmarker",str(model.await_args.args[0]))
                    for secret in SECRET:self.assertNotIn(secret,str(model.await_args_list))
        self.assertIn(SECRET[0],str(self.info(self.ids[0])))
        self.assertNotIn("independentBmarker",str(self.info(self.ids[0])))

    def test_M02_independent_latest_windows_and_no_padding(self):
        p=self.ids[0];old=[self.add(p,f"violin topic {i}",kind=("heard","experienced","inferred")[i%3]) for i in range(3)]
        for i in range(12):
            latest=[self.add(p,f"{kind} {i}",kind) for kind in ("summary","state","diary")]
        recent=[self.add(p,f"rain weather {i}",kind=("heard","experienced","inferred")[i]) for i in range(3)]
        self.assertEqual({r.id for r in self.recalled(p)},set(latest+recent))
        self.assertEqual({r.id for r in self.recalled(p,"violin")},set(latest+recent+old))
        self.assertEqual(len(self.recalled(p,"violin")),9)
        self.assertEqual({r.id for r in self.recalled(p,"unmatchedquery")},set(latest+recent))

    def test_M03_old_note_outside_history_and_recent_windows(self):
        p=self.ids[0];self.configure(p)
        oldtext="父亲带我去琴行挑小提琴（violin）"
        self.decide(p,"old note setup",memories=[{"kind":"heard","text":oldtext}])
        for i in range(18):
            with self.engine.begin() as db:
                db.execute(letters.insert().values(person=p,body=f"Unrelated weather {i}",sent=NOW,due=NOW,status="answered"))
            self.add(p,f"Weather routine {i}")
        self.add(p,"Current unrelated summary",kind="summary")
        for q in ("琴行","VIOLIN"):
            msgs=self.decide(p,q)
            self.assertNotIn(oldtext,str(msgs[:-1]))
            self.assertIn(oldtext,str(self.details(msgs)))
        self.assertIn(oldtext,str(self.details(self.wake(p,"plan","琴行"))))
        for msgs in (self.decide(p,"unrelated topic"),self.wake(p,"heartbeat")):
            self.assertNotIn(oldtext,str(msgs))

    def test_M04_terms_weights_dedup_and_cue_limit(self):
        p=self.ids[0]
        self.assertEqual(normalized(" ＶＩＯＬＩＮ  Art "),"violin art")
        self.assertEqual(terms(normalized("art party art")) , {"art","party"})
        self.assertTrue({"琴行","行挑","小提","提琴","かな","한글"}.issubset(terms(normalized("琴行挑小提琴 かな 한글"))))
        rare=self.add(p,"violin rarecue")
        art=self.add(p,"party only")
        ties=[self.add(p,f"twintopic fixture {i}") for i in range(4)]
        for i in range(8):self.add(p,f"violin generic {i}")
        ids=lambda q:[r.id for r in self.recalled(p,q)]
        self.assertNotIn(art,ids("art"))
        self.assertIn(rare,ids("RARECUE violin violin violin"))
        self.assertEqual(ids("violin rarecue"),ids("violin violin violin rarecue"))
        self.assertEqual(set(ids("twintopic")) & set(ties),set(ties[1:]))
        self.assertEqual(ids("twintopic"),ids("twintopic"))
        self.assertIn(rare,ids("rarecue"))
        # Cues are intentionally limited: many longer distinct terms displace
        # a short matching term. Record that bounded-search miss.
        self.assertEqual(ids(""),ids(" ".join("longcue"+str(i) for i in range(800))+" rarecue"))
        self.assertEqual(ids(""),ids("   "))

    def test_M05_source_kind_conflict_and_summary_exact_ids(self):
        p=self.ids[0];self.configure(p)
        self.add(p,"Past disliked piano","heard")
        newest=self.add(p,"Past disliked piano","heard")
        same=self.add(p,"Past disliked piano","inferred")
        changed=self.add(p,"Recently likes piano","experienced")
        for i in range(3):self.add(p,f"Other weather {i}")
        selected=self.recalled(p,"piano")
        ids=[r.id for r in selected]
        self.assertIn(newest,ids);self.assertIn(same,ids);self.assertIn(changed,ids)
        self.assertEqual(len([r for r in selected if r.kind=="heard" and r.text=="Past disliked piano"]),1)
        msgs=self.decide(p,"piano",summary="Fixture reflects changed views")
        detail=self.details(msgs);self.assertEqual(len(detail),len(ids))
        self.assertTrue(all(x["recorded_at"] and x["event"] and x["kind"] for x in detail))
        summary=next(n for n in self.info(p)["notes"] if n["kind"]=="summary")
        self.assertEqual(summary["sources"],ids)

    def test_M06_index_failure_atomic_and_restart_twice(self):
        p=self.ids[0];self.configure(p);first=self.send(p,"Atomic fixture")
        model=AsyncMock(return_value=json.dumps({"action":"write","body":"uncommitted reply",
            "plan":{"after_seconds":300,"note":"uncommitted plan"},
            "memories":[{"kind":"heard","text":"uncommitted indexed word"}]}))
        def broken(*a):
            index_note(*a)
            raise OperationalError("synthetic index commit failure",{},Exception())
        with patch("app.agency.index_note",side_effect=broken):
            with self.assertRaises(OperationalError):self.run_step(model)
        def counts():
            with self.engine.connect() as db:return tuple(db.scalar(select(func.count()).select_from(t)) for t in (notes,keywords,plans,letters))
        self.assertEqual(counts(),(0,0,0,1))
        for _ in range(2):
            self.engine.dispose();self.engine=database(self.path/"post.db")
            self.addCleanup(self.engine.dispose);self.run_step(model)
            self.assertEqual(counts(),(0,0,0,1))
        model.assert_awaited_once()
        with self.engine.connect() as db:
            row=db.execute(select(letters.c.body,letters.c.status).where(letters.c.id==first)).one()
            self.assertEqual(tuple(row),("Atomic fixture","failed"))
            self.assertEqual(db.scalar(select(failures.c.category).where(failures.c.letter==first)),"interrupted")
            self.assertEqual(db.scalar(select(actors.c.spent).where(actors.c.person==p)),1)
        empty=self.add(p,"!")
        for _ in range(2):
            self.engine.dispose();self.engine=database(self.path/"post.db");self.addCleanup(self.engine.dispose)
            with self.engine.connect() as db:
                self.assertEqual(db.scalars(select(keywords.c.term).where(keywords.c.note==empty)).all(),[""])

    def test_M07_backfill_and_snapshot_branch(self):
        p=self.ids[0];older=self.add(p,"rareoldmemory violin",indexed=False)
        for i in range(4):self.add(p,f"Weather {i}")
        with self.engine.begin() as db:
            # Simulate pre-index schema in this throwaway database only.
            db.exec_driver_sql("DROP TABLE actor_note_terms")
            db.exec_driver_sql("DROP INDEX actor_notes_recent")
        count=None
        for _ in range(2):
            self.engine.dispose();self.engine=database(self.path/"post.db");self.addCleanup(self.engine.dispose)
            self.assertIn(older,[r.id for r in self.recalled(p,"rareoldmemory")])
            with self.engine.connect() as db:
                n=db.scalar(select(func.count()).select_from(keywords))
                self.assertIn("actor_notes_recent",[r[1] for r in db.exec_driver_sql("PRAGMA index_list(actor_notes)")])
                if count is None:count=n
                self.assertEqual(n,count)
        snap=self.root/"snapshot";restored=self.root/"restored"
        new_snapshot(self.path,snap)
        later=self.add(p,"postcutoffsecret")
        with self.engine.connect() as db:
            identity=db.scalar(select(mailbox.c.identity))
            original=db.scalars(select(notes.c.id)).all()
        restore_snapshot(snap,restored)
        fork=database(restored/"post.db")
        self.addCleanup(fork.dispose)
        with fork.connect() as db:
            self.assertEqual(db.scalar(select(mailbox.c.identity)),identity)
            self.assertNotIn(later,db.scalars(select(notes.c.id)).all())
            self.assertIn(older,[r.id for r in recall(db,p,"rareoldmemory")])
            self.assertNotIn("postcutoffsecret",str(recall(db,p,"postcutoffsecret")))
            self.assertIsNone(db.scalar(select(keywords.c.note).where(keywords.c.term=="postcutoffsecret")))
        with self.engine.connect() as db:self.assertEqual(db.scalars(select(notes.c.id)).all(),original)

    def test_M08_nonmemory_entrypoints_not_indexed(self):
        p=self.ids[0]
        reviewed=self.send(p,"ordinary fixture")
        normal=AsyncMock(return_value="ordinary reply");self.run_step(normal)
        target=self.info(p)["target"]
        consent=self.post("study/settings",enabled=True,version="initial",ref=target["ref"],revision=target["revision"])
        with patch("app.study.compose",AsyncMock(return_value="reviewsecret")) as model:
            self.post(f"study/{p}/{reviewed}",**{k:consent[k] for k in ("ref","revision","version")})
            model.assert_awaited_once()
        self.post("creative/apply",kind="book",source=json.dumps({"entries":[{"key":["nevermatch"],"content":"booksecret"}]}),
            world=1,person=p,request=str(uuid4()))
        future=self.send(p,"futuresecret");paused=self.send(p,"pausedsecret")
        with self.engine.begin() as db:
            db.execute(letters.update().where(letters.c.id==future).values(due=self.clock+86400))
            db.execute(letters.update().where(letters.c.id==paused).values(status="paused_provider"))
        self.send(p,"normal second");self.run_step(normal)
        self.configure(p)
        msgs=self.decide(p,"actual memory",memories=[{"kind":"experienced","text":"realepisode"},
                         {"kind":"heard","text":"heardepisode"},{"kind":"inferred","text":"inferredepisode"}],
                         diary="diarysecret",state="statesecret")
        for packet in (normal.await_args.args[0],msgs,self.wake(p,"plan","ordinary"),self.wake(p,"heartbeat")):
            for forbidden in ("futuresecret","pausedsecret","reviewsecret","booksecret"):
                self.assertNotIn(forbidden,str(packet))
        with self.engine.connect() as db:
            before=db.scalar(select(func.count()).select_from(events))
            self.assertEqual(set(db.scalars(select(keywords.c.term))),{"realepisode","heardepisode","inferredepisode"})
        forbidden_model=AsyncMock(side_effect=AssertionError("debug must not call model"))
        with patch("app.post.compose",forbidden_model):
            self.info(p);self.info(p);forbidden_model.assert_not_called()
        with self.engine.connect() as db:self.assertEqual(db.scalar(select(func.count()).select_from(events)),before)
