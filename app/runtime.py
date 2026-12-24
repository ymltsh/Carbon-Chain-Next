"""Startup policy and staging of changes for the next restart."""
import ipaddress
import json
import os
import ssl
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field, SecretStr

RANGES=[ipaddress.ip_network(s) for s in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")]
KEYS=dict(host="NEXT_HOST",port="NEXT_PORT",delay="NEXT_DELAY",password="NEXT_PASSWORD",allow_http="NEXT_ALLOW_HTTP")
BASE=dict(host="127.0.0.1", port=8765, delay=1800, password="", https=False,allow_http=False,cert_id="",revision="initial")


@dataclass(frozen=True)
class Runtime:
    host: str
    port: int
    delay: int
    password: str=field(repr=False)
    cert: str=field(repr=False)
    key: str=field(repr=False)
    allow_http: bool

    def public(self):
        return dict(host=self.host,port=self.port,delay=self.delay,https=bool(self.cert),
                    has_password=bool(self.password),allow_http=self.allow_http)


def load_saved(root):
    path=root/"runtime.json"
    if not path.exists():return BASE.copy()
    return {**BASE,**json.loads(path.read_text())}


def local_settings(root, saved=None, *, env=True):
    conf=dict(load_saved(root) if saved is None else saved)
    if env:
        for k,name in KEYS.items():
            if name in os.environ:
                v=os.environ[name]
                conf[k]=v=="1" if k=="allow_http" else v
    host=str(conf["host"]);ip=ipaddress.ip_address(host)
    if host!="127.0.0.1" and not any(ip in net for net in RANGES):
        raise ValueError("监听地址只支持 127.0.0.1 或明确的局域网 IPv4 地址。")
    port,delay=int(conf["port"]),int(conf["delay"])
    if not 1<=port<=65535 or not 0<=delay<=2**31-1:raise ValueError("端口或运输延迟无效。")
    password=str(conf["password"])
    cert=key=""
    if conf["https"] and conf["cert_id"]:
        path=root/"tls"/(str(UUID(conf["cert_id"]))+".pem")
        cert=key=str(path)
    if env and ("NEXT_CERT" in os.environ or "NEXT_KEY" in os.environ):
        cert,key=os.getenv("NEXT_CERT",""),os.getenv("NEXT_KEY","")
        if bool(cert)!=bool(key):raise ValueError("NEXT_CERT 和 NEXT_KEY 必须同时设置。")
    if conf["https"] and not cert:raise ValueError("启用 HTTPS 需要一对证书和私钥。")
    if host!="127.0.0.1":
        if len(password)<12:raise ValueError("局域网模式需要至少 12 位的独立口令。")
        if not cert and not conf["allow_http"]:raise ValueError("局域网默认要求 HTTPS；可信隔离网络使用 HTTP 需要明确允许。")
    return Runtime(host,port,delay,password,cert,key,bool(conf["allow_http"]))


def write_private(path, text):
    fd,name=tempfile.mkstemp(dir=path.parent,prefix=".next-")
    try:
        with os.fdopen(fd,"w") as f:
            f.write(text);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


class Setup(BaseModel):
    revision:str=Field(max_length=80)
    host:str=Field(max_length=80)
    port:int=Field(ge=1,le=65535)
    delay:int=Field(ge=0,le=2**31-1)
    https:bool=True
    allow_http:bool=False
    password:SecretStr|None=Field(default=None,max_length=1024)
    clear_password:bool=False
    certificate:str|None=Field(default=None,max_length=131072)
    private_key:SecretStr|None=Field(default=None,max_length=65536)


def require_private(req, active):
    # Startup validation already restricts the listener to loopback/private IPv4
    # and requires a password for LAN. Only the active, explicitly accepted
    # cleartext policy authorizes HTTP, never form data or a forwarded header.
    if active.host=="127.0.0.1" or (active.cert and req.url.scheme=="https"):
        return
    if active.allow_http and not active.cert and req.url.scheme=="http":
        return
    raise HTTPException(403,"请从服务器本机、HTTPS 或明确启用的可信局域网 HTTP 管理服务设置和备份。")


def install_runtime(app,root,active):
    @app.get("/api/runtime")
    def info(req:Request):
        require_private(req,active)
        saved=load_saved(root)
        return {"active":active.public(),"saved":{k:saved[k] for k in ("host","port","delay","https","allow_http","revision")},
                "has_saved_password":bool(saved["password"]),"has_saved_cert":bool(saved["cert_id"]),
                "overrides":[v for v in [*KEYS.values(),"NEXT_CERT","NEXT_KEY"] if v in os.environ]}

    @app.post("/api/runtime")
    async def save(v:Setup,req:Request):
        require_private(req,active)
        saved=load_saved(root)
        if saved["revision"]!=v.revision:raise HTTPException(409,"其他标签页已保存，请重新打开。")
        secret=v.private_key.get_secret_value().strip() if v.private_key else ""
        pem=(v.certificate or "").strip()
        if (secret or pem) and active.host!="127.0.0.1" and req.url.scheme!="https":
            raise HTTPException(403,"请在服务器本机或通过 HTTPS 提供证书与私钥，或在服务器设置 NEXT_CERT/NEXT_KEY。")
        if bool(secret)!=bool(pem):raise HTTPException(422,"证书与私钥必须同时提供。")
        if pem and not v.https:raise HTTPException(422,"请先选择 HTTPS。")
        if v.clear_password and v.password:raise HTTPException(422,"请勿同时设置和清除口令。")
        values={**saved,**v.model_dump(include={"host","port","delay","https","allow_http"}),
                "revision":str(uuid4())}
        if v.clear_password:values["password"]=""
        elif v.password:values["password"]=v.password.get_secret_value()
        certpath=None
        try:
            if pem:
                ident=str(uuid4());directory=root/"tls";directory.mkdir(mode=0o700,exist_ok=True)
                certpath=directory/(ident+".pem")
                write_private(certpath,pem+"\n"+secret+"\n")
                ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(certpath,password=lambda: b"")
                values["cert_id"]=ident
            # Check both persisted choices and effective startup settings; an explicit
            # environment certificate/password may supply an otherwise missing value.
            check=dict(values)
            if os.getenv("NEXT_CERT") and os.getenv("NEXT_KEY") and not check["cert_id"]:
                check["https"]=False
                check["allow_http"]=True
            if os.getenv("NEXT_PASSWORD") and not check["password"]:check["password"]=os.environ["NEXT_PASSWORD"]
            local_settings(root,check,env=False)
            local_settings(root,values)
            write_private(root/"runtime.json",json.dumps(values,ensure_ascii=False))
        except (ValueError,OSError) as exc:
            if certpath and certpath.exists():certpath.unlink()
            msg=str(exc) if isinstance(exc,ValueError) else "无法验证证书/私钥或保存设置。"
            raise HTTPException(422,msg) from None
        return {"ok":True,"restart_required":True}
