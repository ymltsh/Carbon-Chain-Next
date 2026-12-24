"""A letter is addressed to exactly one pen pal, never a whole world."""
import asyncio
import time
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import (Column, Integer, String, Text, ForeignKey,
                        Table, create_engine, select, event, and_, or_, case)
import httpx
from .db import schema
from .creative import enrich_context
from . import agency
from .providers import bound, remember_environment
from openai import AsyncOpenAI, APITimeoutError, APIConnectionError, APIStatusError

mailbox = Table("mailbox", schema, Column("slot", Integer, primary_key=True),
    Column("identity", String, nullable=False))
worlds = Table("worlds", schema,
    Column("id", Integer, primary_key=True),
    Column("name", String, nullable=False), Column("lore", Text, nullable=False),
    Column("language", String, nullable=False), Column("render", String, nullable=False))
identities = Table("world_identities", schema,
    Column("world",ForeignKey("worlds.id"),primary_key=True), Column("identity",Text,nullable=False))
people = Table("people", schema, Column("id", Integer, primary_key=True),
    Column("world", ForeignKey("worlds.id"), nullable=False),
    Column("name", String, nullable=False), Column("persona", Text, nullable=False))
letters = Table("letters", schema, Column("id", Integer, primary_key=True),
    Column("person", ForeignKey("people.id"), nullable=False),
    Column("request", String, unique=True),
    Column("reply_to", ForeignKey("letters.id"), unique=True),
    Column("body", Text, nullable=False), Column("sent", Integer, nullable=False),
    Column("due", Integer, nullable=False), Column("status", String, nullable=False))

failures = Table("delivery_failures", schema,
    Column("letter", ForeignKey("letters.id"), primary_key=True),
    Column("category", String, nullable=False))
# Character budget for historical mail bodies, including the current letter.
# No original is truncated or deleted from the mailbox.
HISTORY_CHARS = 32000
HISTORY_RECORDS = 16


def database(path):
    engine = create_engine("sqlite:///" + str(path), hide_parameters=True, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def integrity(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    schema.create_all(engine)
    with engine.begin() as db:
        remember_environment(db)
        db.execute(insert(mailbox).values(slot=1, identity=str(uuid4())).on_conflict_do_nothing(index_elements=["slot"]))
    return engine


def utc_text(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def elapsed_text(seconds):
    seconds=max(0,int(seconds))
    days, seconds=divmod(seconds,86400)
    hours, seconds=divmod(seconds,3600)
    minutes, seconds=divmod(seconds,60)
    return "".join(f"{n}{unit}" for n,unit in ((days,"天"),(hours,"小时"),(minutes,"分"),(seconds,"秒")) if n) or "0秒"


def context(db, letter, *, autonomous=False, now=None, background=False):
    p = db.execute(select(people).where(people.c.id == letter.person)).one()
    w = db.execute(select(worlds).where(worlds.c.id == p.world)).one()
    prompt = (
        f"你是{p.name}。{p.persona}\n世界：{w.name}。{w.lore}\n"
        f"你使用{w.language}，正文以{w.render}呈现。不要解释语言映射。"
        "你和来自地球的笔友跨世界通信。以朋友的身份写一封署名回信，只输出信件。"
        "从自身经历出发，保留独立判断。不了解的事可以询问，不虚构共同经历。"
        "\n【语言认知边界】实际书写语言是世界内这门语言的呈现方式，不会让你自动懂得其他语言。"
        "以世界背景提供的语言常识为基础；角色个人经历和已发生的往来可以补充例外。"
        "系统指令、人物设定、世界背景、世界书和时间参照中用来描述设定的文字仅是管理者提供给模型的表示，"
        "并不属于角色的语言能力，也不是角色亲自读过的信。"
        "【先判断、再写信或作自主判断】先在内部根据上述设定逐段确定哪些文字、词和短语是角色实际认识的，"
        "哪些是陌生的；不要输出检查过程。模型能够理解原文不等于角色能够理解。"
        "对自己不认识的文字，你只能观察字形、排列和符号，不能凭空得知其中的事件、情绪或含义。"
        "若整封信都是陌生文字且没有认识的词：只可谈实际看见的字形、困惑或请对方澄清；"
        "不能使用该信的具体人物、物件、动作、地点、情绪或问题，不能从不可读内容推断这些事实。"
        "即使原信实际上是在请你猜某个答案，陌生文字也不提供问题的语义；不要借答谜题偷读它。"
        "混合语言来信只回应可读部分；不可读部分不能暗中补入可读段落的细节。"
        "只有角色能指出实际认识的字词、已经学过的词或可读上下文作为依据时才可猜测，"
        "且必须保持该具体猜测的不确定性；没有这些依据便不猜测。不要借添加模糊措辞来掩饰整段翻译，"
        "也不要因学会个别词而突然通晓整门语言。"
        "世界书可以补充你有依据的语言知识，关键词命中不等于角色理解该词或原信；"
        "世界中的已知事实不等于这封信中实际发生的事件。"
        "无法理解时可以坦率表示困惑或请对方换一种说法，不必拒收来信，也不必强制对方换语言。"
        "不要把未经理解的事实写入回信、日记、记忆、状态、归纳或计划；"
        "可以记录自己确实看见的字形、已知部分、困惑以及有依据且明确标为不确定的推测。"
        "输出前以角色视角自检：对于输出中的每个来自本次来信的具体事物或事件，"
        "是否能指出角色已认识的字词或另一个可读来源？不能指出依据的就删除，不要靠模型自己的语言知识补全。"
        "回信以及自主决策中的所有内部记录都要通过这一检查，不输出自检过程。"
        "意思清楚时像朋友一样交流，用自己的语言习惯自然表达，不必照搬对方生硬的用词。"
        "不要主动批改语法；应邀时可以自然地解释或教一两个词。"
    )
    if autonomous:
        prompt=prompt.replace("以朋友的身份写一封署名回信，只输出信件。","你可以判断是否值得回信。")
    identity = db.scalar(select(identities.c.identity).where(identities.c.world==w.id))
    if identity:
        prompt += f"\n这位笔友在此世界选择向你公开的身份：{identity}。这不是已经发生过的共同经历。"
    # A due timestamp is not proof of perception. Only a committed response
    # or autonomous decision can put an original into the role's history.
    # Legacy "no_reply" rows may be created by turning off autonomy before
    # delivery. A later failed plan can also follow a successful perception.
    # Both require positive evidence of a completed earlier decision.
    now = int(time.time()) if now is None else now
    prior = letters.alias("original")
    perceived_silence = select(agency.events.c.id).where(
        agency.events.c.person == p.id, agency.events.c.letter == letters.c.id,
        agency.events.c.state.in_(("wait", "silence"))).exists()
    outgoing = and_(letters.c.reply_to.is_(None), letters.c.id != letter.id,
                    letters.c.due <= now,
                    or_(letters.c.status.in_(("answered", "deferred")),
                        and_(letters.c.status.in_(("no_reply", "failed")), perceived_silence)))
    # The role already knows an authored reply while it is still on its
    # return trip. A retried older original may follow newer known replies.
    authored = and_(letters.c.status == "incoming", letters.c.sent <= now,
                    or_(prior.c.person == p.id, letters.c.reply_to.is_(None)))
    seen_at = case((letters.c.status == "incoming", letters.c.sent), else_=letters.c.due)
    q = (select(letters.c.status, letters.c.body, letters.c.sent, letters.c.due).select_from(
        letters.outerjoin(prior, letters.c.reply_to == prior.c.id))
        .where(letters.c.person == p.id, or_(outgoing, authored))
        .order_by(seen_at.desc(), letters.c.id.desc()).limit(HISTORY_RECORDS - 1))
    remaining = HISTORY_CHARS - len(letter.body)
    history = []
    for row in db.execute(q):
        if len(row.body) > remaining:
            break
        history.append(row)
        remaining -= len(row.body)
    history.reverse()
    # Metadata belongs to the same bounded, visible history. Never append it
    # to the original bodies or let it participate in worldbook matching.
    timing=[f"当前时点：{utc_text(now)}。以下是通信时间参照（UTC），不是书信正文。"
            "到达时点是运输到期时间，不代表那一刻已经读到；本次实际判断发生在当前时点。"
            "写出回信不等于用户已读；不把内部调度状态、时间戳或触发标签写进信件。"
            "以实际过去的时间和最新已知信息判断，不捏造迟到原因。"]
    for i,row in enumerate(history,1):
        if row.status=="incoming":
            timing.append(f"历史通信 {i}（你写的信）写出时点：{utc_text(row.sent)}；"
                          f"已过 {elapsed_text(now-row.sent)}；用户可见时点：{utc_text(row.due)}"
                          + ("（仍在回程）" if row.due>now else "（已到可见时间，未确认已读）"))
        else:
            timing.append(f"历史通信 {i}（收到的原信）到达时点：{utc_text(row.due)}；已过 {elapsed_text(now-row.due)}")
    if not background:
        timing.append(f"本次原信到达时点：{utc_text(letter.due)}；已过 {elapsed_text(now-letter.due)}")
    prompt+="\n【时间参照】"+"\n".join(timing)
    messages=[{"role":"system","content":prompt}, *[
        {"role":"assistant" if row.status=="incoming" else "user","content":row.body}
        for row in history], {"role":"user","content":letter.body}]
    # The final empty sentinel maintains the creative insertion convention
    # for background wakes. It is not sent as a forged new user letter.
    decorated=enrich_context(db,p.id,messages)
    return decorated[:-1] if background else decorated


class EmptyReply(ValueError):
    pass


def failure_category(exc):
    if isinstance(exc, (APITimeoutError, TimeoutError)):
        return "timeout"
    if isinstance(exc, APIStatusError):
        if exc.status_code in (401, 403):
            return "credentials"
        if exc.status_code == 429:
            return "limit"
        return "provider"
    if isinstance(exc, APIConnectionError):
        return "connection"
    if isinstance(exc, EmptyReply):
        return "empty"
    return "provider"


def failed(db, letter, category):
    db.execute(letters.update().where(letters.c.id == letter).values(status="failed"))
    db.execute(insert(failures).values(letter=letter, category=category).on_conflict_do_update(
        index_elements=["letter"], set_={"category": category}))


async def compose(messages, profile, max_tokens=None):
    async with AsyncOpenAI(api_key=profile.key, base_url=profile.url,
            http_client=httpx.AsyncClient(follow_redirects=False, trust_env=False, timeout=60), timeout=60, max_retries=0) as client:
        kwargs = {"max_tokens":max_tokens} if max_tokens else {}
        result = await client.chat.completions.create(model=profile.model, messages=messages, **kwargs)
        body = result.choices[0].message.content if result.choices else None
        if not body or not body.strip():
            raise EmptyReply("Empty reply")
        return body


def recover_delivery(db, now):
    """Repair unfinished work without a model, also on an unconfigured boot."""
    stale = db.scalars(select(letters.c.id).where(letters.c.status == "generating")).all()
    for ident in stale:
        failed(db, ident, "interrupted")
    autonomous = agency.recover(db, now)
    return bool(stale or autonomous)


async def step(engine, delay):
    # Single worker per database. A surviving claim means we cannot know if a
    # provider answered before a crash. Preserve the original; never auto-resend.
    with engine.begin() as db:
        now=int(time.time())
        stale=recover_delivery(db,now)
        row = db.execute(select(letters).where(letters.c.status == "queued",
            letters.c.due <= now).order_by(letters.c.due, letters.c.id).limit(1)).first()
        if not row:
            action=agency.background(db,now)
            if not action:return bool(stale)
        else:
            profile = bound(db, row.id)
            if not profile:
                db.execute(letters.update().where(letters.c.id==row.id).values(status="paused_provider"))
                return True
            action=agency.prepare_mail(db,row,profile,now)
            if action is None:return True
            if action=="basic":messages=context(db,row,now=now)
            db.execute(letters.update().where(letters.c.id == row.id).values(status="generating"))
    if isinstance(action,agency.Work):
        return await agency.finish(engine,delay,action)
    try:
        body = await compose(messages, profile)
        if not isinstance(body, str) or not body.strip():
            raise EmptyReply("Empty reply")
    except Exception as exc:
        with engine.begin() as db:
            failed(db, row.id, failure_category(exc))
        return True
    now = int(time.time())
    with engine.begin() as db:
        db.execute(letters.insert().values(person=row.person, reply_to=row.id, body=body,
                   status="incoming", sent=now, due=now + delay))
        db.execute(letters.update().where(letters.c.id == row.id).values(status="answered"))
    return True


async def worker(engine, delay, health=None, gate=None):
    health = health if health is not None else {}
    pause = 0.5
    while True:
        await asyncio.sleep(pause)
        try:
            if gate is not None and not gate.is_set():
                # A provider might have been disabled during a failed commit.
                # Repair the prior claim even while the worker is gated.
                with engine.begin() as db:
                    recover_delivery(db,int(time.time()))
                await gate.wait()
            await step(engine, delay)
        except SQLAlchemyError:
            # Do not log SQL/parameters, letter bodies, endpoints or provider messages.
            health["status"] = "database_wait"
            pause = min(30, pause * 2)
        else:
            health["status"] = "running"
            pause = 0.5
