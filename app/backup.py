"""Offline or server-local snapshots. Never restore over a directory or send a file over HTTP."""
import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from threading import Lock
from uuid import UUID, uuid4
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from .runtime import require_private

FORMAT="carbon-chain-next/1"
MUST_HAVE={"worlds","people","letters","mailbox"}


def reader(path):
    if path.is_symlink() or not path.is_file():raise ValueError("数据库不存在或不是普通文件。")
    con=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=10)
    con.execute("pragma trusted_schema=off")
    return con


def inspect(db):
    objects=db.execute("select type,name from sqlite_schema").fetchall()
    if not MUST_HAVE.issubset({n for t,n in objects if t=="table"}) or any(t in ("trigger","view") for t,n in objects):
        raise ValueError("不识别此数据库结构。")
    if db.execute("pragma quick_check").fetchone()!=("ok",):raise ValueError("数据库完整性检查失败。")


def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def copy_database(src, dst, scrub):
    # Create exclusively with private permissions before sqlite opens the file.
    fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    with closing(reader(src)) as original, closing(sqlite3.connect(dst)) as db:
        inspect(original)
        original.backup(db)
        db.execute("pragma trusted_schema=off");inspect(db)
        if scrub:
            db.execute("pragma secure_delete=ON")
            names={r[0] for r in db.execute("select name from sqlite_schema where type='table'")}
            if "model_providers" in names:
                for ident, in db.execute("select id from model_providers").fetchall():
                    db.execute("update model_providers set secret='',revision=? where id=?",(str(uuid4()),ident))
            if "env_provider_stamp" in names:db.execute("delete from env_provider_stamp")
            db.commit();db.execute("vacuum")
        inspect(db)


def new_snapshot(data, dest):
    dest.mkdir(mode=0o700,exist_ok=False)
    # staging is private and only the sanitized database is published
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        staged=Path(tmp)/"post.db"
        copy_database(data/"post.db",staged,True)
        meta=dict(format=FORMAT,created=datetime.now(timezone.utc).isoformat(),
                  database_sha256=digest(staged),includes_model_keys=False)
        (Path(tmp)/"manifest.json").write_text(json.dumps(meta,ensure_ascii=False))
        os.replace(staged,dest/"post.db")
        os.replace(Path(tmp)/"manifest.json",dest/"manifest.json")
    return meta


def restore_snapshot(src,dest):
    manifest=src/"manifest.json"
    if manifest.is_symlink() or manifest.stat().st_size>4096:raise ValueError("备份清单无效。")
    meta=json.loads(manifest.read_text())
    source=src/"post.db"
    if source.is_symlink() or meta.get("format")!=FORMAT or meta.get("includes_model_keys") is not False:
        raise ValueError("不识别此备份格式。")
    if digest(source)!=meta.get("database_sha256"):raise ValueError("备份文件与清单不匹配。")
    dest.mkdir(mode=0o700,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        staged=Path(tmp)/"post.db"
        # Defense in depth for an imported snapshot claiming its secrets were removed.
        copy_database(source,staged,True)
        os.replace(staged,dest/"post.db")
    return meta


def install_backups(app,root,active):
    lock=Lock();backups=root/"backups";recovered=root/"recovered"

    @app.get("/api/backups")
    def listing(req:Request):
        require_private(req,active);items=[]
        if backups.is_dir():
            for path in backups.iterdir():
                try:
                    if path.is_symlink() or str(UUID(path.name))!=path.name:continue
                    meta=json.loads((path/"manifest.json").read_text())
                    if meta.get("format")==FORMAT:items.append({"id":path.name,"created":meta["created"]})
                except (ValueError,OSError,KeyError):continue
        return sorted(items,key=lambda x:x["created"],reverse=True)

    def operate(req,restore=None):
        require_private(req,active)
        if not lock.acquire(blocking=False):raise HTTPException(409,"另一个备份操作正在进行。")
        try:
            ident=str(uuid4())
            if restore:
                recovered.mkdir(mode=0o700,exist_ok=True)
                restore_snapshot(backups/str(restore),recovered/ident)
                return {"relative_dir":"recovered/"+ident}
            backups.mkdir(mode=0o700,exist_ok=True)
            new_snapshot(root,backups/ident)
            return {"relative_dir":"backups/"+ident}
        except (ValueError,OSError,sqlite3.Error) as e:
            raise HTTPException(422,"备份或恢复未完成：请核对清单、磁盘空间和目录权限。") from None
        finally:lock.release()

    @app.post("/api/backups")
    def backup(req:Request):return operate(req)

    @app.post("/api/backups/{ident}/restore")
    def restore(ident:UUID,req:Request):return operate(req,ident)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    cmds=parser.add_subparsers(dest="action",required=True)
    for name in ("backup","restore"):
        sub=cmds.add_parser(name);sub.add_argument("source",type=Path);sub.add_argument("new_directory",type=Path)
    args=parser.parse_args()
    (new_snapshot if args.action=="backup" else restore_snapshot)(args.source,args.new_directory)
    print("Completed in a new local directory:",args.new_directory)


if __name__=="__main__":main()
