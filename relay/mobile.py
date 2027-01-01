"""IM worker lifecycle, local event routing and non-secret bindings."""
import json, os, queue, re, subprocess, threading, time
from pathlib import Path
from phone_events import EVENTS
from cooldowns import Cooldowns, rule
from profiles import Profiles, DEFAULT

BASE=Path(__file__).resolve().parent
MAP=Path(os.getenv("LOCALAPPDATA","."))/"Yokonex-Relay-Local"/"mobile-events.json"
SAFE_FIELDS=set(("connect_code uid token game_code appid sign code data id cmd command status type "
                 "name result success ack messageID message_id msg_id device devices device_list "
                 "device_count toy toys toy_list toy_count battery connected bluetooth").split())

class ReceiptLog:
    """Per-login counters and confirmed commands. Only the counters go to disk."""
    def __init__(self,labels=EVENTS):
        self.labels=labels
        self.pending={}
        self.groups=[]
        self.sent_groups=[]
        self.stats=dict(sent=0,confirmed=0,read=0,receipt=0,json=0,text=0,other=0,
                        untracked=0,unparsed=0,network="unknown",launch=[],signature=[],fields=[])
        self.dirty=True

    def track(self,seq,key,cmd):
        self.pending[seq]=(key,cmd,False)
        if len(self.pending)>512:del self.pending[next(iter(self.pending))]

    def sent(self,seq):
        entry=self.pending.get(seq)
        if not entry or entry[2]:return False
        self.pending[seq]=(*entry[:2],True)
        self.record(self.sent_groups,*entry[:2])
        self.stats["sent"]+=1
        self.dirty=True
        return True

    def confirm(self,seq):
        entry=self.pending.get(seq)
        if not entry or not entry[2]:return
        key,cmd,_=self.pending.pop(seq)
        self.stats["confirmed"]+=1
        self.dirty=True
        self.record(self.groups,key,cmd)

    def record(self,groups,key,cmd):
        if groups and groups[0][0]==cmd:
            groups[0][2]+=1
        else:
            groups.insert(0,[cmd,self.labels[key],1])
            del groups[60:]

    def diagnostic(self,value):
        kind=value.get("kind")
        fields=SAFE_FIELDS.intersection(value.get("fields",[]))
        if kind in ("connected","connecting","disconnected"):
            self.stats["network"]=kind
        elif kind in ("launch","signature"):
            self.stats[kind]=sorted(fields)
        elif kind in ("read","receipt","json","text","other","untracked","unparsed"):
            self.stats[kind]+=1
            if fields:self.stats["fields"]=sorted(fields.union(self.stats["fields"]))
        else:return
        self.dirty=True

    def flush(self,path):
        if not self.dirty:return
        self.dirty=False
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.stats),"utf8")
            tmp.replace(path)
        except OSError:pass

    def snapshot(self):
        return dict(events=[[name,count] for _,name,count in self.groups],
                    sentEvents=[[name,count] for _,name,count in self.sent_groups],
                    diagnostic=self.stats.copy())

def credentials(code,scan=False):
    code=code.strip()
    if scan:
        if re.fullmatch(r"[\w.-]{1,128}",code):
            return dict(game_code=code)
        raise ValueError("请填写 App 中的游戏唯一码。")
    fields=code.split()
    if len(fields)!=2 or not re.fullmatch(r"(?:game_)?[0-9]+",fields[0]) or len(fields[1])>2048:
        raise ValueError("请粘贴完整连接码，账号与令牌之间有一个空格。")
    return dict(uid=fields[0],token=fields[1])

def valid(cmd):
    return isinstance(cmd,str) and bool(re.fullmatch(r"(?:#[0-9]{1,5}|[^\W_][\w.:-]{0,127})",cmd))

class Mobile:
    def __init__(self,path=MAP,log=None):
        self.base_path=path
        self.log_override=log
        self.profiles=Profiles(path)
        self.queue=queue.Queue()
        self.proc=None
        self.online=False
        self.linked=False
        self.wait=self.last=self.timeout=0
        self.preview=False
        self.sent=0
        self.sequence=0
        self._load(self.profiles.all[self.profiles.active])

    def _load(self,p):
        self.cool=Cooldowns(self.profiles.cooldowns.get(p.id,{}))
        self.realtime=False
        self.profile=p
        self.labels=p.events
        self.path=self.base_path
        self.log=p.log(self.base_path.parent,self.log_override)
        self.tail=p.tail()
        self.receipts=ReceiptLog(self.labels)
        self.preview=False
        self.last=float("-inf")
        self.sent=0
        try:
            saved=(json.loads(self.path.read_text("utf8")) if p.id==DEFAULT
                   else self.profiles.bindings.get(p.id,{}))
            self.mapping={k:v for k,v in saved.items() if k in self.labels and valid(v)}
        except (OSError,ValueError,AttributeError):self.mapping={}

    def switch(self,p,remove=None):
        self.profiles.save(p,remove)
        self.close()
        self._load(p)

    def stop(self):
        self.linked=False
        self.cool.pending.clear()

    def set_cooldown(self,key,seconds,names):
        if key not in self.labels:raise ValueError("未知事件")
        value=rule(seconds,names)
        rules=self.cool.rules.copy()
        if any(value):rules[key]=value
        else:rules.pop(key,None)
        self.profiles.save(self.profile,rules=rules)
        self.stop()
        self.cool=Cooldowns(rules)

    def bind(self,key,cmd):
        if key not in self.labels or cmd and not valid(cmd):raise ValueError()
        self.stop()
        m=dict(self.mapping)
        if cmd:m[key]=cmd
        else:m.pop(key,None)
        self._save(m)

    def fill_missing(self):
        self.stop()
        self._save({k:self.mapping.get(k,self.profile.suggestion(k)) for k in self.labels})

    def _save(self,m):
        if self.profile.id!=DEFAULT:
            self.profiles.save(self.profile,mapping=m)
            self.mapping=m
            return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(m,ensure_ascii=False,indent=2),"utf8")
        tmp.replace(self.path)
        self.mapping=m

    def connect(self,auth):
        self.close()
        self.receipts=ReceiptLog(self.labels)
        proc=subprocess.Popen([str(BASE/"mobile_runtime/bin/node.exe"),str(BASE/"phone.mjs")],
            cwd=BASE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,text=True,encoding="utf8",errors="replace",
            env={k:v for k,v in os.environ.items() if not k.upper().startswith("NODE_")})
        self.proc=proc
        self.timeout=time.monotonic()+(215 if "game_code" in auth else 30)
        def reader():
            try:
                for line in proc.stdout:
                    if line.startswith("RELAY "):
                        msg=json.loads(line[6:])
                        self.queue.put((proc,msg["type"],msg.get("value","")))
            finally:self.queue.put((proc,"closed",""))
        threading.Thread(target=reader,daemon=True).start()
        self.write(auth)

    def write(self,body):
        self.proc.stdin.write(json.dumps(body)+"\n")
        self.proc.stdin.flush()

    def close(self):
        self.online=False
        self.stop()
        self.cool.until.clear()
        self.wait=self.timeout=0
        p,self.proc=self.proc,None
        if p:
            try:
                if p.poll() is None:p.terminate()
                p.wait(timeout=1)
            except (OSError,subprocess.TimeoutExpired):pass
            try:p.stdin.close()
            except OSError:pass

    def state(self):
        while not self.queue.empty():
            p,t,v=self.queue.get_nowait()
            if p is not self.proc:continue
            if t=="diagnostic":
                self.receipts.diagnostic(v)
                continue
            if t=="peer_read":
                self.receipts.confirm(v)
                continue
            if t=="online":
                self.online=True
                self.timeout=0
                self.stop()
            elif t=="sent":
                if not self.receipts.sent(v):continue
                if self.inflight is self.cool:self.cool.sent(self.inflight_key,time.monotonic())
                self.wait=0
                self.sent+=1
            elif t!="qr":self.close()
            yield t,v
        if self.proc:self.receipts.flush(self.path.with_name("im-diagnostic.json" if self.profile.id==DEFAULT else f"im-{self.profile.id}-diagnostic.json"))
        if (self.timeout and time.monotonic()>self.timeout) or (self.wait and time.monotonic()>self.wait):
            self.close()
            yield "timeout",""

    def ddnet_mode(self,realtime):
        if self.profile.source!="ddnet":raise ValueError("当前不是 DDNet")
        self.stop()
        self.preview=False
        self.realtime=realtime
        base=self.profile.log(self.base_path.parent,self.log_override)
        self.log=base.parent.parent/"dumps" if realtime else base
        self.tail=self.profile.tail()

    def start(self,live=False):
        if live and (not self.online or not self.mapping):return False
        self.stop()
        if self.realtime:
            from ddnet_live import LiveTail
            if not self.preview or not self.tail.path:
                self.tail=LiveTail()
            else:
                # Re-arm at the current file boundary even during catch-up.
                try:
                    with self.tail.path.open("rb") as f:
                        self.tail.baseline=f.seek(0,2)
                except OSError:self.tail=LiveTail()
        else:self.tail=self.profile.tail()
        self.tail.poll(self.log)
        self.preview=True
        self.linked=bool(live)
        return True

    def send(self,key):
        now=time.monotonic()
        cmd=self.mapping.get(key)
        if not self.online or not valid(cmd):return "未连接或没有绑定"
        if self.wait or now-self.last<.3:return "正在发送，请稍后再试"
        if not self.cool.ready(key,now):return "冷却中，请稍后再试"
        self.inflight,self.inflight_key=self.cool,key
        self.wait=now+8
        self.last=now
        self.sequence=max(self.sequence+1,int(time.time()*1000))
        self.receipts.track(self.sequence,key,cmd)
        try:self.write(dict(cmd=cmd,seq=self.sequence))
        except OSError:
            self.close()
            return "通信已断开"
        return "已提交"

    def events(self):
        if not self.preview:return
        session_before=self.tail.session
        rows=self.tail.poll(self.log)
        pending=self.cool.pending
        if session_before!=self.tail.session and pending:
            pending.clear()
            yield "游戏已重新开始，已清空旧队列。"
        for key,session in rows:
            # Keep the log cursor moving even when all events are unbound.
            if session!=self.tail.session or not self.mapping.get(key):continue
            label=self.labels[key]
            if self.linked:
                pending.append(key)
                yield label+" · 已入队"
            else:yield label+" · 预览 → "+self.mapping[key]
        now=time.monotonic()
        if not (self.linked and self.online and pending) or self.wait or now-self.last<.3:
            return
        i=self.cool.next_index(now)
        if i is not None:
            key=pending[i]
            result=self.send(key)
            if result=="已提交":pending.pop(i)
            yield self.labels[key]+" · "+result
