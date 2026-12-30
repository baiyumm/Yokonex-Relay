import tempfile, unittest
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from mobile import Mobile
from phone_events import MARKERS, PREFIX
from cooldowns import rule

class ScheduleTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log=Path(tmp.name)/"log"
        self.log.touch()
        clock=patch("mobile.time.monotonic",return_value=100)
        self.clock=clock.start()
        self.addCleanup(clock.stop)
        self.m=m=Mobile(self.log.with_suffix(".json"),self.log)
        self.sent=[]
        m.online=True
        m.write=lambda msg:self.sent.append(msg["cmd"])
        for marker,duration,groups in [(b"DIED",5,"A"),(b"ITEM",2,"A，B,A"),
                                       (b"ROOM",1,"B"),(b"COST",3,"C"),(b"BOMB",2,"")]:
            key=MARKERS[marker]
            m.bind(key,marker.decode())
            m.set_cooldown(key,duration,groups)
        m.start(True)

    def tick(self,t,*markers,ack=False):
        self.clock.return_value=t
        if ack:
            self.m.queue.put((self.m.proc,"sent",self.m.sequence))
            list(self.m.state())
        with self.log.open("ab") as f:
            for marker in markers:f.write(PREFIX+marker+b"\n")
        list(self.m.events())

    def test_barrier_fifo_and_bypass(self):
        self.tick(100,b"DIED",b"ITEM",b"ROOM",b"COST",b"ITEM")
        self.tick(101)
        self.assertEqual(self.sent,["DIED"])
        self.tick(102,ack=True)
        self.assertEqual(self.sent,["DIED","COST"])
        self.tick(106.99,ack=True)
        self.assertEqual(len(self.sent),2)
        self.tick(107)
        self.tick(107.1,ack=True)
        self.tick(109)
        self.assertEqual(self.sent,["DIED","COST","ITEM"])
        self.tick(109.1)
        self.tick(109.2,ack=True)
        self.tick(110.2)
        self.assertEqual(self.sent,["DIED","COST","ITEM","ROOM","ITEM"])
        self.assertFalse(self.m.cool.pending)

    def test_private_and_transport(self):
        self.tick(100,b"BOMB",b"BOMB",b"COST")
        self.tick(100.1,ack=True)
        self.assertEqual(len(self.sent),1)
        self.tick(100.31)
        self.tick(101,ack=True)
        self.tick(102.11)
        self.assertEqual(self.sent,["BOMB","COST","BOMB"])

    def test_clear(self):
        for action in [self.m.stop,lambda:self.m.bind(MARKERS[b"DIED"],"DIED"),self.m.close]:
            self.m.start(True)
            self.tick(100,b"DIED",b"DIED")
            self.assertTrue(self.m.cool.pending)
            action()
            self.assertFalse(self.m.cool.pending)
            self.assertFalse(self.m.linked)

    def test_timeout(self):
        self.tick(100,b"DIED",b"DIED")
        self.clock.return_value=109
        self.assertEqual(list(self.m.state()),[("timeout","")])
        self.assertFalse(self.m.cool.pending)
        self.assertFalse(self.m.online)

    def test_manual_cooldown(self):
        self.m.stop()
        self.m.send(MARKERS[b"ITEM"])
        self.tick(101,ack=True)
        self.tick(102)
        self.assertIn("冷却",self.m.send(MARKERS[b"DIED"]))
        self.assertFalse(self.m.cool.pending)
        self.assertEqual(self.sent,["ITEM"])

    def test_game_restart(self):
        self.tick(100,b"DIED",b"DIED")
        self.tick(101,b"START",ack=True)
        self.tick(110)
        self.assertEqual(self.sent,["DIED"])

    def test_persistence(self):
        m=self.m
        old=m.profile
        saved=m.cool.rules
        m.switch(replace(old,id="c"*32,name="other"))
        self.assertFalse(m.cool.rules)
        m.switch(old)
        loaded=Mobile(m.path,self.log)
        self.assertEqual(loaded.cool.rules,saved)
        self.assertEqual(loaded.mapping,m.mapping)
        self.assertEqual(saved[MARKERS[b"ITEM"]],[2,["A","B"]])
        loaded.set_cooldown(MARKERS[b"ITEM"],0,"")
        self.assertNotIn(MARKERS[b"ITEM"],Mobile(m.path,self.log).cool.rules)

    def test_validation(self):
        for duration in ["NaN","inf","-1","0.0001","86401"]:
            with self.assertRaises(ValueError):rule(duration,"A")
        self.assertEqual(rule("2.125","左、右  左"),[2.125,["左","右"]])
