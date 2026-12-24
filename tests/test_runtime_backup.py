import asyncio
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.backup import new_snapshot, restore_snapshot
from app.main import make_app
from app.post import database, worlds, people, letters, step
from app.providers import providers, profiles, bind
from app.runtime import local_settings

ORIGIN="http://127.0.0.1:8765"
ROOT=Path(__file__).resolve().parents[1]


class Operations(unittest.TestCase):
    def test_backup_and_non_overwriting_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            live=root/"live";live.mkdir()
            with patch.dict(os.environ,{},clear=True):
                engine=database(live/"post.db")
            secret="random-test-value-not-for-backup"
            try:
                with engine.begin() as db:
                    db.execute(worlds.insert().values(name="Synthetic world",lore="test",language="C",render="English"))
                    db.execute(providers.insert().values(id="test",name="profile",model="m",base_url="http://127.0.0.1:1",
                                                       secret=secret,revision="r1"))
                snapshot=root/"snapshot";new_snapshot(live,snapshot)
                self.assertNotIn(secret.encode(),(snapshot/"post.db").read_bytes())
                self.assertFalse(json.loads((snapshot/"manifest.json").read_text())["includes_model_keys"])
                with self.assertRaises(FileExistsError):restore_snapshot(snapshot,live)
                restored=root/"new-dir";restore_snapshot(snapshot,restored)
                copy=database(restored/"post.db")
                try:
                    with copy.connect() as db:
                        self.assertEqual(db.scalar(select(worlds.c.name)),"Synthetic world")
                        self.assertEqual(db.scalar(select(providers.c.secret)),"")
                        self.assertNotEqual(db.scalar(select(providers.c.revision)),"r1")
                finally:copy.dispose()
                with engine.connect() as db:self.assertEqual(db.scalar(select(providers.c.secret)),secret)
                with (snapshot/"post.db").open("ab") as f:f.write(b"test-corruption")
                with self.assertRaises(ValueError):restore_snapshot(snapshot,root/"invalid")
            finally:engine.dispose()

    def test_restored_queue_never_reuses_old_env_profile(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"NEXT_MODEL":"fixture","NEXT_API_KEY":"fake-key",
                "NEXT_BASE_URL":"http://127.0.0.1:1/v1"},clear=True):
            root=Path(tmp);live=root/"live";live.mkdir()
            (live/"tls").mkdir();(live/"tls"/"fixture.pem").write_text("synthetic-certificate-marker")
            (live/"runtime.json").write_text("synthetic-password-marker")
            engine=database(live/"post.db")
            try:
                with engine.begin() as db:
                    w=db.execute(worlds.insert().values(name="W",lore="fixture",language="X",render="English")).lastrowid
                    person=db.execute(people.insert().values(world=w,name="P",persona="fixture")).lastrowid
                    ident=db.execute(letters.insert().values(person=person,body="Original synthetic",sent=1,due=1,status="queued")).lastrowid
                    bind(db,ident,profiles(db)["env"])
                snapshot=root/"snapshot";new_snapshot(live,snapshot)
                self.assertEqual({p.name for p in snapshot.iterdir()},{"manifest.json","post.db"})
                restored=root/"recovered";restore_snapshot(snapshot,restored)
                copy=database(restored/"post.db")
                try:
                    model=AsyncMock()
                    with patch("app.post.compose",model):asyncio.run(step(copy,0))
                    model.assert_not_awaited()
                    with copy.connect() as db:
                        row=db.execute(select(letters)).one()
                        self.assertEqual((row.body,row.status),("Original synthetic","paused_provider"))
                    with engine.connect() as db:self.assertEqual(db.scalar(select(letters.c.status)),"queued")
                finally:copy.dispose()
            finally:engine.dispose()

    def test_runtime_defaults_and_private_lan(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{},clear=True):
            root=Path(tmp)
            self.assertFalse(local_settings(root).cert)
            with patch.dict(os.environ,{"NEXT_HOST":"192.168.1.20","NEXT_PASSWORD":"synthetic-test"}):
                with self.assertRaises(ValueError):local_settings(root)
                with patch.dict(os.environ,{"NEXT_ALLOW_HTTP":"1"}):self.assertTrue(local_settings(root).allow_http)
            with TestClient(make_app_isolated(root),base_url=ORIGIN,headers={"origin":ORIGIN}) as c:
                c.headers["X-Mailbox-ID"]=c.get("/api/catalog").json()["mailbox"]
                config=c.get("/api/runtime").json()
                response=c.post("/api/runtime",json=dict(revision=config["saved"]["revision"],host="127.0.0.1",
                    port=8765,delay=30,https=True))
                self.assertEqual(response.status_code,422)
                changed=c.post("/api/runtime",json=dict(revision="initial",host="127.0.0.1",port=8765,delay=3,https=False))
                self.assertTrue(changed.json()["restart_required"])
                self.assertEqual(c.get("/api/runtime").json()["active"]["delay"],1800)
                self.assertEqual(c.get("/api/runtime").json()["saved"]["delay"],3)

    @unittest.skipUnless(shutil.which("openssl"), "requires openssl for an ephemeral test certificate")
    def test_real_https_basic_auth_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{},clear=False):
            root=Path(tmp);source=root/"testcert.pem";key=root/"testkey.pem";data=root/"mailbox"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=127.0.0.1",
                        "-addext","subjectAltName=IP:127.0.0.1","-keyout",str(key),"-out",str(source)],
                           check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            with socket.socket() as sock:
                sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
            with patch.dict(os.environ,{"NEXT_DATA":str(data)},clear=True):
                with TestClient(make_app(),base_url=ORIGIN,headers={"origin":ORIGIN}) as c:
                    mailbox=c.get("/api/catalog").json()["mailbox"];c.headers["X-Mailbox-ID"]=mailbox
                    invalid=c.post("/api/runtime",json=dict(revision="initial",host="127.0.0.1",port=port,delay=2,https=True,
                        certificate="not-a-certificate",private_key="not-a-key",password="synthetic-test-only"))
                    self.assertEqual(invalid.status_code,422)
                    result=c.post("/api/runtime",json=dict(revision="initial",host="127.0.0.1",port=port,delay=2,https=True,
                        certificate=source.read_text(),private_key=key.read_text(),password="synthetic-test-only"))
                    self.assertEqual(result.status_code,200,result.text)
                    settings=c.get("/api/runtime").text
                    self.assertNotIn("PRIVATE KEY",settings);self.assertNotIn("synthetic-test-only",settings)
            ctx=ssl.create_default_context(cafile=str(source));origin=f"https://127.0.0.1:{port}"
            env={k:v for k,v in os.environ.items() if not k.startswith("NEXT_")};env["NEXT_DATA"]=str(data)
            for _ in range(2):
                p=subprocess.Popen([sys.executable,"-m","app.main"],cwd=ROOT,env=env,
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                try:
                    with httpx.Client(base_url=origin,verify=ctx,trust_env=False,timeout=2) as c:
                        for _ in range(200):
                            if p.poll() is not None:raise AssertionError("TLS test server exited")
                            try:
                                if c.get("/api/catalog").status_code==401:break
                            except httpx.RequestError:time.sleep(.05)
                        else:raise AssertionError("TLS test server not ready")
                        with httpx.Client(base_url=origin,trust_env=False,timeout=2) as untrusted:
                            with self.assertRaises(httpx.ConnectError):untrusted.get("/api/catalog")
                        auth=("carbon","synthetic-test-only")
                        self.assertEqual(c.get("/api/catalog",auth=("carbon","wrong")).status_code,401)
                        cat=c.get("/api/catalog",auth=auth)
                        self.assertEqual((cat.status_code,cat.json()["mailbox"],cat.json()["delay"]),(200,mailbox,2))
                        self.assertEqual(c.get("/api/catalog",headers={"Host":"localhost"},auth=auth).status_code,403)
                        self.assertEqual(c.post("/api/worlds",auth=auth,headers={"X-Mailbox-ID":mailbox},json={}).status_code,403)
                finally:p.terminate();p.wait(timeout=10)


def make_app_isolated(root):
    # Config and startup root are captured by make_app, avoiding any actual mailbox.
    with patch.dict(os.environ,{"NEXT_DATA":str(root)},clear=True):return make_app()
