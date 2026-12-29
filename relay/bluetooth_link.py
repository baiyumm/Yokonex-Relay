"""Windows BLE transport. Only vibration motor commands and status queries."""
import asyncio
import json
import queue
import sys
import threading
import time
from pathlib import Path
from receiver import CONFIG,read_json,request

if sys.version_info[:2]==(3,10):
    sys.path.insert(0,str(Path(__file__).resolve().parent/".deps"))

def uuid(n):
    return f"0000{n:04x}-0000-1000-8000-00805f9b34fb"

SERVICES={"EMS":0xff30,"TOY":0xff40,"GCQ_AES":0xffb0}
NAMES={"EMS":"EMS · 仅震动","TOY":"TOY · 马达","GCQ_AES":"GCQ 一代 · 仅识别"}

def frame(*body):
    b=bytes((0x35,*body))
    return b+bytes([sum(b)&255])

def parse_notice(kind,b):
    if len(b)<4 or b[0]!=0x35 or sum(b[:-1])&255!=b[-1]:
        return {}
    if kind=="TOY":
        if len(b)==10 and b[1]==16 and b[2] and any(b[4:7]):
            return dict(model=f"{b[2]} / v{b[3]}",motors=tuple(bool(x) for x in b[4:7]))
        if len(b)==5 and b[1:3]==b"\x13\x01" and b[3]<=100:
            return dict(battery=b[3])
    if kind=="EMS" and b[1]==0x71:
        if len(b)==5 and b[2]==4 and b[3]<=100:
            return dict(battery=b[3])
        if len(b)==5 and b[2]==3:
            return dict(motor=b[3])
        if len(b)==5 and b[2]==0x55:
            return dict(error=b[3])
    return {}

def silent(kind):
    return frame(0x12,0) if kind=="EMS" else frame(0x12,0,0,0)

def plan(packet,cap,motors):
    """One finite waveform, maximum two seconds. Never send channel control to EMS."""
    if packet.mode!="ONCE" or packet.family not in ("EMS","TOY"):
        raise ValueError("只转发单次波形")
    if not 1<=cap<=5:
        raise ValueError("上限无效")
    wave=json.loads(packet.raw).get("waveform")
    if not wave or len(wave["steps"])!=len(packet.rows):
        raise ValueError("需要完整波形")
    steps=[]
    for step,(ms,*v) in zip(wave["steps"],packet.rows):
        if ms<100:
            raise ValueError("分段短于 100 毫秒")
        if packet.family=="TOY":
            if step.get("toyControlMode")!="SPEED" or step.get("fixedMode",0) or step.get("motorMask",0) or max(v)>20:
                raise ValueError("不支持该马达模式")
            if len(motors)!=3 or any(n and not ok for n,ok in zip(v,motors)):
                raise ValueError("设备缺少所需马达")
            data=frame(0x12,*(min(n,cap) for n in v))
        else:
            if max(v)>276:
                raise ValueError("通道值越界")
            data=frame(0x12,int(any(v)))
        steps.append((ms/1000,data))
    return steps

def direct_idle():
    try:
        opts=read_json(CONFIG/"bluetooth_settings.json")["bluetooth_settings"]
        if opts.get("enabled",True) and opts.get("auto_reconnect",True) and (
                opts.get("last_connected_device_ids") or opts.get("last_connected_device_id")):
            return False
        port=read_json(CONFIG/"settings.json")["listener"]["port"]
        code,s=request(port,"/v1/status")
        return code==200 and s["bluetooth"]["connected_count"]==0
    except Exception:
        return False

def disable_auto(call):
    code,status=call("/v1/status")
    if code!=200 or status["bluetooth"]["connected_count"]!=0:
        raise RuntimeError("先在 GameHub 断开已连接的设备。")
    code,studio=call("/v1/bluetooth/studio")
    if code!=200 or type(studio["settings"]["auto_reconnect"]) is not bool:
        raise RuntimeError("无法读取自动重连设置。")
    if studio["settings"]["auto_reconnect"]:
        code,reply=call("/v1/bluetooth/settings","PUT",dict(studio["settings"],auto_reconnect=False))
        if code!=200 or reply["settings"]["auto_reconnect"] is not False:
            raise RuntimeError("未确认修改，请检查 GameHub。")


class Radio:
    def __init__(self):
        self.log=queue.Queue()
        self.results=[]
        self.busy=False
        self.client=None
        self.kind=None
        self.info={}
        self.ready=False
        self.deadline=0
        self.cap=1
        self.run=None
        self.serial=0
        self.rest=0
        self.link_until=0
        self.loop=asyncio.new_event_loop()
        self.guard=threading.RLock()
        self.worker=threading.Thread(target=self.loop.run_forever,daemon=True)
        self.worker.start()

    def shutdown(self):
        self.stop()
        self.link_until=0
        async def finish():
            await self.disconnect()
            other=[t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
            if other:await asyncio.gather(*other,return_exceptions=True)
        self.submit(finish()).result(timeout=10)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.worker.join(timeout=1)
        if not self.worker.is_alive():self.loop.close()

    def note(self,text):
        self.log.put(time.strftime("%H:%M:%S")+"   "+text)

    def submit(self,coro):
        return asyncio.run_coroutine_threadsafe(coro,self.loop)

    async def prepare(self):
        def update():
            port=read_json(CONFIG/"settings.json")["listener"]["port"]
            disable_auto(lambda *args:request(port,*args))
        try:
            await asyncio.to_thread(update)
            self.note("GameHub 设备自动重连已关闭，等待中继就绪。")
        except RuntimeError as e:self.note(str(e))
        except Exception:self.note("请先启动 GameHub，检查网关是否在线。")
        finally:self.busy=False

    def command(self,index=None):
        if self.busy or self.client or self.run:return
        self.busy=True
        self.submit(self._work(index))

    async def _work(self,index):
        try:
            from bleak import BleakScanner,BleakClient
            if index is None:
                self.results=[]
                self.note("正在扫描附近的兼容设备…")
                found=await BleakScanner.discover(timeout=5,return_adv=True,
                    service_uuids=[uuid(n) for n in SERVICES.values()])
                matches=[]
                for dev,adv in found.values():
                    kinds=[k for k,n in SERVICES.items() if uuid(n) in adv.service_uuids]
                    if len(kinds)==1:
                        matches.append((dev,kinds[0],adv.rssi))
                self.results=matches
                self.note(f"找到 {len(matches)} 台兼容设备" if matches else "未找到设备，请检查电源及其他蓝牙连接。")
                return
            dev,kind,_=self.results[index]
            if kind=="GCQ_AES":
                self.note("该型号仅支持识别，不连接泵或阀门。")
                return
            if not await asyncio.to_thread(direct_idle):
                self.note("请启动网关并断开 GameHub 直连，关闭其设备自动重连。")
                return
            self.note("正在连接并校验设备…")
            client=BleakClient(dev,disconnected_callback=self.lost,timeout=10)
            self.client=client
            self.kind=kind
            self.info={}
            await client.connect()
            n=SERVICES[kind]
            service=client.services.get_service(uuid(n))
            tx=service.get_characteristic(uuid(n+1))
            rx=service.get_characteristic(uuid(n+2))
            if "write-without-response" not in tx.properties or "notify" not in rx.properties:
                raise ValueError("GATT")
            self.tx=tx
            self.writes=asyncio.Lock()
            def notify(_,data):
                if self.client is not client:return
                info=parse_notice(kind,data)
                self.info.update(info)
                if "error" in info:
                    self.ready=False
                    self.stop()
                    self.note("设备报错，请断开并检查。")
            await client.start_notify(rx,notify)
            if kind=="EMS":
                await self.write(client,frame(0x71,4))
                await self.write(client,frame(0x71,3))
            else:
                await self.write(client,frame(0x10))
            for i in range(40):
                if self.client is not client or "error" in self.info:raise ValueError()
                if ("motor" if kind=="EMS" else "motors") in self.info:break
                await asyncio.sleep(.1)
            else:raise ValueError()
            self.ready=True
            self.note("协议响应已校验。当前仅监视，不转发。")
        except Exception as e:
            msg=str(e).lower()
            self.note("Windows 蓝牙已关闭，请先打开蓝牙。" if "powered on" in msg else
                      "蓝牙依赖不可用，请使用随附启动器。" if isinstance(e,ImportError) else
                      "蓝牙操作未完成，检查权限、型号及设备占用。 "+type(e).__name__)
            await self.disconnect()
        finally:
            self.busy=False

    def lost(self,client):
        if self.client is client:
            self.ready=False
            self.deadline=0
            self.client=None
            self.serial+=1
            self.note("连接断开，转发已锁定。请检查实体设备是否停机。")

    async def write(self,client,data,serial=None):
        async with self.writes:
            if self.client is not client or not client.is_connected:raise ConnectionError()
            if serial is not None and (serial!=self.serial or not self.armed()):return
            await asyncio.wait_for(client.write_gatt_char(self.tx,data,response=False),.45)

    def armed(self):
        return self.ready and time.monotonic()<min(self.deadline,self.link_until)

    def arm(self,cap):
        if not self.ready or time.monotonic()>=self.link_until or self.busy or self.run:return False
        self.cap=cap
        self.deadline=time.monotonic()+60
        self.note("已允许马达转发 60 秒。每次最多 2 秒。")
        return True

    def incoming(self,family,packet):
        with self.guard:
            if family!=self.kind or not self.armed():return
            if self.run or time.monotonic()<self.rest:
                self.note("马达忙或处于间隔期，仅模拟。")
                return
            try:
                steps=plan(packet,self.cap,self.info.get("motors",()))
            except (ValueError,KeyError,TypeError) as e:
                self.note("仅模拟 · "+str(e)[:40])
                return
            self.serial+=1
            self.run=self.submit(self.play(self.client,self.serial,steps,time.monotonic()))

    async def play(self,client,serial,steps,received):
        try:
            if not await asyncio.to_thread(direct_idle):
                self.deadline=0
                self.note("无法排除设备直连，已锁定转发。")
                return
            if time.monotonic()-received>.4:
                self.note("网关检查延迟过长，已跳过此次动作。")
                return
            end=time.monotonic()+2
            prev=None
            for delay,data in steps:
                if serial!=self.serial or not self.armed() or time.monotonic()>=end:break
                if data!=prev:
                    await self.write(client,data,serial)
                    prev=data
                until=min(end,time.monotonic()+delay)
                while time.monotonic()<until and serial==self.serial and self.armed():
                    await asyncio.sleep(.02)
        except Exception:
            self.deadline=0
            self.note("写入失败，已锁定。请检查实体设备。")
        finally:
            await self.zero(client)
            self.rest=time.monotonic()+.5
            self.run=None

    async def zero(self,client):
        if client is None or self.client is not client or not hasattr(self,"writes"):return
        try:
            await self.write(client,silent(self.kind))
            self.note("已发送马达停止指令，请确认实际状态。")
        except Exception:
            self.deadline=0
            self.note("停止指令发送失败，请立即使用设备本身的停止开关。")

    def stop(self):
        with self.guard:
            active=self.deadline or self.run
            self.deadline=0
            self.serial+=1
            if active:self.submit(self.zero(self.client))

    async def disconnect(self):
        client=self.client
        if client:
            active=self.deadline or self.run
            self.deadline=0
            self.serial+=1
            self.ready=False
            if active:await self.zero(client)
            try:await asyncio.wait_for(client.disconnect(),3)
            except Exception:self.note("断开未确认，请检查设备。")
            self.lost(client)

