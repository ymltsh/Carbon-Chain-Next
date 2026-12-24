"""Paged inbox preserves legacy API, visibility and selected older letter metadata."""
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import make_app
from app.post import letters, failures

class InboxPages(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,{"NEXT_DATA":tmp.name,"NEXT_PORT":"8765"},clear=True)
        env.start();self.addCleanup(env.stop)
        app=make_app();self.db=app
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"Origin":"http://127.0.0.1:8765"})
        self.c.__enter__();self.addCleanup(self.c.__exit__,None,None,None)
        self.c.headers["X-Mailbox-ID"]=self.c.get("/api/catalog").json()["mailbox"]
        w=self.post("worlds",dict(name="Synthetic W",lore="Synthetic",language="X",render="English"))["id"]
        self.a=self.post("people",dict(world=w,name="A",persona="Synthetic"))["id"]
        self.b=self.post("people",dict(world=w,name="B",persona="Synthetic"))["id"]
        with app.state.engine.begin() as db:
            self.old=db.execute(letters.insert().values(person=self.a,body="old "+'A'*1000,status="queued",sent=1,due=1)).lastrowid
            self.late=db.execute(letters.insert().values(person=self.a,body="late arrival",status="incoming",sent=2,due=2**31)).lastrowid
            db.execute(letters.insert(),[dict(person=self.a,body="synthetic "+str(i)+" "+"B"*11000,status="answered",sent=3,due=3) for i in range(99)])
            self.foreign=db.execute(letters.insert().values(person=self.b,body="foreign fixture",status="answered",sent=1,due=1)).lastrowid

    def post(self,path,data):
        r=self.c.post("/api/"+path,json=data);r.raise_for_status();return r.json()
    def test_page_conditional_and_old_status_late_arrival(self):
        path=f"/api/letters/{self.a}/page?offset=0&selected={self.old}"
        r=self.c.get(path); self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["total"],100);self.assertEqual(len(r.json()["rows"]),50)
        self.assertEqual(r.json()["selected"]["id"],self.old)
        self.assertNotIn("body",r.json()["rows"][0]);self.assertLessEqual(len(r.json()["rows"][0]["preview"]),60)
        self.assertEqual(r.headers["Cache-Control"],"no-store")
        tag=r.headers["ETag"]
        self.assertEqual(self.c.get(path,headers={"If-None-Match":tag}).status_code,304)
        self.assertEqual(self.c.get(f"/api/letters/{self.a}/{self.late}").status_code,404)
        self.assertEqual(self.c.get(f"/api/letters/{self.a}/{self.foreign}").status_code,404)
        detail=self.c.get(f"/api/letters/{self.a}/{self.old}")
        self.assertEqual(detail.headers["Cache-Control"],"no-store")
        self.assertEqual(detail.json()["body"],"old "+'A'*1000)
        with self.db.state.engine.begin() as db:
            db.execute(letters.update().where(letters.c.id==self.old).values(status="failed"))
            db.execute(failures.insert().values(letter=self.old,category="interrupted"))
        r=self.c.get(path,headers={"If-None-Match":tag});self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["selected"]["failure"],"interrupted")
        older=f"/api/letters/{self.a}/page?offset=50&selected={self.old}"
        before=self.c.get(older)
        self.assertNotIn(self.late,[l["id"] for l in before.json()["rows"]])
        with self.db.state.engine.begin() as db:
            db.execute(letters.update().where(letters.c.id==self.late).values(due=int(time.time())-1))
        after=self.c.get(older,headers={"If-None-Match":before.headers["ETag"]})
        self.assertEqual(after.status_code,200)
        self.assertIn(self.late,[l["id"] for l in after.json()["rows"]])
        self.assertEqual(after.json()["total"],101)
        self.assertEqual(self.c.get(f"/api/letters/{self.a}/{self.late}").json()["body"],"late arrival")
        legacy=self.c.get(f"/api/letters/{self.a}").json()
        self.assertEqual(len(legacy),101);self.assertIn("body",legacy[0])
        self.assertEqual(self.c.get(f"/api/letters/{self.a}/page?selected={self.foreign}").json()["selected"],None)
