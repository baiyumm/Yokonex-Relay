from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rabbit_events import RabbitTail, GEMS

def record(name, value=None, stamp=100):
    return f"tset_debug     {name}     {name if value is None else value}        time {stamp}\r".encode()

def mark(n,stamp=100):
    return record(8735200+n,stamp=stamp)

class RabbitTests(unittest.TestCase):
    def setUp(self):
        self.reader=RabbitTail()

    def read(self,*lines):
        return [k for k,_ in self.reader.decode(lines)]

    def test_combat(self):
        self.assertEqual(self.read(mark(0)),[])
        self.assertEqual(self.read(mark(1),mark(5),mark(6),mark(7),mark(8),mark(9),mark(1)),
                         ["battle_start","primary","secondary","special","defensive","battle_start"])

    def test_penalty(self):
        self.assertEqual(self.read(mark(14),mark(14),mark(7)),["penalty","penalty","special"])

    def test_enrage(self):
        self.assertEqual(self.read(mark(13),mark(13)),["enrage","enrage"])
        self.assertEqual(self.read(mark(13),mark(2),record("r_hp",3),mark(12)),
                         ["enrage","hit","death"])
        self.assertEqual(self.read(mark(13),mark(12)),["enrage","death"])

    def test_octa_revives(self):
        self.assertEqual(self.read(mark(12),mark(12)),["death","death"])
        self.assertEqual(self.read(mark(3),mark(2),record("r_hp",3),mark(12),mark(5)),
                         ["hit","death","primary"])
        self.assertEqual(self.read(mark(2),record("r_hp",0)),["hit","death"])

    def test_lethal(self):
        self.assertEqual(self.read(mark(4),mark(10),record("r_hp",0)),[])
        self.assertEqual(self.read(mark(2)),["hit"])
        self.assertEqual(self.read(record("r_hp",0),record("r_hp",0)),["death"])

    def test_shields(self):
        with patch("rabbit_events.time.monotonic",return_value=10):
            self.assertEqual(self.read(mark(3),mark(4),mark(2),record("r_hp",2)),["hit"])
            self.assertEqual(self.read(mark(3),mark(4)),[])
        with patch("rabbit_events.time.monotonic",return_value=10.25):
            self.assertEqual(self.read(),["block"])
            self.assertEqual(self.read(),[])
        self.assertEqual(self.read(mark(3),mark(2,500)),["block","hit"])

    def test_gem(self):
        def count(key,n):
            return self.read(mark(11),record("u_link",key),record("ths1_sqVar0",n))
        for gem in GEMS:
            self.assertEqual(count(gem.decode(),2),[])
            self.assertEqual(count(gem.decode(),0),["gem_break"])
            self.assertEqual(count(gem.decode(),0),[])
        self.assertEqual(count("it_other",1),[])
        self.assertEqual(count("it_other",0),[])

    def test_limited_loot(self):
        def counter(slot,key,value):
            return self.read(mark(11),record("u_link",key),record(f"ths{slot}_sqVar0",value))
        for key in ("it_phoenix_charm","it_emerald_chestplate"):
            self.assertEqual(counter(0,key,0),[])
            self.assertEqual(counter(0,key,1),[])
            self.assertEqual(counter(0,key,0),["gem_break"])
            self.assertEqual(counter(0,key,0),[])
        counter(0,"it_ruby_circlet",2)
        counter(1,"it_amethyst_bracelet",1)
        self.assertEqual(counter(0,"it_ruby_circlet",0),["gem_break"])
        self.assertEqual(counter(1,"it_amethyst_bracelet",0),["gem_break"])
        counter(1,"it_amethyst_bracelet",1)
        self.read(mark(1))
        self.assertEqual(counter(1,"it_amethyst_bracelet",0),[])

    def test_shield_then_hit_and_break(self):
        self.assertEqual(self.read(mark(1),mark(11),record("u_link","it_emerald_chestplate"),
                         record("ths1_sqVar0",1)),["battle_start"])
        self.assertEqual(self.read(mark(3),mark(4),mark(11),record("u_link","it_emerald_chestplate"),
                         record("ths1_sqVar0",0),mark(4,185),mark(3,5100),mark(4,5101),
                         mark(2,5166),record("r_hp",2,5170)),["gem_break","block","hit"])

    def test_lethal_gem(self):
        self.read(mark(11),record("u_link","it_topaz_charm"),record("ths2_sqVar0",1))
        self.assertEqual(self.read(mark(2),record("r_hp",0),mark(11),record("u_link","it_topaz_charm"),
                         record("ths2_sqVar0",0)),["hit","death","gem_break"])

    def test_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"game.log"
            p.write_bytes(mark(5)+b"\n")
            self.assertEqual(self.reader.poll(p),[])
            with p.open("ab") as f:f.write(mark(7))
            self.assertEqual(self.reader.poll(p),[])
            with p.open("ab") as f:f.write(b"\n")
            self.assertEqual([k for k,_ in self.reader.poll(p)],["special"])
            self.assertEqual(self.reader.poll(p),[])
