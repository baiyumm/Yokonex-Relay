import json
import tempfile
from pathlib import Path
import unittest
from http.client import HTTPConnection
from receiver import ADDR, Device, Packet, listen, Fleet, TYPES,ADDRESSES
from follow import Follower
from lab import self_test,test_fleet as run_fleet,isolated
from connection import sync,open_relay,WAIT,INVALID,BUSY,RETRY,RELAY
import os


def sample(mode="ONCE", count=1):
    return dict(deviceAddress=ADDR, waveformId="local", loopMode=mode, loopCount=count,
                waveform=dict(name="Sim",family="EMS",steps=[
                    dict(durationMs=100, channelA=1, channelB=2),
                    dict(durationMs=200, channelA=0, channelB=1)]))


class Tests(unittest.TestCase):
    def setUp(self):
        self.d=Device()
        self.server=listen(self.d)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self,path,data=None,token=True):
        c=HTTPConnection("127.0.0.1",self.server.server_port,timeout=2)
        try:
            headers={"Authorization":"Bearer "+self.d.token} if token else {}
            c.request("POST" if data is not None else "GET", path,
                      json.dumps(data) if data is not None else None,headers)
            r=c.getresponse()
            return r.status,json.loads(r.read())
        finally:c.close()

    def test_auth(self):
        self.assertEqual(self.call("/health",token=False)[0],200)
        self.assertEqual(self.call("/v1/status",token=False)[0],401)
        self.assertEqual(self.call("/v1/play",sample(),False)[0],401)
        self.assertEqual(self.d.count,0)

    def test_limits(self):
        pkt=Packet.parse(sample("COUNT",2),{})
        self.assertEqual(pkt.position(99)[3:],(1,2))
        self.assertEqual(pkt.position(100)[3:],(0,1))
        self.assertEqual(pkt.position(300)[:2],(2,0))
        self.assertIsNone(pkt.position(600))
        self.assertIsNone(Packet.parse(sample(),{}).position(300))
        self.assertIsNotNone(Packet.parse(sample("CONTINUOUS"),{}).position(30000))

    def test_transport(self):
        self.assertEqual(self.call("/v1/scan",{})[1]["devices"][0]["family"],"EMS")
        self.assertEqual(self.call("/v1/disconnect",{})[0],200)
        self.assertEqual(self.call("/v1/play",sample())[0],409)
        self.assertEqual(self.call("/v1/connect",{})[0],200)
        for stop in ("stop","emergency-stop"):
            self.assertEqual(self.call("/v1/play",sample("CONTINUOUS"))[0],200)
            self.assertTrue(self.call("/v1/status")[1]["devices"][0]["running"])
            self.assertEqual(self.call("/v1/"+stop,{})[0],200)
            self.assertFalse(self.d.playing)
        self.d.halted=True
        self.assertEqual(self.call("/v1/play",sample())[0],409)
        self.assertEqual(self.d.count,2)

    def test_reject(self):
        for data in ([],{"waveformId":"none"},sample("OTHER"),sample("COUNT",0),{"waveform":{"steps":[]}}):
            self.assertEqual(self.call("/v1/play",data)[0],400)
        self.assertEqual(self.call("/v1/play",dict(sample(),deviceAddress="unexpected"))[0],404)
        self.assertEqual(self.d.count,0)

    def test_local_catalog(self):
        wave=next(iter(self.d.library))
        self.assertEqual(self.call("/v1/play",dict(deviceAddress=ADDR,waveformId=wave))[0],200)
        self.assertEqual(self.d.packet.wave_id,wave)

    def test_follow(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"test.log"
            entry="INFO 发送 source=test event=test.one commandId=sample success=False\n"
            path.write_text(entry,encoding="utf8")
            f=Follower(self.d,path)
            f.maps={"sample":next(iter(f.lib))}
            f.poll()
            self.assertEqual(self.d.seq,0)
            with path.open("a",encoding="utf8") as o:o.write(entry)
            f.poll()
            self.assertEqual(self.d.records[0][2],"日志预览")
            self.assertEqual(self.d.count,0)
            f.preview("test","test.one","result","global_cooldown")
            self.assertEqual(self.d.records[0][2],"日志 · 过滤")
            f.preview("test","test.one","commandId","unknown")
            self.assertEqual(self.d.records[0][2],"未绑定波形")

    def test_parallel_devices(self):
        fleet=Fleet()
        self.assertEqual(len(fleet.status()["devices"]),4)
        packets=run_fleet(fleet)
        for k,d in fleet.devices.items():
            pkt=packets[k]
            self.assertEqual(d.count,1)
            self.assertEqual(json.loads(pkt.raw)["deviceAddress"],ADDRESSES[k])
            self.assertEqual(len(pkt.rows[0])-1,len(TYPES[k][1]))
            self.assertEqual(pkt.family,k)
            self.assertEqual(pkt.position(0)[3:],pkt.rows[0][1:])

    def test_independent_stop(self):
        fleet=Fleet()
        for k,d in fleet.devices.items():
            wave=sample("CONTINUOUS")
            wave.update(deviceAddress=d.addr)
            wave["waveform"].update(family=k,steps=[dict(durationMs=100,motorA=1,motorB=0,motorC=1,channelA=1,channelB=0)])
            self.assertEqual(fleet.handle("/v1/play",wave)[0],200)
        fleet.handle("/v1/stop",dict(deviceAddress=ADDR))
        self.assertEqual(sum(d.playing for d in fleet.devices.values()),3)
        fleet.handle("/v1/emergency-stop",{})
        self.assertFalse(any(d.playing for d in fleet.devices.values()))
        self.assertEqual(fleet.handle("/v1/play",dict(sample(), deviceAddress="unknown"))[0],404)
        self.assertEqual(fleet.handle("/v1/play",dict(sample(),deviceAddress=ADDRESSES["TOY"]))[0],400)

    def test_real_gateway(self):
        packet=self_test(self.d,"ems-preset-02")
        self.assertTrue(self.d.count==1 and len(packet.rows)>1)
        self.assertEqual(packet.wave_id,"ems-preset-02")
        self.assertEqual(self.d.records[0][2],"自测播放")


class ReconnectTests(unittest.TestCase):
    def test_gateway_temp_cleanup(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as sandbox:
            setting=dict(TEMP=sandbox,TMP=sandbox,TMPDIR=sandbox)
            with patch.dict(os.environ,setting),patch.object(tempfile,"tempdir",sandbox):
                with self.assertRaisesRegex(RuntimeError,"abort test"):
                    with isolated("ems-preset-01"):
                        self.assertEqual(os.environ["TEMP"],sandbox)
                        self.assertFalse(list(Path(sandbox).glob("_MEI*")))
                        raise RuntimeError("abort test")
                self.assertEqual(list(Path(sandbox).iterdir()),[])


    def test_restart(self):
        with listen(Fleet()) as server:
            try:
                for _ in range(2):
                    with isolated("ems-preset-01") as call:
                        self.assertEqual(sync(server,call).count,4)
                        self.assertEqual(sync(server,call).count,4)
                        self.assertFalse(any(d.count for d in server.device.devices.values()))
            finally:server.shutdown()

    @unittest.skipUnless(os.name=="nt","Windows session storage")
    def test_reopen_and_keep_other_relay(self):
        with tempfile.TemporaryDirectory() as tmp, isolated("ems-preset-01") as call:
            cache=Path(tmp)/"relay.bin"
            with open_relay(Fleet(),cache) as first:
                try:
                    self.assertEqual(sync(first,call).count,4)
                    self.assertNotIn(first.device.token.encode(),cache.read_bytes())
                    with listen(Fleet()) as other:
                        try:
                            self.assertEqual(sync(other,call),BUSY)
                            self.assertEqual(sync(first,call).count,4)
                        finally:other.shutdown()
                finally:first.shutdown()
            with open_relay(Fleet(),cache) as second:
                try:
                    self.assertEqual(first.url,second.url)
                    self.assertEqual(sync(second,call).count,4)
                finally:second.shutdown()

    def test_no_unverified_registration(self):
        def offline(path):
            raise ConnectionRefusedError()
        self.assertEqual(sync(self,offline),WAIT)
        for data in ({},{"phoneRelay":{"configured":None}},{"phoneRelay":{"configured":"false"}}):
            self.assertEqual(sync(self,lambda path:(200,data)),INVALID)
        with listen(Fleet()) as server:
            try:
                self.assertEqual(sync(server,lambda path:(200,{"phoneRelay":{"configured":False}}),lambda:False),WAIT)
                def stale(path,method="GET",body=None):
                    self.assertEqual(method,"GET")
                    if path==RELAY:return 502,{}
                    return 200,{"phoneRelay":{"configured":True,"available":True,"connectedDevices":4}}
                self.assertEqual(sync(server,stale),RETRY)
            finally:server.shutdown()

if __name__=="__main__":
    unittest.main()

