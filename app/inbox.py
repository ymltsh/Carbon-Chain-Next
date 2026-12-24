"""Bounded, conditional metadata pages; immutable original bodies fetched on demand."""
import hashlib
import json
import time

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response, JSONResponse
from sqlalchemy import select, func

from .post import letters, failures
from .providers import profiles, queued_routes

router=APIRouter(prefix="/api/letters")
PAGE_SIZE=50


def visible(person, now):
    return (letters.c.person==person) & ((letters.c.status!="incoming") | (letters.c.due<=now))


def needs_route(row,route,current):
    return not row["reply_to"] and row["status"] in ("queued","paused_provider","failed") and (
                     row["status"]=="paused_provider" or route not in current)

def summaries(db, person, now, current, *, offset=None, selected=None):
    # Body is immutable; only the short preview participates in polling.
    cols=[c for c in letters.c if c.name!="body"]
    query=select(*cols, func.substr(letters.c.body,1,60).label("preview"),
                 failures.c.category.label("failure"),queued_routes.c.ref,queued_routes.c.revision
                ).select_from(letters.outerjoin(failures,failures.c.letter==letters.c.id)
                              .outerjoin(queued_routes,queued_routes.c.letter==letters.c.id)
                ).where(visible(person,now))
    if selected is not None:query=query.where(letters.c.id==selected)
    else:query=query.order_by(letters.c.id.desc()).offset(offset).limit(PAGE_SIZE)
    results=[]
    for row in db.execute(query).mappings():
        x=dict(row)
        route=(x.pop("ref"),x.pop("revision"))
        x["needs_route"]=needs_route(x,route,current)
        results.append(x)
    return results


@router.get("/{person}/page")
def page(person:int,request:Request,offset:int=Query(0,ge=0),selected:int|None=Query(None,ge=1)):
    with request.app.state.engine.connect() as db:
        # One SQLite read transaction: page, total and selected state correspond
        # to the same snapshot even if a worker commits during this request.
        db.exec_driver_sql("BEGIN")
        now=int(time.time())
        total=db.scalar(select(func.count()).select_from(letters).where(visible(person,now)))
        current={(p.ref,p.revision) for p in profiles(db).values() if p.ready}
        rows=summaries(db,person,now,current,offset=offset)
        active=next((row for row in rows if row["id"]==selected),None)
        if selected is not None and active is None:
            active=next(iter(summaries(db,person,now,current,selected=selected)),None)
        content=json.dumps({"rows":rows,"total":total,"selected":active,"size":PAGE_SIZE},
                           ensure_ascii=False,separators=(",",":"),sort_keys=True).encode("utf-8")
    tag='"'+hashlib.sha256(content).hexdigest()+'"'
    # The application maintains the in-memory tag and selected body; do not
    # persist private mailbox responses in an HTTP cache shared across tabs.
    headers={"ETag":tag,"Cache-Control":"no-store"}
    if tag in (v.strip() for v in request.headers.get("if-none-match","").split(",")):
        return Response(status_code=304,headers=headers)
    return Response(content,media_type="application/json",headers=headers)


@router.get("/{person}/{letter}")
def original(person:int,letter:int,request:Request):
    with request.app.state.engine.connect() as db:
        body=db.scalar(select(letters.c.body).where(visible(person,int(time.time())),letters.c.id==letter))
    if body is None:raise HTTPException(404,"信件不存在或尚未送达。")
    return JSONResponse({"id":letter,"body":body},headers={"Cache-Control":"no-store"})
