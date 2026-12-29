import unittest,asyncio,time
from unittest.mock import patch
from receiver import Fleet,Packet,ADDRESSES
from bluetooth_link import Radio,parse_notice,frame,plan,silent,disable_auto
from lab import isolated

def wave(kind="TOY",ms=150):
    return dict(deviceAddress=ADDRESSES[kind],waveform=dict(family=kind,steps=[
        dict(durationMs=ms,channelA=80,channelB=0,motorA=18,motorB=0,motorC=0,toyControlMode="SPEED")]))

class Client:
    is_connected=True
    def __init__(self):self.out=[]
    async def write_gatt_char(self,tx,data,response):
        assert not response
        self.out.append(data)
    async def disconnect(self):self.is_connected=False

class TestRadio(unittest.TestCase):
    def test_notice(self):
        self.assertEqual(parse_notice("EMS",bytes.fromhex("35710450fa")),{"battery":80})
        self.assertFalse(parse_notice("EMS",bytes.fromhex("3571045000")))
        self.assertEqual(parse_notice("TOY",frame(16,1,1,3,0,1,0,0))["motors"],(True,False,True))

    def test_ems_motor_only(self):
        p=Packet.parse(wave("EMS"),{},"EMS")
        self.assertEqual(plan(p,1,())[0][1],bytes.fromhex("35120148"))
        self.assertEqual(silent("EMS"),bytes.fromhex("35120047"))

    def test_reject(self):
        for w in [wave(ms=30),dict(wave(),loopMode="CONTINUOUS"),wave()]:
            with self.assertRaises(ValueError):plan(Packet.parse(w,{},"TOY"),2,())
        with self.assertRaises(ValueError):plan(Packet.parse(wave("GCQ"),{},"GCQ"),2,(True,)*3)

    @patch("bluetooth_link.direct_idle",return_value=True)
    def test_gatt(self,_):
        import bleak
        from types import SimpleNamespace
        from bluetooth_link import uuid
        r=self.r
        r.client=None
        r.ready=False
        class Fake(Client):
            async def connect(self):pass
            async def start_notify(self,rx,fn):self.notify=fn
            async def write_gatt_char(self,tx,data,response):
                await super().write_gatt_char(tx,data,response)
                if data==frame(16):self.notify(None,frame(16,1,1,5,0,0,0,0))
        client=Fake()
        chars={uuid(0xff41):SimpleNamespace(properties=["write-without-response"]),
               uuid(0xff42):SimpleNamespace(properties=["notify"])}
        client.services=SimpleNamespace(get_service=lambda key:SimpleNamespace(get_characteristic=chars.get))
        r.results=[(object(),"TOY",-40)]
        with patch.object(bleak,"BleakClient",return_value=client):
            r.submit(r._work(0)).result(3)
        self.assertTrue(r.ready)
        self.assertFalse(r.armed())
        self.assertEqual(client.out,[frame(16)])
        self.assertEqual(r.info["motors"],(True,False,False))

    def test_gateway_settings(self):
        with isolated("ems-preset-01") as call:
            s=call("/v1/bluetooth/studio")[1]["settings"]
            call("/v1/bluetooth/settings","PUT",dict(s,auto_reconnect=True))
            disable_auto(call)
            self.assertFalse(call("/v1/bluetooth/studio")[1]["settings"]["auto_reconnect"])

    def setUp(self):
        self.f=Fleet()
        self.f.radio=r=Radio()
        self.r=r
        r.kind="TOY";r.tx=1;r.writes=asyncio.Lock()
        r.client=Client();r.info={"motors":(True,False,False)}
        r.ready=True;r.link_until=time.monotonic()+10
        self.addCleanup(r.shutdown)

    @patch("bluetooth_link.direct_idle",return_value=True)
    def test_forward(self,_):
        r=self.r
        self.f.handle("/v1/play",wave())
        self.assertTrue(r.arm(2))
        for src in ("联测","自测","日志预览"):
            self.f.handle("/v1/play",wave(),src)
        self.f.handle("/v1/play",wave("EMS"))
        self.assertFalse(r.run)
        self.f.handle("/v1/play",wave())
        r.run.result(2)
        self.assertEqual(r.client.out,[bytes.fromhex("351202000049"),silent("TOY")])

    @patch("bluetooth_link.direct_idle",return_value=True)
    def test_stop(self,_):
        r=self.r
        r.arm(1)
        self.f.handle("/v1/play",wave(ms=4000))
        future=r.run
        time.sleep(.1)
        self.f.handle("/v1/emergency-stop",{})
        future.result(.75)
        self.assertEqual(r.client.out[-1],silent("TOY"))
        self.assertFalse(r.armed())
        r.arm(1)
        r.lost(r.client)
        self.assertFalse(r.armed())

    @patch("bluetooth_link.direct_idle",return_value=True)
    def test_expire(self,_):
        r=self.r
        r.arm(2)
        r.deadline=time.monotonic()+.1
        self.f.handle("/v1/play",wave(ms=5000))
        r.run.result(.8)
        self.assertEqual(r.client.out[-1],silent("TOY"))
        self.assertFalse(r.armed())

if __name__=="__main__":unittest.main()
