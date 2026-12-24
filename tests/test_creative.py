"""Synthetic API and context acceptance for M3; no provider, no existing mailbox."""
import hashlib
import json
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from app.main import make_app
from app.creative import enrich_context, convert, MAX_BYTES, MAX_PERSONA, MAX_ENTRIES, MAX_KEYS, MAX_KEY_LENGTH, assets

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
    def test_repository_real_size_fixtures_import_without_automatic_content(self):
        folder=Path(__file__).resolve().parent/"fixtures"/"creative"
        expected=[
            ("main_rudeus-greyrat-c4949122675e_spec_v2.json",22335,
             "31e0e12beb05dd4cee6157ff30add85fb0e5e189d3e60150802ca883c148de97"),
            ("Mushoku Tensei Jobless Reincarnation✨.json",779112,
             "aaa368e36060c8811b6de37ecd132f72a346e3fb5715bebdc56bfa331707f657")]
        sources=[]
        for filename,length,digest in expected:
            raw=(folder/filename).read_bytes()
            self.assertEqual(len(raw),length)
            self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
            sources.append(raw.decode("utf-8"))
        card=dict(kind="card",source=sources[0],world=self.east)
        self.assertEqual(self.c.get("/api/catalog").json()["people"],[])
        preview=self.c.post("/api/creative/preview",json=card)
        self.assertEqual(preview.status_code,200)
        plan=preview.json()
        self.assertEqual(len(plan["card"]["persona"]),16176)
        self.assertEqual(self.c.get("/api/catalog").json()["people"],[])
        p=self.commit(card)
        record=next(x for x in self.c.get("/api/catalog").json()["people"] if x["id"]==p)
        self.assertTrue(all(record[k]==plan["card"][k] for k in ("name","persona")))
        other=self.commit(self.payload("card",{"name":"Independent fixture","description":"No shared book"},self.west))
        before=self.c.get(f"/api/creative/{p}").json()
        book=dict(kind="book",source=sources[1],world=self.east,person=p,budget=6000)
        preview=self.c.post("/api/creative/preview",json=book)
        self.assertEqual(preview.status_code,200)
        plan=preview.json()
        self.assertEqual(plan["summary"]["book_total"],320)
        self.assertEqual(plan["summary"]["book_accepted"],314)
        self.assertEqual(plan["summary"]["entries_over_budget"],18)
        self.assertEqual(sum("secondary" in x for x in plan["entries"]),52)
        self.assertEqual(self.c.get(f"/api/creative/{p}").json(),before)
        self.assertEqual(self.commit(book),p)
        self.assertEqual(self.c.get(f"/api/creative/{p}").json()["assets"],[{"kind":"book","count":314}])
        self.assertEqual(self.c.get(f"/api/creative/{other}").json()["assets"],[])
        # Trigger a bounded selection of resource keywords with test-only
        # messages; the original source and normalized stored entries are exact.
        keywords=" ".join(x["keys"][0] for x in plan["entries"] if x["keys"])[:12000]
        msgs=[{"role":"system","content":"Base fixture"},{"role":"user","content":keywords}]
        with self.app.state.engine.connect() as conn:
            stored=json.loads(conn.execute(assets.select().where(assets.c.person==p,assets.c.kind=="book")).one().data)
            self.assertTrue(stored["entries"]==plan["entries"])
            self.assertEqual(stored["budget"],6000)
            out=enrich_context(conn,p,msgs)
            self.assertEqual(enrich_context(conn,other,msgs),msgs)
        self.assertEqual(out[0],msgs[0])
        self.assertEqual(out[-1],msgs[-1])
        injected=[x["content"].split("\n",1)[1] for x in out[1:-1]]
        self.assertTrue(injected)
        self.assertLessEqual(sum(map(len,injected)),6000)
        self.assertEqual(self.c.get(f"/api/letters/{p}/page").json()["rows"],[])
        self.assertEqual(self.c.get(f"/api/letters/{other}/page").json()["rows"],[])
        self.assertIsNone(self.app.state.worker)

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
        for i in (p,other):self.assertEqual(self.c.get(f"/api/letters/{i}/page").json()["rows"],[])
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
        for src in ('{"name":"A","name":"B"}', '[]','{"entries":NaN}',"["*2000+"]"*2000, "x"*(MAX_BYTES+1)):
            with self.assertRaises(ValueError):convert("book",src)
        for d in ({"entries":[{"keys":[],"content":"never"}]},
                  {"entries":[{"keys":["x"],"content":"never","use_regex":True}]}):
            skipped=convert("book",json.dumps(d))
            self.assertFalse(skipped["applicable"]);self.assertTrue(skipped["notes"])

    def test_large_card_edit_and_book_without_expanding_runtime_budget(self):
        desc="D"*15155
        scenario="S"*1042
        d=self.payload("card",{"name":"Large","description":desc,"scenario":scenario},self.east)
        p=self.commit(d)
        prior=next(x for x in self.c.get("/api/catalog").json()["people"] if x["id"]==p)
        self.assertEqual(prior["persona"],"描述："+desc+"\n背景："+scenario)
        before={k:prior[k] for k in ("name","world","persona")}
        self.assertEqual(self.c.post(f"/api/people/{p}",json={"before":before,"value":{**before,"name":"Edited"}}).status_code,200)
        self.assertEqual(self.c.post(f"/api/people/{p}",json={"before":{**before,"name":"Edited"},"value":{**before,"persona":"x"*(MAX_PERSONA+1)}}).status_code,422)
        base={"constant":True,"content":"a"*3000}
        entries=[{"key":["K"*195+str(i) for i in range(163)],"content":"match","order":-2},
                 {"constant":True,"content":"B"*8402,"order":-1},
                 {"constant":True,"content":" C "*1000,"order":0},
                 {"key":["K"],"content":"never conditional","selective":True,"keysecondary":["missing"]}]
        entries.extend(base.copy() for _ in range(316))
        src={"entries":entries}
        d=self.payload("book",src,self.east,p)
        self.assertGreater(len(d["source"].encode()),262144)
        # Fit just below the 1 MiB bound; full content is persisted.
        self.assertLess(len(d["source"].encode()),MAX_BYTES)
        pv=self.c.post("/api/creative/preview",json=d)
        self.assertEqual(pv.status_code,200)
        plan=pv.json()
        self.assertEqual(plan["summary"]["book_total"],320)
        self.assertEqual(plan["summary"]["book_accepted"],320)
        self.assertEqual(plan["summary"]["entries_over_budget"],1)
        self.assertEqual(len(plan["entries"][0]["keys"]),163)
        self.assertEqual(plan["entries"][1]["text"],"B"*8402)
        self.assertEqual(plan["entries"][2]["text"]," C "*1000)
        self.commit(d)
        msgs=[{"role":"system","content":"Base"},{"role":"user","content":"K"}]
        with self.app.state.engine.connect() as conn:
            stored=json.loads(conn.execute(assets.select().where(assets.c.person==p)).one().data)["entries"]
            self.assertEqual(stored,plan["entries"])
            out=enrich_context(conn,p,msgs)
        self.assertEqual(out[0],msgs[0]);self.assertEqual(out[-1],msgs[-1])
        text="".join(x["content"].split("\n",1)[1] for x in out[1:-1])
        self.assertNotIn("B",text);self.assertNotIn("never conditional",text)
        self.assertLessEqual(len(text.replace("\n","")),6000)
        for bad in ({"entries":[base]*(MAX_ENTRIES+1)},
                    {"entries":[{"key":["x"]*(MAX_KEYS+1),"content":"x"}]},
                    {"entries":[{"key":["x"*(MAX_KEY_LENGTH+1)],"content":"x"}]}):
            with self.assertRaises(ValueError):convert("book",json.dumps(bad))

    def test_explicit_unsupported_activation_never_broadens(self):
        entries=[{"key":["trigger"],"content":"excluded","characterFilter":{"names":["Another"]}},
                 {"key":["trigger"],"content":"excluded","caseSensitive":True},
                 {"key":["trigger"],"content":"excluded","matchWholeWords":True},
                 {"key":["trigger"],"content":"excluded","scanDepth":0},
                 {"key":["trigger"],"content":"excluded","scanDepth":3},
                 {"key":["trigger"],"content":"excluded","selective":True,"keysecondary":["other"],"selectiveLogic":99},
                 {"key":["trigger"],"content":"excluded","probability":0},
                 {"key":["trigger"],"content":"kept","scanDepth":None,"caseSensitive":None,"matchWholeWords":None}]
        p=convert("book",json.dumps({"entries":entries}))
        self.assertEqual(p["summary"]["book_accepted"],1)
        self.assertEqual(sum(p["summary"]["skipped"].values()),7)
        self.assertEqual(p["entries"][0]["text"],"kept")

    def test_four_secondary_modes(self):
        p=self.commit(self.payload("card",{"name":"Jin","description":"Test"},self.east))
        entries=[{"key":["primary"],"keysecondary":["red","blue"],"selective":True,"selectiveLogic":i,
                  "content":"mode"+str(i)} for i in range(4)]
        self.commit(self.payload("book",{"entries":entries},self.east,p))
        for text,want in (("primary",["mode1","mode2"]),("primary red",["mode0","mode1"]),
                          ("primary red blue",["mode0","mode3"]),("red blue",[])):
            msgs=[{"role":"system","content":"Base"},{"role":"user","content":text}]
            with self.app.state.engine.connect() as conn: out=enrich_context(conn,p,msgs)
            got=[word for word in ("mode0","mode1","mode2","mode3") if any(word in m["content"] for m in out[1:-1])]
            self.assertEqual(got,want)
