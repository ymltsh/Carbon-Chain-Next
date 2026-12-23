"""Shared SQLAlchemy table registry. Tables are additive for existing mailboxes."""
from sqlalchemy import MetaData

schema = MetaData()
