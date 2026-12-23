"""Server-only provider secrets, immutable queue destinations, explicit route choices."""
import hashlib
import ipaddress
import json
import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit
from uuid import uuid4

from sqlalchemy import Column, ForeignKey, Integer, String, Table, select
from sqlalchemy.dialects.sqlite import insert

from .db import schema

providers = Table("model_providers", schema, Column("id", String, primary_key=True),
    Column("name", String, nullable=False), Column("model", String, nullable=False),
    Column("base_url", String, nullable=False), Column("secret", String, nullable=False),
    Column("revision", String, nullable=False))
env_stamp = Table("env_provider_stamp", schema, Column("slot", Integer, primary_key=True),
    Column("fingerprint", String, nullable=False), Column("revision", String, nullable=False))
routes = Table("model_routes", schema, Column("scope", String, primary_key=True), Column("ref", String, nullable=False))
queued_routes = Table("letter_model_routes", schema, Column("letter", ForeignKey("letters.id"), primary_key=True),
    Column("ref", String, nullable=False), Column("revision", String, nullable=False))


def base_url(value):
    value = value.strip().rstrip("/")
    try:
        u = urlsplit(value)
        if not u.hostname or u.username is not None or u.password is not None or u.query or u.fragment or not u.netloc:
            raise ValueError
        _ = u.port
        loopback = u.hostname == "localhost"
        try:
            loopback = loopback or ipaddress.ip_address(u.hostname).is_loopback
        except ValueError:
            pass
        if u.scheme != "https" and not (u.scheme == "http" and loopback):
            raise ValueError
        if any(c.isspace() or ord(c) < 32 or c == "\\" for c in value):
            raise ValueError
    except ValueError:
        raise ValueError("模型地址必须使用 HTTPS（本机回环可用 HTTP），不可包含凭据、查询或片段。") from None
    return value


@dataclass(frozen=True)
class Profile:
    ref: str
    name: str
    model: str
    url: str
    revision: str
    key: str = field(repr=False)

    @property
    def ready(self):
        return bool(self.key and self.model and self.url)

    def public(self):
        return dict(ref=self.ref, name=self.name, model=self.model, base_url=self.url,
                    revision=self.revision, has_key=bool(self.key), configured=self.ready)


def environment():
    try:
        url = base_url(os.getenv("NEXT_BASE_URL") or "https://api.openai.com/v1")
    except ValueError:
        url = ""
    return os.getenv("NEXT_MODEL","").strip(), url, os.getenv("NEXT_API_KEY","").strip()


def remember_environment(db):
    # Never persist or return the environment credential. The version sent to the
    # client is a random ID, unrelated to the secret and stable across restarts.
    fingerprint = hashlib.sha256(json.dumps(environment()).encode()).hexdigest()
    old = db.execute(select(env_stamp)).first()
    if old is None or old.fingerprint != fingerprint:
        values=dict(fingerprint=fingerprint,revision=str(uuid4()))
        db.execute(insert(env_stamp).values(slot=1,**values).on_conflict_do_update(index_elements=["slot"],set_=values))


def profiles(db):
    model,url,key = environment()
    revision=db.scalar(select(env_stamp.c.revision)) or ""
    env=Profile("env", "启动环境", model, url, revision, key)
    all_profiles={"env": env}
    for p in db.execute(select(providers)):
        all_profiles[p.id]=Profile(p.id,p.name,p.model,p.base_url,p.revision,p.secret)
    return all_profiles


def bindings(db):
    return dict(db.execute(select(routes.c.scope,routes.c.ref)).all())


def effective(config, assigned, person=None):
    ref = assigned.get(f"person:{person}", assigned.get("default","env"))
    return config.get(ref)


def bind(db, letter, profile):
    vals=dict(ref=profile.ref,revision=profile.revision)
    db.execute(insert(queued_routes).values(letter=letter,**vals).on_conflict_do_update(index_elements=["letter"],set_=vals))


def bound(db, letter):
    dest = db.execute(select(queued_routes).where(queued_routes.c.letter==letter)).first()
    if dest:
        profile=profiles(db).get(dest.ref)
        if profile and profile.ready and profile.revision==dest.revision:
            return profile
    return None
