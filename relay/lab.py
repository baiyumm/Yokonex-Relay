"""Local integration test using a separate clean GameHub profile. Never submits to the normal port."""
from pathlib import Path
import os,json,time,tempfile,uuid,subprocess,socket
from datetime import datetime,timezone
from receiver import ROOT, request, listen, Device, read_json as get

from contextlib import contextmanager


def put(p,d):p.write_text(json.dumps(d,ensure_ascii=False),'utf8')

@contextmanager
def isolated(wave_id, family="EMS"):
    root=ROOT/'resources'
    hub=root/'backend'/'YokonexGatewayBackend.exe'
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        with socket.socket() as sk:
            sk.bind(('127.0.0.1',0));port=sk.getsockname()[1]
        if port==43002: raise RuntimeError('port conflict')
        config=tmp/'config'
        config.mkdir()
        defaults=root/'defaults'/'config'
        settings=get(defaults/'settings.json')
        settings['listener']={'host':'127.0.0.1','port':port}
        settings['upstream']['connectCode']=''
        put(config/'settings.json',settings)
        bt=get(defaults/'bluetooth_settings.json')
        bt['bluetooth_settings'].update(enabled=False,auto_reconnect=False,last_connected_device_ids=[],last_connected_device_id='',default_target_device_id='')
        # GCQ 一代无内置波形，仅在临时网关中准备仿真样本。
        bt['toy_waveforms'].append(dict(id="sim-gcq-aes",name="GCQ AES 模拟样本",device_family="gcq_aes",
            builtin=False,editable=True,loop_count=1,steps=[
                dict(duration_ms=240,motor_a=a,motor_b=b,motor_c=0,control_mode="speed",fixed_mode=0,motor_mask=0)
                for a,b in [(0,0),(1,0),(0,1),(0,0)]]))
        put(config/'bluetooth_settings.json',bt)
        put(config/'bluetooth_mappings.json',{'mappings':[{'command_id':'sim-test','device_type':family.lower(),'waveform_id':wave_id,'enabled':True}]})
        d=tmp/'marketplace'/'sim';d.mkdir(parents=True)
        put(d/'manifest.json',dict(id='sim',name='Lab',version='1.0.0',author='test',sdk='1',entry='bridge.py',yokonex=dict(source='sim',displayName='Lab',adapter='sim',tutorial='USAGE.md',events=[dict(name='test',eventKey='sim.test',commandId='sim-test')])))
        (d/'USAGE.md').touch();(d/'bridge.py').touch()
        put(config/'game_integrations.json',{'sim':{'enabled':True,'events_enabled':{'sim.test':True},'mappings':{'sim.test':'sim-test'}}})
        def call(path,method='GET',body=None):
            return request(port,path,method,body)
        # taskkill also ends the one-file bootloader. Keep its _MEI extraction
        # inside this test's TemporaryDirectory so Python owns cleanup on exit.
        scratch=tmp/'gateway-temp'
        scratch.mkdir()
        env=dict(os.environ,YOKONEX_BASE_DIR=td,PYTHONUTF8='1',NO_PROXY='127.0.0.1,localhost',
                 TEMP=str(scratch),TMP=str(scratch),TMPDIR=str(scratch))
        with (tmp/'run.txt').open('wb') as out:
            child=subprocess.Popen([str(hub)],cwd=td,env=env,stdout=out,stderr=out,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                for i in range(100):
                    if child.poll()!=None: raise RuntimeError('gateway exit')
                    try:
                        if call('/health')[0]==200:break
                    except OSError:pass
                    time.sleep(.15)
                else:raise RuntimeError('no health')
                st=call('/v1/status')[1]
                if st['bluetooth']['connected_count'] or st['imBridgeConnected'] or st['phoneRelay']['configured']: raise RuntimeError('lab not isolated')
                if [x['source'] for x in call('/v1/game-integrations')[1]['games']]!=['sim']: raise RuntimeError('wrong profile')
                yield call
            finally:
                if child.poll() is None:subprocess.run(['taskkill.exe','/PID',str(child.pid),'/T','/F'],stdout=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
                child.wait(timeout=8)
                time.sleep(.3)

def submit(call):
    return call('/v1/events','POST',dict(source='sim',eventKey='sim.test',commandId='sim-test',eventId=str(uuid.uuid4()),occurredAt=datetime.now(timezone.utc).isoformat(),data={}))

def self_test(device, wave_id="ems-preset-01"):
    # 单独的回环端口和全新的配置目录。后台进程不继承现有连接、映射或用户目录。
    with isolated(wave_id,device.family) as call, listen(device,origin="自测") as server:
        try:
            code,status=call('/v1/bluetooth/phone-relay','PUT',dict(baseUrl=server.url,token=device.token))
            if code!=200 or status.get('connectedDevices')!=1:
                raise RuntimeError("测试网关未识别虚拟设备")
            before=device.seq
            code,reply=submit(call)
            # IM 的响应与手机中继异步执行。只有实际到达 /v1/play 才算成功。
            for _ in range(70):
                with device.lock:
                    for seq,ts,action,msg,packet in device.records:
                        if seq>before and action.startswith("自测") and packet and packet.wave_id==wave_id:
                            if "waveform" not in json.loads(packet.raw):
                                raise RuntimeError("未收到完整波形")
                            return packet
                time.sleep(.05)
            raise RuntimeError("未收到测试波形，请确认接收未暂停")
        finally:
            server.shutdown()


def test_fleet(fleet):
    # 一条测试事件同时分发到四个虚拟地址；映射仅写入隔离进程的临时配置。
    waves={"EMS":"ems-preset-01","TOY":"toy-preset-01","GCQ":"gcq-toy-preset-01","GCQ_AES":"sim-gcq-aes"}
    with isolated(waves["EMS"]) as call, listen(fleet,origin="联测") as server:
        try:
            code,status=call('/v1/bluetooth/phone-relay','PUT',dict(baseUrl=server.url,token=fleet.token))
            if code!=200 or status.get("connectedDevices")!=len(waves):
                raise RuntimeError("未发现四台虚拟设备，请先恢复连接")
            mappings=[dict(command_id="sim-test",device_type=k.lower(),waveform_id=v,enabled=True) for k,v in waves.items()]
            code,res=call("/v1/bluetooth/mappings","PUT",dict(mappings=mappings))
            if code!=200:raise RuntimeError("隔离网关不支持此映射")
            before={k:d.seq for k,d in fleet.devices.items()}
            submit(call)
            arrived={}
            for _ in range(100):
                for k,dev in fleet.devices.items():
                    with dev.lock:
                        for seq,ts,action,msg,pkt in dev.records:
                            if seq<=before[k]:break
                            if pkt and action.startswith("联测") and pkt.wave_id==waves[k] and pkt.family==k and "waveform" in json.loads(pkt.raw):
                                arrived[k]=pkt
                                break
                if len(arrived)==len(waves):return arrived
                time.sleep(.05)
            raise RuntimeError("未实收："+"、".join(k for k in waves if k not in arrived))
        finally:
            server.shutdown()


if __name__=="__main__":
    pkt=self_test(Device())
    print("Verified GameHub -> /v1/play:",pkt.name,len(pkt.rows),pkt.ends[-1],pkt.mode)
