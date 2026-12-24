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
            rows=self.c.get(f"/api/letters/{p}/page").json()["rows"]
            return [{**r,**self.c.get(f"/api/letters/{p}/{r['id']}").json()} for r in reversed(rows)]

    def concert(self, person, note="Ask about concert"):
        self.configure(person)
        self.send(person,"Concert tomorrow")
        self.step(AsyncMock(return_value=json.dumps(dict(
            action="wait",plan=dict(note=note,after_seconds=300)))))
        return self.info(person)["plans"][0]["id"]

    def test_recall_old_episode_by_letter_and_plan_only(self):
        a,_=self.ids
        self.configure(a,budget=12)
        def decide(body,**decision):
            self.send(a,body)
            m=AsyncMock(return_value=json.dumps(dict(action="silence",**decision)))
            self.step(m)
            return m.await_args.args[0][-1]["content"]

        decide("Hello",memories=[dict(kind="heard",text="琴行里有把小提琴（violin）")])
        for i in range(4):
            decide("News",memories=[dict(kind="experienced",text=f"rain {i}")])
        unrelated=decide("Clouds")
        self.assertNotIn("琴行",unrelated)
        related=decide("My violin",summary="A musical friend")
        self.assertIn("琴行",related)
        cfg=self.info(a)
        old=next(n for n in cfg["notes"] if n["kind"]=="heard")
        summary=next(n for n in cfg["notes"] if n["kind"]=="summary")
        self.assertIn(old["id"],summary["sources"])
        decide("Another day",plan=dict(note="问问琴行",after_seconds=300))
        self.clock+=301
        m=AsyncMock(return_value='{"action":"silence"}')
        self.step(m)
        self.assertIn("小提琴",m.await_args.args[0][-1]["content"])
        self.assertEqual(m.await_count,1)

    def test_actor_retires_obsolete_plan_once(self):
        a,b=self.ids
        pid=self.concert(a)
        self.concert(b,"Other private task")
        self.send(a,"Cancelled, please don't ask")
        model=AsyncMock(return_value=json.dumps(dict(action="silence",cancel_plans=[pid])))
        self.step(model)
        instruction=model.await_args.args[0][-1]["content"]
        self.assertIn("Ask about concert",instruction)
        self.assertNotIn("Other private task",instruction)
        self.assertEqual(self.info(a)["plans"],[])
        self.assertEqual(self.mail(a)[0]["status"],"no_reply")
        self.assertEqual(len(self.info(b)["plans"]),1)
        self.clock+=301
        self.step(model)
        self.assertEqual(model.await_count,2)  # only B wakes
        self.assertIn("Other private task",model.await_args.args[0][-1]["content"])
        self.assertEqual(len(self.info(a)["events"]),2)

    def test_foreign_plan_rejects_whole_action(self):
        a,b=self.ids
        own=self.concert(a)
        foreign=self.concert(b)
        self.send(a,"Update")
        self.step(AsyncMock(return_value=json.dumps(dict(
            action="write",body="Never commit",cancel_plans=[own,foreign]))))
        self.assertEqual(self.mail(a)[-1]["failure"],"invalid_decision")
        self.assertEqual(self.info(a)["plans"][0]["id"],own)
        self.assertEqual(self.info(b)["plans"][0]["id"],foreign)

    def test_manual_cancel_wins_during_decision(self):
        a,_=self.ids
        pid=self.concert(a)
        self.send(a,"Update")
        async def respond(*args,**kwargs):
            self.post(f"agency/{a}/plans/{pid}/cancel")
            return json.dumps(dict(action="silence",cancel_plans=[pid]))
        self.step(respond)
        self.assertEqual(self.mail(a)[0]["failure"],"autonomy_cancelled")
        self.assertEqual(self.mail(a)[1]["status"],"no_reply")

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
        self.assertEqual((self.mail(a)[0]["status"],self.mail(a)[0]["failure"]),("failed","autonomy_cancelled"))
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

    def test_interrupted_plan_recovers_on_restart_without_provider(self):
        a,_=self.ids;self.configure(a,budget=4)
        first=self.send(a,"synthetic delayed")
        model=AsyncMock(return_value=json.dumps({"action":"wait","plan":{"after_seconds":300,"note":"Later"},
                                                "diary":"Earlier diary"}))
        self.step(model)
        self.clock+=301
        from app.agency import background
        with self.app.state.engine.begin() as db:
            work=background(db,self.clock)
        self.assertIsNotNone(work);self.assertEqual(work.letter,first)
        # The claim and its charge survive, but the model outcome is unknown.
        # Restart using no credential, so no worker can be launched.
        self.c.__exit__(None,None,None)
        with patch.dict(os.environ,{"NEXT_API_KEY":""}),patch("app.agency.time.time",return_value=self.clock):
            with TestClient(make_app(),base_url=ORIGIN,headers={"Origin":ORIGIN}) as c:
                c.headers["X-Mailbox-ID"]=c.get("/api/catalog").json()["mailbox"]
                self.assertIsNone(c.app.state.worker)
                row=c.get(f"/api/letters/{a}/page").json()["rows"][0]
                self.assertEqual((row["status"],row["failure"]),("failed","interrupted"))
                self.assertEqual(row["preview"],"synthetic delayed")
                cfg=c.get(f"/api/agency/{a}").json()
                self.assertEqual(cfg["spent"],2)
                self.assertEqual(cfg["plans"],[])
                self.assertEqual(cfg["events"][0]["state"],"interrupted")
                self.assertEqual(len(cfg["notes"]),1)
        self.c.__enter__()
        self.c.headers["X-Mailbox-ID"]=self.c.get("/api/catalog").json()["mailbox"]
        denied=AsyncMock(side_effect=AssertionError("must not retry"))
        self.step(denied);self.step(denied);denied.assert_not_awaited()
        self.assertEqual(len(self.mail(a)),1)
        self.assertEqual(len(self.info(a)["notes"]),1)
        self.assertEqual(self.info(a)["spent"],2)
        # Reauthorizing the refreshed provider is explicit, and another paid
        # call happens only after the user also confirms rerouting the original.
        self.configure(a)
        target=self.info(a)["target"]
        self.post(f"reroute/{first}",ref=target["ref"],revision=target["revision"])
        reply=AsyncMock(return_value='{"action":"write","body":"fresh reply"}')
        self.step(reply);self.step(reply)
        reply.assert_awaited_once()
        self.clock+=5
        self.assertEqual([x["body"] for x in self.mail(a)],["synthetic delayed","fresh reply"])
        self.assertEqual(self.info(a)["spent"],3)

    def test_failed_plan_and_pause_in_flight_never_become_silence(self):
        a,_=self.ids;self.configure(a,budget=12)
        wait=AsyncMock(return_value=json.dumps({"action":"wait","plan":{"after_seconds":300,"note":"Later"}}))
        self.send(a,"first");self.step(wait)
        self.clock+=301
        timeout=AsyncMock(side_effect=TimeoutError())
        self.step(timeout);self.step(timeout)
        timeout.assert_awaited_once()
        self.assertEqual((self.mail(a)[0]["status"],self.mail(a)[0]["failure"]),("failed","timeout"))
        self.send(a,"second");self.step(wait)
        # A failed later plan must not erase the prior committed wait decision.
        self.assertIn("first",str(wait.await_args.args[0]))
        self.clock+=301;self.configure(a,"paused",budget=12)
        self.assertFalse(self.step(timeout));self.assertEqual(len(self.info(a)["plans"]),1)
        self.configure(a,budget=12)
        async def pause(*args,**kwargs):
            self.configure(a,"paused",budget=12)
            return '{"action":"write","body":"discard me","diary":"not recorded"}'
        decision=AsyncMock(side_effect=pause)
        self.step(decision);self.step(decision)
        decision.assert_awaited_once()
        rows=self.mail(a)
        self.assertEqual(len(rows),2)
        self.assertEqual((rows[1]["status"],rows[1]["failure"]),("failed","autonomy_changed"))
        self.assertEqual(self.info(a)["notes"],[])
        self.assertEqual(self.info(a)["plans"],[])

    def test_legacy_orphaned_deferred_is_repaired_and_normal_plan_is_not(self):
        a,_=self.ids;self.configure(a,budget=12)
        first=self.send(a,"old interrupted");second=self.send(a,"valid plan")
        wait=AsyncMock(return_value=json.dumps({"action":"wait","plan":{"after_seconds":300,"note":"Later"}}))
        self.step(wait);self.step(wait)
        with self.app.state.engine.begin() as db:
            db.execute(plans.update().where(plans.c.letter==first).values(state="consumed"))
        # Prior releases could already mark the event interrupted, leaving a
        # dangling deferred row. Recover it even without any running event.
        self.step(wait);self.step(wait)
        rows=self.mail(a)
        self.assertEqual((rows[0]["status"],rows[0]["failure"]),("failed","interrupted"))
        self.assertEqual(rows[1]["status"],"deferred")
        self.assertEqual(len(self.info(a)["plans"]),1)
        self.clock+=301
        ok=AsyncMock(return_value='{"action":"write","body":"normal answer","diary":"once"}')
        self.step(ok);self.step(ok)
        self.clock+=5
        self.assertEqual(self.mail(a)[1]["status"],"answered")
        self.assertEqual(self.mail(a)[-1]["reply_to"],second)
        self.assertEqual(len(self.info(a)["notes"]),1)
        ok.assert_awaited_once()

    def test_plan_result_transaction_rolls_back_without_second_charge(self):
        a,_=self.ids;self.configure(a,budget=8)
        first=self.send(a,"original");wait=AsyncMock(return_value=json.dumps(
            {"action":"wait","plan":{"after_seconds":300,"note":"Later"}}))
        self.step(wait);self.clock+=301
        from sqlalchemy import event
        from sqlalchemy.exc import OperationalError
        def fail_note(conn,cursor,statement,params,ctx,many):
            if statement.startswith("INSERT INTO actor_notes"):
                raise OperationalError("synthetic commit error",{},Exception())
        engine=self.app.state.engine
        event.listen(engine,"before_cursor_execute",fail_note)
        reply=AsyncMock(return_value='{"action":"write","body":"uncommitted","diary":"uncommitted"}')
        try:
            with self.assertRaises(OperationalError):self.step(reply)
        finally:
            event.remove(engine,"before_cursor_execute",fail_note)
        self.assertEqual(self.mail(a)[0]["status"],"deferred")
        self.step(reply);self.step(reply);reply.assert_awaited_once()
        self.assertEqual(len(self.mail(a)),1)
        self.assertEqual((self.mail(a)[0]["status"],self.mail(a)[0]["failure"]),("failed","interrupted"))
        info=self.info(a)
        self.assertEqual(info["spent"],2);self.assertEqual(info["plans"],[]);self.assertEqual(info["notes"],[])
        self.assertEqual(info["events"][0]["state"],"interrupted")

    def test_turn_off_and_coalesced_plans_report_explicit_outcomes(self):
        a,_=self.ids;self.configure(a,budget=12)
        wait=AsyncMock(return_value=json.dumps({"action":"wait","plan":{"after_seconds":300,"note":"Later"}}))
        self.send(a,"first");self.step(wait)
        self.clock+=1;self.send(a,"second");self.step(wait)
        self.clock+=301
        reply=AsyncMock(return_value='{"action":"write","body":"one reply"}')
        self.step(reply)
        self.assertEqual((self.mail(a)[0]["status"],self.mail(a)[0]["failure"]),("failed","plan_coalesced"))
        self.clock+=5;self.assertEqual(self.mail(a)[1]["status"],"answered")
        self.send(a,"third");self.step(wait)
        self.configure(a,"paused",budget=12)
        self.send(a,"fourth");self.step(wait)
        self.configure(a,"off",budget=12)
        rows=self.mail(a)
        for row in (r for r in rows if r["body"] in ("third","fourth")):
            self.assertEqual((row["status"],row["failure"]),("failed","autonomy_cancelled"))
        self.assertEqual(self.info(a)["plans"],[])
        self.clock+=300;self.step(reply);reply.assert_awaited_once()

    def test_long_plan_segments_and_optional_shape_diagnostics(self):
        a,_=self.ids;self.configure(a,budget=8)
        self.send(a,"My performance is in forty-five days. Write the day after.")
        model=AsyncMock(side_effect=[
            json.dumps({"action":"wait","plan":{"after_seconds":30*86400,"note":"Check again in thirty days"},
                        "state":{"private":"fixture-object-must-not-be-persisted"},"diary":"I will revisit the plan."}),
            json.dumps({"action":"wait","plan":{"after_seconds":16*86400,"note":"Write after the performance"},
                        "state":"Waiting"}),
            json.dumps({"action":"write","body":"How did it go?","diary":["fixture-list-must-not-be-persisted"],
                        "memories":[{"kind":"invented","text":"fixture-invalid-memory"}],"summary":42})])
        self.step(model)
        info=self.info(a)
        self.assertEqual(self.mail(a)[0]["status"],"deferred")
        self.assertEqual(len(info["plans"]),1)
        self.assertEqual(info["plans"][0]["due"],self.clock+30*86400)
        self.assertEqual(info["events"][0]["state"],"wait")
        self.assertEqual(info["events"][0]["discarded_optional"],["state"])
        self.assertIn("I will revisit the plan.",str(info["notes"]))
        self.assertNotIn("fixture-object-must-not-be-persisted",str(info))
        self.clock+=30*86400;self.step(model)
        self.assertEqual(self.info(a)["plans"][0]["due"],self.clock+16*86400)
        self.clock+=16*86400;self.step(model);self.step(model)
        model.assert_awaited()
        self.assertEqual(model.await_count,3)
        self.clock+=5
        self.assertEqual([x["body"] for x in self.mail(a)][-1],"How did it go?")
        info=self.info(a)
        self.assertEqual(info["spent"],1)
        self.assertEqual(info["plans"],[])
        self.assertEqual(info["events"][0]["state"],"write")
        self.assertEqual(set(info["events"][0]["discarded_optional"]),{"diary","memories","summary"})
        self.assertNotIn("fixture-list-must-not-be-persisted",str(info))
        self.assertNotIn("fixture-invalid-memory",str(info))
        self.assertEqual(len(info["notes"]),2)
        # A restart preserves the successful action and sanitized diagnostics,
        # not malformed content. No new model call is generated by recovery.
        self.c.__exit__(None,None,None)
        self.c.__enter__()
        self.c.headers["X-Mailbox-ID"]=self.c.get("/api/catalog").json()["mailbox"]
        self.step(model);self.assertEqual(model.await_count,3)
        self.assertEqual(set(self.info(a)["events"][0]["discarded_optional"]),{"diary","memories","summary"})

    def test_invalid_action_contract_never_executes_or_retries(self):
        a,_=self.ids;self.configure(a,budget=24)
        invalid=[
            {"action":"wait","diary":"must not persist"},
            {"action":"write","plan":{"after_seconds":300,"note":"not executable"}},
            {"action":"write","body":"   "},
            {"action":"silence","body":"not empty"},
            {"action":"wait","plan":{"after_seconds":30*86400+1,"note":"too far"}},
            {"action":"wait","plan":{"after_seconds":299,"note":"too soon"}},
            {"action":"write","body":"must not send","plan":{"after_seconds":"300","note":"string"}},
            {"action":"wait","plan":{"after_seconds":300.0,"note":"not integer JSON"}},
            {"action":"wait","plan":{"after_seconds":True,"note":"not integer JSON"}},
            {"action":"wait","plan":{"after_seconds":300,"note":"  "}},
        ]
        raw=[json.dumps(x) for x in invalid]+['{"action":"write","body":"truncated','{"action":"write","action":"silence","body":""}']
        model=AsyncMock(side_effect=raw)
        for i in range(len(raw)):
            self.send(a,f"Invalid fixture {i}")
            self.step(model)
        self.step(model);self.step(model)
        self.assertEqual(model.await_count,len(raw))
        self.assertEqual(len(self.mail(a)),len(raw))
        self.assertTrue(all(x["status"]=="failed" and x["failure"]=="invalid_decision" for x in self.mail(a)))
        info=self.info(a)
        self.assertEqual(info["spent"],len(raw));self.assertEqual(info["plans"],[]);self.assertEqual(info["notes"],[])
        self.assertTrue(all(x["state"]=="invalid_decision" for x in info["events"]))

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
