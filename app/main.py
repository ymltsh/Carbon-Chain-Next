import asyncio
import os
import secrets
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from uuid import UUID
from typing import Annotated
from ipaddress import ip_address

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from .post import database, mailbox, worlds, people, letters, failures, worker

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]


class World(BaseModel):
    name: Name
    language: Name
    render: Name
    lore: Body


class Person(BaseModel):
    world: int
    name: Name
    persona: Body


class Letter(BaseModel):
    person: int
    body: Body
    request: UUID


def make_app():
    root = Path(os.getenv("NEXT_DATA", "data"))
    delay = int(os.getenv("NEXT_DELAY", "1800"))
    if delay < 0:
        raise ValueError("NEXT_DELAY must be nonnegative")
    configured = all(os.getenv(k, "").strip() for k in ("NEXT_MODEL", "NEXT_API_KEY"))

    def require_model():
        if not configured:
            raise HTTPException(503, "请配置 NEXT_MODEL 和 NEXT_API_KEY 后重启服务。")

    @asynccontextmanager
    async def lifespan(app):
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        engine = database(root / "post.db")
        app.state.engine = engine
        with engine.connect() as db:
            app.state.mailbox = db.scalar(select(mailbox.c.identity).where(mailbox.c.slot == 1))
        app.state.health = {"status": "running" if configured else "unconfigured"}
        task = asyncio.create_task(worker(engine, delay, app.state.health)) if configured else None
        app.state.worker = task
        try:
            yield
        finally:
            if task is not None:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            engine.dispose()

    app = FastAPI(title="Carbon Chain Next", lifespan=lifespan, docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def access(req: Request, call_next):
        from base64 import b64encode
        host = os.getenv("NEXT_HOST", "127.0.0.1")
        authority = req.headers.get("host", "")
        if req.url.hostname != host or authority != req.url.netloc or '@' in authority:
            return Response(status_code=403)
        if req.method not in ("GET", "HEAD") and (req.headers.get("origin") != f"{req.url.scheme}://{authority}"
                or req.headers.get("content-type", "").split(";")[0] != "application/json"):
            return Response(status_code=403)
        password = os.getenv("NEXT_PASSWORD")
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
            task = app.state.worker
            delivery = "stopped" if task is not None and task.done() else app.state.health["status"]
            return {"mailbox": app.state.mailbox, "delivery": delivery, "worlds": [dict(x) for x in db.execute(select(worlds)).mappings()],
                    "people": [dict(x) for x in db.execute(select(people)).mappings()],
                    "configured": configured, "delay": delay}

    @app.post("/api/worlds")
    def world(v: World):
        with app.state.engine.begin() as db:
            return {"id": db.execute(worlds.insert().values(**v.model_dump())).lastrowid}

    @app.post("/api/people")
    def person(v: Person):
        with app.state.engine.begin() as db:
            if db.scalar(select(worlds.c.id).where(worlds.c.id == v.world)) is None:
                raise HTTPException(404)
            return {"id": db.execute(people.insert().values(**v.model_dump())).lastrowid}

    @app.get("/api/letters/{person}")
    def inbox(person: int):
        with app.state.engine.connect() as db:
            q = select(letters, failures.c.category.label("failure")).outerjoin(failures, failures.c.letter == letters.c.id).where(letters.c.person == person,
                (letters.c.reply_to.is_(None)) | (letters.c.due <= int(time.time()))).order_by(letters.c.id)
            return [dict(x) for x in db.execute(q).mappings()]

    @app.post("/api/letters")
    def send(v: Letter):
        require_model()
        now = int(time.time())
        with app.state.engine.begin() as db:
            if not db.scalar(select(people.c.id).where(people.c.id == v.person)):
                raise HTTPException(404)
            db.execute(insert(letters).values(**v.model_dump(mode="json"), sent=now, due=now+delay,
                status="queued").on_conflict_do_nothing(index_elements=["request"]))
            row = db.execute(select(letters).where(letters.c.request == str(v.request))).one()
            if (row.person, row.body) != (v.person, v.body):
                raise HTTPException(409)
            return {"id": row.id}

    @app.post("/api/retry/{letter}")
    def retry(letter: int):
        require_model()
        with app.state.engine.begin() as db:
            if not db.execute(letters.update().where(letters.c.id == letter, letters.c.status == "failed")
                              .values(status="queued")).rowcount:
                raise HTTPException(409)
            db.execute(failures.delete().where(failures.c.letter == letter))
        return {"ok": True}

    dist = Path(__file__).resolve().parents[1] / "web" / "dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("NEXT_HOST", "127.0.0.1")
    ip = ip_address(host)
    if ip.version != 4 or ip.is_unspecified or not ip.is_private:
        raise SystemExit("Use a private IPv4 address")
    if host != "127.0.0.1" and len(os.getenv("NEXT_PASSWORD", "")) < 12:
        raise SystemExit("Set NEXT_PASSWORD (12+ characters)")
    cert, key = os.getenv("NEXT_CERT"), os.getenv("NEXT_KEY")
    if bool(cert) != bool(key):
        raise SystemExit("Set both NEXT_CERT and NEXT_KEY")
    if not cert and host != "127.0.0.1":
        print("WARNING: HTTP sends credentials and mail without encryption.")
    uvicorn.run(make_app(), host=host, port=int(os.getenv("NEXT_PORT", "8765")),
                ssl_certfile=cert, ssl_keyfile=key, proxy_headers=False)
