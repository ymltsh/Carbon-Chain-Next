"""Deterministic Alpha2 role prompt tests; all worlds and mail are fixtures."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from sqlalchemy import select
from app.post import database, worlds, people, letters, context, step
from app.creative import assets, convert
from app.providers import providers, profiles, bind
from app.agency import actors, plans, events, background

NOW=86400*10
UNKNOWN="我的小提琴昨天断了一根弦。我把它埋在梨树下了。"
MIXED=UNKNOWN+" I am sad."
TAUGHT="The word 梨 means pear in my language."
BOUNDARY=(
    "模型能够理解原文不等于角色能够理解",
    "字形、排列和符号",
    "不能凭空得知其中的事件、情绪或含义",
    "世界背景",
    "个人经历",
    "可读部分",
    "已经学过的词",
    "关键词命中不等于角色理解",
    "不要把未经理解的事实写入回信、日记、记忆、状态、归纳或计划",
    "用自己的语言习惯自然表达",
    "逐段确定哪些文字",
    "只可谈实际看见的字形、困惑或请对方澄清",
    "不可读部分不能暗中补入可读段落的细节",
    "没有这些依据便不猜测",
    "世界中的已知事实不等于这封信中实际发生的事件",
    "并不属于角色的语言能力",
    "陌生文字也不提供问题的语义",
    "不能指出依据的就删除",
)


class RoleContext(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.engine=database(Path(tmp.name)/"post.db");self.addCleanup(self.engine.dispose)
        with self.engine.begin() as db:
            w=db.execute(worlds.insert().values(name="Fixture",lore="普通居民只懂大陆通用语，未接触地球文字。",
                language="大陆通用语",render="英语")).lastrowid
            self.world=w
            self.student=db.execute(people.insert().values(world=w,name="Student",persona="音乐学院学生，从未接触地球文字。")).lastrowid
            self.reborn=db.execute(people.insert().values(world=w,name="Reborn",persona="保留日本生活记忆，懂日语，可能认出汉字。")).lastrowid
            db.execute(providers.insert().values(id="fixture",name="fixture",model="fixture",
                base_url="http://127.0.0.1:1/v1",secret="not-a-secret",revision="v1"))
    def add(self,p,body,status="queued",due=NOW):
        with self.engine.begin() as db:
            ident=db.execute(letters.insert().values(person=p,body=body,status=status,sent=due,due=due)).lastrowid
            bind(db,ident,profiles(db)["fixture"])
            return ident
    def book(self,p):
        resource=convert("book",json.dumps({"entries":[{"key":["梨树"],"content":"Fixture dialect detail"}]}))
        with self.engine.begin() as db:
            db.execute(assets.insert().values(person=p,kind="book",
                data=json.dumps({"entries":resource["entries"],"budget":6000})))
    def prompt(self,ident):
        with self.engine.connect() as db,patch("app.post.time.time",return_value=NOW):
            row=db.execute(select(letters).where(letters.c.id==ident)).one()
            return context(db,row)

    def test_language_boundary_first_message_and_personal_exception(self):
        a=self.add(self.student,UNKNOWN);b=self.add(self.reborn,UNKNOWN)
        self.book(self.student)
        ordinary,reincarnated=self.prompt(a),self.prompt(b)
        for messages in (ordinary,reincarnated):
            self.assertEqual(messages[0]["role"],"system")
            for phrase in BOUNDARY:self.assertIn(phrase,messages[0]["content"])
            self.assertIn("大陆通用语",messages[0]["content"])
            self.assertIn("英语",messages[0]["content"])
            self.assertEqual(messages[-1],{"role":"user","content":UNKNOWN})
        self.assertNotIn("保留日本生活记忆",ordinary[0]["content"])
        self.assertIn("保留日本生活记忆",reincarnated[0]["content"])
        self.assertIn("Fixture dialect detail",str(ordinary[1:-1]))
        self.assertNotIn("Fixture dialect detail",str(reincarnated))
        with self.engine.begin() as db:db.execute(worlds.update().where(worlds.c.id==self.world).values(render="法语"))
        changed=self.prompt(a)
        self.assertIn("法语",changed[0]["content"])
        self.assertNotIn("英语",changed[0]["content"])
        with self.engine.connect() as db:self.assertEqual(db.scalar(select(letters.c.body).where(letters.c.id==a)),UNKNOWN)

    def test_known_word_mixed_language_and_unperceived_worldbook(self):
        self.add(self.student,TAUGHT,status="answered",due=NOW-10)
        self.add(self.student,UNKNOWN,status="paused_provider",due=NOW-5)
        self.add(self.reborn,"other fixture secret",status="answered",due=NOW-5)
        self.book(self.student)
        clean=self.add(self.student,"Hello.")
        messages=self.prompt(clean)
        self.assertIn(TAUGHT,str(messages));self.assertNotIn(UNKNOWN,str(messages))
        self.assertNotIn("Fixture dialect detail",str(messages))
        self.assertNotIn("other fixture secret",str(messages))
        mixed=self.add(self.student,MIXED)
        messages=self.prompt(mixed)
        self.assertEqual(messages[-1]["content"],MIXED)
        self.assertIn("Fixture dialect detail",str(messages))
        self.assertIn("可读部分",messages[0]["content"])
        self.assertIn("已经学过的词",messages[0]["content"])
        self.assertIn("不要主动批改",messages[0]["content"])

    def test_mail_times_are_metadata_not_changed_originals(self):
        arrival=NOW-86400
        first=self.add(self.student,"previous original",status="answered",due=arrival)
        with self.engine.begin() as db:
            db.execute(letters.insert().values(person=self.student,body="returning reply",reply_to=first,
                status="incoming",sent=NOW-60,due=NOW+60))
        self.add(self.student,"not perceived",status="paused_provider",due=NOW-100)
        current=self.add(self.student,"new original",due=NOW-30)
        messages=self.prompt(current)
        meta=messages[0]["content"]
        self.assertIn("当前时点：1970-01-11 00:00:00 UTC",meta)
        self.assertIn("到达时点：1970-01-10 00:00:00 UTC",meta)
        self.assertIn("写出时点：1970-01-10 23:59:00 UTC",meta)
        self.assertIn("用户可见时点：1970-01-11 00:01:00 UTC（仍在回程）",meta)
        self.assertIn("本次原信到达时点：1970-01-10 23:59:30 UTC",meta)
        self.assertIn("已过 30秒",meta)
        self.assertNotIn("not perceived",str(messages))
        self.assertEqual(messages[1:],[{"role":"user","content":"previous original"},
                                      {"role":"assistant","content":"returning reply"},
                                      {"role":"user","content":"new original"}])

    def test_plan_clock_on_time_late_and_new_information(self):
        day0=NOW
        first=self.add(self.student,"My performance is tomorrow.",status="deferred",due=day0)
        with self.engine.begin() as db:
            from app.providers import routes
            db.execute(routes.insert().values(scope=f"person:{self.student}",ref="fixture"))
            db.execute(actors.insert().values(person=self.student,mode="on",version="fixture",
                ref="fixture",revision="v1",daily_limit=4,heartbeat_hours=24,next_heartbeat=day0+10*86400,
                day=day0//86400,spent=1))
            prior=db.execute(events.insert().values(person=self.student,kind="letter",token="wait-fixture",
                letter=first,state="wait",started=day0)).lastrowid
            db.execute(plans.insert().values(person=self.student,event=prior,letter=first,
                due=day0+2*86400,note="Ask how the performance went.",state="pending"))
        # Compare the same plan's context in rollback-only claim transactions.
        def claim(at):
            with self.engine.connect() as db:
                tx=db.begin()
                try:return background(db,at).messages
                finally:tx.rollback()
        early=claim(day0+2*86400);late=claim(day0+8*86400)
        for msgs in (early,late):
            self.assertIn("原计划到期：1970-01-13 00:00:00 UTC",msgs[-1]["content"])
            self.assertIn("不能自称准时",msgs[-1]["content"])
            self.assertNotIn({"role":"user","content":""},msgs)
        self.assertIn("到期至今：0秒",early[-1]["content"])
        self.assertIn("到期至今：6天",late[-1]["content"])
        self.assertIn("当前时点：1970-01-19 00:00:00 UTC",late[0]["content"])
        self.add(self.student,"The performance already went well.",status="answered",due=day0+86400)
        self.assertIn("The performance already went well.",str(claim(day0+8*86400)))
        self.assertNotIn("The performance already went well.",str(early))

    def test_shared_ordinary_and_autonomous_model_entry(self):
        first=self.add(self.student,UNKNOWN);second=self.add(self.reborn,UNKNOWN)
        with self.engine.begin() as db:
            db.execute(actors.insert().values(person=self.reborn,mode="on",version="fixture",
                ref="fixture",revision="v1",daily_limit=4,heartbeat_hours=24,next_heartbeat=NOW+86400,
                day=NOW//86400,spent=0))
            # Explicitly select the same provider for the autonomous role.
            from app.providers import routes
            db.execute(routes.insert().values(scope=f"person:{self.reborn}",ref="fixture"))
        model=AsyncMock(side_effect=["ordinary fixture",'{"action":"silence"}'])
        with patch("app.post.time.time",return_value=NOW),patch("app.post.compose",model):
            asyncio.run(step(self.engine,0));asyncio.run(step(self.engine,0))
        self.assertEqual(model.await_count,2)
        for call in model.await_args_list:
            msgs=call.args[0]
            for phrase in BOUNDARY:self.assertIn(phrase,msgs[0]["content"])
            self.assertIn({"role":"user","content":UNKNOWN},msgs)
        with self.engine.connect() as db:
            self.assertEqual(db.scalar(select(letters.c.body).where(letters.c.id==first)),UNKNOWN)
            self.assertEqual(db.scalar(select(letters.c.body).where(letters.c.id==second)),UNKNOWN)
