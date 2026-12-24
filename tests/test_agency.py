"""Actor clock, consent, scope and spend; all letters and model calls are synthetic."""
import asyncio
import json
import os
import tempfile
import unittest
from unittest.mock import AsyncMock,patch
from uuid import uuid4
from sqlalchemy import select
from fastapi.testclient import TestClient
from app.main import make_app
from app.post import step,letters
from app.agency import actors,events,plans

ORIGIN="http://127.0.0.1:8765"
START=86400*10+100


class Autonomy(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,{"NEXT_DATA":self.tmp.name,"NEXT_DELAY":"0","NEXT_MODEL":"synthetic",
                     "NEXT_BASE_URL":"http://127.0.0.1:1/v1","NEXT_API_KEY":"local-test-only"},clear=True)
        self.env.start();self.addCleanup(self.env.stop)
        async def idle(*args):await asyncio.Event().wait()
        mute=patch("app.main.worker",idle);mute.start();self.addCleanup(mute.stop)
        self.app=make_app()
        self.c=TestClient(self.app,base_url=ORIGIN,headers={"Origin":ORIGIN})
        self.c.__enter__();self.addCleanup(self.c.__exit__,None,None,None)
        self.c.headers["X-Mailbox-ID"]=self.c.get("/api/catalog").json()["mailbox"]
        self.ids=[]
        for name in ("East","West"):
            w=self.post("worlds",name=name,lore=name,language="Common",render="English")["id"]
            self.ids.append(self.post("people",world=w,name="Ana",persona=name)["id"])
        self.clock=START

    def post(self,path,**data):
        with patch("app.agency.time.time",return_value=getattr(self,"clock",START)):
            r=self.c.post("/api/"+path,json=data)
        self.assertEqual(r.status_code,200,r.text);return r.json()

    def info(self,person):
        with patch("app.agency.time.time",return_value=self.clock):
            return self.c.get(f"/api/agency/{person}").json()

    def configure(self,person,mode="on",budget=4):
        cfg=self.info(person);p=cfg["target"]
        return self.post(f"agency/{person}/settings",mode=mode,version=cfg["version"],ref=p["ref"],
                         revision=p["revision"],daily_limit=budget,heartbeat_hours=1)

    def send(self,p,text):
        return self.post("letters",person=p,body=text,request=str(uuid4()))["id"]

    def step(self,model,delay=5):
        with patch("app.post.compose",model),patch("app.agency.time.time",return_value=self.clock):
            return asyncio.run(step(self.app.state.engine,delay))

    def mail(self,p):
        with patch("app.agency.time.time",return_value=self.clock):
            return self.c.get(f"/api/letters/{p}").json()

    def test_one_pipeline_defer_memory_future_and_budget(self):
        a,b=self.ids
        self.assertEqual(self.info(a)["mode"],"off")
        self.configure(a,budget=2)
        self.send(a,"Private concert next week.")
        model=AsyncMock(side_effect=[
            json.dumps(dict(action="wait",plan=dict(after_seconds=300,note="Check new information"),
                            memories=[dict(kind="heard",text="A mentioned a concert")],diary="I heard news.",state="curious")),
            json.dumps(dict(action="silence",summary="The outcome is known",memories=[dict(kind="inferred",text="It went well")])),
            json.dumps(dict(action="write",body="Thanks for the update."))])
        self.assertTrue(self.step(model))
        self.assertEqual(self.mail(a)[0]["status"],"deferred")
        cfg=self.info(a);self.assertEqual(len(cfg["plans"]),1);self.assertEqual(cfg["spent"],1)
        self.clock+=10;self.send(a,"The concert already finished.")
        self.step(model);self.assertEqual(self.mail(a)[1]["status"],"no_reply")
        cfg=self.info(a)
        summary=next(n for n in cfg["notes"] if n["kind"]=="summary")
        self.assertTrue(summary["sources"])
        self.assertEqual(self.info(b)["notes"],[])
        self.clock+=300
        self.assertFalse(self.step(model));self.assertEqual(model.await_count,2)
        self.configure(a,budget=3)
        self.step(model)
        observed=model.await_args.args[0]
        self.assertIn("The concert already finished.",str(observed));self.assertIn("A mentioned a concert",str(observed))
        self.assertEqual(len(self.mail(a)),2)  # return trip
        self.clock+=5;self.assertEqual(self.mail(a)[-1]["body"],"Thanks for the update.")
        self.assertFalse(self.step(model));self.assertEqual(model.await_count,3)
        self.send(b,"Other fixture");basic=AsyncMock(return_value="West answer");self.step(basic)
        self.assertNotIn("concert",str(basic.await_args.args[0]))
        self.assertEqual(self.info(b)["events"],[])

    def test_pause_cancel_bad_decision_and_daily_reset(self):
        a,_=self.ids;self.configure(a,budget=1)
        self.send(a,"Fixture 1");m=AsyncMock(return_value=json.dumps(dict(action="wait",plan={"after_seconds":300,"note":"Later"})))
        self.step(m);p=self.info(a)["plans"][0]
        self.post(f"agency/{a}/plans/{p['id']}/cancel")
        self.assertEqual(self.mail(a)[0]["status"],"no_reply")
        self.send(a,"Fixture 2");self.step(m)
        self.assertEqual(self.mail(a)[1]["status"],"waiting_budget")
        self.configure(a,"paused",budget=2);self.send(a,"Fixture 3")
        self.step(m);self.assertEqual(self.mail(a)[2]["status"],"waiting_actor")
        self.assertEqual(m.await_count,1)
        self.clock+=86400;self.configure(a,budget=1)
        bad=AsyncMock(return_value='{"action":"write","body":""}')
        self.step(bad)
        self.assertEqual(self.mail(a)[1]["failure"],"invalid_decision")
        self.step(bad);self.assertEqual(bad.await_count,1)
        self.assertEqual(self.info(a)["spent"],1)

    def test_offline_coalesce_budget_and_spontaneous_visibility(self):
        a,b=self.ids
        self.configure(a);self.configure(b)
        with self.app.state.engine.begin() as db:
            for p in [a,b]:
                db.execute(actors.update().where(actors.c.person==p).values(next_heartbeat=1))
            for n in [1,2,3]:
                db.execute(plans.insert().values(person=a,event=None,letter=None,due=n,note=f"plan {n}",state="pending"))
        m=AsyncMock(return_value=json.dumps({"action":"write","body":"A spontaneous hello"}))
        self.assertTrue(self.step(m));self.assertIn("plan 3",str(m.await_args.args[0]))
        self.assertFalse(self.step(m));self.assertEqual(self.mail(a),[])
        self.clock+=5
        mail=self.mail(a);self.assertEqual(len(mail),1);self.assertIsNone(mail[0]["request"]);self.assertIsNone(mail[0]["reply_to"])
        self.assertEqual(self.mail(b),[])
        self.clock+=55;self.step(m)
        self.assertEqual(m.await_count,2)
        self.assertNotIn("A spontaneous hello",str(m.await_args.args[0]))
        with self.app.state.engine.connect() as db:
            self.assertEqual(db.scalars(select(plans.c.state).order_by(plans.c.id)).all(),["coalesced","coalesced","consumed"])
        self.assertFalse(self.step(m))

    def test_background_context_uses_only_perceived_mail(self):
        a,b=self.ids;self.configure(a,budget=12)
        wait=AsyncMock(return_value=json.dumps({"action":"wait","plan":{"after_seconds":300,"note":"Later"}}))
        self.send(a,"known-wait");self.step(wait)
        self.send(a,"known-silence");self.step(AsyncMock(return_value='{"action":"silence"}'))
        for status in ("queued","paused_provider","waiting_actor","waiting_budget","failed","no_reply"):
            ident=self.send(a,"denied-"+status)
            with self.app.state.engine.begin() as db:
                db.execute(letters.update().where(letters.c.id==ident).values(status=status,due=self.clock-1 if status!="queued" else self.clock+9999))
        self.send(b,"other-world-secret")
        with self.app.state.engine.begin() as db:
            db.execute(letters.update().where(letters.c.person==b).values(due=self.clock+9999))
        self.post("creative/apply",kind="book",world=1,person=a,source=json.dumps({"entries":[
            {"key":["denied-paused_provider"],"content":"denied-worldbook"},
            {"key":["known-silence"],"content":"known-worldbook"}]}),request=str(uuid4()))
        self.clock+=301
        model=AsyncMock(return_value='{"action":"write","body":"authored-in-transit"}')
        # Directly claim a background event to exercise history filtering even
        # when other states exist, without automatically releasing a budget wait.
        from app.agency import background,finish
        def wake():
            with patch("app.agency.time.time",return_value=self.clock),patch("app.post.compose",model):
                with self.app.state.engine.begin() as db:work=background(db,self.clock)
                self.assertIsNotNone(work)
                asyncio.run(finish(self.app.state.engine,600,work))
                return work
        first=wake();self.assertEqual(first.kind,"plan")
        with self.app.state.engine.begin() as db:
            db.execute(actors.update().where(actors.c.person==a).values(next_heartbeat=self.clock+60))
        self.clock+=60
        second=wake();self.assertEqual(second.kind,"heartbeat")
        for call in model.await_args_list:
            content=str(call.args[0])
            self.assertNotIn("denied-",content);self.assertNotIn("other-world-secret",content)
            self.assertIn("known-silence",content);self.assertIn("known-wait",content)
            self.assertIn("known-worldbook",content)
        self.assertIn("authored-in-transit",str(model.await_args.args[0]))

    def test_pause_while_running_drops_result(self):
        a,_=self.ids;self.configure(a)
        self.send(a,"Synthetic original")
        async def pause(*args,**kwargs):
            self.configure(a,"paused")
            return json.dumps({"action":"write","body":"discard me","diary":"also discard"})
        m=AsyncMock(side_effect=pause)
        self.step(m);rows=self.mail(a)
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]["status"],rows[0]["failure"]),("failed","autonomy_changed"))
        self.assertEqual(self.info(a)["notes"],[])
        self.assertEqual(self.info(a)["spent"],1)
