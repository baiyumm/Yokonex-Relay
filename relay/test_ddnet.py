import struct
import tempfile
import unittest
from pathlib import Path

from ddnet_demo import CHARACTER_UUID, chunks, delta, snapshot
from ddnet_events import Detector, DemoTail, EVENTS, LASER, FINISH
from ddnet_live import LiveTail
from mobile import Mobile
from profiles import Profile


def player(x=16,y=16,attack=-1):
    obj = [0]*22
    obj[1:3] = x,y
    obj[21] = attack
    return obj


def frame(end=0,x=16):
    return {32762:list(CHARACTER_UUID),10<<16:[1,0,0,0,0],
            9<<16:player(x),32762<<16:[0,end,2,0,0,0,0,0]}


def packed(value):
    v = ~value if value<0 else value
    parts = [(v&63)|(64 if value<0 else 0)]
    v >>= 6
    while v:
        parts[-1] |= 128
        parts.append(v&127)
        v >>= 7
    return bytes(parts)


def record(tick, end):
    items = frame(end)
    data = [0,len(items),0]
    for k,v in items.items():
        data.extend([k>>16,k&65535])
        if k>>16 not in (9,10):data.append(len(v))
        data.extend(v)
    payload = b"".join(map(packed,data))
    crc = (sum(map(sum,items.values()))+2**31)%2**32-2**31
    msg = b"".join(map(packed,[15,tick,tick+1,crc,len(payload)]))+payload
    body = bytes([len(msg)>>4,len(msg)&15])+msg
    return struct.pack("<ii",1,len(body))+body


class DDNetTests(unittest.TestCase):
    def test_water_refresh_and_after_exit(self):
        d = Detector({})
        self.assertEqual(d.observe(100,frame()),["map_entered"])
        self.assertEqual(d.observe(101,frame(251)),["frozen"])
        self.assertEqual(d.observe(180,frame(330)),[])
        self.assertEqual(d.observe(251,frame(401)),["frozen"])
        self.assertEqual(d.observe(310,frame(460)),[])
        self.assertEqual(d.observe(400,frame(460)),[])
        self.assertEqual(d.observe(401,frame(460)),["frozen"])
        self.assertEqual(d.observe(420,frame(0)),[])
        self.assertEqual(d.observe(421,frame(571)),["frozen"])
        self.assertEqual(d.observe(571,frame(571)),[])
        self.assertEqual(d.observe(580,frame(-1)),["deep_frozen"])
        self.assertEqual(d.observe(730,frame(-1)),[])
        self.assertEqual(d.observe(880,{}),[])
        self.assertEqual(d.observe(881,frame()),[])

    def test_hammer_victim(self):
        d = Detector({})
        d.observe(10,frame())
        s = frame()
        s[16<<16] = [30,16]
        s[9<<16|1] = player(56,16,11)
        self.assertEqual(d.observe(12,s),["hammered"])
        s[9<<16|1] = player(56)
        s[9<<16] = player(16,16,13)
        self.assertEqual(d.observe(14,s),[])
        s[10<<16][0] = 0
        self.assertEqual(d.observe(15,s),[])

    def test_portal_pair_only(self):
        d = Detector({(0,0):(10,3),(10,0):(27,3),(20,0):(27,5)})
        d.observe(2,frame())
        self.assertEqual(d.observe(4,frame(x=336)),["teleported"])
        self.assertEqual(d.observe(6,frame(x=336)),[])
        d.observe(8,frame())
        self.assertEqual(d.observe(10,frame(x=656)),[])

    def test_death_and_map(self):
        d = Detector({})
        self.assertEqual(d.observe(1,frame()),["map_entered"])
        s = frame()
        s[17<<16] = [16,16,0]
        self.assertFalse(d.observe(2,s))
        del s[9<<16]
        self.assertEqual(d.observe(3,s),["died"])
        self.assertFalse(d.observe(4,s))
        self.assertFalse(d.observe(5,frame()))
        s[17<<16][2] = 1
        self.assertFalse(d.observe(6,s))

    def test_k_self_kill_and_particles(self):
        from ddnet_events import TEAM_KILL
        from ddnet_live import messages
        tail = LiveTail()
        tail.detector.observe(1,frame())
        kill = bytes([8,0,0,65,0])
        self.assertEqual(list(messages(bytes([64,5,1])+kill)),[kill])
        self.assertFalse(tail.process(bytes([8,1,1,65,0])))
        self.assertFalse(tail.process(bytes([8,0,0,66,0])))
        self.assertEqual(tail.process(kill),["died"])
        self.assertFalse(tail.process(kill))
        dead = frame()
        del dead[9<<16]
        dead[17<<16] = [16,16,0]
        self.assertFalse(tail.detector.observe(2,dead))
        tail.detector.observe(40,frame())
        self.assertFalse(tail.process(TEAM_KILL+bytes([2,1])))
        self.assertEqual(tail.process(TEAM_KILL+bytes([2,0])),["died"])

    def test_demo_kill(self):
        from ddnet_events import Stream
        from unittest.mock import patch
        stream = Stream({})
        stream.detector.observe(1,frame())
        with patch("ddnet_events.unpack",return_value=[0x41000008,0]):
            self.assertEqual(stream.feed(2,b""),["died"])
            self.assertFalse(stream.feed(2,b""))

    def test_cached_map_without_demo(self):
        import zlib
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            maps = root/"downloadedmaps"
            maps.mkdir()
            (maps/"Test_abc.map").write_bytes(b"map data")
            t = LiveTail()
            t.map_name = "Test"
            t.map_crc = zlib.crc32(b"map data")
            with patch("ddnet_live.portals",return_value={(1,2):(26,1)}) as parser:
                t.load_map(root/"dumps")
                self.assertEqual(parser.call_args.args[2],0)
                self.assertEqual(t.detector.tiles[(1,2)],(26,1))

    def test_impacts_and_finish(self):
        d = Detector({})
        d.observe(10,frame())
        s = frame()
        s[32761] = list(LASER)
        s[32760] = list(FINISH)
        s[32761<<16] = [16,16,200,16,11,1,0]
        self.assertEqual(d.observe(12,s),["laser_hit"])
        self.assertFalse(d.observe(13,s))
        s[32761<<16][4:] = [14,1,1]
        self.assertEqual(d.observe(14,s),["shotgun_hit"])
        s[32761<<16] = [300,16,16,16,15,0,0]
        s[32760<<16] = [300,16]
        s[14<<16] = [30,16]
        self.assertFalse(d.observe(15,s))
        s[19<<16] = [30,16,6]
        s[32760<<16] = [16,16]
        self.assertCountEqual(d.observe(16,s),["finished","grenade_hit"])

    def test_deep_thaw(self):
        d = Detector({})
        d.observe(10,frame(150))
        self.assertEqual(d.observe(11,frame(-1)),["deep_frozen"])
        self.assertFalse(d.observe(161,frame(-1)))
        self.assertEqual(d.observe(162,frame(280)),["frozen"])

    def test_demo_bounds(self):
        self.assertEqual(list(chunks(bytes([63,255]))),[])
        with self.assertRaises(ValueError):snapshot([8,1,0])
        with self.assertRaises(ValueError):delta({},[0,1,0,9,0])
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            tail = DemoTail()
            tail.poll(folder)
            header = bytearray(484)
            header[:11] = b"TWDEMO\x00\x060.6"
            header[144:150] = b"client"
            header[155] = 3
            (folder/"done.demo").write_bytes(header)
            self.assertFalse(tail.poll(folder))
            self.assertIsNone(tail.path)

    def test_live_split_and_history(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            t = LiveTail()
            (folder/"network_recv_old.txt").write_bytes(record(9,-1))
            self.assertEqual(t.poll(folder),[])
            p = folder/"network_recv_new.txt"
            buf = record(10,180)
            p.write_bytes(buf[:-1])
            self.assertFalse(t.poll(folder))
            with p.open("ab") as f:f.write(buf[-1:])
            self.assertEqual(t.poll(folder),[("map_entered",t.session),("frozen",t.session)])
            self.assertFalse(t.poll(folder))
            with p.open("ab") as f:f.write(record(160,190))
            self.assertEqual(t.poll(folder),[("frozen",t.session)])

    def test_reconnect_after_preview_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            m = Mobile(root/"phone.json",root/"demos"/"auto")
            m.switch(Profile("a"*32,"DDNet 备用","","ddnet",{}))
            m.fill_missing()
            m.ddnet_mode(True)
            m.log.mkdir()
            m.start()
            path = m.log/"network_recv_play.txt"
            path.write_bytes(record(10,180))
            self.assertEqual(len(list(m.events())),2)
            m.preview=False
            with path.open("ab") as f:f.write(record(160,300))
            sent=[]
            m.write=sent.append
            m.online=True
            m.start(True)
            self.assertEqual(list(m.events()),[])
            with path.open("ab") as f:f.write(record(170,300))
            self.assertEqual(list(m.events()),[])
            self.assertEqual(m.tail.tick,170)
            with path.open("ab") as f:f.write(record(310,420))
            list(m.events())
            self.assertEqual([s["cmd"] for s in sent],["frozen"])

    def test_profile(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            m = Mobile(root/"phone.json",root/"demos"/"auto")
            old = m.profile
            m.switch(Profile("a"*32,"DDNet 备用","","ddnet",{}))
            m.fill_missing()
            m.set_cooldown("frozen",2,"A")
            m.ddnet_mode(True)
            m.start()
            m.log.mkdir()
            p = m.log/"network_recv_test.txt"
            p.write_bytes(record(10,180))
            self.assertEqual(len(list(m.events())),2)
            m.online = True
            sent = []
            m.write = sent.append
            m.start(True)
            self.assertFalse(list(m.events()))
            with p.open("ab") as f:f.write(record(160,200))
            list(m.events())
            self.assertEqual([s["cmd"] for s in sent],["frozen"])
            loaded = Mobile(m.path)
            self.assertEqual(loaded.labels,EVENTS)
            self.assertFalse(loaded.realtime)
            self.assertEqual(loaded.cool.rules["frozen"],[2,["A"]])
            m.switch(old)
            self.assertFalse(m.cool.rules or m.mapping or m.linked)
