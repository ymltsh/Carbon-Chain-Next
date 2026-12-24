"""Offline tests of the real SQLite delivery loop; no model service or real mailbox."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError

from app.providers import providers, profiles, bind
from app.agency import events
from app.post import (database, worlds, people, letters, failures, step, worker,
                      context, HISTORY_CHARS, HISTORY_RECORDS)


class Delivery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "post.db"
        self.engine = database(self.path)
        with self.engine.begin() as db:
            db.execute(providers.insert().values(id="fixture",name="fixture",model="fixture",
                       base_url="http://127.0.0.1:1/v1",secret="nonsecret-fixture",revision="v1"))
            for w in ["East", "West"]:
                wid = db.execute(worlds.insert().values(name=w,lore=w,language="Common",render="English")).lastrowid
                db.execute(people.insert().values(world=wid,name="Ana",persona=w))

    def tearDown(self):
        self.engine.dispose()
        self.tmp.cleanup()

    def send(self, body, due, person=1):
        with self.engine.begin() as db:
            ident=db.execute(letters.insert().values(person=person,body=body,status="queued",due=due,sent=0)).lastrowid
            bind(db,ident,profiles(db)["fixture"])
            return ident

    def rows(self):
        with self.engine.connect() as db:
            return db.execute(select(letters).order_by(letters.c.id)).all()

    def reopen(self):
        self.engine.dispose()
        self.engine = database(self.path)

    async def test_back_to_back_and_restart_in_both_directions(self):
        first = self.send("first", 10)
        second = self.send("second", 10)
        self.send("future", 200)
        self.send("west secret", 205, person=2)
        self.reopen()
        model = AsyncMock(side_effect=["first answer","second answer","future answer","west answer"])
        with patch("app.post.compose", model):
            with patch("app.post.time.time", return_value=9):
                self.assertFalse(await step(self.engine,5))
            with patch("app.post.time.time", return_value=10):
                self.assertTrue(await step(self.engine,5))
                self.reopen()
                self.assertTrue(await step(self.engine,5))
                self.assertFalse(await step(self.engine,5))
                self.assertEqual(model.await_args_list[0].args[0][1:], [{"role":"user","content":"first"}])
                self.assertEqual(model.await_args_list[1].args[0][1:], [
                    {"role":"user","content":"first"},{"role":"assistant","content":"first answer"},
                    {"role":"user","content":"second"}])
                replies = [r for r in self.rows() if r.reply_to]
                self.assertEqual([(r.reply_to,r.due) for r in replies],[(first,15),(second,15)])
                # The actor knows their answer immediately; user's inbox still hides it.
                from app.main import make_app
                from fastapi.testclient import TestClient
                import os
                with patch.dict(os.environ, {"NEXT_DATA":self.tmp.name}, clear=True):
                    with TestClient(make_app(),base_url="http://127.0.0.1:8765") as client:
                        client.headers["X-Mailbox-ID"]=client.get("/api/catalog").json()["mailbox"]
                        self.assertFalse(any(r["reply_to"] for r in client.get("/api/letters/1/page").json()["rows"]))
                        with patch("app.main.time.time", return_value=15):
                            self.assertEqual(sum(bool(r["reply_to"]) for r in client.get("/api/letters/1/page").json()["rows"]),2)
            self.reopen()
            with patch("app.post.time.time", return_value=210):
                self.assertTrue(await step(self.engine,5))
                self.assertTrue(await step(self.engine,5))
            self.assertEqual(model.await_args_list[-1].args[0][1:], [{"role":"user","content":"west secret"}])
            self.assertEqual(model.await_count,4)
            self.assertEqual(len([r for r in self.rows() if r.reply_to]),4)

    async def test_history_budget_preserves_full_current_and_mailbox(self):
        for i in range(20):
            self.send(str(i)*6000, 1)
        with self.engine.begin() as db:
            db.execute(letters.update().values(status="answered"))
        current = "x"*12000
        last = self.send(current, 2)
        with self.engine.connect() as db:
            row=db.execute(select(letters).where(letters.c.id==last)).one()
            messages=context(db,row)[1:]
            self.assertEqual(messages[-1]["content"],current)
            self.assertLessEqual(sum(len(m["content"]) for m in messages), HISTORY_CHARS)
            self.assertLessEqual(len(messages), HISTORY_RECORDS)
            self.assertEqual(len(self.rows()),21)

    async def test_only_committed_perceptions_enter_history(self):
        """Unprocessed/cancelled rows are not experiences even when due."""
        denied=("queued","paused_provider","waiting_actor","waiting_budget","failed","generating","no_reply")
        for status in denied:
            ident=self.send("denied-"+status,10)
            with self.engine.begin() as db:
                db.execute(letters.update().where(letters.c.id==ident).values(status=status))
        for status in ("answered","deferred","no_reply","failed"):
            ident=self.send("known-"+status,10)
            with self.engine.begin() as db:
                db.execute(letters.update().where(letters.c.id==ident).values(status=status))
                if status!="answered":
                    db.execute(events.insert().values(person=1,kind="letter",token=status,letter=ident,
                        state="wait" if status in ("deferred","failed") else "silence",started=10))
        with self.engine.begin() as db:
            db.execute(letters.insert().values(person=1,reply_to=None,body="authored on return trip",
                sent=10,due=100,status="incoming"))
        self.send("future",100)
        self.send("other world",10,person=2)
        current=self.send("current",11)
        with self.engine.connect() as db, patch("app.post.time.time",return_value=11):
            row=db.execute(select(letters).where(letters.c.id==current)).one()
            for autonomous in (False,True):
                content=str(context(db,row,autonomous=autonomous))
                for status in denied:self.assertNotIn("denied-"+status,content)
                for status in ("answered","deferred","no_reply","failed"):self.assertIn("known-"+status,content)
                self.assertIn("authored on return trip",content)
                self.assertNotIn("future",content)
                self.assertNotIn("other world",content)

    async def test_timeout_empty_and_success_continue_after_restart(self):
        for name in ("private timeout","private empty","next"): self.send(name,1)
        with patch("app.post.compose",AsyncMock(side_effect=[TimeoutError("private log"),"  ","ok"])):
            for _ in range(3): self.assertTrue(await step(self.engine,0))
        self.reopen()
        with self.engine.connect() as db:
            categories = db.scalars(select(failures.c.category).order_by(failures.c.letter)).all()
            self.assertEqual(categories,["timeout","empty"])
        self.assertEqual([r.body for r in self.rows()],["private timeout","private empty","next","ok"])
        self.assertEqual([r.status for r in self.rows()],["failed","failed","answered","incoming"])

    async def test_lost_commit_after_provider_never_automatically_rebills(self):
        first = self.send("first",1)
        self.send("second",1)
        def fail_once(conn, cursor, statement, parameters, ctxt, many):
            if statement.startswith("INSERT INTO letters"):
                raise OperationalError("synthetic failure",{},Exception())
        event.listen(self.engine, "before_cursor_execute", fail_once)
        model=AsyncMock(side_effect=["lost answer","next answer"])
        with patch("app.post.compose",model):
            with self.assertRaises(OperationalError):
                await step(self.engine,0)
            self.assertEqual(self.rows()[0].status,"generating")
            self.reopen()
            await step(self.engine,0)
            await step(self.engine,0)
        self.assertEqual(model.await_count,2)
        self.assertEqual([r.status for r in self.rows()],["failed","answered","incoming"])
        with self.engine.connect() as db:
            self.assertEqual(db.scalar(select(failures.c.category).where(failures.c.letter==first)),"interrupted")

    async def test_worker_recovers_from_transient_database_failure(self):
        state={}
        slept=[]
        async def paced(seconds):
            slept.append(seconds)
            if len(slept)==3: raise asyncio.CancelledError
        transient=OperationalError("synthetic",{},Exception())
        with patch("app.post.step",AsyncMock(side_effect=[transient,False])) as run, patch("app.post.asyncio.sleep",paced):
            with self.assertRaises(asyncio.CancelledError):
                await worker(self.engine,0,state)
            self.assertEqual(run.await_count,2)
        self.assertEqual(slept,[.5,1,.5])
        self.assertEqual(state["status"],"running")
