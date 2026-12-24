import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from app.main import make_app
from app.post import letters, context

origin = "http://127.0.0.1:8765"


class TestMail(unittest.TestCase):
    def test_people_and_worlds(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"NEXT_DATA":root,"NEXT_DELAY":"300","NEXT_MODEL":"test","NEXT_API_KEY":"test","NEXT_BASE_URL":"http://127.0.0.1:1/v1"}, clear=True):
            app = make_app()
            with TestClient(app,base_url=origin,headers={"origin":origin}) as c:
                c.headers["X-Mailbox-ID"] = c.get("/api/catalog").json()["mailbox"]
                def add(route, **params):
                    response = c.post("/api/"+route,json=params)
                    self.assertEqual(response.status_code,200,response.text)
                    return response.json()["id"]
                ids=[]
                for city in ["East","West"]:
                    w=add("worlds",name=city,lore=city,language="Common",render="English")
                    for role in ["pianist","baker"]:
                        ids.append(add("people",world=w,name="Ana",persona=role))
                letter=dict(person=ids[0],body="Secret",request=str(uuid4()))
                self.assertEqual(add("letters",**letter),add("letters",**letter))
                self.assertEqual(c.post("/api/letters",json={**letter,"body":"X"}).status_code,409)
                self.assertEqual(c.post("/api/letters",json={**letter,"person":ids[1]}).status_code,409)
                self.assertEqual(c.post("/api/letters",json=letter,headers={"origin":"http://other"}).status_code,403)
                for person in ids[1:]:
                    self.assertEqual(c.get(f"/api/letters/{person}/page").json()["rows"],[])
                add("letters",person=ids[-1],body="New",request=str(uuid4()))
                with app.state.engine.connect() as db:
                    messages=context(db,db.execute(letters.select().where(letters.c.person==ids[-1])).one())
                    self.assertIn("West",str(messages))
                    self.assertNotIn("Secret",str(messages))
                    self.assertNotIn("East",str(messages))
            with TestClient(make_app(),base_url=origin) as c:
                c.headers["X-Mailbox-ID"] = c.get("/api/catalog").json()["mailbox"]
                self.assertEqual(len(c.get(f"/api/letters/{ids[0]}/page").json()["rows"]),1)

    def test_unconfigured_mailbox(self):
        with tempfile.TemporaryDirectory() as root:
            for env in ({}, {"NEXT_MODEL":"test"}, {"NEXT_API_KEY":"test"}):
                with patch.dict(os.environ, {"NEXT_DATA":root, **env}, clear=True):
                    with TestClient(make_app(),base_url=origin,headers={"origin":origin}) as c:
                        c.headers["X-Mailbox-ID"] = c.get("/api/catalog").json()["mailbox"]
                        self.assertFalse(c.get("/api/catalog").json()["configured"])
                        self.assertEqual(c.get("/api/catalog").json()["worlds"],[])
                        self.assertEqual(c.get("/api/catalog").json()["people"],[])
                        data = {"person":1, "body":"Letter", "request":str(uuid4())}
                        self.assertEqual(c.post("/api/letters", json=data).status_code,503)
                        self.assertEqual(c.post("/api/retry/1",json={}).status_code,503)
                        self.assertEqual(c.get("/api/letters/1/page").json()["rows"],[])

    def test_provider_failure_preserves_only_original(self):
        import asyncio
        from app.post import step
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {
            "NEXT_DATA":root, "NEXT_MODEL":"test", "NEXT_API_KEY":"test", "NEXT_DELAY":"3600"
        }, clear=True):
            app = make_app()
            with TestClient(app, base_url=origin, headers={"origin": origin}) as c:
                c.headers["X-Mailbox-ID"] = c.get("/api/catalog").json()["mailbox"]
                w = c.post("/api/worlds", json=dict(name="A", lore="B", language="C", render="D")).json()
                p = c.post("/api/people", json=dict(world=w["id"], name="Ana", persona="Musician")).json()
                sent = c.post("/api/letters", json=dict(person=p["id"], body="Hello", request=str(uuid4()))).json()
                with patch("app.post.compose", side_effect=TimeoutError):
                    with app.state.engine.begin() as db:
                        db.execute(letters.update().values(due=0))
                    asyncio.run(step(app.state.engine, 0))
                rows = c.get(f"/api/letters/{p['id']}/page").json()["rows"]
                self.assertEqual([(r["id"], r["status"]) for r in rows], [(sent["id"], "failed")])
