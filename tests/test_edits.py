import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import make_app
from app.post import context, letters

ORIGIN="http://127.0.0.1:8765"


class CatalogEdits(unittest.TestCase):
    def test_world_identity_and_queued_settings_never_rewrite_mail(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,{
            "NEXT_DATA":root,"NEXT_MODEL":"fixture","NEXT_API_KEY":"fixture","NEXT_BASE_URL":"http://127.0.0.1:1/v1",
            "NEXT_DELAY":"86400"},clear=True):
            app=make_app()
            with TestClient(app,base_url=ORIGIN,headers={"Origin":ORIGIN}) as c:
                def cat():return c.get("/api/catalog").json()
                c.headers["X-Mailbox-ID"]=cat()["mailbox"]
                def post(path,**v):
                    r=c.post("/api/"+path,json=v);self.assertEqual(r.status_code,200,r.text);return r.json()["id"]
                a=post("worlds",name="East",lore="Eastern",language="E",render="English")
                b=post("worlds",name="West",lore="Western",language="W",render="Japanese")
                one=post("people",world=a,name="Ana",persona="First musician")
                two=post("people",world=b,name="Ana",persona="Second musician")
                for pid,body in [(one,"Synthetic original"),(two,"Other original")]:
                    post("letters",person=pid,body=body,request=str(uuid4()))
                old_world=cat()["worlds"][0];old_pal=cat()["people"][0]
                new_world={**old_world,"name":"East Harbor","identity":"Published harbor visitor"}
                post(f"worlds/{a}",before=old_world,value=new_world)
                new_pal={**old_pal,"name":"Ana East","persona":"New musician persona"}
                post(f"people/{one}",before=old_pal,value=new_pal)
                self.assertEqual(c.post(f"/api/worlds/{a}",json={"before":old_world,"value":old_world}).status_code,409)
                self.assertEqual(c.post(f"/api/people/{one}",json={"before":old_pal,"value":old_pal}).status_code,409)
                self.assertEqual(c.post(f"/api/people/{one}",json={"before":new_pal,"value":{**new_pal,"world":b}}).status_code,422)
                with app.state.engine.connect() as db:
                    first,second=db.execute(select(letters).order_by(letters.c.id)).all()
                    msgs=context(db,first);self.assertIn("Published harbor visitor",msgs[0]["content"])
                    self.assertIn("New musician persona",msgs[0]["content"])
                    self.assertEqual(msgs[-1]["content"],"Synthetic original")
                    self.assertNotIn("Published harbor visitor",str(context(db,second)))
                    self.assertEqual(first.body,"Synthetic original")
                    self.assertEqual(second.body,"Other original")
                self.assertEqual(cat()["worlds"][1]["identity"],"")
            with TestClient(make_app(),base_url=ORIGIN) as c:
                catalog=c.get("/api/catalog").json()
                self.assertEqual(catalog["worlds"][0]["identity"],"Published harbor visitor")
                self.assertEqual(catalog["people"][0]["name"],"Ana East")
