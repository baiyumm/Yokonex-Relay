import tempfile, unittest
from pathlib import Path
from dataclasses import replace
from unittest.mock import Mock
from mobile import Mobile
from profiles import Profile, DEFAULT, DDNET_ID, RABBIT_ID, parse_events

class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"mobile-events.json"
        self.path.write_text('{"isaac_rep_plus.player_died":"#2"}')
        self.game=Profile("a"*32,"测试游戏","game.example","lines",parse_events("hit 受击\nwin 胜利"))
        self.m=Mobile(self.path)
        self.first=self.m.profile

    def test_isolated_switch(self):
        m=self.m
        proc=m.proc=Mock()
        proc.poll.return_value=None
        m.online=m.linked=m.preview=True
        m.wait=10
        m.queue.put((proc,"online",""))
        m.switch(self.game)
        proc.terminate.assert_called_once()
        self.assertEqual(list(m.state()),[])
        self.assertFalse(m.online or m.linked or m.preview or m.wait)
        self.assertFalse(m.mapping)
        m.bind("hit","myHit")
        m.fill_missing()
        loaded=Mobile(self.path)
        self.assertEqual(loaded.profile,self.game)
        self.assertEqual(loaded.mapping,{"hit":"myHit","win":"win"})
        loaded.switch(self.first)
        self.assertEqual(loaded.mapping,{"isaac_rep_plus.player_died":"#2"})
        loaded.switch(replace(self.first,id="b"*32,name="以撒备用",code="other"))
        self.assertEqual(loaded.mapping,{})
        loaded.fill_missing()
        self.assertEqual(len(loaded.mapping),14)
        self.assertEqual(loaded.mapping["isaac_rep_plus.player_died"],"player_died")
        loaded.switch(self.first)
        self.assertEqual(loaded.mapping["isaac_rep_plus.player_died"],"#2")

    def test_rabbit_cleared_binding(self):
        m=self.m
        m.switch(m.profiles.all[RABBIT_ID])
        m.log=self.path.with_suffix(".log")
        m.log.touch()
        m.bind("hit","")
        m.online=True
        m.write=Mock()
        self.assertTrue(m.start(True))
        with m.log.open("ab") as f:
            f.write(b"tset_debug 8735202 8735202 time 100\ntset_debug r_hp 0 time 100\n")
            f.write(b"tset_debug 8735214 8735214 time 500\n")
        rows=list(m.events())
        self.assertFalse(any("受击" in row or "未绑定" in row for row in rows))
        self.assertEqual(m.write.call_args.args[0]["cmd"],"death")
        self.assertEqual(m.cool.pending,["penalty"])

    def test_enrage_upgrade(self):
        import json
        m=self.m
        m.switch(m.profiles.all[RABBIT_ID])
        m.bind("hit","custom")
        p=m.profiles.path
        data=json.loads(p.read_text("utf8"))
        data.pop("rabbit_penalty_seeded")
        data["bindings"][RABBIT_ID].pop("penalty")
        data.pop("rabbit_enrage_seeded")
        data["bindings"][RABBIT_ID].pop("enrage")
        p.write_text(json.dumps(data),encoding="utf8")
        loaded=Mobile(self.path)
        self.assertEqual(loaded.mapping["penalty"],"penalty")
        self.assertEqual(loaded.mapping["enrage"],"enrage")
        self.assertEqual(loaded.mapping["hit"],"custom")
        loaded.profiles.save(loaded.profile,mapping={"hit":"custom"})
        self.assertNotIn("penalty",Mobile(self.path).mapping)
        self.assertNotIn("enrage",Mobile(self.path).mapping)

    def test_builtin_ddnet(self):
        m=self.m
        m.switch(m.profiles.all[DDNET_ID])
        self.assertEqual(m.profile.code,"com.baiyumao.ddnet")
        self.assertEqual(len(m.mapping),10)
        self.assertEqual(m.mapping,{k:k for k in m.labels})
        self.assertFalse(m.online or m.linked or m.preview or m.realtime)
        m.bind("died","custom")
        self.assertEqual(Mobile(self.path).mapping["died"],"custom")
        m.switch(self.first,remove=DDNET_ID)
        self.assertNotIn(DDNET_ID,Mobile(self.path).profiles.all)

    def test_sources(self):
        m=self.m
        m.switch(self.game)
        m.log.parent.mkdir()
        m.log.write_bytes(b"hit\n")
        m.fill_missing()
        m.online=True
        m.write=Mock()
        m.start(True)
        self.assertEqual(list(m.events()),[])
        with m.log.open("ab") as f:f.write(b"junk\n[INFO] - Lua Debug: [YokonexIsaac:v1] ROOM\nhi")
        self.assertEqual(list(m.events()),[])
        with m.log.open("ab") as f:f.write(b"t\r\n")
        self.assertIn("受击",list(m.events())[0])
        m.write.assert_called_once()
        m.receipts.sent(m.sequence)
        self.assertEqual(m.receipts.snapshot()["sentEvents"],[["受击",1]])
        old=m.log
        m.switch(replace(self.game,id="b"*32,name="测试二"))
        self.assertNotEqual(old,m.log)
        self.assertFalse(m.receipts.sent_groups)

    def test_edit_remove(self):
        m=self.m
        m.switch(self.game)
        m.fill_missing()
        m.switch(replace(self.game,rows={"hit":"其他","win":"胜利"}))
        self.assertEqual(m.mapping,{"win":"win"})
        m.switch(self.first,remove=self.game.id)
        self.assertEqual(list(Mobile(self.path).profiles.all),[DEFAULT,DDNET_ID,RABBIT_ID])
        self.assertNotIn("game.example",m.profiles.path.read_text("utf8"))
        for text in ["","hit","hit 一\nhit 二","../a 一","hit 同名\nwin 同名"]:
            with self.assertRaises(ValueError):parse_events(text)
        with self.assertRaises(ValueError):m.switch(replace(self.first,id="a"*32))
        with self.assertRaises(ValueError):m.switch(replace(self.game,code="123 secret"))
        self.assertEqual(m.profile,self.first)

    def test_saved_game_choice(self):
        m=self.m
        dd=m.profiles.all[DDNET_ID]
        m.switch(replace(dd,id="c"*32,name="常用"))
        m.bind("died","custom")
        m.switch(replace(self.first,id="d"*32,name="常用"))
        loaded=Mobile(self.path)
        self.assertEqual(loaded.profile.game,"isaac")
        self.assertEqual(len(loaded.profiles.for_game("ddnet")),2)
        loaded.switch(loaded.profiles.selected("ddnet"))
        self.assertEqual(loaded.mapping,{"died":"custom"})

    def test_log_cleanup(self):
        from game_cards import logs,cleanup
        from unittest.mock import patch
        root=self.path.parent
        folder=root/"dumps"
        folder.mkdir()
        target=folder/"network_recv_2026-12-30_10-40-24.txt"
        active=folder/"network_sent_2026-12-30_10-40-24.txt"
        other=folder/"network_recv_notes.txt"
        for p in (active,target,other):p.write_text("test")
        self.assertEqual(set(logs(folder)),{active,target})
        with patch("game_cards.directory",return_value=root/"demos"/"auto"),patch("game_cards.messagebox.askokcancel",return_value=False) as ok:
            cleanup(None,Mock())
            self.assertTrue(target.exists())
            ok.return_value=True
            with active.open("ab"):
                cleanup(None,Mock())
            self.assertTrue(other.exists() and active.exists())
            self.assertFalse(target.exists())
