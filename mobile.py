"""IM worker lifecycle, local event routing and non-secret bindings."""
import hashlib, json, os, queue, re, subprocess, threading, time
from pathlib import Path
from phone_events import Tail, EVENTS, default_log

BASE=Path(__file__).resolve().parent
MAP=Path(os.getenv("LOCALAPPDATA","."))/"Yokonex-Simulator"/"mobile-events.json"
SAFE_FIELDS=set(("connect_code uid token game_code appid sign code data id cmd command status type "
                 "name result success ack messageID message_id msg_id device devices device_list "
                 "device_count toy toys toy_list toy_count battery connected bluetooth").split())

class ReceiptLog:
    """Per-login counters and confirmed commands. Only the counters go to disk."""
    def __init__(self):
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

    @staticmethod
    def record(groups,key,cmd):
        if groups and groups[0][0]==cmd:
            groups[0][2]+=1
        else:
            groups.insert(0,[cmd,EVENTS[key],1])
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

    def web(self):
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

class LaunchLogin:
    """Single short-lived request from the hotspot. Only Tk starts an IM worker."""
    def __init__(self,path=MAP.with_name("paired-im.sha256")):
        self.path=path
        self.lock=threading.Lock()
        self.pending=self.candidate=None
        self.session=None
        self.viewer=None
        self.snapshot={}
        self.next_allowed=0
        self.enabled=True
        self.epoch=0

    def offer(self,auth,viewer=None,fields=()):
        with self.lock:
            now=time.monotonic()
            if not self.enabled or self.pending or now<self.next_allowed:return False
            self.pending=(now,auth,self.epoch,viewer,tuple(fields))
            self.next_allowed=now+1
            return True

    def cancel(self,disable=False):
        with self.lock:
            self.epoch+=1
            self.pending=self.candidate=None
            self.viewer=None
            self.snapshot={}
            if disable:self.enabled=False

    def poll(self,m,confirm,note):
        with self.lock:
            request,self.pending=self.pending,None
        if not request:return
        created,auth,epoch,viewer,fields=request
        previous=m.proc
        if previous and previous is not self.session:
            note("手动登录中或已连接，请先断开再从 App 启动。")
            return
        if time.monotonic()-created>15:return
        uid=auth["uid"].removeprefix("game_")
        fingerprint=hashlib.sha256(uid.encode()).hexdigest()
        try:paired=self.path.read_bytes()==fingerprint.encode()
        except OSError:paired=False
        if not paired and not confirm(uid[-4:]):return
        if epoch!=self.epoch or m.proc is not previous or time.monotonic()-created>90:
            note("请求已失效，请重新点「开始游戏」。")
            return
        try:
            m.connect(auth)
            m.receipts.diagnostic(dict(kind="launch",fields=fields))
            self.session=m.proc
            with self.lock:
                self.viewer=viewer
                self.snapshot={"state":"connecting"}
            self.candidate=(m.proc,fingerprint) if not paired else None
            note("已收到役次元启动请求，正在登录 IM…")
        except OSError:
            m.close()
            note("无法启动手机登录组件。")

    def publish(self,m):
        if not self.viewer:return
        if not m.proc or self.session is not m.proc:
            self.snapshot={"state":"offline"}
        elif m.online:
            self.snapshot={"state":"online","bound":len(m.mapping),
                           "preview":m.preview,"linked":m.linked,
                           **m.receipts.web()}

    def status(self,viewer):
        with self.lock:
            if viewer and self.viewer==viewer:return self.snapshot
            return {"state":"guest"}

    def remember(self,m,note):
        candidate,self.candidate=self.candidate,None
        if not candidate or candidate[0] is not m.proc or not m.online:return
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            self.path.write_bytes(candidate[1].encode())
        except OSError:note("未能保存账号配对，下次需重新确认。")

class Mobile:
    def __init__(self,path=MAP,log=None):
        self.path=path
        self.log=log or default_log()
        self.tail=Tail()
        self.queue=queue.Queue()
        self.proc=None
        self.online=False
        self.linked=False
        self.wait=self.last=self.timeout=0
        self.preview=False
        self.sent=0
        self.receipts=ReceiptLog()
        self.sequence=0
        try:
            self.mapping={k:v for k,v in json.loads(path.read_text("utf8")).items() if k in EVENTS and valid(v)}
        except (OSError,ValueError,AttributeError):self.mapping={}

    def bind(self,key,cmd):
        if key not in EVENTS or cmd and not valid(cmd):raise ValueError()
        self.linked=False
        m=dict(self.mapping)
        if cmd:m[key]=cmd
        else:m.pop(key,None)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(m,ensure_ascii=False,indent=2),"utf8")
        tmp.replace(self.path)
        self.mapping=m

    def connect(self,auth):
        self.close()
        self.receipts=ReceiptLog()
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
        self.linked=False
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
                self.linked=False
            elif t=="sent":
                if not self.receipts.sent(v):continue
                self.wait=0
                self.sent+=1
            elif t!="qr":self.close()
            yield t,v
        if self.proc:self.receipts.flush(self.path.with_name("im-diagnostic.json"))
        if (self.timeout and time.monotonic()>self.timeout) or (self.wait and time.monotonic()>self.wait):
            self.close()
            yield "timeout",""

    def start(self,live=False):
        if live and (not self.online or not self.mapping):return False
        self.tail=Tail()
        self.tail.poll(self.log)
        self.preview=True
        self.linked=bool(live)
        return True

    def send(self,key):
        now=time.monotonic()
        cmd=self.mapping.get(key)
        if not self.online or not valid(cmd):return "未连接或没有绑定"
        if self.wait or now-self.last<.3:return "跳过 · 正在发送或间隔不足"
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
        for key,session in self.tail.poll(self.log):
            if session!=self.tail.session:continue
            label=EVENTS[key]
            if key not in self.mapping:yield label+" · 未绑定"
            elif self.linked:yield label+" · "+self.send(key)
            else:yield label+" · 预览 → "+self.mapping[key]
