"""Opt-in local DDNet receive log reader. Growing files only, no network access."""
import time
import struct
import uuid
import zlib

from ddnet_demo import delta, portals
from ddnet_events import Detector, TEAM_KILL


def integer(buf, pos):
    head = byte = buf[pos]
    pos += 1
    value = head & 63
    shift = 6
    while byte & 128:
        if shift>27:raise ValueError("invalid integer")
        byte = buf[pos]
        pos += 1
        value |= (byte & 127)<<shift
        shift += 7
    return (~value if head & 64 else value),pos


def messages(body):
    pos = 0
    while pos+2<=len(body):
        a,b = body[pos:pos+2]
        size = (a&63)*16+(b&15)
        pos += 3 if a&64 else 2
        if size<1 or pos+size>len(body):return
        if body[pos] in (5,8,11,13,15) or body.startswith(TEAM_KILL,pos):
            yield body[pos:pos+size]
        pos += size


class LiveTail:
    def __init__(self):
        self.known = None
        self.path = None
        self.offset = 0
        self.reset()
        self.baseline = 0
        self.candidate = None
        self.status = "等待实时日志写入，请确认游戏已开启记录并进服"

    def reset(self):
        self.session = uuid.uuid4().hex
        self.detector = Detector({})
        self.history = {}
        self.parts = {}
        self.tick = -1
        self.last_frame = None
        self.next_map_check = 0
        self.map_crc = None
        self.map_name = ""
        self.status = "等待完整快照，请重新进服"

    def load_map(self, folder):
        if self.map_crc is None or time.monotonic()<self.next_map_check:return
        self.next_map_check = time.monotonic()+1
        # Match only a locally recorded map. Never use a server-provided path.
        # Match local cache names, then verify the map contents against the
        # server CRC before reading a layer. Never open a path from a message.
        if self.map_name:
            for sub in ("downloadedmaps","maps"):
                for path in (folder.parent/sub).glob("*.map"):
                    stem = path.stem
                    if stem!=self.map_name and stem.rpartition("_")[0]!=self.map_name:continue
                    try:
                        with path.open("rb") as f:
                            size = f.seek(0,2)
                            if size>64*1024*1024:continue
                            f.seek(0)
                            if zlib.crc32(f.read(size))!=self.map_crc:continue
                            self.detector.tiles = portals(f,size,0)
                            self.map_crc = None
                            return
                    except (OSError,ValueError,struct.error,zlib.error):
                        continue
        recordings = (folder.parent/"demos"/"auto").glob("*.demo")
        for path in sorted(recordings,key=lambda p:p.stat().st_ctime,reverse=True):
            with path.open("rb") as f:
                header = f.read(484)
                if header[:7]!=b"TWDEMO\x00" or int.from_bytes(header[140:144],"big")!=self.map_crc:continue
                size = int.from_bytes(header[136:140],"big")
                if f.seek(0,2)>=484+size:
                    self.detector.tiles = portals(f,size)
                    self.map_crc = None
                    return

    def process(self, msg):
        if msg[0]==8 or msg.startswith(TEAM_KILL):
            return self.detector.death_message(msg)
        if msg[0]==5:
            crc,_ = integer(msg,msg.index(0,1)+1)
            self.reset()
            self.map_name = msg[1:msg.index(0,1)].decode("utf8","replace")
            self.map_crc = crc & 0xffffffff
            return []
        tick,pos = integer(msg,1)
        diff,pos = integer(msg,pos)
        base = tick-diff
        if tick<=self.tick or tick<0:return []
        if base>=0 and base not in self.history:
            self.status = "快照不同步，请重新进服"
            return []
        old = self.history.get(base,{})
        if msg[0]==13:
            items = old
        else:
            count,index = 1,0
            if msg[0]==11:
                count,pos = integer(msg,pos)
                index,pos = integer(msg,pos)
            crc,pos = integer(msg,pos)
            size,pos = integer(msg,pos)
            if not 0<=index<count<=64 or not 0<size<=900 or pos+size!=len(msg):
                return []
            key = tick,base,count,crc
            if len(self.parts)>8:self.parts.clear()
            parts = self.parts.setdefault(key,{})
            parts[index] = msg[pos:]
            if len(parts)!=count:return []
            payload = b"".join(parts[n] for n in range(count))
            del self.parts[key]
            data = []
            pos = 0
            while pos<len(payload):
                value,pos = integer(payload,pos)
                data.append(value)
            items = delta(old,data)
            if (sum(map(sum,items.values()))-crc)&0xffffffff:return []
        self.last_frame = time.monotonic()
        self.tick = tick
        self.history[tick] = items
        while len(self.history)>150:
            del self.history[next(iter(self.history))]
        self.status = "DDNet 实时读取中" if self.detector.tiles else "实时读取中 · 暂无传送层"
        return self.detector.observe(tick,items)

    def poll(self, folder):
        try:
            if self.last_frame is not None and time.monotonic()-self.last_frame>3:
                self.last_frame = None
                self.session = uuid.uuid4().hex
                self.status = "实时数据已暂停，请检查游戏记录和连接"
            files = set(folder.glob("network_recv_*.txt"))
            if self.known is None:
                self.known = files
                self.candidate = max(files,default=None,key=lambda p:p.stat().st_ctime)
                if self.candidate:
                    with self.candidate.open("rb") as f:
                        self.baseline = f.seek(0,2)
                return []
            new = files-self.known
            self.known = files
            if new:
                self.candidate = None
                self.baseline = 0
                self.path = max(new,key=lambda p:p.stat().st_ctime)
                self.offset = 0
                self.reset()
            elif self.candidate and self.candidate in files:
                # Only rebuild from a log that is still being written. Never
                # enqueue events from the prefix that predates this listener.
                with self.candidate.open("rb") as f:
                    if f.seek(0,2)<=self.baseline:return []
                self.path,self.candidate = self.candidate,None
                self.reset()
            elif self.path and self.path not in files:
                self.path = None
                self.reset()
                self.status = "实时日志已关闭，请重新开启记录并进服"
            if not self.path:return []
            with self.path.open("rb") as f:
                size = f.seek(0,2)
                if size-self.offset>=524288 and self.offset>=self.baseline:
                    self.path = None
                    self.reset()
                    self.status = "日志积压，请重新开启记录并进服"
                    return []
                f.seek(self.offset)
                buf = f.read(32768 if self.offset<self.baseline else 524288)
            pos = 0
            events = []
            while pos+8<=len(buf):
                kind,size = struct.unpack_from("<ii",buf,pos)
                if kind not in (0,1) or not 0<=size<=1400:
                    raise ValueError("invalid record")
                if pos+8+size>len(buf):break
                pos += 8
                if kind==1:
                    for msg in messages(buf[pos:pos+size]):
                        try:
                            found = self.process(msg)
                            if msg[0]==5:self.load_map(folder)
                        except (ValueError,IndexError):
                            continue
                        if self.offset+pos-8>=self.baseline:
                            events.extend((key,self.session) for key in found)
                pos += size
            self.offset += pos
            if self.offset<self.baseline:
                self.status = "正在恢复实时快照，跳过历史事件"
            if buf and self.map_crc is not None:self.load_map(folder)
            return events
        except (ValueError,OSError,struct.error,zlib.error):
            self.path = None
            self.reset()
            self.status = "记录异常，请重新开启记录并进服"
            return []
