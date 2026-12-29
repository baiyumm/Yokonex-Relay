"""GameHub 启动与中继连接。只在网关明确报告没有中继时登记。"""
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from http.client import HTTPException
import json
import os
from pathlib import Path
import subprocess
from receiver import CONFIG, ROOT, read_json, request, listen

RELAY = "/v1/bluetooth/phone-relay"
CACHE = Path(os.getenv("LOCALAPPDATA", ".")) / "Yokonex-Relay-Local" / "relay.bin"


@dataclass(frozen=True)
class Link:
    title: str
    hint: str
    count: int = -1
    delay: int = 3


WAIT = Link("等待网关", "等待网关启动，程序会自动重试。")
BUSY = Link("已有其他中继", "已保留原连接。要用模拟器，请先在 GameHub 断开其他手机中继。", delay=12)
RETRY = Link("中继未响应", "请检查手机中继。若开了代理，请从托盘退出 GameHub，再点「启动并连接 GameHub」。",delay=8)
INVALID = Link("无法确认网关", "请确认 GameHub 已安装并启动网关，稍后再试。")


def sync(server, call=None, allow=lambda:True):
    """必须看到当前监听端收到认证回访。网关的缓存计数不能证明已经接通。"""
    try:
        if call is None:
            port=read_json(CONFIG/"settings.json")["listener"]["port"]
            if type(port) is not int or not 0<port<65536:
                return INVALID
            def call(path, method="GET", body=None):
                return request(port,path,method,body)
        code, data=call("/v1/status")
        if code!=200 or not isinstance(data,dict):
            return INVALID
        relay=data.get("phoneRelay")
        if not isinstance(relay,dict) or type(relay.get("configured")) is not bool:
            return INVALID
        previous=server.status_reads
        if relay["configured"]:
            code,status=call(RELAY)
        elif allow():
            code,status=call(RELAY,"PUT",dict(baseUrl=server.url,token=server.device.token))
        else:
            return WAIT
        if code!=200 or not isinstance(status,dict) or status.get("available") is not True:
            return RETRY
        if server.status_reads==previous:
            return BUSY
        count=status.get("connectedDevices")
        total=len(server.device.devices)
        if type(count) is not int or not 0<=count<=total:
            return INVALID
        hint="等待游戏事件。网关重启后会自动重连。" if count==total else "部分设备离线，请在 GameHub 中连接对应设备。"
        return Link(f"已连接 {count}/{total} 台",hint,count,5)
    except (OSError, HTTPException):
        return WAIT
    except (ValueError,KeyError,TypeError):
        return INVALID


def start_gamehub():
    """仅由用户点击按钮调用，不在自动重试时反复拉起程序。"""
    exe=ROOT/"Yokonex-Gamehub.exe"
    if not exe.is_file():
        return "找不到 GameHub，请自行打开已安装的 GameHub。"
    try:
        result=subprocess.run(["tasklist.exe","/FI","IMAGENAME eq "+exe.name,"/NH"],
                              capture_output=True,timeout=5,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode or exe.name.lower().encode() in result.stdout.lower():
            return ""
        env=os.environ.copy()
        env["NO_PROXY"]="127.0.0.1,localhost,"+env.get("NO_PROXY","")
        subprocess.Popen([str(exe)],cwd=ROOT,env=env)
        return ""
    except (OSError,subprocess.SubprocessError):
        return "自动启动失败，请手动打开 GameHub。"


class Blob(ctypes.Structure):
    _fields_=[("size",wintypes.DWORD),("ptr",ctypes.c_void_p)]


def protect(data, save):
    # 用 Windows 当前用户的 DPAPI 保存本机回环会话，便于只关闭模拟器后再打开。
    buf=ctypes.create_string_buffer(data)
    source=Blob(len(data),ctypes.addressof(buf))
    result=Blob()
    api=ctypes.windll.crypt32
    fn=api.CryptProtectData if save else api.CryptUnprotectData
    if not fn(ctypes.byref(source),None,None,None,None,1,ctypes.byref(result)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.ptr,result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.ptr))


def open_relay(fleet,cache=CACHE):
    if os.name!="nt":
        return listen(fleet)
    try:
        port,token=json.loads(protect(cache.read_bytes(),False))
        if type(port) is int and 1024<=port<=65535 and isinstance(token,str) and len(token)>=24:
            original=fleet.token
            fleet.token=token
            try:
                return listen(fleet,port)
            except OSError:
                fleet.token=original
    except (OSError,TypeError,ValueError):
        pass
    server=listen(fleet)
    try:
        cache.parent.mkdir(parents=True,exist_ok=True)
        temp=cache.with_suffix(".tmp")
        temp.write_bytes(protect(json.dumps([server.server_port,fleet.token]).encode(),True))
        temp.replace(cache)
    except OSError:
        pass
    return server


def instance(radio=False,phone=False,connect=False):
    """Windows 会话内重复双击时，唤醒已有窗口。"""
    kernel=ctypes.windll.kernel32
    kernel.CreateEventW.restype=wintypes.HANDLE
    handle=kernel.CreateEventW(None,False,False,"Local\\YokonexRelayLocal.Fleet.Wake")
    if not handle:
        raise ctypes.WinError()
    exists=kernel.GetLastError()==183
    other=kernel.CreateEventW(None,False,False,"Local\\YokonexRelayLocal.Fleet.Radio")
    mobile=kernel.CreateEventW(None,False,False,"Local\\YokonexRelayLocal.Fleet.Mobile")
    launch=kernel.CreateEventW(None,False,False,"Local\\YokonexRelayLocal.Fleet.Connect")
    legacy=kernel.GetLastError()!=183
    if exists:
        kernel.SetEvent(wintypes.HANDLE(mobile if phone or (legacy and not connect) else other if radio else launch if connect else handle))
        raise SystemExit()
    def wake():
        wake.connect=kernel.WaitForSingleObject(wintypes.HANDLE(launch),0)==0
        wake.phone=kernel.WaitForSingleObject(wintypes.HANDLE(mobile),0)==0
        wake.radio=kernel.WaitForSingleObject(wintypes.HANDLE(other),0)==0
        return wake.connect or wake.phone or wake.radio or kernel.WaitForSingleObject(wintypes.HANDLE(handle),0)==0
    return wake
