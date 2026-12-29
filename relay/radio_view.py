"""Bluetooth control page, using the application's existing controls."""
import tkinter as tk
from tkinter import messagebox
import time
from bluetooth_link import NAMES

def build(app,page,ui):
    box,label,panel,Button,px=ui.box,ui.label,ui.panel,ui.Button,ui.px
    r=app.radio
    top=ui.title_row(page,"BLUETOOTH RELAY","蓝牙中继")
    Button(top,"断开设备",lambda:r.submit(r.disconnect()) if not r.busy else None,width=98).pack(side="right")
    scan=Button(top,"扫描设备",r.command,ui.BLUE,width=104)
    scan.pack(side="right",padx=px(9))
    def prepare():
        if r.busy or r.client:return
        if messagebox.askokcancel("关闭 GameHub 的设备自动重连？","仅关闭 GameHub 的蓝牙自动重连，保留配对记录和波形。以后可在 GameHub 里重新开启。请勿同时从两处连接。",default="cancel",parent=app.root):
            r.busy=True
            r.submit(r.prepare())
    prep=Button(top,"关闭直连自动重连",prepare,width=150)
    prep.pack(side="right")
    line=box(page)
    line.pack(fill="x",pady=px((0,12)))
    cards=[]
    for i,name in enumerate(("转发条件","蓝牙设备","电量","实体输出")):
        line.columnconfigure(i,weight=1,uniform="link")
        card,p=panel(line,11)
        card.grid(row=0,column=i,sticky="ew",ipady=px(38),padx=px((0 if not i else 5,0 if i==3 else 5)))
        label(p,name,9,ui.SUB).pack(anchor="w")
        value=label(p,"—",12,ui.INK,True)
        value.pack(anchor="w",pady=px(3))
        cards.append(value)
    area=box(page)
    area.pack(fill="both",expand=True)
    area.columnconfigure(0,weight=5,uniform="col")
    area.columnconfigure(1,weight=6,uniform="col")
    area.rowconfigure(0,weight=1)
    a,left=panel(area,17)
    a.grid(row=0,column=0,sticky="nsew",padx=px((0,6)))
    b,right=panel(area,17)
    b.grid(row=0,column=1,sticky="nsew",padx=px((6,0)))
    label(left,"附近设备",12,ui.INK,True).pack(anchor="w")
    label(left,"先断开 GameHub 的蓝牙直连，再扫描并选择自己的设备。",9,ui.SUB,wraplength=px(315),justify="left").pack(anchor="w",pady=px(8))
    devices=tk.Listbox(left,bd=0,bg=ui.BG,fg=ui.INK,font=(ui.F,10),selectbackground=ui.BLUE,
        selectforeground="white",highlightthickness=0,exportselection=False,height=3,activestyle="none")
    def pair():
        sel=devices.curselection()
        if sel and sel[0]<len(r.results):r.command(sel[0])
        else:r.note("请先扫描并选中设备。")
    pairbtn=Button(left,"连接选中设备",pair,ui.BLUE,width=135)
    pairbtn.pack(side="bottom",anchor="w",pady=px((10,0)))
    devices.pack(fill="both",expand=True)
    devices.insert("end","  等待扫描")
    label(right,"转发控制",12,ui.INK,True).pack(anchor="w")
    label(right,"TOY 仅转发速率。EMS 只用内置震动马达，不发送电刺激。\n只转发同类设备的单次波形，单次最多 2 秒。",9,ui.SUB,justify="left").pack(anchor="w",pady=px(6))
    row=box(right);row.pack(fill="x")
    label(row,"TOY 马达上限",10,ui.INK).pack(side="left")
    limit=tk.Scale(row,from_=1,to=5,orient="horizontal",length=px(125),bg=ui.CARD,fg=ui.INK,
                   troughcolor=ui.SOFT,highlightthickness=0,bd=0)
    limit.pack(side="left",padx=px(8))
    def enable():
        if r.armed():
            r.stop()
            return
        if app.mobile.linked or app.mobile.wait:
            r.note("请先停止手机联动。");return
        if not r.ready or r.link_until<=time.monotonic():
            r.note("请确认中继在线、GameHub 蓝牙直连已断开，并连接一台兼容设备。")
            return
        client=r.client
        cap=limit.get()
        msg=("仅转发 EMS 的开关节奏至内置震动马达" if r.kind=="EMS" else f"转发 TOY 速率，马达上限 {cap} / 20")
        if messagebox.askokcancel("允许真实马达动作？",f"{msg}。\n接下来 60 秒内，GameHub 播放请求可能使设备动作。\n请先在无人接触的台面验证实体停止开关，确保只有此程序连接设备。断线时软件无法保证停机。",default="cancel",parent=app.root):
            if client is not r.client or not r.arm(cap):r.note("连接已改变，请重新检查。")
    arm=Button(row,"允许转发 60 秒",enable,width=134)
    arm.pack(side="right")
    label(right,"中继日志",10,ui.INK,True).pack(anchor="w",pady=px((9,4)))
    logs=tk.Listbox(right,bd=0,highlightthickness=0,bg=ui.CARD,fg=ui.SUB,font=(ui.F,9),height=2)
    logs.pack(fill="both",expand=True)
    r.note("默认只模拟。扫描和连接不会启动马达。")
    previous=None
    def refresh():
        nonlocal previous
        now=time.monotonic()
        if r.deadline and not r.armed():r.stop()
        if r.results is not previous:
            previous=r.results
            devices.delete(0,"end")
            if not previous:devices.insert("end","  未列出兼容设备")
            for dev,k,signal in previous:
                devices.insert("end",f"  {NAMES[k]}   {dev.address[-8:]}   {signal} dBm")
        while not r.log.empty():
            logs.insert(0,r.log.get_nowait())
            if logs.size()>80:logs.delete(80,"end")
        armed=r.armed()
        for w in (scan,pairbtn,prep):w.config(state="disabled" if r.busy or r.client else "normal")
        scan.config(text="操作中…" if r.busy else "扫描设备")
        limit.config(state="disabled" if armed or r.kind=="EMS" and r.ready else "normal")
        arm.config(text="锁定转发" if armed else "允许转发 60 秒",bg=ui.PALE if armed else ui.SOFT)
        app.safety.config(text="停止转发" if armed else "急停",bg=ui.RED if armed else ui.PALE,fg="white" if armed else ui.RED)
        vals=["中继就绪" if r.link_until>now else "检查网关或直连",NAMES[r.kind] if r.ready else "未连接",
              str(r.info["battery"])+" %" if r.ready and "battery" in r.info else "—",
              f"马达 · {max(0,int(r.deadline-now)+1)} 秒" if armed else "已锁定"]
        for w,v in zip(cards,vals):w.configure(text=v,fg=ui.RED if armed and w==cards[-1] else ui.INK)
        app.root.after(250,refresh)
    refresh()

