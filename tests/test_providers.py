import asyncio
import json
import httpx
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import make_app
from app.post import letters, step
from app.providers import bound

ORIGIN="http://127.0.0.1:8765"


class ProviderRoutes(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,{"NEXT_DATA":self.tmp.name,"NEXT_DELAY":"86400"},clear=True)
        self.env.start();self.addCleanup(self.env.stop)
        # The tests drive the real delivery step explicitly; the background
        # task must never race that step or make an unpatched request.
        async def idle(*args):await asyncio.Event().wait()
        muted=patch("app.main.worker",idle);muted.start();self.addCleanup(muted.stop)
        self.app=make_app()
        self.client=TestClient(self.app,base_url=ORIGIN,headers={"Origin":ORIGIN})
        self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
        self.client.headers["X-Mailbox-ID"]=self.client.get("/api/catalog").json()["mailbox"]
        self.world=self.post("worlds",name="Synthetic",lore="Fixture",language="Common",render="English")["id"]
        self.person=self.post("people",world=self.world,name="One",persona="Fixture")["id"]

    def post(self,route,**payload):
        r=self.client.post("/api/"+route,json=payload)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def settings(self):
        return self.client.get("/api/settings").json()

    def save(self, name, **kwargs):
        return self.post("providers", **{"name":name,"model":"model","base_url":"http://127.0.0.1:1/v1",
                                          "key":"fixture-key-"+name,**kwargs})["ref"]

    def meta(self,ref):
        return next(p for p in self.settings()["providers"] if p["ref"]==ref)

    def send(self,body):
        return self.post("letters",person=self.person,body=body,request=str(uuid4()))["id"]

    def memory_route(self, ref, person=None):
        scope = "default" if person is None else f"person:{person}"
        state = self.settings()["memory"].get(scope, {})
        revision = None if ref in ("off","inherit") else self.meta(ref)["revision"]
        self.post("memory-model", person=person, version=state.get("version","initial"),
                  ref=ref, revision=revision)

    def deliver(self, outputs):
        model=AsyncMock(side_effect=outputs)
        with self.app.state.engine.begin() as db:
            db.execute(letters.update().where(letters.c.status=="queued").values(due=1))
        with patch("app.post.compose",model):
            self.assertTrue(asyncio.run(step(self.app.state.engine,0)))
        return model

    def test_chat_and_memory_openai_wire_format(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        calls=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path,data["model"],self.headers.get("Authorization")))
                answer = ("A friendly letter" if data["model"]=="chat" else
                          '{"memories":[{"kind":"heard","text":"concert"}]}')
                payload=json.dumps({"id":"offline","model":data["model"],"object":"chat.completion",
                    "created":0,"choices":[{"index":0,"finish_reason":"stop",
                    "message":{"role":"assistant","content":answer}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            url=f"http://127.0.0.1:{server.server_port}/v1"
            rp=self.save("RP",model="chat",base_url=url)
            small=self.save("M",model="memory",base_url=url)
            self.post("bindings",ref=rp)
            self.memory_route(small)
            uid=str(uuid4())
            for _ in range(2):
                self.post("letters",person=self.person,body="concert",request=uid)
            with self.app.state.engine.begin() as db:
                db.execute(letters.update().values(due=1))
            self.assertTrue(asyncio.run(step(self.app.state.engine,0)))
            self.assertFalse(asyncio.run(step(self.app.state.engine,0)))
            self.assertEqual(calls,[("/v1/chat/completions","chat","Bearer fixture-key-RP"),
                                    ("/v1/chat/completions","memory","Bearer fixture-key-M")])
            info=self.client.get(f"/api/agency/{self.person}").json()
            self.assertEqual(info["notes"][0]["text"],"concert")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_memory_model_is_optional_pinned_and_distinct(self):
        rp=self.save("RP",model="chat")
        memory=self.save("Memory",model="small")
        self.post("bindings",ref=rp)
        self.send("not authorized for memory")
        self.memory_route(memory)
        self.assertEqual(self.deliver(["early reply"]).await_count,1)
        self.send("a violin")
        model=self.deliver(["a reply",json.dumps(dict(memories=[dict(kind="heard",text="violin memory")]))])
        self.assertEqual([c.args[1].model for c in model.await_args_list],["chat","small"])
        data=json.loads(model.await_args_list[1].args[0][1]["content"])
        self.assertEqual(data,dict(letter="a violin",reply="a reply",prior=[],action="write"))
        self.assertNotIn("fixture-key",str(self.settings()))
        self.send("violin again")
        model=self.deliver(["next reply",TimeoutError()])
        self.assertIn("violin memory",str(model.await_args_list[0].args[0]))
        self.assertEqual(model.await_count,2)
        info=self.client.get(f"/api/agency/{self.person}").json()
        self.assertEqual([r["text"] for r in info["notes"]],["violin memory"])
        self.assertEqual([j["status"] for j in info["memory_jobs"]],["timeout","done"])
        with self.app.state.engine.connect() as db:
            self.assertEqual(len(db.execute(select(letters).where(letters.c.status=="answered")).all()),3)
        with patch("app.post.compose",AsyncMock()) as no_retry:
            self.assertFalse(asyncio.run(step(self.app.state.engine,0)))
            no_retry.assert_not_awaited()

    def test_memory_override_revision_and_late_result(self):
        rp=self.save("RP")
        memory=self.save("Memory")
        self.post("bindings",ref=rp)
        self.memory_route(memory)
        self.memory_route("off",self.person)
        self.send("no extra")
        self.assertEqual(self.deliver(["reply"]).await_count,1)
        self.memory_route("inherit",self.person)
        self.send("old revision")
        revision=self.meta(memory)["revision"]
        self.save("Memory",ref=memory,model="new",revision=revision)
        self.assertEqual(self.deliver(["reply"]).await_count,1)
        self.memory_route(memory)
        self.send("cancel in flight")
        async def respond(messages,profile,**kw):
            if profile.ref==rp:return "reply"
            self.memory_route("off")
            return '{"memories":[{"kind":"heard","text":"drop me"}]}'
        self.assertEqual(self.deliver(respond).await_count,2)
        self.assertEqual(self.client.get(f"/api/agency/{self.person}").json()["notes"],[])

    def test_memory_cannot_act_or_duplicate_autonomous_records(self):
        rp=self.save("RP")
        memory=self.save("Memory")
        self.post("bindings",ref=rp)
        self.memory_route(memory,self.person)
        self.post(f"agency/{self.person}/settings",mode="on",version="initial",ref=rp,
                  revision=self.meta(rp)["revision"],daily_limit=4,heartbeat_hours=1)
        self.send("letter")
        decision='{"action":"write","body":"hello","diary":"private","memories":[{"kind":"heard","text":"duplicate"}]}'
        model=self.deliver([decision,'{"memories":[{"kind":"heard","text":"specialist"}]}'])
        self.assertNotIn("private",str(model.await_args_list[1].args[0]))
        self.send("more")
        self.deliver(['{"action":"silence"}','{"action":"write","body":"bad","memories":[]}'])
        info=self.client.get(f"/api/agency/{self.person}").json()
        self.assertEqual({n["text"] for n in info["notes"]},{"private","specialist"})
        self.assertEqual(info["spent"],2)
        with self.app.state.engine.connect() as db:
            self.assertEqual(db.scalars(select(letters.c.body).where(letters.c.status=="incoming")).all(),["hello"])

    def test_versions_secrets_precedence_and_worker(self):
        self.assertIsNone(self.app.state.worker)
        a=self.save("A")
        task=self.app.state.worker
        self.assertIsNotNone(task)
        b=self.save("B")
        self.assertIs(task,self.app.state.worker)
        self.assertNotIn("fixture-key",str(self.settings()))
        self.assertNotIn("secret",str(self.client.get("/api/catalog").json()))
        self.post("bindings",ref=a)
        n1=self.send("synthetic old route")
        self.post("bindings",person=self.person,ref=b)
        n2=self.send("synthetic override")
        self.post("bindings",ref="none")
        with self.app.state.engine.connect() as db:
            self.assertEqual((bound(db,n1).ref,bound(db,n2).ref),(a,b))
        rev=self.meta(a)["revision"]
        changed=self.save("A",ref=a,revision=rev,base_url="http://127.0.0.1:2/v1",key=None)
        self.assertFalse(self.meta(changed)["has_key"])
        self.assertNotEqual(self.meta(changed)["revision"],rev)
        self.assertEqual(self.client.post("/api/providers",json=dict(ref=a,revision=rev,name="stale",
            model="model",base_url="http://127.0.0.1:1",key="fixture-key")).status_code,409)
        with self.app.state.engine.begin() as db:
            db.execute(letters.update().where(letters.c.id==n1).values(due=0))
        with patch("app.post.compose",AsyncMock(side_effect=AssertionError("no provider calls"))) as model:
            asyncio.run(step(self.app.state.engine,60))
            model.assert_not_awaited()
        rows=self.client.get(f"/api/letters/{self.person}/page").json()["rows"][::-1]
        self.assertTrue(rows[0]["needs_route"])
        self.assertEqual(rows[0]["status"],"paused_provider")
        self.assertEqual(self.client.post(f"/api/reroute/{n1}",json={"ref":a,"revision":rev}).status_code,409)
        self.post(f"reroute/{n1}",ref=b,revision=self.meta(b)["revision"])
        with self.app.state.engine.connect() as db:
            self.assertEqual(bound(db,n1).ref,b)
        self.post("providers/"+b+"/delete",revision=self.meta(b)["revision"])
        self.assertFalse(self.app.state.gate.is_set())
        self.assertIs(task,self.app.state.worker)
        self.assertFalse(self.client.get("/api/catalog").json()["people"][0]["configured"])

    def test_original_text_and_idempotent_replay_do_not_change_route(self):
        a=self.save("A");b=self.save("B");self.post("bindings",ref=a)
        original="  Synthetic original.\n "
        data=dict(person=self.person,body=original,request=str(uuid4()))
        first=self.post("letters",**data)["id"]
        self.post("bindings",ref=b)
        self.assertEqual(self.post("letters",**data)["id"],first)
        self.assertEqual(self.client.post("/api/letters",json={**data,"body":original.strip()}).status_code,409)
        with self.app.state.engine.connect() as db:
            self.assertEqual(bound(db,first).ref,a)
        self.assertEqual(self.client.get(f"/api/letters/{self.person}/page").json()["rows"][0]["preview"],original)

    def assert_paused_history_isolated(self, *, delete):
        a=self.save("A");b=self.save("B");self.post("bindings",ref=a)
        first=self.send("isolated-alpha-original")
        self.post("creative/apply",kind="book",world=self.world,person=self.person,
                  source=json.dumps({"entries":[{"key":["isolated-alpha-original"],
                                                "content":"fixture-worldbook-match"}]}),request=str(uuid4()))
        if delete:
            self.post(f"providers/{a}/delete",revision=self.meta(a)["revision"])
        else:
            self.save("A",ref=a,revision=self.meta(a)["revision"],model="new-version",key=None)
        self.post("bindings",ref=b)
        second=self.send("beta-original")
        with self.app.state.engine.begin() as db:
            db.execute(letters.update().where(letters.c.id.in_([first,second])).values(due=0))
        model=AsyncMock(side_effect=["beta reply","alpha reply"])
        with patch("app.post.compose",model):
            self.assertTrue(asyncio.run(step(self.app.state.engine,60)))
            model.assert_not_awaited()
            self.assertTrue(asyncio.run(step(self.app.state.engine,60)))
            model.assert_awaited_once()
            msgs,target=model.await_args.args
            self.assertEqual(target.ref,b)
            self.assertNotIn("isolated-alpha-original",str(msgs))
            self.assertNotIn("fixture-worldbook-match",str(msgs))
            self.assertIn("beta-original",str(msgs))
            rows=self.client.get(f"/api/letters/{self.person}/page").json()["rows"][::-1]
            self.assertEqual((rows[0]["preview"],rows[0]["status"]),("isolated-alpha-original","paused_provider"))
            self.post(f"reroute/{first}",ref=b,revision=self.meta(b)["revision"])
            self.assertTrue(asyncio.run(step(self.app.state.engine,60)))
            self.assertFalse(asyncio.run(step(self.app.state.engine,60)))
            self.assertEqual(model.await_count,2)
            self.assertIn("isolated-alpha-original",str(model.await_args.args[0]))
            self.assertIn("fixture-worldbook-match",str(model.await_args.args[0]))
            self.assertIn("beta-original",str(model.await_args.args[0]))
            self.assertIn("beta reply",str(model.await_args.args[0]))
            with self.app.state.engine.connect() as db:
                self.assertEqual(db.scalars(select(letters.c.reply_to).where(letters.c.status=="incoming").order_by(letters.c.id)).all(),[second,first])

    def test_deleted_provider_does_not_leak_paused_history(self):
        self.assert_paused_history_isolated(delete=True)

    def test_changed_provider_revision_does_not_leak_paused_history(self):
        self.assert_paused_history_isolated(delete=False)

    def test_probe_uses_no_history_and_never_returns_key_or_output(self):
        a=self.save("A");self.post("bindings",ref=a);self.send("private synthetic history")
        with patch("app.main.compose",AsyncMock(return_value="sensitive output")) as probe:
            result=self.post("providers/"+a+"/test",revision=self.meta(a)["revision"])
            self.assertTrue(result["ok"])
            self.assertNotIn("sensitive",str(result))
            messages, profile=probe.await_args.args
            self.assertEqual(messages,[{"role":"user","content":"Connection test. Reply OK."}])
            self.assertEqual(profile.ref,a)
        self.assertEqual(len(self.client.get(f"/api/letters/{self.person}/page").json()["rows"]),1)
        with patch("app.main.compose",AsyncMock(side_effect=TimeoutError("fixture-key-A private details"))):
            self.assertEqual(self.post("providers/"+a+"/test",revision=self.meta(a)["revision"]),{"ok":False,"category":"timeout"})
        invalid=self.client.post("/api/providers",json=dict(name="x",model="y",base_url="http://example.com",
                                                           key="secret-test-value"))
        self.assertEqual(invalid.status_code,422);self.assertNotIn("secret-test-value",invalid.text)
        invalid=self.client.post("/api/providers",json=dict(name="",model="y",base_url="https://example.com",
                                                           key="secret-test-value"))
        self.assertEqual(invalid.status_code,422);self.assertNotIn("secret-test-value",invalid.text)

    def test_probe_allows_bounded_reasoning_tokens_without_retry(self):
        ref=self.save("reasoning");self.post("bindings",ref=ref)
        self.send("private synthetic history")
        rev=self.meta(ref)["revision"]
        calls=[]
        # Exercise the real compose/OpenAI client through an in-process mock
        # HTTP transport. The small legacy budget returns reasoning only;
        # a larger bounded budget leaves room for a visible completion.
        force_empty=False
        async def completion(request):
            payload=json.loads(request.content)
            calls.append(payload)
            empty=force_empty or payload["max_tokens"]<=8
            return httpx.Response(200,json={
                "id":"fixture","object":"chat.completion","created":0,"model":"model",
                "choices":[{"index":0,"finish_reason":"length" if empty else "stop",
                    "message":{"role":"assistant","reasoning_content":"private fixture reasoning",
                               "content":"" if empty else "OK"}}]})
        transport=httpx.MockTransport(completion)
        with patch.object(httpx.AsyncHTTPTransport,"handle_async_request",transport.handle_async_request):
            result=self.post(f"providers/{ref}/test",revision=rev)
            self.assertTrue(result["ok"],result)
            self.assertEqual(len(calls),1)
            self.assertEqual(calls[0]["max_tokens"],1024)
            self.assertEqual(calls[0]["messages"],[{"role":"user","content":"Connection test. Reply OK."}])
            self.assertNotIn("private",str(result))
            force_empty=True
            self.assertEqual(self.post(f"providers/{ref}/test",revision=rev),
                             {"ok":False,"category":"empty"})
            self.assertEqual(len(calls),2)

    def test_legacy_unbound_and_environment_rotation(self):
        # An old queued row may not be assigned to whatever happens to be configured first.
        self.save("A")
        with self.app.state.engine.begin() as db:
            legacy=db.execute(letters.insert().values(person=self.person,body="old fixture",status="queued",sent=0,due=0)).lastrowid
        with patch("app.post.compose",AsyncMock()) as model:
            asyncio.run(step(self.app.state.engine,1));model.assert_not_awaited()
        row=self.client.get(f"/api/letters/{self.person}/page").json()["rows"][0]
        self.assertEqual((row["id"],row["status"]),(legacy,"paused_provider"))
        from app.post import database
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"NEXT_MODEL":"m","NEXT_API_KEY":"key1"}):
            path=Path(tmp)/"post.db"
            def revision():
                from app.providers import profiles
                engine=database(path)
                try:
                    with engine.connect() as db:return profiles(db)["env"].revision
                finally:engine.dispose()
            v1=revision()
            self.assertEqual(revision(),v1)
            with patch.dict(os.environ,{"NEXT_API_KEY":"key2"}):self.assertNotEqual(revision(),v1)
