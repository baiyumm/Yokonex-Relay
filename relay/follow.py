"""只读日志预览。只依据本机映射推算，不计入实际收到的中继请求。"""
import re
import time
from pathlib import Path
from receiver import CONFIG, Packet, catalog, read_json

EVENT = re.compile(r"\bsource=([A-Za-z0-9_.-]+) event=([A-Za-z0-9_.-]+) (commandId|result)=([^\s]+)")


class Follower:
    def __init__(self, device, path=None):
        self.device = device
        self.path = path or CONFIG.parent / "logs" / "gateway.log"
        self.size = self.path.stat().st_size if self.path.exists() else 0
        self.tail = b""
        self.stamp = None
        self.reload()

    def reload(self):
        paths = [CONFIG / (k + ".json") for k in ("bluetooth_mappings","bluetooth_settings","game_integrations")]
        stamp = tuple(p.stat().st_mtime_ns for p in paths)
        if stamp == self.stamp:
            return
        maps = read_json(paths[0])["mappings"]
        self.events = read_json(paths[2])
        self.lib = catalog(self.device.family)
        self.maps = {m["command_id"]:m["waveform_id"] for m in maps if m.get("enabled") and m["device_type"]==self.device.family.lower()}
        self.stamp = stamp

    def poll(self):
        if not self.path.exists():
            self.size=0
            self.tail=b""
            return
        with self.path.open("rb") as f:
            if f.seek(0,2)<self.size:
                self.size=0
                self.tail=b""
            f.seek(self.size)
            data=f.read(131072)
            self.size=f.tell()
        if not data:
            return
        self.reload()
        lines = (self.tail+data).split(b"\n")
        self.tail = lines.pop()[-4096:]
        for line in lines:
            match=EVENT.search(line.decode("utf8","replace"))
            if match:
                self.preview(*match.groups())

    def preview(self, source, event, kind, value):
        d=self.device
        short=event.removeprefix(source+".")
        with d.lock:
            if d.halted or not d.connected:return
            if kind=="result":
                d.log("日志 · 过滤",short+"  /  "+value)
                return
            wid=self.maps.get(value)
            if not wid or wid not in self.lib:
                d.log("未绑定波形",short)
                return
            out=self.events.get(source,{}).get("event_outputs",{}).get(event,{})
            b=dict(waveformId=wid,waveform=self.lib[wid],preview=True,eventKey=event)
            if out.get("timing_mode")=="count":
                b.update(loopMode="COUNT",loopCount=out.get("repeat_count",1))
            try:
                p=Packet.parse(b,{},self.device.family)
            except (ValueError,TypeError):
                d.log("跳过预览",short+" 波形无法解析")
                return
            d.packet=p
            d.started=time.monotonic()
            d.playing=True
            d.log("日志预览",short+"   /   "+p.name,p)

