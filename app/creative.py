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

MAX_BYTES, MAX_ENTRIES, BUDGET = 1024 * 1024, 512, 6000
MAX_PERSONA, MAX_KEYS, MAX_KEY_LENGTH = 24000, 200, 256
MAX_GROUPS = 200
# ST world_info_logic enum (official release/public/scripts/world-info.js).
SECONDARY_LOGIC = {0:"AND ANY",1:"NOT ALL",2:"NOT ANY",3:"AND ALL"}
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

def _list(v, limit=MAX_ENTRIES):
    if not isinstance(v, list) or len(v) > limit:
        raise ValueError(f"预期最多 {limit} 个项目的列表")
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
        raise ValueError("JSON 超出 1 MiB 上限")
    try:
        obj = _obj(json.loads(source,object_pairs_hook=_unique,parse_constant=_reject_number))
        json.dumps(obj,ensure_ascii=False).encode("utf-8")
    except (json.JSONDecodeError, RecursionError) as e:
        raise ValueError("无效或嵌套过深的 JSON") from e
    notes = set()
    skips = defaultdict(int)
    book_total = 0
    ignored_fields = defaultdict(int)
    def ignored(d, keys, path):
        for k in d.keys()-set(keys):
            if path.startswith("entries["):
                scope = "entries[].extensions" if path.endswith(".extensions") else "entries[]"
                ignored_fields[f"{scope}.{k[:100]}"] += 1
            else:
                notes.add(f"{path}.{k[:100]}：未导入")
    def skip(tag, reason):
        skips[reason] += 1
        notes.add(f"{tag}：{reason}，跳过")
    def macros(text):
        for m in MACRO.finditer(text):
            if m[1].strip().lower() not in KNOWN:
                notes.add("未支持宏（保留为纯文本）：" + m[0][:100])
    def piece(text, order, depth=None, keys=None):
        _text(text); macros(text)
        return dict(text=text,order=order,depth=depth,keys=keys)
    def book(d):
        nonlocal book_total
        ignored(d,{"entries","name"},"book")
        rows=d.get("entries")
        if isinstance(rows,dict): rows=list(rows.values())
        pieces=[]
        notes.add("关键词按已可见信件正文进行不区分大小写的子串匹配；未指定大小写/整词/扫描深度的全局默认不随文件迁移")
        for i,row in enumerate(_list(rows)):
            book_total += 1
            e=_obj(row)
            tag=f"entries[{i}]"
            ignored(e,{"key","keys","constant","content","order","insertion_order","position","enabled","disable","depth","comment","name","uid","id","extensions","selective","keysecondary","secondary_keys","selectiveLogic"},tag)
            ext=_obj(e.get("extensions",{}))
            ignored(ext,{"position","depth"},tag+".extensions")
            if e.get("enabled") is False or e.get("disable") is True:
                skip(tag,"已停用"); continue
            # Do not accidentally broaden an entry whose secondary matching is unsupported.
            restricted = bool(e.get("selective") and (e.get("keysecondary") or e.get("secondary_keys")))
            char_filter = e.get("characterFilter") or ext.get("characterFilter") or {}
            if not isinstance(char_filter, dict): raise ValueError("角色筛选格式无效")
            conditional = any(e.get(k) or ext.get(k) for k in ("use_regex","useRegex","vectorized","delayUntilRecursion","group","sticky","cooldown","delay"))
            probability = e.get("probability",ext.get("probability",100))
            if probability is not None and probability != 100:
                skip(tag,"概率触发条件未转换"); continue
            explicit_search = (any(e.get(k) is True or ext.get(k) is True for k in ("caseSensitive","matchWholeWords"))
                               or e.get("scanDepth") is not None or ext.get("scanDepth") is not None)
            if conditional or explicit_search or char_filter.get("names") or char_filter.get("tags") or any(e.get(k) or ext.get(k) for k in (
                "matchPersonaDescription","matchCharacterDescription","matchCharacterPersonality",
                "matchCharacterDepthPrompt","matchScenario","matchCreatorNotes","automationId","triggers")):
                skip(tag,"复杂触发条件未转换"); continue
            keys=e.get("key",e.get("keys",[]))
            keys=[_text(k,MAX_KEY_LENGTH) for k in _list(keys,MAX_KEYS)]
            keys=[k for k in keys if k]
            secondary=None
            logic=None
            if restricted and not e.get("constant"):
                raw=e.get("keysecondary") or e.get("secondary_keys")
                secondary=[_text(k,MAX_KEY_LENGTH) for k in _list(raw,MAX_KEYS)]
                secondary=[k for k in secondary if k]
                logic=e.get("selectiveLogic",ext.get("selectiveLogic",0))
                if type(logic) is not int or logic not in SECONDARY_LOGIC or not secondary:
                    skip(tag,"未知或空次级关键词逻辑"); continue
            if any(k.startswith("/") and "/" in k[1:] for k in keys+(secondary or [])):
                skip(tag,"正则关键词不支持"); continue
            if not e.get("constant") and not keys:
                skip(tag,"没有启用方式");continue
            pos=ext.get("position",e.get("position",0))
            if pos in (0,1,"before_char","after_char"):
                depth=None
                notes.add("角色定义前/后位置统一转换为基础设定之后、通信历史之前")
            elif pos==4:
                if e.get("role",ext.get("role",0)) not in (0,None): notes.add(tag+"：历史深度角色转换为设定片段，不伪造通信历史")
                depth=_int(ext.get("depth",e.get("depth",4)),0,100)
            else:
                skip(tag,"示例、作者备注或 outlet 位置不支持");continue
            entry=piece(e.get("content"),_int(e.get("order",e.get("insertion_order",100)),-100000,100000),depth,None if e.get("constant") else keys)
            if secondary:
                entry.update(secondary=secondary,secondary_logic=logic)
            if entry["text"].strip():
                pieces.append(entry)
                if len(entry["text"])>BUDGET: notes.add(tag+"：规范化全文保留，原文长度超过每次生成预算，不截断注入；宏替换后仍超限则整条跳过")
            else: skip(tag,"正文为空")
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
            val=_text(d.get(key,""),MAX_PERSONA)
            if val: macros(val);parts.append(f"{title}：{val}")
        persona="\n".join(parts)
        if not name or not persona or len(persona)>MAX_PERSONA:
            raise ValueError(f"需要角色名与有效设定（合计最多 {MAX_PERSONA} 字符）")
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
        groups=_list(obj.get("prompt_order",[]),MAX_GROUPS)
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
    notes.update(f"{k}：未导入（{n} 条）" for k,n in ignored_fields.items())
    return dict(card=card,entries=entries,notes=sorted(notes),budget=BUDGET,applicable=bool(card or entries),
                summary={"book_total":book_total,"book_accepted":book_total-sum(skips.values()),"skipped":dict(skips),
                         "entries_over_budget":sum(len(e["text"])>BUDGET for e in entries)})

def decorate(db, person, name, world, messages):
    """Only receive this person's already-visible history. Never query other mail."""
    rows=db.execute(select(assets.c.kind,assets.c.data).where(assets.c.person==person)
                    .order_by(assets.c.kind))
    visible="\n".join(m["content"] for m in messages[1:]).casefold()
    remaining=BUDGET; buckets=defaultdict(list); last=len(messages)-1
    for _,data in rows:
        resource=json.loads(data); available=resource["budget"]
        for entry in resource["entries"]:
            text=expand(entry["text"],name,world)
            if not text or len(text)>min(remaining,available): continue
            if entry["keys"] is not None and not any(k.casefold() in visible for k in entry["keys"]):continue
            if entry.get("secondary"):
                matches=[k.casefold() in visible for k in entry["secondary"]]
                logic=entry.get("secondary_logic")
                allowed={0:any(matches),1:not all(matches),2:not any(matches),3:all(matches)}.get(logic,False)
                if not allowed:continue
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
