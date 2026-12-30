"""DDNet local player events. No game process access or server connection."""
import math
import os
import struct
import uuid
import zlib
from pathlib import Path

from ddnet_demo import CHARACTER_UUID, chunks, delta, portals, snapshot, unpack

EVENTS = {"hammered":"被锤击", "teleported":"进入传送门", "frozen":"变成黑蛋",
          "died":"死亡", "deep_frozen":"变成大黑蛋（深冻）", "laser_hit":"被激光命中",
          "grenade_hit":"被榴弹命中", "shotgun_hit":"被散弹命中",
          "map_entered":"进入地图", "finished":"通过终点"}
LASER = struct.unpack(">4i",bytes.fromhex("29de68a2692831b88360a2307e0d844f"))
FINISH = struct.unpack(">4i",bytes.fromhex("68bf8939ef553878908213527eb0a597"))
TEAM_KILL = bytes.fromhex("00ee610b6f909f311e93f711a95f55a086")
FREEZE_INTERVAL = 3 * 50


def directory():
    return Path(os.environ.get("APPDATA","."))/"DDNet"/"demos"/"auto"


def position(core, tick):
    # Dead reckoning can keep the previous core between snapshots.
    dt = min(4,max(0,tick-core[0])) if core[0] else 0
    return core[1]+dt*core[3]/256, core[2]+dt*core[4]/256


def nearby(tiles, pos, radius):
    x,y = pos
    for i in range(int((x-radius)//32),int((x+radius)//32)+1):
        for j in range(int((y-radius)//32),int((y+radius)//32)+1):
            tile = tiles.get((i,j))
            if tile:
                yield tile


def crossed(tiles, before, after):
    if not tiles or math.dist(before,after)<32:
        return False
    exits = set(nearby(tiles,after,28))
    for kind, number in nearby(tiles,before,40):
        if kind in (10,26) and number and (27,number) in exits:
            return True
        if kind in (31,63) and any(t==30 for t,n in exits):
            return True
    return False


def hammered(items, cid, me, before, tick):
    players = {k&65535:v for k,v in items.items() if k>>16==9 and len(v)==22}
    # HammerHit carries a position but no victim id. Require a nearby
    # different player actually swinging, then compare candidate victims.
    for key, hit in items.items():
        if key>>16!=16 or len(hit)!=2:
            continue
        distance = min(math.dist(hit,me),math.dist(hit,before))
        if distance>36:
            continue
        for attacker, core in players.items():
            if attacker==cid or core[19]!=0 or not 0<=tick-core[21]<=4:
                continue
            if math.dist(hit,position(core,tick))>90:
                continue
            if all(math.dist(hit,position(other,tick))>distance
                   for n,other in players.items() if n not in (attacker,cid)):
                return True
    return False


class Detector:
    def __init__(self, tiles):
        self.tiles = tiles
        self.previous = None
        self.next_freeze = None
        self.last_portal = -100

        self.entered = False
        self.local = None
        self.dead = False
        self.deep = False
        self.beams = set()

    def death_message(self, msg):
        # Sv_KillMsg (4 << 1) or the initiating player in Sv_KillMsgTeam.
        # All valid client ids fit one packed byte under the 0.6 protocol.
        if msg.startswith(TEAM_KILL) and len(msg)>=len(TEAM_KILL)+2:
            victim = msg[len(TEAM_KILL)+1]
        elif len(msg)>=5 and msg[0]==8 and msg[3]!=0x42:
            victim = msg[2]  # Ignore WEAPON_GAME (team changes/disconnects).
        else:
            return []
        if victim!=self.local or self.dead:return []
        self.dead = True
        self.next_freeze = None
        self.deep = False
        return ["died"]

    def impacts(self, tick, items, types, cid, pos, before):
        # Server snapshots describe effects, not who received them.
        sounds = {tuple(v[:2]) for k,v in items.items() if k>>16==19 and len(v)==3 and v[2]==6}
        others = [position(v,tick) for k,v in items.items()
                  if k>>16==9 and k&65535!=cid and len(v)==22]
        current = set()
        results = []
        for key,v in items.items():
            kind = key>>16
            if kind==14 and len(v)==2 and tuple(v) in sounds:
                if min(math.dist(pos,v),math.dist(before,v))<=120:
                    results.append("grenade_hit")
            elif kind==types.get(FINISH) and len(v)==2:
                if math.dist(pos,v)<=32 and all(math.dist(p,v)>math.dist(pos,v) for p in others):
                    results.append("finished")
            elif kind==types.get(LASER) and len(v)>=7 and v[6] in (0,1):
                identity = key,v[4]
                current.add(identity)
                if identity in self.beams or not 0<=tick-v[4]<=5:continue
                end = v[:2]
                distance = min(math.dist(pos,end),math.dist(before,end))
                if distance<=30 and all(math.dist(p,end)>distance for p in others):
                    results.append("laser_hit" if v[6]==0 else "shotgun_hit")
        self.beams = current
        return results

    def observe(self, tick, items):
        cid = next((k&65535 for k,v in items.items()
                    if k>>16==10 and len(v)==5 and v[0]==1 and v[2]>=0),None)
        if cid is not None and cid!=self.local:
            self.local,self.dead = cid,False
        core = items.get(9<<16 | cid) if cid is not None else None
        previous = self.previous
        events = []
        if cid is not None and not self.entered:
            events.append("map_entered")
            self.entered = True
        if not core or len(core)!=22:
            # Tele-gun also generates death particles, but retains the character.
            if not self.dead and previous and previous[0]==cid and any(
                    k>>16==17 and len(v)==3 and v[2]==cid for k,v in items.items()):
                self.dead = True
                events.append("died")
            self.previous = self.next_freeze = None
            self.deep = False
            self.beams.clear()
            return events
        self.dead = False
        pos = position(core,tick)
        self.previous = cid,pos,tick
        if not previous or previous[0]!=cid or tick<previous[2]:
            self.next_freeze = None
            self.last_portal = -100
            self.deep = False
            self.beams.clear()
        else:
            before = previous[1]
            if hammered(items,cid,pos,before,tick):
                events.append("hammered")
            if tick-self.last_portal>3 and crossed(self.tiles,before,pos):
                events.append("teleported")
                self.last_portal = tick
        types = {tuple(v):k for k,v in items.items() if k<65536 and len(v)==4}
        events.extend(self.impacts(tick,items,types,cid,pos,previous[1] if previous and previous[0]==cid else pos))
        ext = types.get(CHARACTER_UUID)
        character = items.get(ext<<16 | cid) if ext is not None else None
        end = character[1] if character and len(character)>1 else 0
        # Water refreshes FreezeEnd. Never restart the cadence on an extension.
        if end==-1 and not self.deep:events.append("deep_frozen")
        self.deep = end==-1
        if end>tick:
            if self.next_freeze is None or tick>=self.next_freeze:
                events.append("frozen")
                self.next_freeze = (self.next_freeze or tick)+FREEZE_INTERVAL
                if self.next_freeze<=tick:
                    self.next_freeze = tick+FREEZE_INTERVAL
        else:
            self.next_freeze = None
        return events


class Stream:
    def __init__(self, tiles):
        self.detector = Detector(tiles)
        self.tick = 0
        self.items = None

    def feed(self, kind, payload):
        if kind==-1:
            self.tick = payload
        elif kind==0:
            self.tick += payload
        elif kind==2:
            words = unpack(payload)
            if words and words[0]&255 in (0,8):
                raw = b"".join((word & 0xffffffff).to_bytes(4,"little") for word in words[:5])
                return self.detector.death_message(raw)
        elif kind==1 or (kind==3 and self.items is not None):
            data = unpack(payload)
            self.items = snapshot(data) if kind==1 else delta(self.items,data)
            return self.detector.observe(self.tick,self.items)
        return []


class DemoTail:
    """Watch growing client recordings only. Never play completed demos."""
    def __init__(self):
        self.session = uuid.uuid4().hex
        self.sizes = None
        self.path = None
        self.status = "等待 DDNet 自动录像"
        self.stream = None
        self.closed = set()

    def reset(self, path=None):
        self.session = uuid.uuid4().hex
        self.path = path
        self.stream = None
        self.offset = 0
        self.status = "等待 DDNet 自动录像"

    def poll(self, folder):
        try:
            sizes = {}
            for path in folder.glob("*.demo"):
                if path in self.closed:continue
                # Windows directory listings may cache the size until close.
                with path.open("rb") as f:
                    sizes[path] = f.seek(0,2)
            self.closed = {p for p in self.closed if p.exists()}
            prior,self.sizes = self.sizes,sizes
            if prior is None:
                for path,size in sizes.items():
                    if size>=484:
                        with path.open("rb") as f:
                            f.seek(152)
                            if any(f.read(4)):self.closed.add(path)
                return []
            if self.path and sizes.get(self.path,-1)<prior.get(self.path,0):
                self.reset()
            for path,size in sizes.items():
                if size<484 or (size<=prior.get(path,0) and path!=self.path):
                    continue
                with path.open("rb") as f:
                    header = f.read(484)
                    if header[:11]!=b"TWDEMO\x00\x060.6" or header[144:150]!=b"client" or any(header[152:156]):
                        self.closed.add(path)
                        if path==self.path:self.reset()
                        continue
                    if size<=prior.get(path,0):continue
                    start = 484+int.from_bytes(header[136:140],"big")
                    if size<start:continue
                    attach = path!=self.path
                    if attach:
                        self.reset(path)
                        self.stream = Stream(portals(f,start-484))
                        self.offset = start
                        self.status = "正在读取 DDNet 自动录像"
                    return self.read(f,size,prior.get(path,0) if attach else 0)
        except (OSError,ValueError,IndexError,struct.error,zlib.error):
            self.reset()
            self.status = "录像读取失败，等待下一次写入"
        return []

    def read(self, f, size, baseline):
        # On attach, locate a recent complete keyframe without decoding history.
        f.seek(self.offset)
        if self.offset<baseline:
            last = self.offset
            while self.offset<baseline:
                f.seek(self.offset)
                start = self.offset
                buf = f.read(min(262144,baseline-start))
                for end,kind,value in chunks(buf):
                    self.offset = start+end
                    if kind==-1 and buf[end-5]&64:last = self.offset-5
                if start==self.offset:break
            self.offset = last
        f.seek(self.offset)
        start = self.offset
        events = []
        for end,kind,value in chunks(f.read(min(size-start,1048576))):
            before = self.offset
            self.offset = start+end
            found = self.stream.feed(kind,value)
            if before>=baseline:
                events.extend((key,self.session) for key in found)
        return events
