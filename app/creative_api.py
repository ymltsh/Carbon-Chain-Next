"""Preview never writes. Apply re-parses the exact source and binds it to a target."""
from typing import Literal
from uuid import UUID
from hashlib import sha256

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Column, ForeignKey, Integer, String, Table, select
from sqlalchemy.dialects.sqlite import insert
import json

from .db import schema
from .creative import MAX_BYTES, MAX_PERSONA, BUDGET, assets, convert, expand
from .post import worlds, people

receipts=Table("creative_receipts", schema, Column("request", String, primary_key=True),
    Column("fingerprint",String,nullable=False), Column("person",ForeignKey("people.id"),nullable=False))

class Source(BaseModel):
    kind: Literal["card","book","preset"]
    source: str = Field(min_length=2,max_length=MAX_BYTES)
    group: int = Field(default=0,ge=0,lt=200)
    budget: int = Field(default=BUDGET,ge=0,le=BUDGET)
    world: int = Field(gt=0)
    person: int | None = Field(default=None,gt=0)

class Commit(Source):
    request: UUID

def plan(db, data):
    world=db.execute(select(worlds).where(worlds.c.id==data.world)).first()
    if not world: raise HTTPException(404)
    if data.kind=="card":
        if data.person is not None:raise HTTPException(422,"角色卡只能创建新笔友")
    else:
        person=db.scalar(select(people.c.id).where(people.c.world==data.world,people.c.id==data.person))
        if not person:raise HTTPException(404)
    try: result=convert(data.kind,data.source,data.group)
    except (ValueError, TypeError, OverflowError, UnicodeError) as e:
        # Never echo the raw payload, even if JSON decoding / conversion failed.
        raise HTTPException(422,str(e)[:160] if type(e) is ValueError else "JSON 输入无效") from None
    if result["card"]:
        card=result["card"];card["persona"]=expand(card["persona"],card["name"],world.name)
        if len(card["persona"])>MAX_PERSONA:raise HTTPException(422,f"展开宏后角色设定超过 {MAX_PERSONA} 字符")
    result["budget"]=data.budget
    return result

def install(app):
    @app.post("/api/creative/preview")
    def preview(data:Source):
        with app.state.engine.connect() as db:return plan(db,data)

    @app.post("/api/creative/apply")
    def apply(data:Commit):
        with app.state.engine.begin() as db:
            result=plan(db,data)
            if not result["applicable"]: raise HTTPException(422,"没有可导入的内容")
            digest=sha256(data.model_dump_json(exclude={"request"}).encode()).hexdigest()
            prior=db.execute(select(receipts).where(receipts.c.request==str(data.request))).first()
            if prior:
                if prior.fingerprint!=digest:raise HTTPException(409,"同一确认标识的导入内容或目标不一致")
                return {"person":prior.person}
            person=data.person
            kind=data.kind
            if kind=="card":
                card=result["card"]
                person=db.execute(people.insert().values(world=data.world,**card)).lastrowid
                kind="book"
            if result["entries"]:
                val=json.dumps({"entries":result["entries"],"budget":data.budget},ensure_ascii=False)
                db.execute(insert(assets).values(person=person,kind=kind,data=val)
                           .on_conflict_do_update(index_elements=["person","kind"],set_={"data":val}))
            db.execute(receipts.insert().values(request=str(data.request),fingerprint=digest,person=person))
            return {"person":person}

    @app.get("/api/creative/{person}")
    def list_assets(person:int):
        with app.state.engine.connect() as db:
            if not db.scalar(select(people.c.id).where(people.c.id==person)):raise HTTPException(404)
            return {"assets":[{"kind":r.kind,"count":len(json.loads(r.data)["entries"])}
                for r in db.execute(select(assets).where(assets.c.person==person))]}

    @app.post("/api/creative/{person}/remove/{kind}")
    def remove(person:int,kind:Literal["book","preset"]):
        with app.state.engine.begin() as db:
            if not db.execute(assets.delete().where(assets.c.person==person,assets.c.kind==kind)).rowcount:
                raise HTTPException(404)
        return {"ok":True}
