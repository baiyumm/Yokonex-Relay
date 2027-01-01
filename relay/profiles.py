"""Local game profiles. Never serialize login credentials or the live switch."""
from dataclasses import dataclass, asdict
import json
import re
from cooldowns import rule
import ddnet_events
import rabbit_events
RABBIT_ID = "e47658b24e2644e8979a37ae8f953d8e"
from phone_events import EVENTS, Tail, default_log

DEFAULT = "isaac"
DDNET_ID = "d81bc785ee9b4733af4d74cfc70e8b56"
ISAAC = "以撒的结合：忏悔+"
ID = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}")

def parse_events(text):
    rows = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split(maxsplit=1)
        if len(parts)!=2 or not ID.fullmatch(parts[0]):
            raise ValueError(f"第 {number} 行请按「英文ID 事件名称」填写。")
        key, label = parts[0], parts[1].strip()
        if key in rows or label in rows.values():
            raise ValueError(f"第 {number} 行的 ID 或名称重复。")
        if not label.isprintable() or len(label)>32:
            raise ValueError(f"第 {number} 行的事件名称请限制在 32 个字符内。")
        rows[key] = label
    if not 1 <= len(rows) <= 200:
        raise ValueError("请填写 1 至 200 项事件。")
    return rows

class LineTail(Tail):
    """One exact ASCII event ID per complete line in a dedicated file."""
    def __init__(self, events):
        super().__init__()
        self.ids = {key.encode("ascii"):key for key in events}

    def decode(self, lines):
        result = []
        for line in lines:
            key = self.ids.get(line.removesuffix(b"\r"))
            if key:
                result.append((key,self.session))
        return result

@dataclass(frozen=True)
class Profile:
    id: str
    name: str
    code: str
    source: str
    rows: dict
    group: str = ""

    @property
    def game(self):
        return (self.group or self.id) if self.source=="lines" else self.source

    @property
    def events(self):
        if self.source=="rabbit":return rabbit_events.EVENTS
        if self.source=="ddnet":return ddnet_events.EVENTS
        return EVENTS if self.source=="isaac" else self.rows

    def tail(self):
        if self.source=="rabbit":return rabbit_events.RabbitTail()
        if self.source=="ddnet":return ddnet_events.DemoTail()
        return Tail() if self.source=="isaac" else LineTail(self.rows)

    def log(self, root, override):
        if self.source=="rabbit":return override or rabbit_events.default_log()
        if self.source=="ddnet":return override or ddnet_events.directory()
        if self.source=="isaac":
            return override or default_log()
        return root/"game-input"/(self.id+".log")

    def suggestion(self,key):
        return key.removeprefix("isaac_rep_plus.") if self.source=="isaac" else key

def validate(p, profiles):
    if p.id!=DEFAULT and not re.fullmatch("[0-9a-f]{32}",p.id):
        raise ValueError("指令集标识无效。")
    if not p.name.strip() or not p.name.isprintable() or len(p.name)>24:
        raise ValueError("请输入 1 至 24 个字符的指令集名称。")
    if p.group and (p.source!="lines" or not re.fullmatch("[0-9a-f]{32}",p.group)):
        raise ValueError("游戏标识无效。")
    if any(q.id!=p.id and q.game==p.game and q.name.casefold()==p.name.casefold() for q in profiles.values()):
        raise ValueError("已有同名指令集。")
    if p.code and not re.fullmatch(r"[\w.-]{1,128}",p.code):
        raise ValueError("请填写游戏唯一码，或留空。请勿填写连接码。")
    if p.source not in ("isaac","lines","ddnet","rabbit") or (p.id==DEFAULT and p.source!="isaac"):
        raise ValueError("不支持该事件来源。")
    if not isinstance(p.rows,dict) or (p.source!="lines" and p.rows):
        raise ValueError("事件表无效。")
    if p.source=="lines":
        rows=parse_events("\n".join(f"{k} {v}" for k,v in p.rows.items()))
        if rows!=p.rows:
            raise ValueError("事件表格式错误。")

class Profiles:
    def __init__(self,path):
        self.path=path.with_suffix(".profiles.json")
        self.active=DEFAULT
        self.all={DEFAULT:Profile(DEFAULT,ISAAC,"com.baiyumao.isaacrepplus","isaac",{})}
        self.bindings={}
        self.cooldowns={}
        self.last={}
        self.error=False
        try:
            data=json.loads(self.path.read_text("utf8"))
            profiles={}
            for obj in data["profiles"]:
                p=Profile(**obj)
                validate(p,profiles)
                if p.id in profiles:
                    raise ValueError()
                profiles[p.id]=p
            if DEFAULT not in profiles or data["active"] not in profiles:
                raise ValueError()
            saved=data.get("bindings",{})
            if not isinstance(saved,dict) or not all(isinstance(x,dict) for x in saved.values()):
                raise ValueError()
            cooldowns=data.get("cooldowns",{})
            for pid, rules in cooldowns.items():
                for key, value in rules.items():
                    seconds, names=value
                    if key not in profiles[pid].events or rule(seconds,",".join(names))!=value:
                        raise ValueError()
            for game,key in data.get("last",{}).items():
                if key in profiles and profiles[key].game==game:self.last[game]=key
            self.last[profiles[data["active"]].game]=data["active"]
            self.cooldowns=cooldowns
            self.bindings=saved
            self.active,self.all=data["active"],profiles
        except FileNotFoundError:
            data={}
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            self.error=True
            return
        # Seed once. Never overwrite an existing DDNet profile or restore a removed one.
        if not data.get("ddnet_seeded") and DDNET_ID not in self.all and not any(
                p.source=="ddnet" or p.name.casefold()=="ddnet" for p in self.all.values()):
            self.all[DDNET_ID]=Profile(DDNET_ID,"DDNet","com.baiyumao.ddnet","ddnet",{})
            self.bindings[DDNET_ID]={key:key for key in ddnet_events.EVENTS}

        if not data.get("rabbit_seeded") and RABBIT_ID not in self.all and not any(
                p.source=="rabbit" or p.name.casefold()=="rabbit and steel" for p in self.all.values()):
            self.all[RABBIT_ID]=Profile(RABBIT_ID,"Rabbit and Steel","com.baiyumao.rabbitandsteel","rabbit",{})
            self.bindings[RABBIT_ID]={key:key for key in rabbit_events.EVENTS}

        # Migrate the built-in profile once. Preserve custom mappings and future unbinds.
        if RABBIT_ID in self.all and self.all[RABBIT_ID].source=="rabbit":
            for event in ("enrage","penalty"):
                if not data.get(f"rabbit_{event}_seeded"):
                    self.bindings.setdefault(RABBIT_ID,{}).setdefault(event,event)

    def for_game(self,game):
        return [p for p in self.all.values() if p.game==game]

    def selected(self,game):
        return self.all.get(self.last.get(game)) or self.for_game(game)[0]

    def save(self,p,remove=None,mapping=None,rules=None):
        if self.error:
            raise ValueError("指令集文件无法读取，请先检查配置。")
        profiles=self.all.copy()
        if remove:
            if remove==DEFAULT or remove==p.id:
                raise ValueError("不能移除默认指令集。")
            del profiles[remove]
        validate(p,profiles)
        previous=profiles.get(p.id)
        bindings=self.bindings.copy()
        if remove:
            bindings.pop(remove,None)
        if p.id!=DEFAULT:
            if mapping is None:
                mapping={k:v for k,v in bindings.get(p.id,{}).items()
                         if previous and k in p.events and previous.events.get(k)==p.events[k]}
            bindings[p.id]=mapping
        cooldowns=self.cooldowns.copy()
        if remove:
            cooldowns.pop(remove,None)
        if rules is None:
            rules={k:v for k,v in cooldowns.get(p.id,{}).items()
                   if previous and k in p.events and previous.events.get(k)==p.events[k]}
        cooldowns[p.id]=rules
        profiles[p.id]=p
        last={g:k for g,k in self.last.items() if k in profiles and profiles[k].game==g}
        last[p.game]=p.id
        data=dict(last=last,active=p.id,ddnet_seeded=True,rabbit_seeded=True,rabbit_enrage_seeded=True,rabbit_penalty_seeded=True,cooldowns=cooldowns,profiles=[asdict(q) for q in profiles.values()],bindings=bindings)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8")
        tmp.replace(self.path)
        self.cooldowns=cooldowns
        self.last=last
        self.active,self.all,self.bindings=p.id,profiles,bindings
