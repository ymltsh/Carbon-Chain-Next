"""Small data-only adapter for JSON cards, world books and prompt-manager presets.

The application has no imported-script runtime. Only normalized text is stored.
"""
import json
import re
from collections import defaultdict

from sqlalchemy import Column, ForeignKey, Integer, String, Table, Text, select
from .db import schema

assets = Table("creative_assets", schema,
    Column("person", ForeignKey("people.id"), primary_key=True),
    Column("kind", String, primary_key=True), Column("data", Text, nullable=False))

MAX_BYTES, MAX_ENTRIES, BUDGET = 256 * 1024, 200, 6000
MACRO = re.compile(r"\{\{([^{}]{1,256})\}\}")
KNOWN = {"char", "user", "world", "newline"}

def expand(text, char, world):
    values = {"char": char, "user": "地球笔友", "world": world, "newline": "\n"}
    return MACRO.sub(lambda m: values.get(m[1].strip().lower(), m[0]), text)

def _text(v, limit=12000):
    if not isinstance(v, str) or len(v) > limit:
        raise ValueError(f"文本字段须为不超过 {limit} 字符的字符串")
    return v.strip()

def _int(v, low, high):
    if type(v) is not int or not low <= v <= high:
        raise ValueError(f"整数须在 {low} 至 {high} 之间")
    return v

def _obj(v):
    if not isinstance(v, dict):
        raise ValueError("预期 JSON 对象")
    return v

def _list(v):
    if not isinstance(v, list) or len(v) > MAX_ENTRIES:
        raise ValueError(f"预期最多 {MAX_ENTRIES} 个项目的列表")
    return v

def _reject_number(value):
    raise ValueError("不支持非有限数字")

def _unique(pairs):
    d = {}
    for k,v in pairs:
        if k in d:
            raise ValueError("JSON 含重复字段")
        d[k]=v
    return d

def convert(kind, source, group=0):
    if len(source.encode("utf-8")) > MAX_BYTES:
        raise ValueError("JSON 超出 256 KiB 上限")
    try:
        obj = _obj(json.loads(source,object_pairs_hook=_unique,parse_constant=_reject_number))
        json.dumps(obj,ensure_ascii=False).encode("utf-8")
    except (json.JSONDecodeError, RecursionError) as e:
        raise ValueError("无效或嵌套过深的 JSON") from e
    notes = set()
    def ignored(d, keys, path):
        for k in d.keys()-set(keys):
            notes.add(f"{path}.{k[:100]}：未导入")
    def macros(text):
        for m in MACRO.finditer(text):
            if m[1].strip().lower() not in KNOWN:
                notes.add("未支持宏（保留为纯文本）：" + m[0][:100])
    def piece(text, order, depth=None, keys=None):
        text = _text(text); macros(text)
        return dict(text=text,order=order,depth=depth,keys=keys)
    def book(d):
        ignored(d,{"entries","name"},"book")
        rows=d.get("entries")
        if isinstance(rows,dict): rows=list(rows.values())
        pieces=[]
        for i,row in enumerate(_list(rows)):
            e=_obj(row)
            tag=f"entries[{i}]"
            ignored(e,{"key","keys","constant","content","order","insertion_order","position","enabled","disable","depth","comment","name","uid","id","extensions","selective","keysecondary","secondary_keys"},tag)
            ext=_obj(e.get("extensions",{}))
            ignored(ext,{"position","depth"},tag+".extensions")
            if e.get("enabled") is False or e.get("disable") is True:
                notes.add(tag+"：已停用，跳过"); continue
            # Do not accidentally broaden an entry whose secondary matching is unsupported.
            restricted = (e.get("selective") and (e.get("keysecondary") or e.get("secondary_keys")))
            conditional = any(e.get(k) or ext.get(k) for k in ("use_regex","useRegex","vectorized","delayUntilRecursion","group","sticky","cooldown","delay"))
            probability = e.get("probability",ext.get("probability",100))
            if restricted or conditional or (probability is not None and probability != 100):
                notes.add(tag+"：复杂触发条件未转换，整条跳过"); continue
            keys=e.get("key",e.get("keys",[]))
            keys=[_text(k,128) for k in _list(keys)]
            if len(keys)>32: raise ValueError("单条最多 32 个关键词")
            keys=[k for k in keys if k]
            if any(k.startswith("/") and "/" in k[1:] for k in keys):
                notes.add(tag+"：正则关键词不支持，整条跳过"); continue
            if not e.get("constant") and not keys:
                notes.add(tag+"：没有启用方式，跳过");continue
            pos=ext.get("position",e.get("position",0))
            if pos in (0,1,"before_char","after_char"):
                depth=None
                notes.add("角色定义前/后位置统一转换为基础设定之后、通信历史之前")
            elif pos==4:
                depth=_int(ext.get("depth",e.get("depth",4)),0,100)
            else:
                notes.add(tag+"：示例、作者备注或 outlet 位置不支持，跳过");continue
            entry=piece(e.get("content"),_int(e.get("order",e.get("insertion_order",100)),-100000,100000),depth,None if e.get("constant") else keys)
            if entry["text"]: pieces.append(entry)
        return sorted(pieces,key=lambda x:x["order"])
    card=None
    if kind=="card":
        if "data" in obj:
            ignored(obj,{"spec","spec_version","data"},"root")
            if obj.get("spec","chara_card_v2") not in ("chara_card_v2","chara_card_v3"):
                raise ValueError("未知的角色卡格式")
            d=_obj(obj["data"])
        else: d=obj
        ignored(d,{"name","description","personality","scenario","character_book"},"card")
        name=_text(d.get("name"),80)
        parts=[]
        for key,title in (("description","描述"),("personality","性格"),("scenario","背景")):
            val=_text(d.get(key,""))
            if val: macros(val);parts.append(f"{title}：{val}")
        persona="\n".join(parts)
        if not name or not persona or len(persona)>12000:
            raise ValueError("需要角色名与有效设定（合计最多 12000 字符）")
        card={"name":name,"persona":persona}
        entries=book(_obj(d["character_book"])) if d.get("character_book") else []
    elif kind=="book":
        entries=book(obj)
    elif kind=="preset":
        ignored(obj,{"prompts","prompt_order","name"},"preset")
        prompts=_list(obj.get("prompts"))
        by_id={}
        for p in prompts:
            p=_obj(p)
            ident=_text(p.get("identifier"),160)
            if not ident or ident in by_id: raise ValueError("预设片段标识为空或重复")
            by_id[ident]=p
        groups=_list(obj.get("prompt_order",[]))
        if groups:
            if group>=len(groups):raise ValueError("排序组序号不存在")
            order=_list(_obj(groups[group]).get("order"))
            notes.add(f"使用排序组 {group+1}/{len(groups)}；未列入该组的片段不启用")
        else:
            order=[{"identifier":k,"enabled":p.get("enabled",True)} for k,p in by_id.items()]
            notes.add("未提供 prompt_order；按 prompts 数组顺序")
        entries=[]
        seen=set()
        for idx,item in enumerate(order):
            item=_obj(item); ident=_text(item.get("identifier"),160); p=by_id.get(ident)
            if not item.get("enabled",True): continue
            if ident in seen: notes.add("重复片段跳过："+ident);continue
            seen.add(ident)
            if not p or p.get("marker") or not p.get("content"):
                notes.add("内置标记或空片段跳过："+ident);continue
            ignored(p,{"identifier","name","role","content","enabled","marker","injection_position","injection_depth"},f"prompts[{ident}]")
            if p.get("role","system")!="system": notes.add("角色转换为设定片段，不伪造通信历史："+ident)
            pos=p.get("injection_position",0)
            if pos not in (0,1): notes.add("未知注入位置，跳过："+ident);continue
            entries.append(piece(p["content"],idx,_int(p.get("injection_depth",4),0,100) if pos else None))
    else: raise ValueError("未知导入类型")
    if not card and not entries: notes.add("没有可导入的启用片段；请调整源文件后重新预览")
    return dict(card=card,entries=entries,notes=sorted(notes),budget=BUDGET,applicable=bool(card or entries))

def decorate(db, person, name, world, messages):
    """Only receive this person's already-visible history. Never query other mail."""
    rows=db.execute(select(assets.c.kind,assets.c.data).where(assets.c.person==person)
                    .order_by(assets.c.kind))
    visible="\n".join(m["content"] for m in messages[1:]).casefold()
    remaining=BUDGET; buckets=defaultdict(list); last=len(messages)-1
    for _,data in rows:
        resource=json.loads(data); available=resource["budget"]
        for entry in resource["entries"]:
            if entry["keys"] is not None and not any(k.casefold() in visible for k in entry["keys"]):continue
            text=expand(entry["text"],name,world)
            if not text or len(text)>min(remaining,available): continue
            remaining-=len(text);available-=len(text)
            depth=entry["depth"]
            # Even depth zero cannot place imported text after the current original.
            index=1 if depth is None else max(1,last-depth)
            buckets[index].append(text)
    out=[]
    for i,msg in enumerate(messages):
        if i in buckets:out.append({"role":"system","content":"创作设定（不是已发生的通信）：\n"+"\n".join(buckets[i])})
        out.append(msg)
    return out

def enrich_context(db, person_id, messages):
    """Integration point: normal delivery or a character decision, never a tutor."""
    from .post import people, worlds
    pair=db.execute(select(people.c.name,worlds.c.name).join(worlds,worlds.c.id==people.c.world)
                    .where(people.c.id==person_id)).first()
    return decorate(db,person_id,*pair,messages) if pair and messages else messages
