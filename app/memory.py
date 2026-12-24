"""Read only the actor's own notes. No letter search or external inference."""
import json
import re
import unicodedata

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Column, ForeignKey, Index, Integer, String, Table, Text, func, select
from .db import schema

notes=Table("actor_notes",schema,Column("id",Integer,primary_key=True),
    Column("person",ForeignKey("people.id"),nullable=False),Column("event",ForeignKey("actor_events.id"),nullable=False),
    Column("letter",ForeignKey("letters.id")),Column("kind",String,nullable=False),Column("text",Text,nullable=False),
    Column("sources",Text,nullable=False),Column("created",Integer,nullable=False))



EPISODES = ("experienced", "heard", "inferred")
RECENT = 3
RELATED = 3
# CJK bigrams also work inside unsegmented sentences. Keep word boundaries
# in alphabetic scripts so "art" cannot match "party".
_CJK = r"\u3400-\u9fff\u3040-\u30ff\uac00-\ud7a3"
_WORD = re.compile(fr"[{_CJK}]+|[^\W_{_CJK}]+")
_COMMON = frozenset("""
the this that these those for from and are was were with have has had
your you our they their his her she its about how what when where who
but not can could would will just dear friend today yesterday again
我在 我的 你的 他的 我们 他们 今天 昨天 这个 那个 知道 笔友 觉得
""".split())


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def terms(text):
    result = set()
    for word in _WORD.findall(text):
        if re.match(fr"[{_CJK}]", word):
            result.update(word[i:i+2] for i in range(len(word)-1))
        elif len(word) >= 3:
            result.add(word)
    return result - _COMMON


recent_index = Index("actor_notes_recent", notes.c.person, notes.c.id)
keywords = Table(
    "actor_note_terms", schema,
    Column("person", ForeignKey("people.id"), primary_key=True),
    Column("term", Text, primary_key=True),
    Column("note", ForeignKey("actor_notes.id", ondelete="CASCADE"), primary_key=True, index=True),
    sqlite_with_rowid=False,
)


def index_note(db, person, note, kind, text):
    if kind in EPISODES:
        # A blank marker records that a note without searchable words was processed.
        words = terms(normalized(text)) or {""}
        db.execute(keywords.insert(), [
            dict(person=person, note=note, term=word) for word in sorted(words)
        ])


def backfill(db):
    """Index pre-existing episodes, including those from restored snapshots."""
    recent_index.create(db, checkfirst=True)
    missing = ~select(keywords.c.note).where(keywords.c.note == notes.c.id).exists()
    query = select(notes).where(notes.c.kind.in_(EPISODES), missing)
    for row in db.execute(query):
        index_note(db, row.person, row.id, row.kind, row.text)


def recall(db, person, query=""):
    """Read a bounded set. The returned IDs are also the summary's sources."""
    base = select(notes).where(notes.c.person == person).order_by(notes.c.id.desc())
    selected = []
    for kind in ("summary", "state", "diary"):
        row = db.execute(base.where(notes.c.kind == kind).limit(1)).first()
        if row:
            selected.append(row)

    seen = set()

    def take(rows, count):
        for row in rows:
            key = (row.kind, normalized(row.text))
            if key not in seen:
                selected.append(row)
                seen.add(key)
                count -= 1
                if not count:
                    break

    episodes = base.where(notes.c.kind.in_(EPISODES))
    with db.execute(episodes) as rows:
        take(rows, RECENT)

    # Bound the SQL parameter count for long letters. Each distinct cue votes
    # once; hits on less common words contribute more than generic matches.
    cues = sorted(terms(normalized(query)), key=lambda t: (-len(t), t))[:512]
    if cues:
        hits = select(
            keywords.c.note,
            func.count().over(partition_by=keywords.c.term).label("frequency"),
        ).where(keywords.c.person == person, keywords.c.term.in_(cues)).subquery()
        scores = (select(hits.c.note, func.sum(1.0 / hits.c.frequency).label("score"))
                  .group_by(hits.c.note).subquery())
        ranked = (select(notes).join(scores, scores.c.note == notes.c.id)
                  .where(notes.c.person == person, notes.c.kind.in_(EPISODES))
                  .order_by(scores.c.score.desc(), notes.c.id.desc()))
        with db.execute(ranked) as rows:
            take(rows, RELATED)
    return sorted(selected, key=lambda row: (row.created, row.id))


class Memo(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    kind:Literal["experienced","heard","inferred"]
    text:str=Field(min_length=1,max_length=500)


def save_records(db, person, event, letter, records, now):
    for kind, text, sources in records:
        saved = db.execute(notes.insert().values(person=person, event=event, letter=letter,
            kind=kind, text=text, sources=json.dumps(sources), created=now))
        index_note(db, person, saved.lastrowid, kind, text)
