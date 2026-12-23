"""A letter is addressed to exactly one pen pal, never a whole world."""
import asyncio
import os
import time
from uuid import uuid4
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy import (Column, Integer, String, Text, ForeignKey, MetaData,
                        Table, create_engine, select, event)
from openai import AsyncOpenAI

schema = MetaData()
mailbox = Table("mailbox", schema, Column("slot", Integer, primary_key=True),
    Column("identity", String, nullable=False))
worlds = Table("worlds", schema,
    Column("id", Integer, primary_key=True),
    Column("name", String, nullable=False), Column("lore", Text, nullable=False),
    Column("language", String, nullable=False), Column("render", String, nullable=False))
people = Table("people", schema, Column("id", Integer, primary_key=True),
    Column("world", ForeignKey("worlds.id"), nullable=False),
    Column("name", String, nullable=False), Column("persona", Text, nullable=False))
letters = Table("letters", schema, Column("id", Integer, primary_key=True),
    Column("person", ForeignKey("people.id"), nullable=False),
    Column("request", String, unique=True),
    Column("reply_to", ForeignKey("letters.id"), unique=True),
    Column("body", Text, nullable=False), Column("sent", Integer, nullable=False),
    Column("due", Integer, nullable=False), Column("status", String, nullable=False))


def database(path):
    engine = create_engine("sqlite:///" + str(path), connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def integrity(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    schema.create_all(engine)
    with engine.begin() as db:
        db.execute(insert(mailbox).values(slot=1, identity=str(uuid4())).on_conflict_do_nothing(index_elements=["slot"]))
    return engine


def context(db, letter):
    p = db.execute(select(people).where(people.c.id == letter.person)).one()
    w = db.execute(select(worlds).where(worlds.c.id == p.world)).one()
    prompt = (
        f"你是{p.name}。{p.persona}\n世界：{w.name}。{w.lore}\n"
        f"你使用{w.language}，正文以{w.render}呈现。不要解释语言映射。"
        "你和来自地球的笔友跨世界通信。以朋友的身份写一封署名回信，只输出信件。"
        "从自身经历出发，保留独立判断。不了解的事可以询问，不虚构共同经历。"
        "只理解设定允许你掌握的语言。无法理解时如实表达。不要主动批改语法。"
    )
    # Earlier pairs only. Later mail and replies still in transit must not leak.
    q = select(letters).where(letters.c.person == p.id, letters.c.due <= letter.due,
        letters.c.status != "failed", letters.c.id <= letter.id).order_by(letters.c.id.desc()).limit(16)
    history = db.execute(q).all()
    messages = [{"role": "system", "content": prompt}]
    messages.extend({"role": "assistant" if row.reply_to else "user", "content": row.body}
                    for row in reversed(history))
    return messages


async def compose(messages):
    async with AsyncOpenAI(api_key=os.environ["NEXT_API_KEY"],
            base_url=os.getenv("NEXT_BASE_URL") or "https://api.openai.com/v1",
            timeout=60, max_retries=0) as client:
        result = await client.chat.completions.create(model=os.environ["NEXT_MODEL"], messages=messages)
        body = result.choices[0].message.content
        if not body or not body.strip():
            raise ValueError("Empty reply")
        return body


async def step(engine, delay):
    with engine.begin() as db:
        row = db.execute(select(letters).where(letters.c.status == "queued",
            letters.c.due <= int(time.time())).order_by(letters.c.due, letters.c.id).limit(1)).first()
        if not row:
            return False
        messages = context(db, row)
    try:
        body = await compose(messages)
    except Exception:
        with engine.begin() as db:
            db.execute(letters.update().where(letters.c.id == row.id).values(status="failed"))
        return True
    now = int(time.time())
    with engine.begin() as db:
        db.execute(letters.insert().values(person=row.person, reply_to=row.id, body=body,
                   status="incoming", sent=now, due=now + delay))
        db.execute(letters.update().where(letters.c.id == row.id).values(status="answered"))
    return True


async def worker(engine, delay):
    while True:
        await asyncio.sleep(0.5)
        await step(engine, delay)
