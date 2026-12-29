"""Yokonex 本机虚拟接收端。没有蓝牙驱动，也不向任何设备转发。"""
import bisect
import hmac
import json
import os
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ADDR = "02:00:00:00:00:01"
HOST = "127.0.0.1"
CONFIG = Path(os.getenv("APPDATA", ".")) / "Yokonex-Gamehub" / "config"
ROOT = Path(os.getenv("GAME_HUB_ROOT", str(Path(os.getenv("LOCALAPPDATA",".")) / "Programs" / "Yokonex-Gamehub")))
TYPES = {
    "EMS": ("EMS", ("A 通道", "B 通道")),
    "TOY": ("飞机杯", ("旋转", "吮吸", "震动")),
    "GCQ": ("灌肠机二代", ("阀门", "气泵", "水泵")),
    "GCQ_AES": ("灌肠机一代", ("蠕动泵", "水路")),
}
ADDRESSES = {k: f"02:00:00:00:00:{i:02d}" for i,k in enumerate(TYPES,1)}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def catalog(family="EMS"):
    for base in (CONFIG, ROOT / "resources" / "defaults" / "config"):
        try:
            waves = {}
            group = "ems_waveforms" if family=="EMS" else "toy_waveforms"
            for w in read_json(base / "bluetooth_settings.json")[group]:
                if family!="EMS" and w.get("device_family","toy").upper()!=family:
                    continue
                steps = []
                for step in w["steps"]:
                    row = {}
                    for key, val in step.items():
                        first, *rest = key.split("_")
                        row[first + "".join(k.title() for k in rest)] = val
                    if "controlMode" in row:
                        row["toyControlMode"]=row.pop("controlMode").upper()
                    steps.append(row)
                waves[w["id"]] = dict(id=w["id"], name=w["name"], family=family, steps=steps)
            if waves:
                return waves
        except (ValueError, OSError, TypeError, KeyError, AttributeError):
            continue
    return {}


def integer(x, low, high):
    if type(x) is not int or not low <= x <= high:
        raise ValueError("invalid number")
    return x


@dataclass(frozen=True)
class Packet:
    name: str
    wave_id: str
    rows: tuple
    ends: tuple
    mode: str
    loops: int
    raw: str
    family: str

    @classmethod
    def parse(cls, body, library, family="EMS"):
        # 后台自动联动附带完整波形；手机中继页面手动播放也可只传波形 ID。
        wave = body.get("waveform")
        if wave is None:
            wave = library.get(body.get("waveformId"))
        if not isinstance(wave, dict) or str(wave.get("family", "EMS")).upper() != family:
            raise ValueError("invalid waveform")
        steps = wave.get("steps")
        if not isinstance(steps, list) or not 1 <= len(steps) <= 4096:
            raise ValueError("invalid steps")
        rows, ends, elapsed = [], [], 0
        for r in steps:
            if not isinstance(r, dict):
                raise ValueError("invalid step")
            ms = integer(r.get("durationMs"), 1, 86400000)
            channels = TYPES[family][1]
            prefix = "channel" if family=="EMS" else "motor"
            values = [integer(r.get(prefix+letter),0,65535) for letter in "ABC"[:len(channels)]]
            rows.append((ms, *values))
            elapsed += ms
            ends.append(elapsed)
        mode = body.get("loopMode", "ONCE")
        if mode not in ("ONCE", "COUNT", "CONTINUOUS"):
            raise ValueError("unknown loopMode")
        loops = integer(body.get("loopCount", 1), 1, 9999) if mode == "COUNT" else int(mode == "ONCE")
        wid = str(wave.get("id", body.get("waveformId", "")))[:128]
        return cls(str(wave.get("name") or wid or "无名波形")[:80], wid, tuple(rows),
                   tuple(ends), mode, loops, json.dumps(body, ensure_ascii=False, indent=2), family)

    def position(self, elapsed_ms):
        # 以上一次开始时间为基准，避免 GUI 刷新频率影响分段和循环。
        loop, offset = divmod(max(0, int(elapsed_ms)), self.ends[-1])
        if self.loops and loop >= self.loops:
            return None
        i = bisect.bisect_right(self.ends, offset)
        return loop + 1, offset, i, *self.rows[i][1:]


class Device:
    def __init__(self, family="EMS"):
        self.family = family
        self.addr = ADDRESSES[family]
        self.lock = threading.RLock()
        self.token = secrets.token_urlsafe(18)
        self.library = catalog(family)
        self.connected = True
        self.playing = False
        self.packet = None
        self.count = self.seq = 0
        self.records = deque(maxlen=60)
        self.started = self.last_contact = 0
        self.halted = False
        self.info = "等待播放请求"
        self.external = False

    def log(self, action, msg, packet=None):
        self.seq += 1
        self.info = msg
        self.records.appendleft((self.seq, time.strftime("%H:%M:%S"), action, msg, packet))

    def position(self):
        if self.playing:
            pos = self.packet.position((time.monotonic()-self.started)*1000)
            if pos is None:
                self.playing = False
                self.log("结束", "本次播放完成")
            return pos

    def status(self):
        with self.lock:
            self.position()
            return dict(success=True, ok=True, scanning=False, devices=[
                dict(address=self.addr, name="虚拟 "+TYPES[self.family][0], protocol=self.family, family=self.family,
                     status="CONNECTED" if self.connected else "DISCONNECTED",
                     batteryPercent=100, rssi=-30, running=self.playing)],
                waveforms=[dict(id=k, name=w["name"], family=self.family) for k,w in self.library.items()])

    def handle(self, path, body, origin="中继"):
        with self.lock:
            self.last_contact = time.monotonic()
            if path == "/v1/status":
                return 200, self.status()
            if path == "/v1/scan":
                return 200, self.status()
            if path != "/v1/emergency-stop" and body.get("deviceAddress", self.addr) != self.addr:
                return 404, {"detail":"unknown device"}
            if path == "/v1/play":
                if self.halted or not self.connected:
                    self.log("拒收", "接收已暂停或设备已断开")
                    return 409, {"detail":"device unavailable"}
                try:
                    packet = Packet.parse(body, self.library, self.family)
                except (TypeError, ValueError):
                    self.log("拒收", "波形格式无效或不受支持")
                    return 400, {"detail":"invalid waveform"}
                self.position()
                action = origin + ("替换" if self.playing else "播放")
                self.started = time.monotonic()
                self.packet, self.playing = packet, True
                if origin=="中继": self.external=True
                self.count += 1
                self.log(action, packet.name, packet)
            elif path in ("/v1/stop", "/v1/emergency-stop", "/v1/disconnect"):
                self.playing = False
                if path == "/v1/disconnect":
                    self.connected = False
                self.log("停止", path.rsplit("/",1)[1])
            elif path == "/v1/connect":
                self.connected = True
                self.log("连接", "虚拟设备已连接")
            else:
                return 404, {"detail":"unknown route"}
            return 200, dict(ok=True, success=True, running=self.playing, deviceAddress=self.addr)


class Fleet:
    """共用一个本机中继，按虚拟地址分流，设备之间的播放和暂停互相独立。"""
    def __init__(self):
        self.token=secrets.token_urlsafe(18)
        self.devices={family:Device(family) for family in TYPES}
        self.radio=None
        self.by_addr={d.addr:d for d in self.devices.values()}

    def status(self):
        result=dict(ok=True,success=True,scanning=False,devices=[],waveforms=[])
        for dev in self.devices.values():
            info=dev.status()
            result["devices"].extend(info["devices"])
            result["waveforms"].extend(info["waveforms"])
        return result

    def handle(self,path,body,origin="中继"):
        if path in ("/v1/status","/v1/scan"):
            return 200,self.status()
        if path=="/v1/emergency-stop" or (path=="/v1/stop" and not body.get("deviceAddress")):
            if self.radio and origin=="中继":self.radio.stop()
            for dev in self.devices.values():
                dev.handle(path,{},origin)
            return 200,dict(ok=True,success=True,running=False)
        target=self.by_addr.get(str(body.get("deviceAddress","")).upper())
        if target is None:
            return 404,{"detail":"unknown virtual device"}
        addressed=dict(body,deviceAddress=target.addr)
        with target.lock:
            result=target.handle(path,addressed,origin)
            if self.radio and origin=="中继" and result[0]==200:
                if path=="/v1/play":
                    self.radio.incoming(target.family,target.packet)
                elif path in ("/v1/stop","/v1/disconnect") and target.family==self.radio.kind:
                    self.radio.stop()
            return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send_json(self, code, obj):
        data = json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def route(self):
        self.connection.settimeout(4)
        device = self.server.device
        if self.command == "GET" and self.path == "/health":
            return self.send_json(200,{"status":"ok","simulator":True})
        if not hmac.compare_digest(self.headers.get("Authorization","").encode(),("Bearer "+device.token).encode()):
            return self.send_json(401,{"detail":"unauthorized"})
        if (self.command=="GET") != (self.path=="/v1/status"):
            return self.send_json(405,{"detail":"method not allowed"})
        try:
            n = int(self.headers.get("Content-Length","0"))
            if n<0 or n>524288 or self.headers.get("Transfer-Encoding"):
                return self.send_json(413,{"detail":"request too large"})
            body = json.loads(self.rfile.read(n)) if n else {}
            if not isinstance(body,dict):
                raise ValueError
        except (ValueError, RecursionError, OSError):
            return self.send_json(400,{"detail":"invalid json"})
        if self.path=="/v1/status":
            self.server.status_reads+=1
        self.send_json(*device.handle(self.path,body,self.server.origin))

    do_GET = do_POST = route


def listen(device,port=0,origin="中继"):
    server=ThreadingHTTPServer((HOST,port),Handler)
    server.status_reads=0
    server.device,server.origin=device,origin
    server.url=f"http://{HOST}:{server.server_port}"
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server


def request(port,path,verb="GET",body=None):
    conn=HTTPConnection(HOST,port,timeout=5)
    try:
        conn.request(verb,path,json.dumps(body) if body else None,{"Content-Type":"application/json"})
        res=conn.getresponse()
        return res.status,json.loads(res.read())
    finally:
        conn.close()




