"""Synthetic API and context acceptance for M3; no provider, no existing mailbox."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from app.main import make_app
from app.creative import enrich_context, convert

class Creative(unittest.TestCase):
    def setUp(self):
        db=tempfile.TemporaryDirectory();self.addCleanup(db.cleanup)
        env=patch.dict(os.environ,{"NEXT_DATA":db.name},clear=True);env.start();self.addCleanup(env.stop)
        self.app=make_app()
        self.c=TestClient(self.app,base_url="http://127.0.0.1:8765",headers={"Origin":"http://127.0.0.1:8765"})
        self.c.__enter__(); self.addCleanup(self.c.__exit__,None,None,None)
        self.c.headers["X-Mailbox-ID"]=self.c.get("/api/catalog").json()["mailbox"]
        self.east=self.create("East");self.west=self.create("West")
    def create(self,name):
        return self.c.post("/api/worlds",json=dict(name=name,lore="Synthetic",language="Common",render="English")).json()["id"]
    def payload(self,kind,src,world,person=None,**extra):
        return dict(kind=kind,source=json.dumps(src),world=world,person=person,**extra)
    def commit(self,d):
        x=self.c.post("/api/creative/apply",json={**d,"request":str(uuid4())});self.assertEqual(x.status_code,200,x.text);return x.json()["person"]
    def test_card_preview_independent_instances_and_literal_extensions(self):
        src={"spec":"chara_card_v2","data":{"name":"Jin","description":"{{char}} of {{world}}, {{user}}",
             "first_mes":"NEVER seed a letter","extensions":{"script":"arbitrary ignored text"},
             "character_book":{"entries":[{"keys":["bell"],"content":"Bookshelf {{opaque::value}}","enabled":True}]}}}
        d=self.payload("card",src,self.east);pv=self.c.post("/api/creative/preview",json=d).json()
        self.assertEqual(pv["card"]["persona"],"描述：Jin of East, 地球笔友")
        self.assertTrue(any("extensions" in x for x in pv["notes"]))
        self.assertTrue(any("{{opaque::value}}" in x for x in pv["notes"]))
        self.assertEqual(self.c.get("/api/catalog").json()["people"],[])
        key=str(uuid4());x=self.c.post("/api/creative/apply",json={**d,"request":key}).json()
        self.assertEqual(x,self.c.post("/api/creative/apply",json={**d,"request":key}).json())
        self.assertEqual(self.c.post("/api/creative/apply",json={**d,"world":self.west,"request":key}).status_code,409)
        p=x["person"]; other=self.commit(self.payload("card",{"name":"Jin","description":"West only"},self.west))
        self.assertNotEqual(p,other)
        for i in (p,other):self.assertEqual(self.c.get(f"/api/letters/{i}").json(),[])
        msgs=[{"role":"system","content":"Base"},{"role":"user","content":"Bell"}]
        with self.app.state.engine.connect() as conn:
            extras=enrich_context(conn,p,msgs)
            self.assertIn("Bookshelf {{opaque::value}}",extras[1]["content"])
            self.assertEqual(enrich_context(conn,other,msgs),msgs)
            silent=[msgs[0],{"role":"user","content":"unrelated"}]
            self.assertEqual(enrich_context(conn,p,silent),silent)
        self.assertNotIn("arbitrary ignored text",json.dumps(pv))
    def test_preset_order_depth_budget_remove_and_no_cross_binding(self):
        p=self.commit(self.payload("card",{"name":"Jin","description":"East only"},self.east))
        src={"prompts":[{"identifier":"near","content":"near","injection_position":1,"injection_depth":0},
                        {"identifier":"first","content":"A"},{"identifier":"second","content":"B"},
                        {"identifier":"huge","content":"x"*6001},{"identifier":"off","content":"skipped"}],
             "prompt_order":[{"order":[{"identifier":k,"enabled":k!="off"} for k in ["second","first","near","huge","off"]]}]}
        d=self.payload("preset",src,self.east,p,budget=6)
        self.assertEqual(self.c.post("/api/creative/preview",json={**d,"world":self.west}).status_code,404)
        self.commit(d)
        msgs=[dict(role="system",content="Base"),dict(role="assistant",content="past"),dict(role="user",content="latest")]
        with self.app.state.engine.connect() as conn:
            out=enrich_context(conn,p,msgs)
        self.assertEqual(len(out),5);self.assertTrue(out[1]["content"].endswith("B\nA"))
        self.assertTrue(out[3]["content"].endswith("near"));self.assertEqual(out[-1],msgs[-1])
        self.assertEqual(self.c.get(f"/api/creative/{p}").json()["assets"],[{"kind":"preset","count":4}])
        self.assertEqual(self.c.post(f"/api/creative/{p}/remove/preset",json={}).status_code,200)
        with self.app.state.engine.connect() as conn:self.assertEqual(enrich_context(conn,p,msgs),msgs)
    def test_invalid_oversize_or_ambiguous_json_rejected(self):
        for src in ('{"name":"A","name":"B"}', '[]','{"entries":NaN}',"["*2000+"]"*2000, "x"*262145):
            with self.assertRaises(ValueError):convert("book",src)
        for d in ({"entries":[{"keys":[],"content":"never"}]},
                  {"entries":[{"keys":["x"],"content":"never","use_regex":True}]}):
            skipped=convert("book",json.dumps(d))
            self.assertFalse(skipped["applicable"]);self.assertTrue(skipped["notes"])
