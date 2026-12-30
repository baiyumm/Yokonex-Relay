"""白宇猫猫 · 本机多设备模拟器，Yokonex GameHub 手机中继协议。"""
import sys
sys.dont_write_bytecode = True
import threading,queue,time
import tkinter as tk
from receiver import Fleet,TYPES,listen
from connection import open_relay, instance, start_gamehub, sync, INVALID
from lab import self_test,test_fleet
from follow import Follower
import ctypes
import bluetooth_link,radio_view,phone_view
from types import SimpleNamespace

# 在创建第一个 Tk 窗口前接管 DPI，避免 Windows 放大低分辨率窗口位图。
if sys.platform=="win32":
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except AttributeError:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)

scale=1.0

def px(n):
    if isinstance(n,tuple):return tuple(px(i) for i in n)
    return round(n*scale)

def size(w,h):
    return f"{px(w)}x{px(h)}"


BG,CARD,INK,SUB,LINE = "#f5f6ff","#ffffff","#20223f","#747994","#dfe2f4"
A,B,BLUE,GREEN = "#6576e8","#8f7ee8","#6576e8","#169b70"
SOFT, RED, PALE = "#eef0fc","#bb485e","#fcecf1"
F,M = "Microsoft YaHei UI","Consolas"


def box(parent,**opts):
    for k in ("width","height"):
        if k in opts:opts[k]=px(opts[k])
    return tk.Frame(parent,**{"bg":parent["bg"],**opts})


def label(parent,text,size=10,color=INK,bold=False,mono=False,**opts):
    return tk.Label(parent,text=text,font=(M if mono else F,size,"bold" if bold else "normal"),
                    bg=parent["bg"],fg=color,anchor="w",bd=0,padx=0,pady=0,**opts)


def rounded(c,x,y,w,h,r,color,line=""):
    pts=[x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,
         x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y]
    return c.create_polygon(pts,smooth=True,splinesteps=24,fill=color,outline=line)


class Button(tk.Canvas):
    def __init__(self,parent,text,cmd,bg=SOFT,fg=None,width=None,height=34,sz=10):
        self.text=text
        self.cmd=cmd
        self.fill=bg
        self.fg=fg
        self.off=False
        self.over=False
        self.sz=sz
        super().__init__(parent,bg=parent["bg"],height=px(height),width=px(width or 26+len(text)*14),
                         highlightthickness=0,cursor="hand2",takefocus=True)
        self.bind("<Configure>",lambda e:self.paint())
        self.bind("<Enter>",lambda e:self.hover(True))
        self.bind("<Leave>",lambda e:self.hover(False))
        self.bind("<ButtonRelease-1>",lambda e:self.run() if self.over else None)
        self.bind("<Return>",lambda e:self.run())
        self.bind("<space>",lambda e:self.run())
        self.bind("<FocusIn>",lambda e:self.paint())
        self.bind("<FocusOut>",lambda e:self.paint())

    def run(self):
        if not self.off and self.cmd:self.cmd()

    def hover(self,on):
        self.over=on
        self.paint()

    def config(self,**options):
        self.fill=options.get("bg",self.fill)
        self.text=options.get("text",self.text)
        self.fg=options.get("fg",self.fg)
        if "state" in options:self.off=options["state"]=="disabled"
        self.paint()

    def paint(self):
        self.delete("all")
        w,h=self.winfo_width(),self.winfo_height()
        if w<4:return
        fill=self.fill
        fg=self.fg or ("white" if fill in (BLUE,GREEN) else A if fill==SOFT else INK)
        if self.off:fill,fg="#eaedf6","#969eb8"
        elif self.over:fill={BLUE:"#5564d6",SOFT:"#e0e6ff",PALE:"#f9dce3"}.get(fill,fill)
        # A ttk combobox popup only exists in Tcl. focus_get() raises KeyError
        # while its list owns focus, interrupting periodic UI refresh.
        focused = str(self.tk.call("focus")) == str(self)
        rounded(self,1,1,w-2,h-2,px(9),fill,BLUE if focused else "")
        self.create_text(w/2,h/2,text=self.text,font=(F,self.sz,"bold"),fill=fg)


def panel(parent,margin=15):
    margin=px(margin)
    plane=tk.Canvas(parent,highlightthickness=0,bg=parent["bg"],width=2,height=2)
    inner=box(plane,bg=CARD)
    inner.place(x=margin,y=margin,relheight=1,relwidth=1,width=-2*margin,height=-2*margin)
    def paint(e):
        plane.delete("all")
        rounded(plane,1,2,e.width-2,e.height-2,px(16),"#e9ebf8")
        rounded(plane,1,0,e.width-2,e.height-3,px(16),CARD,LINE)
    plane.bind("<Configure>",paint)
    return plane,inner


def title_row(parent,en,zh):
    row=box(parent)
    row.pack(fill="x",pady=px((0,15)))
    col=box(row);col.pack(side="left")
    label(col," ".join(en),10,BLUE,True,True).pack(anchor="w")
    label(col,zh,20,INK,True).pack(anchor="w",pady=px((4,0)))
    return row


class App:
    def __init__(self,root,connect=False,wake=None):
        global scale
        scale=round(root.winfo_fpixels("1i")/96,2)
        scale=min(scale,(root.winfo_screenheight()-95)/685,(root.winfo_screenwidth()-40)/942)
        root.tk.call("tk","scaling",scale*96/72)
        self.root=root
        self.fleet=Fleet()
        self.radio=self.fleet.radio=bluetooth_link.Radio()
        self.device=self.fleet.devices["EMS"]
        self.server=open_relay(self.fleet) if connect or wake else listen(self.fleet)
        self.wake=wake
        self.link_results=queue.Queue()
        self.link_due=0
        self.checking=False
        self.link_active=False
        self.start_requested=False
        self.auto=tk.BooleanVar(value=False)
        self.badges={}
        self.selectors={}
        self.wave_sets={
            "EMS":{"呼吸":"ems-preset-01","潮汐":"ems-preset-02","心跳节奏":"ems-preset-06"},
            "TOY":{f"预设 {n:02d}":f"toy-preset-{n:02d}" for n in range(1,11)},
            "GCQ":{f"预设 {n:02d}":f"gcq-toy-preset-{n:02d}" for n in range(1,11)},
            "GCQ_AES":{"模拟样本":"sim-gcq-aes"},
        }
        self.errors=queue.Queue()
        self.lockout=False
        self.follow=None
        self.poll_due=0
        self.revision=-1
        self.items=[]
        self.graph_key=None
        root.title("Yokonex Relay   ·   设备中继中心  2.14.0-beta2 本地版")
        root.geometry(size(min(1050,int((root.winfo_screenwidth()-36)/scale)),min(758,int((root.winfo_screenheight()-94)/scale))))
        root.minsize(px(942),px(685))
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.icon=tk.PhotoImage(width=28,height=28)
        self.icon.put(BLUE,to=(0,0,28,28))
        for i,n in enumerate([8,17,12]):self.icon.put("white",to=(5+7*i,22-n,9+7*i,22))
        root.iconphoto(True,self.icon)
        head=box(root,height=72)
        head.pack(fill="x",padx=px(34))
        head.pack_propagate(False)
        logo=tk.Canvas(head,width=px(30),height=px(30),bg=BG,highlightthickness=0)
        logo.pack(side="left")
        rounded(logo,1,1,px(28),px(28),px(8),BLUE)
        for i,n in enumerate([7,16,11]):
            x=8+7*i
            logo.create_line(px(x),px(22),px(x),px(22-n),width=px(4),fill=("#d4dbff","white","#edefff")[i],capstyle="round")
        label(head,"Yokonex Relay",11,INK,True).pack(side="left",padx=px(10))
        nav=box(head,bg="#eaecfa")
        nav.place(relx=.46,rely=.5,anchor="center")
        self.tabs=[]
        for i,text in enumerate(["虚拟设备","接收记录","网关连接","蓝牙中继","手机联动"]):
            tab=Button(nav,text,lambda k=i:self.page(k),nav["bg"],SUB,74,32)
            tab.pack(side="left",padx=px(2),pady=px(3))
            self.tabs.append(tab)
        self.mode=Button(head,"●  尚未连接",lambda:self.page(2),SOFT,SUB,143,33)
        self.mode.pack(side="right")
        self.safety=Button(head,"急停",self.emergency,PALE,RED,77,33)
        self.safety.pack(side="right",padx=px(6))
        root.bind("<Escape>",lambda e:self.emergency())
        box(root,height=1,bg=LINE).pack(fill="x",padx=px(32))
        self.footer=label(root,"网关自测使用独立配置，不改变日常设备设置。",9,SUB)
        self.footer.pack(side="bottom",fill="x",padx=px(39),pady=px((9,13)))
        self.dock=dock=box(root)
        dock.pack(fill="x",padx=px(37),pady=px((14,0)))
        for i,(family,(name,channels)) in enumerate(TYPES.items()):
            dock.columnconfigure(i,weight=1,uniform="devices")
            tab=Button(dock,name,lambda key=family:self.switch(key),CARD,INK,140,38,10)
            tab.grid(row=0,column=i,sticky="ew",padx=px((0 if not i else 4,0 if i==3 else 4)))
            self.selectors[family]=tab
        self.body=body=box(root)
        body.pack(fill="both",expand=True,padx=px(37),pady=px((14,0)))
        self.pages=[box(body) for _ in self.tabs]
        home,history,gateway_page,radio_page,phone_page=self.pages
        row=title_row(home,"DEVICE SIMULATOR","虚拟设备")
        self.link=Button(row,"启动并连接 GameHub",self.attach,BLUE, width=181,height=38)
        self.link.pack(side="right")
        self.auto_box=tk.Checkbutton(row,text="自动重连",state="disabled",variable=self.auto,command=self.toggle_auto,
                                     bg=BG,activebackground=BG,fg=INK,font=(F,10),cursor="hand2",
                                     bd=0,highlightthickness=0)
        self.auto_box.pack(side="right",padx=px(12))
        self.link_hint=label(row,"按需启动 GameHub，手机联动可独立使用。",9,SUB,wraplength=px(340),justify="left")
        self.link_hint.pack(side="right",padx=px(5))

        line=box(home,height=91)
        line.pack(fill="x",pady=px((0,14)))
        line.pack_propagate(False)
        stats,inside=panel(line,11)
        stats.pack(fill="both",expand=True)
        self.meters=[]
        self.titles=[]
        self.parts=[]
        self.stats=inside
        for i,(name,color) in enumerate([("接收状态",INK),("实收播放请求",INK),("A 通道",A),("B 通道",B),("C 通道",GREEN)]):
            inside.columnconfigure(i,weight=1,uniform="meters")
            part=box(inside)
            part.grid(row=0,column=i,sticky="nsew",pady=px(4))
            if i:box(part,width=1,bg=LINE).pack(side="left",fill="y")
            self.parts.append(part)
            t=label(part,name,9,SUB)
            t.pack(fill="x",padx=px(19),pady=px((0,3)))
            self.titles.append(t)
            v=label(part,"—",16,color,True)
            v.pack(fill="x",padx=px(19))
            self.meters.append(v)

        controls=box(home)
        controls.pack(side="bottom",fill="x",pady=px((12,0)))
        self.test=Button(controls,"网关自测",self.runlab,BLUE,width=94,height=38)
        self.test.pack(side="left")
        self.choice=tk.StringVar(value="呼吸")
        self.waves=self.wave_sets["EMS"]
        self.wave_btn=Button(controls,"呼吸     ▾",self.choose,CARD,INK,width=113,height=38)
        self.wave_btn.pack(side="left",padx=px(8))
        self.watch=Button(controls,"跟随日志",self.toggle_watch,width=91,height=38)
        self.watch.pack(side="left")
        self.all_test=Button(controls,"四机联测",self.runall,width=91,height=38)
        self.all_test.pack(side="left",padx=px(8))
        self.pause=Button(controls,"暂停接收",self.halt,width=90,height=38)
        self.pause.pack(side="right")
        Button(controls,"停止模拟",self.stop,PALE,RED,92,38).pack(side="right",padx=px(8))

        area=box(home)
        area.pack(fill="both",expand=True)
        area.columnconfigure(0,weight=60,uniform="col")
        area.columnconfigure(1,weight=40,uniform="col")
        area.rowconfigure(0,weight=1)
        a,graph=panel(area,18);a.grid(row=0,column=0,sticky="nsew",padx=px((0,7)))
        b,logs=panel(area,18);b.grid(row=0,column=1,sticky="nsew",padx=px((7,0)))
        top=box(graph);top.pack(fill="x")
        label(top,"波形监视",12,INK,True).pack(side="left")
        Button(top,"再看一次",self.replay,width=80,height=29,sz=9).pack(side="right")
        self.name=label(graph,"等待首次信号",10,INK,True)
        self.name.pack(fill="x",pady=px((12,1)))
        self.meta=label(graph,"A / B   ·   单轮时间轴",9,SUB)
        self.meta.pack(fill="x")
        bottom=box(graph)
        bottom.pack(side="bottom",fill="x",pady=px((5,0)))
        self.step=label(bottom,"选择「网关自测」可先验证收包。",9,SUB)
        self.step.pack(side="left")
        self.limit=label(bottom,"",9,SUB)
        self.limit.pack(side="right")
        self.plot=tk.Canvas(graph,bg=CARD,bd=0,highlightthickness=0,height=184,width=180)
        self.plot.pack(fill="both",expand=True,pady=px((7,0)))

        hdr=box(logs);hdr.pack(fill="x")
        label(hdr,"运行日志",12,INK,True).pack(side="left")
        Button(hdr,"全部记录",lambda:self.page(1),width=76,height=29,sz=9).pack(side="right")
        box(logs,bg=LINE,height=1).pack(fill="x",pady=px((11,10)))
        self.recent=tk.Text(logs,font=(F,10),bg=CARD,fg=INK,wrap="word",bd=0,
                            highlightthickness=0,height=3,width=10,spacing3=5,cursor="arrow")
        self.recent.pack(fill="both",expand=True)
        self.recent.tag_config("tag",foreground=A,font=(F,10,"bold"),spacing1=4)
        self.recent.tag_config("ts",foreground=SUB,font=(M,10))
        self.recent.tag_config("note",foreground=SUB,font=(F,9),spacing3=12)
        self.recent.bind("<Double-Button-1>",lambda e:self.page(1))

        row=title_row(history,"SIGNAL HISTORY","接收记录")
        Button(row,"查看数据",self.inspect,BLUE).pack(side="right")
        Button(row,"回放选中波形",self.replay,width=115).pack(side="right",padx=px(9))
        frame,pane=panel(history,21)
        frame.pack(fill="both",expand=True)
        label(pane,"最近 60 条记录     ·     双击播放记录查看原始请求，日志预览不计入实收。",10,SUB).pack(anchor="w")
        box(pane,bg=LINE,height=1).pack(fill="x",pady=px(13))
        scroll=tk.Scrollbar(pane)
        scroll.pack(side="right",fill="y")
        self.hist=tk.Listbox(pane,bg=CARD,fg=SUB,font=(F,11),activestyle="none",
                             bd=0,highlightthickness=0,selectbackground=SOFT,selectforeground=INK,
                             exportselection=False,height=4,yscrollcommand=scroll.set)
        scroll.config(command=self.hist.yview)
        self.hist.pack(fill="both",expand=True)
        self.hist.bind("<Double-Button-1>",lambda e:self.inspect())

        row=title_row(gateway_page,"PHONE RELAY","网关连接")
        self.gateway_button=Button(row,"启动并连接 GameHub",self.attach,BLUE,width=181,height=38)
        self.gateway_button.pack(side="right")
        self.gateway_hint=label(row,"点击右侧按钮启动并自动连接网关。",9,SUB,wraplength=px(390),justify="left")
        self.gateway_hint.pack(side="right",padx=px(12))
        card,con=panel(gateway_page,22)
        card.pack(fill="x",ipady=px(110))
        label(con,"手动连接（可选）",12,INK,True).pack(anchor="w")
        label(con,"通常只需点击右上方的「启动并连接 GameHub」。需要手动设置时，再把下面两项填入 GameHub 的手机中继页。",10,SUB).pack(anchor="w",pady=px((6,16)))
        fields=box(con)
        fields.pack(fill="x")
        for key,value in [("服务地址",self.server.url),("访问密钥",self.fleet.token)]:
            col=box(fields)
            col.pack(side="left",fill="x",expand=True,padx=px((0,12)))
            label(col,key,9,SUB).pack(anchor="w",pady=px((0,5)))
            row=box(col,bg="#f4f6fb")
            row.pack(fill="x")
            def copy(v=value,k=key):
                root.clipboard_clear();root.clipboard_append(v)
                self.message(k+"已复制，仅供本机连接。")
            Button(row,"复制",copy,width=58).pack(side="right")
            label(row,value if key=="服务地址" else "•"*18,11,INK,mono=True).pack(side="left",padx=px(10))
        label(con,"请勿分享密钥。Windows 会为当前用户加密保存本机连接信息。",9,SUB).pack(anchor="w",pady=px((15,0)))
        note,p=panel(gateway_page,22);note.pack(fill="x",pady=px(14),ipady=px(85))
        label(p,"连接方式",12,INK,True).pack(anchor="w")
        for text in ["自动重连    保持模拟器打开，网关重启后会自动接回。取消勾选只停止重试，保留当前连接。","点击启动    打开 GameHub 并连接四台虚拟设备。已有手机中继时会保留原连接。","网关自测    仅测试收包。日常连接请认准右上角绿色的「虚拟 4/4 台」。"]:
            label(p,text,10,SUB).pack(anchor="w",pady=px((9,0)))
        phone_view.build(self,phone_page,SimpleNamespace(**globals()))
        radio_view.build(self,radio_page,SimpleNamespace(**globals()))
        self.page(2 if connect else 0)
        self.switch("EMS")
        self.refresh()

    def switch(self,family):
        if self.lockout:return
        if self.follow:self.stop_watch()
        self.device=self.fleet.devices[family]
        self.revision=-1
        self.graph_key=None
        self.waves=self.wave_sets[family]
        self.choice.set(next(iter(self.waves)))
        self.wave_btn.config(text=self.choice.get()+"     ▾")
        self.pause.config(text="恢复接收" if self.device.halted else "暂停接收")
        cols=TYPES[family][1]
        if len(cols)==2:
            self.parts[4].grid_remove()
            self.stats.columnconfigure(4,weight=0,uniform="")
        else:
            self.stats.columnconfigure(4,weight=1,uniform="meters")
            self.parts[4].grid()
        for i,name in enumerate(cols):self.titles[i+2].configure(text=name)
        self.name.configure(text="等待首次信号")
        self.meta.configure(text=" / ".join(cols)+"   ·   单轮时间轴")
        self.limit.configure(text="")
        self.step.configure(text="选择「网关自测」可先验证收包。")
        self.badges.clear()
        self.message("当前查看 "+family.replace("_"," ")+"   ·   四台设备并行接收，网关自测仅发送到所选设备。")
        self.update_devices()
        self.render_device()

    def update_devices(self):
        for key,dev in self.fleet.devices.items():
            with dev.lock:
                dev.position()
                active=key==self.device.family
                name=TYPES[key][0]
                caption=key.replace("_"," ")+("  "+name if key!="EMS" else "")
                state="离线" if not dev.connected else "暂停" if dev.halted else "播放" if dev.playing else str(dev.count)
                summary=(active,state,dev.playing)
                if self.badges.get(key)==summary:continue
                self.badges[key]=summary
                self.selectors[key].config(text=caption+"   ·   "+state,bg=BLUE if active else CARD,
                                           fg=CARD if active else GREEN if dev.playing else INK)

    def page(self,k):
        if k>=2:
            self.dock.pack_forget()
            self.message("扫描与连接不会启动马达。Esc 可锁定转发并停止所有模拟。")
        else:
            self.dock.pack(before=self.body,fill="x",padx=px(37),pady=px((14,0)))
        if k==4:self.message("请让役次元停留在有「扫码连接」的游戏详情页。急停不能撤回已发送的指令。")
        self.current=k
        for i,(p,t) in enumerate(zip(self.pages,self.tabs)):
            if i==k:p.place(x=0,y=0,relwidth=1,relheight=1)
            else:p.place_forget()
            t.config(bg=CARD if k==i else "#eaecfa",fg=INK if k==i else SUB)

    def choose(self):
        menu=tk.Menu(self.root,tearoff=False,font=(F,10),bg=CARD,fg=INK,activebackground=SOFT,activeforeground=BLUE)
        def pick(v):
            self.choice.set(v)
            self.wave_btn.config(text=v+"     ▾")
        for key in self.waves:menu.add_command(label=key,command=lambda v=key:pick(v))
        w=self.wave_btn
        try:menu.tk_popup(w.winfo_rootx(),w.winfo_rooty()-px(30*len(self.waves)))
        finally:menu.grab_release()

    def log_summary(self):
        t=self.recent
        t.config(state="normal")
        t.delete("1.0","end")
        if not self.items:
            t.insert("end","等待播放请求\n","tag")
            t.insert("end","可在下方选择波形并运行网关自测。","note")
        for idx,ts,tag,msg,pkt in self.items[:16]:
            t.insert("end",ts+"   ","ts")
            t.insert("end",tag+"\n","tag")
            t.insert("end",msg+"\n")
            if pkt:t.insert("end",f"{len(pkt.rows)} 段     ·     {pkt.ends[-1]} ms / 轮\n","note")
            else:t.insert("end","\n","note")
        t.config(state="disabled")

    def message(self,text,err=False):
        self.footer.config(text=text,fg=RED if err else GREEN)

    def background(self,mode,fn):
        if self.lockout:return
        self.lockout=True
        self.test.config(state="disabled")
        self.all_test.config(state="disabled")
        self.watch.config(state="disabled")
        def work():
            try:
                result=fn()
                self.errors.put((mode,result,None))
            except Exception as exc:
                self.errors.put((mode,None,str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def stop_watch(self):
        self.follow=None
        self.watch.config(text="跟随日志",bg=SOFT)
        self.message("日志预览已关闭。")

    def toggle_watch(self):
        if self.follow:
            self.stop_watch()
            return
        try:
            self.device.external=False
            self.follow=Follower(self.device)
            self.watch.config(text="退出跟随",bg=GREEN)
            self.message("仅预览新增日志，按本机映射估算。不会计入实收请求，也不改变 GameHub 本身的输出。")
        except (ValueError,OSError,KeyError,TypeError):
            self.message("读取 GameHub 配置失败，请检查使用说明。",True)

    def runlab(self):
        if self.device.halted or not self.device.connected:
            self.message("请先恢复接收或重新连接虚拟设备。",True)
            return
        key=self.waves[self.choice.get()]
        self.message("正在启动隔离网关并发送一条测试事件，通常需要几秒钟…")
        dev=self.device
        self.background("test",lambda:self_test(dev,key))

    def runall(self):
        if any(d.halted or not d.connected for d in self.fleet.devices.values()):
            self.message("请先连接并恢复所有虚拟设备。",True)
            return
        self.message("正在用一个隔离网关验证同一事件能否投递到四台虚拟设备…")
        self.background("fleet",lambda:test_fleet(self.fleet))

    def link_buttons(self,**options):
        for button in (self.link,self.gateway_button):
            button.config(**options)

    def link_status(self,text,fg):
        for label in (self.link_hint,self.gateway_hint):
            label.config(text=text,fg=fg)

    def attach(self):
        if self.follow:self.stop_watch()
        self.auto_box.config(state="normal")
        self.auto.set(True)
        self.start_requested=True
        self.toggle_auto()

    def toggle_auto(self):
        self.link_active=self.auto.get()
        if not self.link_active:self.radio.link_until=0;self.radio.stop()
        if self.link_active:
            self.link_due=0
            self.mode.config(text="●  正在连接",bg=SOFT,fg=A)
            self.link_status(text="正在检查 GameHub，请稍候…",fg=SUB)
        else:
            self.start_requested=False
            self.link_status(text="已停止自动重连，保留现有连接。",fg=SUB)
            self.mode.config(text="●  未检查连接",bg=SOFT,fg=SUB)
            self.link_buttons(text="启动并连接 GameHub",bg=BLUE)

    def check_link(self):
        if self.wake and self.wake():
            self.root.deiconify()
            try:
                grab=self.root.grab_current()
            except (KeyError,tk.TclError):
                grab=None
            window=grab.winfo_toplevel() if grab else self.root
            if window is not self.root:window.deiconify()
            window.lift()
            try:
                (window.focus_lastfor() or window).focus_force()
            except (KeyError,tk.TclError):
                window.focus_force()
            if window is self.root:
                if self.wake.phone:self.page(4)
                elif self.wake.radio:self.page(3)
                elif self.wake.connect:self.page(2)
        if not self.link_results.empty():
            result,notice,idle=self.link_results.get_nowait()
            self.radio.link_until=time.monotonic()+8 if self.link_active and result.count==4 and idle else 0
            if not self.radio.link_until:self.radio.stop()
            self.checking=False
            self.link_buttons(state="normal")
            if self.link_active:
                good=result.count==len(self.fleet.devices)
                self.mode.config(text=("虚拟 "+str(result.count)+"/4 台" if result.count>=0 else "●  "+result.title),bg="#e5f6f1" if good else SOFT,fg=GREEN if good else A)
                self.link_status(text=result.hint if result.count>=0 else notice or result.hint,
                                      fg=GREEN if good else SUB)
                self.link_buttons(text="检查连接" if good else "启动并连接 GameHub",bg=SOFT if good else BLUE)
                self.link_due=time.monotonic()+result.delay
        if self.checking or not self.link_active or (not self.start_requested and time.monotonic()<self.link_due):
            return
        launch=self.start_requested
        self.start_requested=False
        self.checking=True
        if launch:self.link_buttons(state="disabled",text="正在连接…")
        def worker():
            try:
                notice=start_gamehub() if launch and self.link_active else ""
                result=sync(self.server,allow=lambda:self.link_active)
                self.link_results.put((result,notice, result.count==4 and bluetooth_link.direct_idle()))
            except Exception:
                self.link_results.put((INVALID,"",False))
        threading.Thread(target=worker,daemon=True).start()

    def emergency(self):
        self.mobile.close()
        self.fleet.handle("/v1/emergency-stop",{})
        self.message("已断开手机、锁定马达并停止模拟。已发送的指令无法撤回，请确认设备状态。",True)

    def stop(self):
        if self.device.family==self.radio.kind:self.radio.stop()
        with self.device.lock:
            self.device.playing=False
            self.device.log("停止","手动停止模拟")

    def halt(self):
        if self.device.family==self.radio.kind:self.radio.stop()
        d=self.device
        with d.lock:
            d.halted=not d.halted
            d.playing=False
            self.pause.config(text="恢复接收" if d.halted else "暂停接收")
            d.log("暂停" if d.halted else "恢复","暂停时拒收播放请求" if d.halted else "可以接收播放请求")

    def selected(self):
        sel=self.hist.curselection()
        if self.current==1 and sel and sel[0]<len(self.items) and self.items[sel[0]][4]:
            return self.items[sel[0]][4]
        return self.device.packet

    def replay(self):
        p=self.selected()
        if p:
            with self.device.lock:
                if self.device.halted or not self.device.connected:return
                self.device.packet=p
                self.device.started=time.monotonic()
                self.device.playing=True
                self.device.log("本地回放",p.name,p)
            self.page(0)
        else:self.message("暂无可回放的信号。",True)

    def inspect(self):
        p=self.selected()
        if not p:
            self.message("暂无播放请求。",True)
            return
        w=tk.Toplevel(self.root);w.title("日志预览  /  依据映射生成" if '"preview": true' in p.raw else "播放请求  /  POST /v1/play")
        w.geometry(size(670,550));w.config(bg=BG)
        label(w,p.name+"    ·    仅显示请求正文",11,INK,True).pack(padx=px(16),pady=px(12),anchor="w")
        t=tk.Text(w,font=(M,11),bg=CARD,fg=INK,wrap="char",relief="flat",padx=px(12),pady=px(10))
        t.insert("end",p.raw);t.config(state="disabled");t.pack(fill="both",expand=True,padx=px(16),pady=px((0,16)))

    def draw(self,p,pos):
        c=self.plot
        width=c.winfo_width()
        height=max(146,c.winfo_height())
        x0,x1=px(36),max(px(110),width-px(27))
        if self.graph_key!=(id(p),width,height):
            c.delete("all")
            self.graph_key=id(p),width,height
            length=p.ends[-1] if p else 1000
            peak=max(1,max(max(row[1:]) for row in p.rows)) if p else 100
            for i in range(6):
                x=x0+(x1-x0)*i/5
                c.create_line(x,10,x,height-px(28),fill=LINE)
                c.create_text(x,height-px(12),text=f"{length/1000*i/5:.2f}s",fill=SUB,font=(M,9))
            n=len(TYPES[self.device.family][1])
            for ch,color in enumerate((A,B,GREEN)[:n]):
                unit=(height-px(32))/n
                base=unit*(ch+1)
                c.create_text(px(12),base-unit*.40,text="ABC"[ch],font=(M,14,"bold"),fill=color)
                for h in (0,unit*.39,unit*.78):c.create_line(x0,base-h,x1,base-h,fill=LINE)
                if p:
                    pts=[]
                    left=x0
                    for row,end in zip(p.rows,p.ends):
                        right=x0+end*(x1-x0)/length
                        y=base-row[ch+1]*unit*.78/peak
                        pts.extend([left,y,right,y])
                        left=right
                    c.create_polygon(x0,base,*pts,x1,base,fill=("#edf0ff","#f1edff","#e4f7f2")[ch],outline="")
                    c.create_line(*pts,fill=color,width=px(2))
                else:c.create_line(x0,base,x1,base,fill=color,width=1)
        c.delete("cursor")
        if pos:
            x=x0+(x1-x0)*pos[1]/p.ends[-1]
            c.create_line(x,6,x,height-px(28),fill=INK,width=2,tags="cursor")

    def refresh(self):
        self.check_link()
        while not self.errors.empty():
            mode,p,err=self.errors.get_nowait()
            self.lockout=False
            self.test.config(state="normal")
            self.all_test.config(state="normal")
            self.watch.config(state="normal")
            if err:self.message(("操作失败  ·  "+err)[:83],True)
            elif mode=="fleet":
                self.message("四机联测通过   ·   4 / 4 台收到完整播放请求，可切换上方设备查看各自的波形。")
            else:self.message(f"自测通过  ·  收到完整的 /v1/play 请求，{len(p.rows)} 段，共 {p.ends[-1]} ms。")
        d=self.device
        if self.follow and not self.lockout and time.monotonic()>=self.poll_due:
            self.poll_due=time.monotonic()+0.15
            try:
                if getattr(d,"external",False):
                    self.stop_watch()
                    self.message("收到实际中继请求，已退出日志预览。")
                else:
                    self.follow.poll()
            except (OSError,ValueError,KeyError,TypeError):
                self.stop_watch()
                self.message("读取日志或映射时出错，请重新开启跟随。",True)
        self.update_devices()
        self.render_device()
        self.root.after(32 if any(dev.playing for dev in self.fleet.devices.values()) else 100,self.refresh)

    def render_device(self):
        d=self.device
        with d.lock:
            pos=d.position()
            p=d.packet
            count=d.count
            state="断开" if not d.connected else "已暂停" if d.halted else "播放中" if pos else "待机"
            if d.seq!=self.revision:
                self.revision=d.seq
                self.items=list(d.records)
                self.hist.delete(0,"end")
                if not self.items:self.hist.insert("end","还没有收到请求。可选择网关自测，或点「启动并连接 GameHub」。")
                for i,(idx,ts,tag,msg,pkt) in enumerate(self.items):
                    extra=f"     ·     {len(pkt.rows)} 段     ·     {pkt.ends[-1]} ms / 轮" if pkt else ""
                    self.hist.insert("end",f"{ts}      {tag}        {msg[:44]}{extra}")
                    self.hist.itemconfig(i,fg=A if pkt else RED if tag=="拒收" else INK)
                self.log_summary()
        for lbl,val in zip(self.meters,[state,count,*(pos[3:] if pos else (0,0,0))]):
            if lbl.cget("text")!=str(val):lbl.configure(text=str(val))
        if p:
            self.name.configure(text=("预览  ·  " if '"preview": true' in p.raw else "")+p.name[:34])
            self.meta.configure(text=f"{len(p.rows)} 段    /    {p.ends[-1]} ms 每轮    /    峰值自适应")
            self.limit.configure(text="连续循环" if not p.loops else f"共 {p.loops} 轮")
            self.step.configure(text=f"第 {pos[0]} 轮    ·    第 {pos[2]+1} 段    ·    {pos[1]} ms" if pos else "已停止   ·   图中保留最后一次波形")
        self.draw(p,pos)


    def close(self):
        self.mobile.close()
        self.radio.stop()
        if self.lockout or self.radio.busy:
            self.message("请等当前网关操作完成后关闭。",True);return
        self.link_active=False
        self.radio.link_until=0
        try:self.radio.shutdown()
        except Exception:
            self.message("蓝牙退出未确认，请检查设备后再关闭。",True);return
        self.server.shutdown()
        self.server.server_close()
        self.root.destroy()


if __name__=="__main__":
    connect="--connect" in sys.argv and not {"--self-test","--test-all"}.intersection(sys.argv)
    phone="--phone" in sys.argv
    home="--home" in sys.argv
    wake=instance("--radio" in sys.argv,phone,connect) if (connect or phone or home) and sys.platform=="win32" else None
    win=tk.Tk()
    app=App(win,connect,wake)
    if "--radio" in sys.argv:app.page(3)
    if "--self-test" in sys.argv:win.after(400,app.runlab)
    if "--test-all" in sys.argv:win.after(400,app.runall)
    if phone:app.page(4)
    win.mainloop()



