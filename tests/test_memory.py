"""Offline recall behavior with real SQLite records, never a live provider."""
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import func, select
from app.agency import events
from app.memory import backfill, index_note, keywords, notes, recall
from app.post import database, people, worlds


class Recall(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "post.db"
        self.engine = database(self.path)
        self.addCleanup(self.engine.dispose)
        with self.engine.begin() as db:
            for person in (1, 2):
                db.execute(worlds.insert().values(name=str(person), lore="Test", language="L", render="R"))
                db.execute(people.insert().values(world=person, name="Alex", persona="Test"))
                db.execute(events.insert().values(person=person, kind="heartbeat",
                           token=str(person), state="silence", started=1))

    def add(self, text, kind="heard", person=1, indexed=True):
        with self.engine.begin() as db:
            ident = db.execute(notes.insert().values(person=person, event=person, text=text,
                               kind=kind, created=10, sources="[]")).lastrowid
            if indexed:
                index_note(db, person, ident, kind, text)
            return ident

    def ids(self, query=""):
        with self.engine.connect() as db:
            return [r.id for r in recall(db, 1, query)]

    def test_recency_and_independent_latest_records(self):
        recent = [self.add(f"Weather {i}") for i in range(3)]
        for i in range(12):
            latest = [self.add(f"{kind} {i}",kind) for kind in ("state","diary","summary")]
        self.assertEqual(self.ids(), recent + latest)
        self.assertEqual(self.ids("Weather"), recent + latest)

    def test_mixed_language_isolation_deduplication_and_budget(self):
        self.add("父亲带我去琴行（violin）")
        old = self.add("父亲带我去琴行（violin）")
        self.add("父亲带我去琴行（violin）",person=2)
        self.add("party")
        recent = [self.add(f"Weather {i}") for i in range(3)]
        for q in ("又走过那家琴行", "My father bought a VIOLIN.", "父亲"):
            self.assertEqual(self.ids(q), [old] + recent)
        self.assertEqual(self.ids("art"), recent)
        self.assertEqual(self.ids("father"), recent)
        self.assertEqual(self.ids(" ".join(f"abcd{i}" for i in range(4000))), recent)

    def test_rare_topic_wins_and_conflicting_views_keep_their_sources(self):
        old = self.add("Disliked piano as a child")
        new = self.add("Now likes piano", "inferred")
        for i in range(10):
            self.add(f"School weather {i}")
        ids = self.ids("school piano")
        self.assertIn(old, ids)
        self.assertIn(new, ids)
        self.assertEqual(len(ids),6)

    def test_old_mailbox_indexed_once_and_rollback_is_atomic(self):
        old = self.add("unusual recital",indexed=False)
        for i in range(3):
            self.add(f"Rain {i}")
        self.engine.dispose()
        self.engine = database(self.path)
        self.addCleanup(self.engine.dispose)
        with self.engine.begin() as db:
            backfill(db)
            self.assertEqual(db.scalar(select(func.count()).select_from(keywords)
                                       .where(keywords.c.note==old)),2)
        self.assertIn(old,self.ids("recital"))
        with self.engine.connect() as db:
            index_note(db,1,old,"heard","temporary")
            db.rollback()
        self.assertNotIn(old,self.ids("temporary"))
