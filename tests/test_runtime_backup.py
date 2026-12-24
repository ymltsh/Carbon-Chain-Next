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
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.backup import new_snapshot, restore_snapshot
from app.main import make_app
from app.post import database, worlds
from app.providers import providers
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

    def test_explicit_lan_http_management(self):
        origin="http://192.168.1.20:8765"
        password="synthetic-lan-password"
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
            "NEXT_DATA":tmp,"NEXT_HOST":"192.168.1.20","NEXT_PASSWORD":password,"NEXT_ALLOW_HTTP":"1"
        },clear=True):
            root=Path(tmp)
            with TestClient(make_app(),base_url=origin) as c:
                self.assertEqual(c.get("/api/catalog").status_code,401)
                c.auth=("carbon",password)
                mailbox=c.get("/api/catalog").json()["mailbox"]
                c.headers.update({"X-Mailbox-ID":mailbox,"Origin":origin})
                config=c.get("/api/runtime")
                self.assertEqual(config.status_code,200)
                self.assertTrue(config.json()["active"]["allow_http"])
                self.assertFalse(config.json()["active"]["https"])
                self.assertNotIn(password,config.text)
                v=dict(revision="initial",host="192.168.1.20",port=8765,delay=3,https=False,allow_http=True)
                for path in ("/api/runtime","/api/backups"):
                    self.assertEqual(c.get(path,headers={"Host":"evil.invalid"}).status_code,403)
                    self.assertEqual(c.get(path,headers={"X-Mailbox-ID":"stale"}).status_code,409)
                    self.assertEqual(c.post(path,json=v,headers={"Origin":"https://evil.invalid"}).status_code,403)
                    self.assertEqual(c.post(path,json=v,headers={"X-Mailbox-ID":"stale"}).status_code,409)
                    self.assertEqual(c.post(path,content="{}",headers={"content-type":"text/plain"}).status_code,403)
                self.assertEqual(c.get("/api/backups").json(),[])
                upload=c.post("/api/runtime",json={**v,"https":True,"certificate":"synthetic-pem",
                                                      "private_key":"synthetic-private-key"})
                self.assertEqual(upload.status_code,403)
                self.assertNotIn("synthetic-private-key",upload.text)
                self.assertFalse((root/"tls").exists())
                self.assertFalse((root/"runtime.json").exists())
                self.assertEqual(c.post("/api/runtime",json={**v,"host":"8.8.8.8"}).status_code,422)
                saved=c.post("/api/runtime",json={**v,"password":"synthetic-next-password"})
                self.assertEqual(saved.status_code,200,saved.text)
                self.assertTrue(saved.json()["restart_required"])
                config=c.get("/api/runtime").json()
                self.assertEqual(config["active"]["delay"],1800)
                self.assertEqual(config["saved"]["delay"],3)
                self.assertEqual(c.post("/api/runtime",json=v).status_code,409)
                with c.app.state.engine.begin() as db:
                    db.execute(worlds.insert().values(name="Synthetic world",lore="test",language="C",render="English"))
                    db.execute(providers.insert().values(id="test",name="profile",model="m",base_url="http://127.0.0.1:1",
                                                       secret="synthetic-model-key",revision="r1"))
                snapshot=c.post("/api/backups",json={})
                self.assertEqual(snapshot.status_code,200,snapshot.text)
                self.assertEqual(set(snapshot.json()),{"relative_dir"})
                ident=snapshot.json()["relative_dir"].split("/")[1]
                self.assertEqual(c.get("/api/backups").json()[0]["id"],ident)
                self.assertEqual(c.post(f"/api/backups/{ident}/restore",json={},headers={"X-Mailbox-ID":"stale"}).status_code,409)
                restored=c.post(f"/api/backups/{ident}/restore",json={})
                self.assertEqual(restored.status_code,200,restored.text)
                self.assertEqual(set(restored.json()),{"relative_dir"})
                for relative in (snapshot.json()["relative_dir"],restored.json()["relative_dir"]):
                    dest=root/relative
                    self.assertNotIn(b"synthetic-model-key",(dest/"post.db").read_bytes())
                    self.assertFalse((dest/"runtime.json").exists())
                    self.assertFalse((dest/"tls").exists())
                self.assertEqual(c.get("/api/catalog").json()["mailbox"],mailbox)
                with c.app.state.engine.connect() as db:
                    self.assertEqual(db.scalar(select(providers.c.secret)),"synthetic-model-key")
            # The environment authorizes only the active HTTP runtime; new
            # configuration applies after restart, not on a live request.
            self.assertEqual(local_settings(root).delay,3)
            self.assertEqual(local_settings(root).password,password) # startup environment overrides saved
            with patch.dict(os.environ,{"NEXT_DATA":tmp},clear=True):
                restarted=local_settings(root)
                self.assertTrue(restarted.allow_http)
                self.assertEqual(restarted.password,"synthetic-next-password")
                self.assertEqual(restarted.host,"192.168.1.20")

    def test_http_request_cannot_authorize_unapproved_lan_management(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
            "NEXT_DATA":tmp,"NEXT_HOST":"192.168.1.20","NEXT_PASSWORD":"synthetic-lan-password",
            "NEXT_CERT":"/not-opened-by-testclient.pem","NEXT_KEY":"/not-opened-by-testclient.key"
        },clear=True):
            # TestClient intentionally presents an HTTP request to an HTTPS-only
            # runtime; actual uvicorn does not enable proxy header trust.
            for override in ("0","1"):
                os.environ["NEXT_ALLOW_HTTP"]=override
                with TestClient(make_app(),base_url="http://192.168.1.20:8765") as c:
                    c.auth=("carbon","synthetic-lan-password")
                    c.headers.update({"X-Mailbox-ID":c.get("/api/catalog").json()["mailbox"],"Origin":"http://192.168.1.20:8765"})
                    v=dict(revision="initial",host="192.168.1.20",port=8765,delay=3,https=False,allow_http=True)
                    self.assertEqual(c.get("/api/runtime").status_code,403)
                    self.assertEqual(c.get("/api/backups").status_code,403)
                    self.assertEqual(c.post("/api/runtime",json=v,headers={"X-Forwarded-Proto":"https"}).status_code,403)
                    self.assertEqual(c.post("/api/backups",json={"allow_http":True}).status_code,403)
                    self.assertFalse((Path(tmp)/"runtime.json").exists())
            # No TLS, without explicit HTTP opt-in: do not even start.
            del os.environ["NEXT_CERT"];del os.environ["NEXT_KEY"];os.environ["NEXT_ALLOW_HTTP"]="0"
            with self.assertRaises(ValueError):make_app()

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
                        auth=("carbon","synthetic-test-only")
                        cat=c.get("/api/catalog",auth=auth)
                        self.assertEqual((cat.status_code,cat.json()["mailbox"],cat.json()["delay"]),(200,mailbox,2))
                        self.assertEqual(c.get("/api/catalog",headers={"Host":"localhost"},auth=auth).status_code,403)
                        self.assertEqual(c.post("/api/worlds",auth=auth,headers={"X-Mailbox-ID":mailbox},json={}).status_code,403)
                        headers={"X-Mailbox-ID":mailbox,"Origin":origin}
                        self.assertEqual(c.get("/api/runtime",auth=auth,headers=headers).status_code,200)
                        self.assertEqual(c.get("/api/backups",auth=auth,headers=headers).status_code,200)
                        self.assertEqual(c.post("/api/backups",auth=auth,headers=headers,json={}).status_code,200)
                finally:p.terminate();p.wait(timeout=10)

    @unittest.skipUnless(shutil.which("openssl"), "requires openssl")
    def test_lan_http_can_reenable_existing_certificate_without_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);cert=root/"certificate";key=root/"key";data=root/"data"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                            "-subj","/CN=192.168.1.20","-keyout",str(key),"-out",str(cert)],
                            check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            with patch.dict(os.environ,{"NEXT_DATA":str(data)},clear=True):
                v=dict(revision="initial",host="192.168.1.20",port=8765,delay=30,https=True,allow_http=True,
                       password="synthetic-lan-password")
                with TestClient(make_app(),base_url=ORIGIN) as c:
                    c.headers.update({"Origin":ORIGIN,"X-Mailbox-ID":c.get("/api/catalog").json()["mailbox"]})
                    self.assertEqual(c.post("/api/runtime",json={**v,"certificate":cert.read_text(),"private_key":key.read_text()}).status_code,200)
                    saved=c.get("/api/runtime").json()["saved"]
                    # Before reboot, explicitly stage HTTP but retain the certificate.
                    self.assertEqual(c.post("/api/runtime",json={**saved,"https":False}).status_code,200)
                origin="http://192.168.1.20:8765"
                with TestClient(make_app(),base_url=origin) as c:
                    c.auth=("carbon","synthetic-lan-password")
                    c.headers.update({"Origin":origin,"X-Mailbox-ID":c.get("/api/catalog").json()["mailbox"]})
                    settings=c.get("/api/runtime").json()
                    self.assertTrue(settings["has_saved_cert"])
                    self.assertFalse(settings["active"]["https"])
                    self.assertEqual(c.post("/api/runtime",json={**settings["saved"],"https":True}).status_code,200)
                    self.assertFalse(c.get("/api/runtime").json()["active"]["https"])
                self.assertTrue(local_settings(data).cert)



def make_app_isolated(root):
    # Config and startup root are captured by make_app, avoiding any actual mailbox.
    with patch.dict(os.environ,{"NEXT_DATA":str(root)},clear=True):return make_app()
