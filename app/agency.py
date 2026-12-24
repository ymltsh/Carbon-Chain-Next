"""Opt-in, single-process character decisions. No executable tools or ambient access."""
import json
import time
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import Column, ForeignKey, Integer, String, Table, Text, select, func
from sqlalchemy.dialects.sqlite import insert
from .db import schema
from .providers import effective, profiles, bindings

actors=Table("actor_settings",schema,Column("person",ForeignKey("people.id"),primary_key=True),
    Column("mode",String,nullable=False),Column("version",String,nullable=False),
    Column("ref",String),Column("revision",String),Column("daily_limit",Integer,nullable=False),
    Column("heartbeat_hours",Integer,nullable=False),Column("next_heartbeat",Integer,nullable=False),
    Column("day",Integer,nullable=False),Column("spent",Integer,nullable=False))
events=Table("actor_events",schema,Column("id",Integer,primary_key=True),
    Column("person",ForeignKey("people.id"),nullable=False),Column("kind",String,nullable=False),
    Column("token",String,unique=True,nullable=False),Column("letter",ForeignKey("letters.id")),
    Column("plan",Integer),Column("state",String,nullable=False),Column("started",Integer,nullable=False))
decision_diagnostics=Table("actor_decision_diagnostics",schema,
    Column("event",ForeignKey("actor_events.id"),primary_key=True),
    Column("discarded_optional",Text,nullable=False))
plans=Table("actor_plans",schema,Column("id",Integer,primary_key=True),
    Column("person",ForeignKey("people.id"),nullable=False),Column("event",ForeignKey("actor_events.id"),unique=True),
    Column("letter",ForeignKey("letters.id")),Column("due",Integer,nullable=False),Column("note",Text,nullable=False),
    Column("state",String,nullable=False))
notes=Table("actor_notes",schema,Column("id",Integer,primary_key=True),
    Column("person",ForeignKey("people.id"),nullable=False),Column("event",ForeignKey("actor_events.id"),nullable=False),
    Column("letter",ForeignKey("letters.id")),Column("kind",String,nullable=False),Column("text",Text,nullable=False),
    Column("sources",Text,nullable=False),Column("created",Integer,nullable=False))

router=APIRouter(prefix="/api/agency")
DAY=86400
BACKGROUND_INTERVAL=60
DEFAULTS=dict(mode="off",version="initial",ref=None,revision=None,daily_limit=4,
              heartbeat_hours=24,next_heartbeat=0,day=-1,spent=0)


class Settings(BaseModel):
    model_config=ConfigDict(extra="forbid")
    version:str=Field(min_length=1,max_length=80)
    mode:Literal["off","on","paused"]
    daily_limit:int=Field(ge=1,le=24)
    heartbeat_hours:int=Field(ge=1,le=168)
    ref:str|None=Field(default=None,max_length=80)
    revision:str|None=Field(default=None,max_length=80)


class Memo(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    kind:Literal["experienced","heard","inferred"]
    text:str=Field(min_length=1,max_length=500)


class Plan(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    after_seconds:int=Field(ge=300,le=30*DAY)
    note:str=Field(min_length=1,max_length=400)


class Decision(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    action:Literal["write","wait","silence"]
    body:str=Field(default="",max_length=12000)
    plan:Plan|None=None
    cancel_plans:list[int]=Field(default_factory=list,max_length=8)
    memories:list[Memo]=Field(default_factory=list,max_length=3)
    diary:str=Field(default="",max_length=800)
    state:str=Field(default="",max_length=400)
    summary:str=Field(default="",max_length=800)


OPTIONAL_RECORDS=("memories","diary","state","summary")


def parse_decision(raw):
    """One strict action contract; each optional record field is independent."""
    if not isinstance(raw,str) or len(raw)>18000:raise ValueError
    def unique(pairs):
        obj={}
        for key,value in pairs:
            if key in obj:raise ValueError
            obj[key]=value
        return obj
    def reject_constant(_):raise ValueError
    data=json.loads(raw,object_pairs_hook=unique,parse_constant=reject_constant)
    if not isinstance(data,dict):raise ValueError
    # Unknown fields remain invalid. A present plan is actionable, even with
    # write/silence; never silently drop a malformed action or schedule.
    action={k:v for k,v in data.items() if k not in OPTIONAL_RECORDS}
    decision=Decision.model_validate(action)
    if decision.action=="write" and not decision.body.strip():raise ValueError
    if decision.action=="wait" and not decision.plan:raise ValueError
    if decision.action!="write" and decision.body.strip():raise ValueError
    if decision.plan and not decision.plan.note.strip():raise ValueError
    discarded=[]
    for field in OPTIONAL_RECORDS:
        if field not in data:continue
        try:
            value=getattr(Decision.model_validate({**action,field:data[field]}),field)
            if field=="memories" and any(not m.text.strip() for m in value):raise ValueError
            setattr(decision,field,value)
        except (ValidationError,ValueError):
            # Discard an invalid whole optional field, never coerce its raw
            # contents into memory. Keep only a fixed field name in diagnostics.
            discarded.append(field)
    return decision,discarded


def cfg(db,person):
    return db.execute(select(actors).where(actors.c.person==person)).mappings().first() or {**DEFAULTS,"person":person}


def usage(c,now):
    return c["spent"] if c["day"]==now//DAY else 0


def ready(c,p):
    return bool(p and p.ready and c["ref"]==p.ref and c["revision"]==p.revision)


def assert_person(db,person):
    from .post import people
    if not db.scalar(select(people.c.id).where(people.c.id==person)):raise HTTPException(404)


@router.get("/{person}")
def info(person:int,req:Request):
    now=int(time.time())
    with req.app.state.engine.connect() as db:
        assert_person(db,person)
        c=cfg(db,person);p=effective(profiles(db),bindings(db),person)
        return {**{k:c[k] for k in ("mode","version","daily_limit","heartbeat_hours","next_heartbeat")},
                "spent":usage(c,now),"target":p.public() if p else None,
                "eligible":bool(p and p.ready),"needs_rebind":c["mode"]!="off" and not ready(c,p),
                "plans":[dict(x) for x in db.execute(select(plans.c.id,plans.c.due,plans.c.note)
                          .where(plans.c.person==person,plans.c.state=="pending").order_by(plans.c.due)).mappings()],
                "events":[{**x,"discarded_optional":json.loads(x["discarded_optional"]) if x["discarded_optional"] else []}
                          for x in db.execute(select(events.c.id,events.c.kind,events.c.state,events.c.started,
                            decision_diagnostics.c.discarded_optional).outerjoin(decision_diagnostics,
                            decision_diagnostics.c.event==events.c.id)
                          .where(events.c.person==person).order_by(events.c.id.desc()).limit(30)).mappings()],
                "notes":[{**x,"sources":json.loads(x["sources"])} for x in db.execute(select(notes)
                          .where(notes.c.person==person).order_by(notes.c.id.desc()).limit(40)).mappings()]}


@router.post("/{person}/settings")
async def configure(person:int,s:Settings,req:Request):
    from .post import letters, failed
    now=int(time.time())
    with req.app.state.engine.begin() as db:
        assert_person(db,person)
        c=cfg(db,person)
        if c["version"]!=s.version:raise HTTPException(409,"自主设置已变更，请重新打开。")
        p=effective(profiles(db),bindings(db),person)
        ref,rev=c["ref"],c["revision"]
        if s.mode=="on":
            if not p or not p.ready or (s.ref,s.revision)!=(p.ref,p.revision):
                raise HTTPException(409,"请重新确认当前模型目标。")
            ref,rev=p.ref,p.revision
        vals=dict(mode=s.mode,version=str(uuid4()),ref=ref,revision=rev,
                  daily_limit=s.daily_limit,heartbeat_hours=s.heartbeat_hours,
                  next_heartbeat=now+s.heartbeat_hours*3600,day=now//DAY,spent=usage(c,now))
        db.execute(insert(actors).values(person=person,**vals).on_conflict_do_update(index_elements=["person"],set_=vals))
        if s.mode=="on":
            db.execute(letters.update().where(letters.c.person==person,letters.c.status=="waiting_actor").values(status="queued"))
        elif s.mode=="off":
            # Never run opted-out plans. Delayed letters are not silently re-sent as basic calls.
            db.execute(plans.update().where(plans.c.person==person,plans.c.state=="pending").values(state="cancelled"))
            cancelled=db.scalars(select(letters.c.id).where(letters.c.person==person,
                letters.c.status.in_(["waiting_actor","waiting_budget","deferred"]))).all()
            for ident in cancelled:failed(db,ident,"autonomy_cancelled")
    return {"ok":True}


@router.post("/{person}/plans/{pid}/cancel")
async def cancel(person:int,pid:int,req:Request):
    from .post import letters, failed
    with req.app.state.engine.begin() as db:
        row=db.execute(select(plans).where(plans.c.id==pid,plans.c.person==person,plans.c.state=="pending")).first()
        if not row:raise HTTPException(409)
        db.execute(plans.update().where(plans.c.id==pid).values(state="cancelled"))
        if row.letter and db.scalar(select(letters.c.id).where(letters.c.id==row.letter,
                letters.c.person==person,letters.c.status=="deferred")):
            failed(db,row.letter,"autonomy_cancelled")
    return {"ok":True}


POLICY="""现在以这位角色的身份做一次自主判断，不是每次都要写信。这是内部决策，不是用户的新来信。
只输出完整的一个 JSON 对象，不要 Markdown、重复键或其他字段。action 是字符串 write、wait 或 silence。
write 必须有非空字符串 body（仅书信正文，最多12000字符），wait 或 silence 的 body 必须省略或为空字符串。
wait 必须提供 plan 对象；write 或 silence 也可安排计划，plan:{"after_seconds":300至2592000之间的整数,"note":"非空短计划字符串，最多400字符"}。
不要使用日期、字符串数字或小数代替整数秒。超过30天的目标，先约定不超过30天的复查，届时根据新信息再安排剩余时间。
可选 memories 为数组，最多3项，每项对象 {"kind":"experienced|heard|inferred","text":"简短有来源的认知字符串，最多500字符"}；
diary（第一人称日记）、state（当下状态）、summary（仅归纳提供的既有记忆）均须是字符串而不是对象、数组或数字，长度上限分别为800、400、800字符。
可选字段没有依据时省略，不要编造共同经历。格式错误的可选记录会丢弃，行动或计划格式无效则不执行。
没有命令、外部工具、文件或额外收件人。计划到期后先看新信息，再决定是否行动。"""


@dataclass
class Work:
    event:int
    person:int
    version:str
    profile:object
    kind:str
    letter:int|None
    plan:int|None
    messages:list
    sources:list
    offered_plans:tuple[int,...]


def remembered(db,person):
    latest=db.execute(select(notes).where(notes.c.person==person,notes.c.kind=="summary")
                       .order_by(notes.c.id.desc()).limit(1)).first()
    recent=db.execute(select(notes).where(notes.c.person==person,notes.c.kind!="summary")
                      .order_by(notes.c.id.desc()).limit(8)).all()
    return ([latest] if latest else [])+list(reversed(recent))


def reserve(db,c,p,kind,token,now,letter=None,plan=None):
    from .post import context,letters,utc_text,elapsed_text
    spent=usage(c,now)
    if spent>=c["daily_limit"]:return None
    ev=db.execute(insert(events).values(person=c["person"],kind=kind,token=token,letter=letter,
                  plan=plan.id if plan else None,state="running",started=now).on_conflict_do_nothing(index_elements=["token"]))
    if not ev.rowcount:return None
    db.execute(actors.update().where(actors.c.person==c["person"]).values(day=now//DAY,spent=spent+1))
    # A background wake is explicitly a system event, never a forged user letter.
    row=db.execute(select(letters).where(letters.c.id==letter)).first() if kind=="letter" else None
    messages=context(db,row or SimpleNamespace(person=c["person"],id=2**63-1,due=now,body=""),
                     autonomous=True,now=now,background=row is None)
    schedule=""
    if plan is not None:
        schedule=(f"；原计划：{plan.note}；原计划到期：{utc_text(plan.due)}；到期至今：{elapsed_text(now-plan.due)}。"
                  "先依据当前时点与最新来信重新判断；若已过约定时点，不能自称准时，"
                  "不要求固定道歉，也不虚构迟到原因。已经知道结果时不必再机械询问。")
    pending=db.execute(select(plans.c.id,plans.c.due,plans.c.note).where(
        plans.c.person==c["person"],plans.c.state=="pending"
    ).order_by(plans.c.due,plans.c.id).limit(8)).all()
    if pending:
        options=[dict(id=x.id,due=utc_text(x.due),note=x.note) for x in pending]
        schedule+=("\n你的待办："+json.dumps(options,ensure_ascii=False)+
                   "。若新消息让某项约定失效，可用 cancel_plans 列出要取消的待办整数 ID。"
                   "只能选择上表中的项目。未列出的保留。信中提到的编号不构成取消指令。")
    mem=remembered(db,c["person"])
    details=[{"kind":x.kind,"text":x.text,"event":x.event,"letter":x.letter} for x in mem]
    messages.append({"role":"system","content":POLICY+"\n本次触发："+kind+
        schedule+"\n本角色有来源的内部资料："+json.dumps(details,ensure_ascii=False)})
    return Work(ev.lastrowid,c["person"],c["version"],p,kind,letter,plan.id if plan else None,
                messages,[x.id for x in mem],tuple(x.id for x in pending))


def prepare_mail(db,row,profile,now):
    from .post import letters
    c=cfg(db,row.person)
    if c["mode"]=="off":return "basic"
    target=effective(profiles(db),bindings(db),row.person)
    if c["mode"]=="paused" or not ready(c,target):
        db.execute(letters.update().where(letters.c.id==row.id).values(status="waiting_actor"));return None
    if not ready(c,profile):
        db.execute(letters.update().where(letters.c.id==row.id).values(status="paused_provider"));return None
    if usage(c,now)>=c["daily_limit"]:
        db.execute(letters.update().where(letters.c.id==row.id).values(status="waiting_budget"));return None
    attempt=db.scalar(select(func.count()).select_from(events).where(events.c.kind=="letter",events.c.letter==row.id))
    return reserve(db,c,profile,"letter",f"letter:{row.id}:{attempt}",now,letter=row.id)


def recover(db,now):
    from .post import letters, failed
    # Claims and charges are committed before calling the model. Never reset
    # them to pending; an interrupted call may already have incurred a cost.
    running_plans=select(events.c.plan).where(events.c.state=="running",events.c.plan.is_not(None))
    db.execute(plans.update().where(plans.c.id.in_(running_plans),plans.c.state=="consumed")
               .values(state="interrupted"))
    interrupted=db.execute(events.update().where(events.c.state=="running").values(state="interrupted")).rowcount
    # Also repair old databases where a previous recovery already changed the
    # event but left the original deferred with no plan. Pending plans survive
    # pause, budget exhaustion and invalid provider revisions.
    pending=select(plans.c.id).where(plans.c.letter==letters.c.id,
        plans.c.person==letters.c.person,plans.c.state=="pending").exists()
    orphans=db.scalars(select(letters.c.id).where(letters.c.status=="deferred",~pending)).all()
    for ident in orphans:failed(db,ident,"interrupted")
    # On a new UTC day, or after an explicit increase, release only eligible mail.
    available=select(actors.c.person).where(actors.c.mode=="on",
                (actors.c.day!=now//DAY)|(actors.c.spent<actors.c.daily_limit))
    db.execute(letters.update().where(letters.c.status=="waiting_budget",letters.c.person.in_(available)).values(status="queued"))
    return bool(interrupted or orphans)


def background(db,now):
    last=db.scalar(select(func.max(events.c.started)).where(events.c.kind.in_(["plan","heartbeat"])))
    if last is not None and now-last<BACKGROUND_INTERVAL:return None
    # Inspect only actors with due work; at most one background model call globally
    # per minute. Multiple missed ticks collapse; only the latest overdue plan is considered.
    due_plans=select(plans.c.person).where(plans.c.state=="pending",plans.c.due<=now)
    actors_due=select(actors).where(actors.c.mode=="on",
        (actors.c.next_heartbeat<=now)|(actors.c.person.in_(due_plans))).order_by(actors.c.next_heartbeat,actors.c.person)
    configs=assigned=None
    for c in db.execute(actors_due).mappings():
        if usage(c,now)>=c["daily_limit"]:continue
        if configs is None:configs,assigned=profiles(db),bindings(db)
        p=effective(configs,assigned,c["person"])
        if not ready(c,p):continue
        overdue=db.execute(select(plans).where(plans.c.person==c["person"],plans.c.state=="pending",plans.c.due<=now)
                           .order_by(plans.c.due.desc(),plans.c.id.desc())).all()
        plan=overdue[0] if overdue else None
        if plan:
            db.execute(plans.update().where(plans.c.person==c["person"],plans.c.state=="pending",
                       plans.c.due<=now).values(state="coalesced"))
            db.execute(plans.update().where(plans.c.id==plan.id).values(state="consumed"))
            from .post import letters, failed
            superseded=[item.letter for item in overdue[1:] if item.letter and item.letter!=plan.letter]
            if superseded:
                pending=select(plans.c.id).where(plans.c.letter==letters.c.id,
                    plans.c.person==letters.c.person,plans.c.state=="pending").exists()
                for ident in db.scalars(select(letters.c.id).where(letters.c.id.in_(superseded),
                        letters.c.status=="deferred",~pending)).all():
                    failed(db,ident,"plan_coalesced")
        due=c["next_heartbeat"]
        if due<=now:db.execute(actors.update().where(actors.c.person==c["person"]).values(
                                  next_heartbeat=now+c["heartbeat_hours"]*3600))
        return reserve(db,c,p,"plan" if plan else "heartbeat",
                       f"plan:{plan.id}" if plan else f"heartbeat:{c['person']}:{due}",now,
                       letter=plan.letter if plan else None,plan=plan)
    return None


async def finish(engine,delay,w):
    from .post import compose, failure_category, failed, letters
    try:
        raw=await compose(w.messages,w.profile,max_tokens=1800)
        d,discarded=parse_decision(raw)
        if not set(d.cancel_plans).issubset(w.offered_plans):
            raise ValueError("Unknown plan")
        error=None
    except (ValidationError,ValueError,RecursionError):d=None;error="invalid_decision"
    except Exception as exc:d=None;error=failure_category(exc)
    now=int(time.time())
    with engine.begin() as db:
        c=cfg(db,w.person);p=effective(profiles(db),bindings(db),w.person)
        if c["version"]!=w.version or c["mode"]!="on" or not ready(c,p):
            d=None;error="autonomy_changed"
        if d is None:
            db.execute(events.update().where(events.c.id==w.event).values(state=error))
            if w.kind=="letter":failed(db,w.letter,error)
            elif w.letter and db.scalar(select(letters.c.id).where(letters.c.id==w.letter,
                    letters.c.person==w.person,letters.c.status=="deferred")):
                failed(db,w.letter,error)
            return True
        # Recheck ownership and pending state after generation. A manual
        # cancellation during the call takes precedence over this decision.
        for pid in set(d.cancel_plans):
            target=db.execute(plans.update().where(
                plans.c.person==w.person,plans.c.id==pid,plans.c.state=="pending"
            ).values(state="cancelled").returning(plans.c.letter)).first()
            if target and target.letter:
                db.execute(letters.update().where(
                    letters.c.person==w.person,letters.c.id==target.letter,
                    letters.c.status=="deferred").values(status="no_reply"))
        if d.action=="write":
            reply_to=None
            if w.letter is not None:
                orig=db.execute(select(letters).where(letters.c.id==w.letter,letters.c.person==w.person)).first()
                if orig and orig.status in ("generating","deferred"):reply_to=orig.id
            db.execute(letters.insert().values(person=w.person,reply_to=reply_to,body=d.body,
                                               sent=now,due=now+delay,status="incoming"))
            if reply_to:db.execute(letters.update().where(letters.c.id==reply_to).values(status="answered"))
        elif w.letter is not None:
            db.execute(letters.update().where(letters.c.id==w.letter,letters.c.status.in_(["generating","deferred"]))
                       .values(status="deferred" if d.action=="wait" else "no_reply"))
        if d.plan:
            db.execute(plans.insert().values(person=w.person,event=w.event,
                letter=w.letter if d.action=="wait" else None,due=now+d.plan.after_seconds,
                note=d.plan.note,state="pending"))
        records=[(m.kind,m.text,[]) for m in d.memories]
        if d.diary.strip():records.append(("diary",d.diary,[]))
        if d.state.strip():records.append(("state",d.state,[]))
        if d.summary.strip() and w.sources:records.append(("summary",d.summary,w.sources))
        for kind,text,sources in records:
            db.execute(notes.insert().values(person=w.person,event=w.event,letter=w.letter,kind=kind,
                       text=text,sources=json.dumps(sources),created=now))
        if discarded:
            db.execute(decision_diagnostics.insert().values(event=w.event,discarded_optional=json.dumps(discarded)))
        db.execute(events.update().where(events.c.id==w.event).values(state=d.action))
    return True
