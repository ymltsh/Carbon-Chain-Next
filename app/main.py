import asyncio
import os
import secrets
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from uuid import UUID, uuid4
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints, Field, SecretStr, field_validator
from sqlalchemy import select, func
from sqlalchemy.dialects.sqlite import insert
from .post import database, mailbox, worlds, identities, people, letters, failures, worker, compose, failure_category, recover_delivery
from .runtime import local_settings, install_runtime
from .backup import install_backups
from .providers import (profiles, providers, bindings, effective, routes, queued_routes, bind, bound,
                        base_url as checked_url)

from .creative import MAX_PERSONA

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]


class World(BaseModel):
    name: Name
    language: Name
    render: Name
    lore: Body
    identity: str = Field(default="", max_length=12000)


class Person(BaseModel):
    world: int
    name: Name
    persona: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_PERSONA)]


class WorldEdit(BaseModel):
    before: World
    value: World


class PersonEdit(BaseModel):
    before: Person
    value: Person


def world_query():
    return select(worlds,func.coalesce(identities.c.identity,"").label("identity")).outerjoin(
        identities,identities.c.world==worlds.c.id)


def save_identity(db, world, identity):
    if identity.strip():
        db.execute(insert(identities).values(world=world,identity=identity).on_conflict_do_update(
            index_elements=["world"],set_={"identity":identity}))
    else:
        db.execute(identities.delete().where(identities.c.world==world))


class Letter(BaseModel):
    person: int
    body: str = Field(min_length=1, max_length=12000)
    request: UUID

    @field_validator("body")
    @classmethod
    def nonblank_original(cls, value):
        if not value.strip():
            raise ValueError("正文不能为空")
        return value


class ProviderInput(BaseModel):
    ref: UUID | None = None
    revision: str | None = None
    name: Name
    model: Name
    base_url: str = Field(min_length=1, max_length=1000)
    key: SecretStr | None = Field(default=None, max_length=2048)
    clear_key: bool = False


class Binding(BaseModel):
    person: int | None = None
    ref: str | None = Field(default=None, max_length=80)


class Revision(BaseModel):
    revision: str = Field(min_length=1, max_length=80)


class Reroute(Revision):
    ref: str = Field(min_length=1, max_length=80)


def make_app():
    root = Path(os.getenv("NEXT_DATA", "data"))
    runtime = local_settings(root)
    delay = runtime.delay

    def update_worker(app):
        with app.state.engine.connect() as db:
            ready = any(p.ready for p in profiles(db).values())
        if ready:
            app.state.gate.set()
            if app.state.worker is None or app.state.worker.done():
                app.state.health["status"] = "running"
                app.state.worker = asyncio.create_task(worker(app.state.engine, delay, app.state.health, app.state.gate))
        else:
            app.state.gate.clear()

    @asynccontextmanager
    async def lifespan(app):
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        engine = database(root / "post.db")
        app.state.engine = engine
        with engine.begin() as db:
            recover_delivery(db,int(time.time()))
            app.state.mailbox = db.scalar(select(mailbox.c.identity).where(mailbox.c.slot == 1))
        app.state.health = {"status": "running"}
        app.state.worker = None
        app.state.gate = asyncio.Event()
        update_worker(app)
        try:
            yield
        finally:
            if app.state.worker is not None:
                app.state.worker.cancel()
                with suppress(asyncio.CancelledError):
                    await app.state.worker
            engine.dispose()

    app = FastAPI(title="Carbon Chain Next", lifespan=lifespan, docs_url=None, redoc_url=None)

    install_runtime(app,root,runtime)
    install_backups(app,root,runtime)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(req, exc):
        # FastAPI's default validation response can echo secret fields / letter text.
        return JSONResponse(status_code=422, content={"detail":"输入格式无效，请检查字段。"})

    @app.middleware("http")
    async def access(req: Request, call_next):
        from base64 import b64encode
        host = runtime.host
        authority = req.headers.get("host", "")
        allowed={f"{host}:{runtime.port}"}
        if (req.url.scheme,runtime.port) in (("http",80),("https",443)):allowed.add(host)
        if authority not in allowed:
            return Response(status_code=403)
        if req.method not in ("GET", "HEAD") and (req.headers.get("origin") != f"{req.url.scheme}://{authority}"
                or req.headers.get("content-type", "").split(";")[0] != "application/json"):
            return Response(status_code=403)
        password = runtime.password
        if not password and host != "127.0.0.1":
            return Response(status_code=403)
        if password:
            expected = b"Basic " + b64encode(("carbon:" + password).encode())
            if not secrets.compare_digest(req.headers.get("authorization", "").encode(), expected):
                return Response(status_code=401, headers={"WWW-Authenticate":'Basic realm="Carbon Chain Next"'})
        # A tab is bound to the database it opened, not to reusable integer IDs.
        if req.url.path.startswith("/api/") and req.url.path != "/api/catalog":
            if req.headers.get("x-mailbox-id") != app.state.mailbox:
                return Response(status_code=409, headers={"X-Mailbox-Changed":"1", "Cache-Control":"no-store"})
        res = await call_next(req)
        res.headers["Cache-Control"] = "no-store"
        res.headers["X-Frame-Options"] = "DENY"
        return res

    @app.get("/api/catalog")
    def catalog():
        with app.state.engine.connect() as db:
            config, assigned = profiles(db), bindings(db)
            default = effective(config,assigned)
            pals=[]
            for x in db.execute(select(people)).mappings():
                target=effective(config,assigned,x["id"])
                pals.append({**x,"configured":bool(target and target.ready)})
            task = app.state.worker
            delivery = ("unconfigured" if not app.state.gate.is_set() else
                        "stopped" if task is not None and task.done() else app.state.health["status"])
            return {"mailbox": app.state.mailbox, "delivery": delivery,
                    "worlds": [dict(x) for x in db.execute(world_query()).mappings()],
                    "people": pals, "configured": bool(default and default.ready), "delay": delay}

    @app.get("/api/settings")
    def settings():
        with app.state.engine.connect() as db:
            return {"providers":[p.public() for p in profiles(db).values()], "bindings":bindings(db)}

    @app.post("/api/providers")
    async def save_provider(v: ProviderInput):
        try:
            url = checked_url(v.base_url)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from None
        ident=str(v.ref or uuid4())
        with app.state.engine.begin() as db:
            old=db.execute(select(providers).where(providers.c.id==ident)).first()
            if v.ref and (not old or old.revision!=v.revision):
                raise HTTPException(409,"配置已变更，请重新打开。")
            key = v.key.get_secret_value().strip() if v.key else ""
            if not key and not v.clear_key and old and old.base_url==url:
                key=old.secret
            # New host, path, or scheme never inherits the previous credential.
            revision = (old.revision if old and (old.model,old.base_url,old.secret)==(v.model,url,key)
                        else str(uuid4()))
            vals=dict(name=v.name,model=v.model,base_url=url,secret=key,revision=revision)
            db.execute(insert(providers).values(id=ident,**vals).on_conflict_do_update(index_elements=["id"],set_=vals))
        update_worker(app)
        return {"ref":ident}

    @app.post("/api/providers/{ref}/delete")
    async def delete_provider(ref: UUID, v: Revision):
        with app.state.engine.begin() as db:
            if not db.execute(providers.delete().where(providers.c.id==str(ref),providers.c.revision==v.revision)).rowcount:
                raise HTTPException(409)
            # Do not silently redirect these users or queued letters to a different endpoint.
            db.execute(routes.update().where(routes.c.ref==str(ref)).values(ref="none"))
        update_worker(app)
        return {"ok":True}

    @app.post("/api/providers/{ref}/test")
    async def test_provider(ref: str, v: Revision):
        with app.state.engine.connect() as db:
            p=profiles(db).get(ref)
        if not p or not p.ready or p.revision!=v.revision:
            raise HTTPException(409,"配置已变更或不完整。")
        start=time.monotonic()
        try:
            # Reasoning models may spend completion tokens before emitting any
            # visible text. Keep the probe bounded, but allow room for both.
            await compose([{"role":"user","content":"Connection test. Reply OK."}],p,max_tokens=1024)
        except Exception as exc:
            return {"ok":False, "category":failure_category(exc)}
        return {"ok":True, "milliseconds":round((time.monotonic()-start)*1000)}

    @app.post("/api/bindings")
    def choose_provider(v: Binding):
        with app.state.engine.begin() as db:
            if v.person is not None and db.scalar(select(people.c.id).where(people.c.id==v.person)) is None:
                raise HTTPException(404)
            scope=f"person:{v.person}" if v.person is not None else "default"
            if v.ref is None:
                db.execute(routes.delete().where(routes.c.scope==scope))
            else:
                if v.ref not in profiles(db) and v.ref!="none":
                    raise HTTPException(422)
                db.execute(insert(routes).values(scope=scope,ref=v.ref).on_conflict_do_update(
                    index_elements=["scope"],set_={"ref":v.ref}))
        return {"ok":True}

    @app.post("/api/worlds")
    def world(v: World):
        with app.state.engine.begin() as db:
            wid=db.execute(worlds.insert().values(**v.model_dump(exclude={"identity"}))).lastrowid
            save_identity(db,wid,v.identity)
            return {"id":wid}

    @app.post("/api/worlds/{wid}")
    def edit_world(wid: int, v: WorldEdit):
        with app.state.engine.begin() as db:
            row=db.execute(world_query().where(worlds.c.id==wid)).mappings().first()
            if row is None:
                raise HTTPException(404)
            if any(row[k]!=value for k,value in v.before.model_dump().items()):
                raise HTTPException(409,"世界设定已变更；请重新打开后编辑。")
            db.execute(worlds.update().where(worlds.c.id==wid).values(**v.value.model_dump(exclude={"identity"})))
            save_identity(db,wid,v.value.identity)
            return {"id":wid}

    @app.post("/api/people")
    def person(v: Person):
        with app.state.engine.begin() as db:
            if db.scalar(select(worlds.c.id).where(worlds.c.id == v.world)) is None:
                raise HTTPException(404)
            return {"id": db.execute(people.insert().values(**v.model_dump())).lastrowid}

    @app.post("/api/people/{pid}")
    def edit_person(pid: int, v: PersonEdit):
        with app.state.engine.begin() as db:
            row=db.execute(select(people).where(people.c.id==pid)).mappings().first()
            if row is None:
                raise HTTPException(404)
            if v.value.world!=row["world"]:
                raise HTTPException(422,"不能把已有通信记录的角色移到另一个世界。")
            if any(row[k]!=value for k,value in v.before.model_dump().items()):
                raise HTTPException(409,"笔友设定已变更；请重新打开后编辑。")
            db.execute(people.update().where(people.c.id==pid).values(name=v.value.name,persona=v.value.persona))
            return {"id":pid}

    @app.get("/api/letters/{person}")
    def inbox(person: int):
        with app.state.engine.connect() as db:
            q = select(letters, failures.c.category.label("failure")).outerjoin(failures, failures.c.letter == letters.c.id).where(letters.c.person == person,
                (letters.c.status != "incoming") | (letters.c.due <= int(time.time()))).order_by(letters.c.id)
            # One route lookup per distinct profile, not a secret-bearing query per letter.
            destinations=dict((r.letter,(r.ref,r.revision)) for r in db.execute(select(queued_routes)
                .join(letters,letters.c.id==queued_routes.c.letter).where(letters.c.person==person)))
            current={(p.ref,p.revision) for p in profiles(db).values() if p.ready}
            return [{**x,"needs_route":not x["reply_to"] and x["status"] in ("queued","paused_provider","failed")
                     and (x["status"]=="paused_provider" or destinations.get(x["id"]) not in current)} for x in db.execute(q).mappings()]

    @app.post("/api/letters")
    def send(v: Letter):
        now = int(time.time())
        with app.state.engine.begin() as db:
            p=effective(profiles(db),bindings(db),v.person)
            if not p or not p.ready:
                raise HTTPException(503,"请先配置这位笔友的模型。")
            if not db.scalar(select(people.c.id).where(people.c.id == v.person)):
                raise HTTPException(404)
            fresh=db.execute(insert(letters).values(**v.model_dump(mode="json"), sent=now, due=now+delay,
                status="queued").on_conflict_do_nothing(index_elements=["request"])).rowcount
            row = db.execute(select(letters).where(letters.c.request == str(v.request))).one()
            if (row.person, row.body) != (v.person, v.body):
                raise HTTPException(409)
            if fresh:
                bind(db,row.id,p)
            return {"id": row.id}

    @app.post("/api/retry/{letter}")
    def retry(letter: int):
        with app.state.engine.begin() as db:
            if not any(p.ready for p in profiles(db).values()):
                raise HTTPException(503)
            row=db.execute(select(letters).where(letters.c.id==letter)).first()
            if not row or row.status!="failed":
                raise HTTPException(409)
            if not bound(db,letter):
                raise HTTPException(409,"原模型配置已失效，请明确选择重新投递的目标。")
            db.execute(letters.update().where(letters.c.id==letter).values(status="queued"))
            db.execute(failures.delete().where(failures.c.letter==letter))
        return {"ok": True}

    @app.post("/api/reroute/{letter}")
    def reroute(letter: int, v: Reroute):
        with app.state.engine.begin() as db:
            row=db.execute(select(letters).where(letters.c.id==letter)).first()
            if not row or row.reply_to or row.status not in ("failed","paused_provider","queued"):
                raise HTTPException(409)
            if bound(db,letter) is not None and row.status!="paused_provider":
                raise HTTPException(409,"原投递配置仍有效。")
            p=effective(profiles(db),bindings(db),row.person)
            if not p or not p.ready or p.ref!=v.ref or p.revision!=v.revision:
                raise HTTPException(409,"当前目标已变更，请重新确认。")
            bind(db,letter,p)
            db.execute(letters.update().where(letters.c.id==letter).values(status="queued"))
            db.execute(failures.delete().where(failures.c.letter==letter))
        return {"ok":True}

    from .creative_api import install as install_creative
    install_creative(app)

    from .agency import router as agency_router
    app.include_router(agency_router)
    from .study import router as study_router
    app.include_router(study_router)

    dist = Path(__file__).resolve().parents[1] / "web" / "dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


if __name__ == "__main__":
    import uvicorn
    runtime = local_settings(Path(os.getenv("NEXT_DATA","data")))
    if not runtime.cert and runtime.host!="127.0.0.1":
        print("WARNING: HTTP sends credentials and mail without encryption.")
    uvicorn.run(make_app(), host=runtime.host,port=runtime.port,
                ssl_certfile=runtime.cert or None,ssl_keyfile=runtime.key or None,proxy_headers=False)
