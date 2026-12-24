import asyncio
import os
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import make_app
from app.post import context, letters
from app.study import GUIDANCE


class LetterStudy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"NEXT_DATA":tmp.name, "NEXT_DELAY":"86400", "NEXT_PORT":"8765"}, clear=True)
        env.start(); self.addCleanup(env.stop)
        self.app = make_app()
        self.c = TestClient(self.app, base_url="http://127.0.0.1:8765", headers={"Origin":"http://127.0.0.1:8765"})
        self.c.__enter__(); self.addCleanup(self.c.__exit__, None, None, None)
        self.c.headers["X-Mailbox-ID"] = self.c.get("/api/catalog").json()["mailbox"]
        wid = self.post("worlds", name="private world", lore="private lore", language="X", render="English")["id"]
        self.p = self.post("people", world=wid,name="test",persona="private persona")["id"]
        self.other = self.post("people", world=wid,name="test",persona="other private persona")["id"]
        for name in ("rp","guide"):
            self.post("providers", name=name, model=name, base_url="http://127.0.0.1:1/v1", key="test-not-real-"+name)
        profiles=self.c.get("/api/settings").json()["providers"]
        self.guide=next(p for p in profiles if p["name"]=="guide")
        self.rp=next(p for p in profiles if p["name"]=="rp")
        self.post("bindings", ref=self.rp["ref"])
        self.body="  My old song are quiet.\n"
        self.one=self.post("letters", person=self.p, body=self.body, request=str(uuid4()))["id"]
        self.two=self.post("letters", person=self.p, body="Unselected private letter", request=str(uuid4()))["id"]
        self.three=self.post("letters", person=self.other, body="Private letter to someone else", request=str(uuid4()))["id"]
        self.url=f"/api/study/{self.p}/{self.one}"

    def post(self, path, **json):
        r=self.c.post("/api/"+path,json=json)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def enable(self):
        s=self.c.get("/api/study/state").json()
        s=self.post("study/settings",enabled=True,ref=self.guide["ref"],revision=self.guide["revision"],version=s["version"])
        return {k:s[k] for k in ("ref","revision","version")}

    def disable(self):
        s=self.c.get("/api/study/state").json()
        return self.post("study/settings", enabled=False, version=s["version"])

    def test_default_off_and_explicit_selected_source_only(self):
        self.assertFalse(self.c.get("/api/study/state").json()["enabled"])
        with patch("app.study.compose",new_callable=AsyncMock) as call:
            fake=dict(version="initial",ref=self.rp["ref"],revision=self.rp["revision"])
            self.assertEqual(self.c.post(self.url,json=fake).status_code,409)
            self.assertEqual(self.c.get(self.url).status_code,409)
            call.assert_not_awaited()
            consent=self.enable()
            call.assert_not_awaited()
            with self.app.state.engine.begin() as db:
                now=int(time.time())
                for reply in (self.one,None): # reply and unsolicited incoming mail
                    key=db.execute(letters.insert().values(person=self.p,reply_to=reply,body="private reply",
                                    status="incoming",sent=now,due=now)).lastrowid
                    self.assertEqual(self.c.post(f"/api/study/{self.p}/{key}",json=consent).status_code,404)
            self.assertEqual(self.c.post(f"/api/study/{self.other}/{self.one}",json=consent).status_code,404)
            self.assertEqual(self.c.post(self.url,json={**consent,"body":"unsent draft"}).status_code,422)
            self.assertEqual(self.c.post(self.url,json={**consent,"ref":self.rp["ref"]}).status_code,409)
            call.assert_not_awaited()
            with self.app.state.engine.connect() as db:
                original=list(db.execute(select(letters).order_by(letters.c.id)))
            self.assertIsNone(self.c.get(self.url).json()["report"])
            call.return_value="Only in independent guidance"
            generated=self.c.post(self.url,json=consent).json()
            self.assertFalse(generated["cached"])
            messages,target=call.await_args.args
            self.assertEqual(messages,[{"role":"system","content":GUIDANCE},{"role":"user","content":self.body}])
            self.assertEqual(target.ref,self.guide["ref"])
            self.assertTrue(self.c.post(self.url,json=consent).json()["cached"])
            self.assertEqual(self.c.get(self.url).json()["report"]["notes"],call.return_value)
            self.assertIsNone(self.c.get(f"/api/study/{self.p}/{self.two}").json()["report"])
            with self.app.state.engine.connect() as db:
                self.assertEqual(original,list(db.execute(select(letters).order_by(letters.c.id))))
                self.assertNotIn(call.return_value,str(context(db,original[1])))
            self.disable()
            self.assertEqual(self.c.get(self.url).status_code,409)
            self.assertEqual(self.c.post(self.url,json=consent).status_code,409)
            self.post("letters", person=self.p, body="RP still works", request=str(uuid4()))
            self.assertIn("RP still works",self.c.get(f"/api/letters/{self.p}/page").text)
            again=self.enable()
            self.assertTrue(self.c.post(self.url,json=again).json()["cached"])
            call.assert_awaited_once()

    def test_changed_target_and_failed_guidance(self):
        consent=self.enable()
        with patch("app.study.compose", new_callable=AsyncMock,side_effect=TimeoutError("do not expose text")) as call:
            r=self.c.post(self.url,json=consent)
            self.assertEqual(r.status_code,502)
            self.assertNotIn("do not expose text",r.text)
            self.assertIsNone(self.c.get(self.url).json()["report"])
            self.post("providers",ref=self.guide["ref"],revision=self.guide["revision"],name="guide",model="changed",
                      base_url="http://127.0.0.1:1/v1")
            self.assertEqual(self.c.post(self.url,json=consent).status_code,409)
            call.assert_awaited_once()
            self.post("letters",person=self.p,body="Working after guidance failure",request=str(uuid4()))


    def test_disabling_during_call_discards_late_report(self):
        consent=self.enable()
        entered=threading.Event();finish=threading.Event()
        async def delayed(messages, target, **kwargs):
            entered.set()
            if not await asyncio.to_thread(finish.wait, 10):
                raise TimeoutError()
            return "Superseded guidance"
        with patch("app.study.compose",side_effect=delayed) as call, ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.c.post,self.url,json=consent)
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(self.c.post(self.url,json=consent).status_code,409)
                self.disable()
            finally:
                finish.set()
            self.assertEqual(pending.result(timeout=10).status_code,409)
            call.assert_awaited_once()
        self.enable()
        self.assertIsNone(self.c.get(self.url).json()["report"])
