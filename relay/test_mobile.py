from mobile import Mobile,EVENTS,credentials
from phone_events import MARKERS,PREFIX
import unittest,tempfile,time
from pathlib import Path

class PhoneTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"log"
        self.path.write_bytes(PREFIX+b"DIED\n")
        self.m=Mobile(self.path.with_suffix(".json"),self.path)
        self.k=MARKERS[b"DIED"]
    def test_mapping(self):
        for k in EVENTS:self.m.bind(k,k.split(".")[1])
        self.assertEqual(len(Mobile(self.m.path,self.path).mapping),14)
        self.m.bind(self.k,"#0")
        self.assertEqual(self.m.mapping[self.k],"#0")
        for cmd in ["_stop_all","01 secret","#-1"]:
            with self.assertRaises(ValueError):self.m.bind(self.k,cmd)
    def test_unbound_events_are_silent(self):
        m=self.m
        m.start()
        with self.path.open("ab") as f:f.write((PREFIX+b"DIED\n")*100)
        self.assertEqual(list(m.events()),[])
        self.assertFalse(m.cool.pending)
        m.bind(self.k,"#0")
        self.assertEqual(list(m.events()),[])
        with self.path.open("ab") as f:f.write(PREFIX+b"DIED\n")
        self.assertEqual(list(m.events()),[m.labels[self.k]+" · 预览 → #0"])
        m.bind(self.k,"")
        with self.path.open("ab") as f:f.write(PREFIX+b"DIED\n")
        self.assertEqual(list(m.events()),[])

    def test_preview(self):
        self.m.fill_missing()
        self.m.start()
        self.assertEqual(list(self.m.events()),[])
        with self.path.open("ab") as f:
            for marker in MARKERS:f.write(PREFIX+marker+b"\n")
        self.assertEqual(len(list(self.m.events())),14)
        self.assertFalse(self.m.start(True))
    def test_send(self):
        m=self.m
        sent=[]
        m.write=sent.append
        m.online=True
        m.bind(self.k,"died")
        self.assertTrue(m.start(True))
        with self.path.open("ab") as f:f.write((PREFIX+b"DIED\n")*2)
        list(m.events())
        self.assertEqual(len(sent),1)
        self.assertEqual(sent[0]["cmd"],"died")
        m.close()
        self.assertFalse(m.linked)
    def test_manual_link(self):
        from unittest.mock import patch
        m=self.m
        sent=[]
        m.write=sent.append
        m.online=True
        m.bind(self.k,"died")
        self.assertTrue(m.start(True))
        with patch("mobile.time.monotonic",return_value=time.monotonic()+3600):
            with self.path.open("ab") as f:f.write(PREFIX+b"DIED\n")
            list(m.events())
            self.assertEqual(len(sent),1)
        m.linked=False
        m.wait=m.last=0
        with self.path.open("ab") as f:f.write(PREFIX+b"DIED\n")
        self.assertIn("预览",list(m.events())[0])
        self.assertEqual(len(sent),1)
        self.assertTrue(m.start(True))
        self.assertEqual(list(m.events()),[])
        m.bind(self.k,"new")
        self.assertFalse(m.linked)

    def test_credential(self):
        self.assertEqual(credentials("game_123  abc")["uid"],"game_123")
        with self.assertRaises(ValueError):credentials("invalid")
        self.assertEqual(credentials("example",True),{"game_code":"example"})
    def test_old_session(self):
        self.m.queue.put((object(),"online",""))
        self.assertEqual(list(self.m.state()),[])
        self.assertFalse(self.m.online)



class ReceiptTests(unittest.TestCase):
    def test_only_matched_receipts(self):
        from mobile import ReceiptLog
        log=ReceiptLog()
        for seq,marker in enumerate([b'ROOM',b'ROOM',b'DIED',b'ROOM']):
            log.track(seq,MARKERS[marker],marker.decode())
            before=log.snapshot()['events']
            log.confirm(seq)
            self.assertTrue(log.sent(seq))
            self.assertFalse(log.sent(seq))
            self.assertEqual(sum(count for _,count in log.snapshot()["sentEvents"]),seq+1)
            log.confirm(700)
            self.assertEqual(log.snapshot()['events'],before)
            log.confirm(seq)
            log.confirm(seq)
        self.assertEqual(log.snapshot()['events'],[['进入房间',1],['玩家死亡',1],['进入房间',2]])
        self.assertEqual(log.stats['confirmed'],4)
        self.assertEqual(log.stats['sent'],4)

    def test_bound_and_redacted(self):
        from mobile import ReceiptLog
        log=ReceiptLog()
        for seq in range(80):
            log.track(seq,MARKERS[b'ITEM'],'private'+str(seq))
            log.sent(seq)
            log.confirm(seq)
        log.diagnostic(dict(kind='json',fields=['battery','private']))
        self.assertEqual(len(log.snapshot()['events']),60)
        self.assertEqual(log.stats['fields'],['battery'])
        self.assertNotIn('private',str(log.snapshot()))

    def test_pipe_isolation(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            m=Mobile(Path(d)/'config.json',Path(d)/'test.log')
            m.online=True
            m.proc=Mock()
            key=MARKERS[b'ROOM']
            m.bind(key,'custom')
            m.send(key)
            for proc,kind,v in [(m.proc,'diagnostic',{'kind':'connected'}),(m.proc,'sent',m.sequence),(Mock(),'peer_read',m.sequence)]:
                m.queue.put((proc,kind,v))
            list(m.state())
            self.assertEqual(m.receipts.groups,[])
            self.assertEqual(m.receipts.snapshot()["sentEvents"],[["进入房间",1]])
            m.queue.put((m.proc,'peer_read',m.sequence))
            list(m.state())
            self.assertEqual(m.receipts.snapshot()['events'],[['进入房间',1]])
            self.assertTrue(m.online)
            self.assertNotIn('custom',(Path(d)/'im-diagnostic.json').read_text())
