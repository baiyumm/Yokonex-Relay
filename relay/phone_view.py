import time,tkinter as tk,sys
from access_guide import show_guide
from tkinter import ttk
from profile_view import editor
from game_cards import game_card,cleanup
from tkinter import messagebox
from mobile import BASE,Mobile,credentials

def build(app,page,ui):
    b,l,btn,px=ui.box,ui.label,ui.Button,ui.px
    m=app.mobile=Mobile()
    row=ui.title_row(page,"MOBILE LINK","手机联动")
    status=l(row,"未登录",11,ui.SUB,True)
    status.pack(side="right")
    badge=l(row,"仅预览",10,ui.GREEN,True)
    badge.pack(side="right",padx=px(16))
    area=b(page);area.pack(fill="both",expand=True)
    area.rowconfigure(0,weight=1)
    for i in range(2):area.columnconfigure(i,weight=1,uniform="mob")
    a,left=ui.panel(area,16);a.grid(row=0,column=0,sticky="news",padx=px((0,6)))
    c,right=ui.panel(area,16);c.grid(row=0,column=1,sticky="news",padx=px((6,0)))
    l(left,"役次元 App",13,ui.INK,True).pack(anchor="w")
    login_area=b(left);login_area.pack(fill="x")
    normal=b(login_area);normal.pack(fill="x")
    confirm=b(login_area)
    l(normal,"用役次元「扫码连接」扫码，或在下方粘贴连接码。",9,ui.SUB).pack(anchor="w",pady=px(6))
    entry=tk.Entry(normal,show="●",bg=ui.BG,fg=ui.INK,font=(ui.F,11),bd=0)
    entry.pack(fill="x",ipady=px(7))
    bar=b(normal);bar.pack(fill="x",pady=px(8))
    controls=b(left);controls.pack(side="bottom",fill="x",pady=px((10,0)))
    l(left,"联动记录",11,ui.INK,True).pack(anchor="w",pady=px(6))
    queue_title=l(left,"等待发送 0 条",9,ui.BLUE,True)
    queue_title.pack(side="bottom",anchor="w")
    timers=tk.Listbox(left,bg=ui.BG,fg=ui.INK,bd=0,highlightthickness=0,height=3,font=(ui.F,9))
    logs=tk.Listbox(left,bg=ui.CARD,fg=ui.SUB,bd=0,highlightthickness=0,height=3,font=(ui.F,9))
    logs.pack(fill="both",expand=True)
    def note(s):
        logs.insert(0,time.strftime("%H:%M:%S")+"   "+s)
        if logs.size()>80:logs.delete(80,"end")
    qrbox=None
    def cancel_scan():
        confirm.pack_forget()
        code.delete(0,"end")
        normal.pack(fill="x")
        entry.focus_set()
    def begin_scan():
        if m.proc:
            note("请先断开当前登录。")
            return
        normal.pack_forget()
        prompt.config(text="请确认游戏唯一码 · "+m.profile.name)
        code.delete(0,"end")
        code.insert(0,m.profile.code)
        confirm.pack(fill="x")
        code.focus_set()
        code.selection_range(0,"end")
    def hide():
        nonlocal qrbox
        if confirm.winfo_manager():cancel_scan()
        if qrbox:qrbox.destroy();qrbox=None
    def disconnect():
        hide();m.close();entry.delete(0,"end");note("手机联动已断开。")
    def qrshow(value):
        nonlocal qrbox
        sys.path.insert(0,str(BASE/"mobile_lib"))
        try:import segno
        finally:sys.path.pop(0)
        image=segno.make(value,micro=False,error="m")
        grid=list(image.matrix_iter(scale=7,border=4))
        qrbox=tk.Toplevel(app.root)
        qrbox.title("请用役次元 App 扫码 · 请勿分享")
        qrbox.transient(app.root)
        qrbox.configure(bg="white")
        tk.Label(qrbox,text="手机游戏页 → 扫码连接",font=(ui.F,12,"bold"),bg="white",fg=ui.INK).pack(pady=10)
        qrbox.protocol("WM_DELETE_WINDOW",disconnect)
        photo=tk.PhotoImage(width=len(grid),height=len(grid))
        photo.put(" ".join("{"+" ".join("#191938" if n else "#ffffff" for n in line)+"}" for line in grid))
        qrbox.photo=photo
        tk.Label(qrbox,image=photo,bg="white").pack()
        tk.Label(qrbox,text="约 3 分钟内有效 · 关闭窗口将取消登录",font=(ui.F,10),bg="white",fg=ui.SUB).pack(pady=9)
        qrbox.update_idletasks()
        qrbox.geometry(f"+{max(0,app.root.winfo_rootx()+(app.root.winfo_width()-qrbox.winfo_reqwidth())//2)}+{max(0,app.root.winfo_rooty()+(app.root.winfo_height()-qrbox.winfo_reqheight())//2)}")
        qrbox.lift()
        qrbox.bind("<Escape>",lambda e:disconnect())
    def login(scan=False):
        if m.proc:note("请先断开当前登录。");return
        try:
            if scan and not confirm.winfo_manager():return
            auth=credentials(code.get() if scan else entry.get(),scan)
            if scan:cancel_scan()
            entry.delete(0,"end")
            m.connect(auth)
            note("正在申请扫码连接…" if scan else "正在通过役次元登录腾讯 IM…")
        except ValueError as exc:
            note(str(exc))
            if scan:code.focus_set()
        except OSError:m.close();note("无法启动手机组件，请完整解压软件。")
    btn(bar,"连接码登录",login,ui.BLUE,width=111).pack(side="left")
    btn(bar,"生成二维码",begin_scan,width=108).pack(side="left",padx=px(7))
    btn(bar,"断开",disconnect,ui.PALE,ui.RED,68).pack(side="right")
    prompt=l(confirm,"",9,ui.SUB)
    prompt.pack(anchor="w",pady=px(6))
    code=tk.Entry(confirm,bg=ui.BG,fg=ui.INK,font=(ui.F,11),bd=0)
    code.pack(fill="x",ipady=px(7))
    code.bind("<Return>",lambda e:login(True))
    code.bind("<Escape>",lambda e:cancel_scan())
    actions=b(confirm);actions.pack(fill="x",pady=px(8))
    btn(actions,"确认生成",lambda:login(True),ui.BLUE,width=111).pack(side="left")
    btn(actions,"取消扫码",cancel_scan,width=108).pack(side="right")
    title=b(right);title.pack(fill="x")
    l(title,"联动游戏",12,ui.INK,True).pack(side="left")
    count=l(title,"",9,ui.SUB)
    count.pack(side="left",padx=px(9))
    btn(title,"＋ 添加游戏",lambda:editor(app,ui,apply,True,True),width=98,height=27,sz=9).pack(side="right")
    nav=b(title);nav.pack(side="right",padx=px(5))
    cards=b(right);cards.pack(fill="x",pady=px((7,0)))
    for col in range(2):cards.columnconfigure(col,weight=1,uniform="game")
    tools=b(right);tools.pack(side="bottom",fill="x",pady=px((10,0)))
    tool_label=l(tools,"游戏工具",10,ui.INK,True)
    clean=btn(tools,"清理调试日志",lambda:cleanup(app.root,note),width=112,height=29,sz=9)
    native=False
    def launch_rabbit(change=False):
        from tkinter import filedialog
        import subprocess
        from pathlib import Path
        from rabbit_events import valid_game,valid_loader,saved_game,save_game,start_loader
        config=m.base_path.with_name("rabbit-steel.path" if native else "rabbit-loader.path")
        validate=valid_game if native else valid_loader
        filename="RabbitSteel.exe" if native else "Reloaded-II.exe"
        name="原生游戏" if native else "加载器"
        def start(exe):
            if native:
                subprocess.Popen([str(exe),"-output",str(m.log)],cwd=exe.parent)
            else:
                start_loader(exe)
            note("已请求启动原生版，请确认已启用中继水晶。" if native else
                 "已请求打开加载器，请选 RabbitSteel.exe 并点「启动应用程序」。")
        if not change:
            if native:
                try:m.log.parent.mkdir(parents=True,exist_ok=True)
                except OSError:
                    note("无法创建游戏日志目录，请检查写入权限。")
                    return
            exe=saved_game(config,validate)
            if exe is not None:
                try:
                    start(exe)
                    return
                except OSError:note("原路径无法启动，请重新选择 "+filename)
        path=filedialog.askopenfilename(title="选择"+name+" · "+filename,
            filetypes=[(name,filename)],parent=app.root)
        if not path:return
        exe=Path(path)
        if not validate(exe):
            note("请选择已安装 YokonexRelay 的 RabbitSteel.exe。" if native else "请选择 Reloaded-II.exe。")
            return
        if not change:
            try:start(exe)
            except OSError:
                note(name+"启动失败，请检查路径和访问权限。")
                return
        try:save_game(config,exe)
        except OSError:
            note("路径保存失败，请检查配置目录权限。" if change else "已请求启动，但无法记住路径。")
            return
        if change:note(name+"路径已更新。")
    def rabbit_tools():
        launch.config(text="启动原生版" if native else "启动 MOD 加载器")
        alternate.config(text="切回魔锁" if native else "原生备用")
        hint.config(text="原生水晶 · 占 1 格，全伤害 +20%，无狂暴事件" if native else
                    "魔锁版 · 单人 1P · 不占战利品格，F8 实伤统计")
    def flip_rabbit():
        nonlocal native
        native=not native
        if guide is not None and guide.winfo_exists():guide.destroy()
        rabbit_tools()
        note("备用模式：启用原生水晶后点「启动原生版」。" if native else
             "魔锁模式：请先关闭原生水晶，再启动 MOD 加载器。")
    launch=btn(tools,"启动 MOD 加载器",launch_rabbit,ui.BLUE,width=124,height=29,sz=9)
    relocate=btn(tools,"更改路径",lambda:launch_rabbit(True),width=74,height=29,sz=9)
    alternate=btn(tools,"原生备用",flip_rabbit,width=74,height=29,sz=9)
    guide=None
    def set_mode(mode):
        m.ddnet_mode(mode)
        update_ddnet_hint()
        note("已切换接入方式，请重新开启预览。")
    def reference():
        nonlocal guide
        if guide is not None and guide.winfo_exists():
            guide.deiconify()
            guide.lift()
            return
        guide=show_guide(app.root,ui,m,set_mode,app.emergency,native)
    ref=btn(tools,"接入方式",reference,ui.BLUE,width=105,height=29,sz=9)
    ref.pack(side="right")
    row=b(right);row.pack(fill="x",pady=px((8,0)))
    btn(row,"新建",lambda:editor(app,ui,apply,True),ui.BLUE,width=58,height=30,sz=9).pack(side="right")
    btn(row,"编辑",lambda:editor(app,ui,apply),width=58,height=30,sz=9).pack(side="right",padx=px(6))
    l(row,"指令集",10,ui.INK,True).pack(side="left",padx=px((0,8)))
    pick=ttk.Combobox(row,state="readonly",font=(ui.F,10),width=12)
    pick.pack(side="left",fill="x",expand=True,ipady=px(3))
    hint=l(right,"",9,ui.SUB)
    hint.pack(anchor="w",pady=px(6))
    edit=b(right);edit.pack(side="bottom",fill="x",pady=px((10,0)))
    line=b(right);line.pack(side="bottom",fill="x",pady=px((10,0)))
    cmd=tk.Entry(line,font=(ui.F,10),bg=ui.BG,fg=ui.INK,bd=0,width=14)
    cmd.pack(side="left",expand=True,fill="x",ipady=px(7))
    sc=tk.Scrollbar(right);sc.pack(side="right",fill="y")
    items=tk.Listbox(right,bg=ui.CARD,fg=ui.INK,bd=0,highlightthickness=0,font=(ui.F,10),height=4,
        selectbackground=ui.SOFT,selectforeground=ui.BLUE,exportselection=False,activestyle="none",yscrollcommand=sc.set)
    sc.config(command=items.yview);items.pack(fill="both",expand=True)
    keys=[]
    def show_cards(page=None):
        games=list(dict.fromkeys(p.game for p in m.profiles.all.values()))
        if page is None:page=games.index(m.profile.game)//2
        for container in (cards,nav):
            for child in container.winfo_children():child.destroy()
        if len(games)>2:
            total=(len(games)+1)//2
            btn(nav,"‹",lambda:show_cards((page-1)%total),width=25,height=25).pack(side="left")
            l(nav,f"{page+1}/{total}",9,ui.SUB).pack(side="left",padx=px(3))
            btn(nav,"›",lambda:show_cards((page+1)%total),width=25,height=25).pack(side="left")
        for col,game in enumerate(games[page*2:page*2+2]):
            options=m.profiles.for_game(game)
            name={"isaac":"以撒 · 忏悔+","ddnet":"DDNet","rabbit":"Rabbit & Steel"}.get(game,options[0].name)
            active=m.profile.game==game
            subtitle=f"{len(options)} 套指令集"+("  ·  当前" if active else "")
            if game=="rabbit":subtitle="魔锁联动 · 原生备用"
            def select(g=game):
                if g!=m.profile.game:apply(m.profiles.selected(g))
            card=game_card(ui,cards,name,subtitle,game,active,select)
            card.grid(row=0,column=col,sticky="ew",padx=px((4,0) if col else (0,4)))
    def sync_picker():
        options=m.profiles.for_game(m.profile.game)
        pick.config(values=[p.name for p in options])
        pick.current(options.index(m.profile))
    def apply(profile,remove=None,parent=None):
        parent=parent or app.root
        sync_picker()
        if cmd.get().strip()!=m.mapping.get(keys[index()],""):
            if not messagebox.askokcancel("尚未保存","当前指令 ID 尚未保存，放弃这次输入吗？",parent=parent,default="cancel"):
                return False
        if profile.id==m.profile.id and any(profile.events.get(k)!=m.labels[k] for k in m.mapping.keys() | m.cool.rules.keys()):
            if not messagebox.askokcancel("确认修改事件","删除或改名的事件会清除绑定和冷却。继续吗？",parent=parent,default="cancel"):
                return False
        if m.proc or m.linked or m.preview or entry.get():
            if not messagebox.askokcancel("切换指令集",f"切换到「{profile.name}」会停止预览和联动，断开当前 IM。切换后需要重新登录。",parent=parent,default="cancel"):
                return False
        try:
            m.switch(profile,remove)
        except (ValueError,OSError) as exc:
            messagebox.showwarning("无法切换指令集",str(exc),parent=parent)
            return False
        if guide is not None and guide.winfo_exists():guide.destroy()
        hide()
        entry.delete(0,"end")
        logs.delete(0,"end")
        fill(0)
        note("当前指令集 · "+m.profile.name+"，请登录对应游戏。")
        return True
    def choose(event):
        p=m.profiles.for_game(m.profile.game)[pick.current()]
        if p.id!=m.profile.id:apply(p)
    pick.bind("<<ComboboxSelected>>",choose)
    def index():return (items.curselection() or (0,))[0]
    def selected(evt=None):
        cmd.delete(0,"end");cmd.insert(0,m.mapping.get(keys[index()],""))
    def update_ddnet_hint():
        mode="实时记录（实验）" if m.realtime else "自动录像（有延迟）"
        hint.config(text=mode+" · 普通冻结每 3 秒，深冻只报一次")
    def fill(i):
        keys[:]=m.labels
        show_cards()
        tool_label.pack_forget()
        if m.profile.source!="rabbit":tool_label.pack(side="left")
        clean.pack_forget()
        launch.pack_forget()
        relocate.pack_forget()
        alternate.pack_forget()
        sync_picker()
        count.config(text=f"已绑定 {len(m.mapping)} / {len(keys)}")
        custom=m.profile.source=="lines"
        hint.config(text="事件 ID → App 指令 ID 或序号（如 #0）" if custom else "填 App 指令 ID，或用 #0、#1 表示指令序号。")
        if m.profile.source=="ddnet":
            update_ddnet_hint()
            clean.pack(side="right",padx=px(6))
        elif m.profile.source=="rabbit":
            launch.pack(side="right",padx=px(6))
            relocate.pack(side="right")
            alternate.pack(side="right",padx=px(5))
            rabbit_tools()
        items.delete(0,"end")
        for j,k in enumerate(keys):
            name=m.labels[k]+("  ("+k+")" if custom else "")
            seconds,names=m.cool.rules.get(k,(0,[]))
            timing=f"  ·  {seconds} 秒 / {', '.join(names) or '独立'}" if seconds or names else ""
            items.insert("end",f" {j+1:02}   {name}{timing}   ·   "+m.mapping.get(k,"未绑定"))
        items.selection_set(i);items.see(i);selected()
    items.bind("<<ListboxSelect>>",selected)
    fill(0)
    def save(clear=False,all_ids=False):
        i=index()
        try:
            if all_ids:
                m.fill_missing()
            else:m.bind(keys[i],"" if clear else cmd.get().strip())
            fill(i)
            if not all_ids and keys[i] not in m.mapping:
                note(m.labels[keys[i]]+" · 已清除绑定，后续事件将忽略。")
            else:note("已更新绑定，修改后仅预览。")
        except ValueError as exc:note(str(exc) or "指令格式无效，请检查空格或序号。")
        except OSError:note("无法写入本机配置。")
    btn(line,"保存",save,ui.BLUE,width=63).pack(side="left",padx=px(5))
    btn(line,"清除",lambda:save(True),width=61).pack(side="left")
    def cooldown():
        i=index()
        key=keys[i]
        seconds,names=m.cool.rules.get(key,(0,[]))
        win=tk.Toplevel(app.root)
        win.title("指令冷却")
        win.bind("<Escape>",lambda evt:app.emergency())
        win.transient(app.root)
        win.configure(bg=ui.CARD)
        win.resizable(False,False)
        body=b(win)
        body.pack(padx=px(22),pady=px(18))
        l(body,m.labels[key],12,ui.INK,True).pack(anchor="w")
        def field(title,value):
            l(body,title,10,ui.INK,True).pack(anchor="w",pady=px((12,5)))
            box=tk.Entry(body,bg=ui.BG,fg=ui.INK,font=(ui.F,10),width=42,bd=0)
            box.pack(fill="x",ipady=px(6))
            box.insert(0,value)
            return box
        duration=field("冷却时间（秒）",f"{seconds:.3f}".rstrip("0").rstrip("."))
        groups=field("冷却组（多个组用逗号分隔）",", ".join(names))
        l(body,"例如 A, B。等两组都空闲才发送，发送后两组同时计时。组名留空只限制本条。设为 0 秒并清空组名可取消冷却。",
          9,ui.SUB,wraplength=px(375),justify="left").pack(anchor="w",pady=px(9))
        known=sorted({g for _,gs in m.cool.rules.values() for g in gs})
        if known:
            choices=ttk.Combobox(body,values=known,state="readonly",font=(ui.F,10))
            choices.set("选择已有组，追加到上方")
            choices.pack(fill="x",pady=px((0,8)))
            def append_group(evt):
                groups.insert("end",(", " if groups.get().strip() else "")+choices.get())
                choices.set("选择已有组，追加到上方")
            choices.bind("<<ComboboxSelected>>",append_group)
        l(body,"保存会关闭联动并清空等待队列。",9,ui.RED).pack(anchor="w",pady=px((0,10)))
        bar=b(body);bar.pack(fill="x")
        def commit():
            try:m.set_cooldown(key,duration.get(),groups.get())
            except (ValueError,OSError) as exc:
                messagebox.showwarning("无法保存冷却",str(exc),parent=win)
                return
            draft=cmd.get()
            fill(i)
            cmd.delete(0,"end");cmd.insert(0,draft)
            note(m.labels[key]+" · 冷却已保存，自动联动已关闭。")
            win.destroy()
        btn(bar,"保存冷却",commit,ui.BLUE,width=100).pack(side="right")
        btn(bar,"取消",win.destroy,width=72).pack(side="right",padx=px(8))
        win.update_idletasks()
        win.geometry(f"+{max(0,app.root.winfo_rootx()+(app.root.winfo_width()-win.winfo_reqwidth())//2)}+{max(0,app.root.winfo_rooty()+(app.root.winfo_height()-win.winfo_reqheight())//2)}")
        win.grab_set()
        duration.focus_set()
        duration.selection_range(0,"end")
    btn(edit,"设置冷却",cooldown,width=88,sz=9).pack(side="left",padx=px(5))
    def preview():
        if m.linked:m.stop();note("已停止自动发送，等待队列已清空。");return
        if m.preview:m.preview=False;note("预览已关闭。");return
        m.start()
        if m.profile.source=="ddnet":note(m.tail.status);return
        note("只预览已绑定的新事件，不发送。" if m.log.exists() else "等待游戏日志，请启动游戏或检查插件。")
    def allow(single=False):
        key=keys[index()]
        if m.linked:m.stop();note("已停止自动发送，等待队列已清空。");return
        if not m.online:note("请先登录手机 App。");return
        if not m.mapping or single and key not in m.mapping:note("请先绑定并保存指令。");return
        if not single and m.profile.source=="lines" and not m.log.is_file():note("尚无插件日志，请先用单次发送测试。");return
        if app.radio.armed():note("请先锁定蓝牙转发。");return
        proc=m.proc
        msg=f"发送一次「{m.labels[key]}」→ {m.mapping[key]}" if single else f"持续转发 {len(m.mapping)} 项已绑定事件，直到关闭联动或断开连接。冷却中的事件会排队，停止会清空队列。需要停止时请点「关闭联动」"
        if not single and m.profile.source=="ddnet" and not m.realtime:
            msg+="。自动录像会延迟或集中触发，可能在解冻后才发送"
        if messagebox.askokcancel("确认向手机发送？",f"「{m.profile.name}」"+msg+"。手机可能立即执行设备动作。请核对 App 配置，关闭重复联动。电脑急停不能撤回已发送的消息。",default="cancel",parent=app.root) and proc is m.proc and m.online:
            if single:note(m.labels[key]+" · "+m.send(key))
            elif m.start(True):
                note("联动已开启，持续转发新增事件，跳过历史日志。")
                if m.realtime:note(m.tail.status)
    btn(edit,"填入空缺建议 ID",lambda:save(all_ids=True),width=145,sz=9).pack(side="left")
    btn(edit,"单次发送",lambda:allow(True),width=98).pack(side="right")
    prev=btn(controls,"离线预览",preview,width=110);prev.pack(side="left")
    live=btn(controls,"开始联动",allow,ui.BLUE,width=155);live.pack(side="right")
    note("指令集配置损坏，请检查配置文件。" if m.profiles.error else "可先离线预览，无需 GameHub 或手机。")
    messages={"online":"IM 在线。手机停留在游戏详情页，电脑点「开始联动」。","offline":"IM 已离线，请重新登录。","login_failed":"登录失败或扫码过期，请检查连接码及网络。","timeout":"请求超时，已断开，不重试。","sent":"IM 已接收，手机执行情况请在 App 确认。","failed":"发送失败，已断开，不补发。","closed":"登录组件已退出。","kicked":"账号已在其他位置登录。"}
    messages.update(qr_rejected="扫码申请未通过，请核对游戏唯一码或平台权限。",qr_network="扫码服务连接失败，请检查网络后重试。",qr_expired="二维码已过期，请重新生成。",qr_auth="扫码已完成，但登录失败，请尝试连接码登录。")
    def refresh():
        try:
            refresh_once()
        finally:
            if app.root.winfo_exists():
                app.root.after(30 if m.preview and m.profile.source=="ddnet" else 120,refresh)
    def refresh_once():
        for t,v in m.state():
            if t=="qr":
                try:qrshow(v)
                except Exception:disconnect();note("二维码生成失败，请使用连接码。")
            else:
                hide()
                msg=messages.get(t,"已断开")
                if t in ("qr_auth","login_failed"):
                    details={"account":"账号信息不完整，请重新获取连接码。","signature":"役次元未签发登录凭证，请重新扫码或使用最新连接码。","sign_network":"无法连接役次元签名服务，请检查网络。","sign_format":"签名服务响应格式不符。","sdk":"腾讯 IM 组件启动失败。","im_timeout":"腾讯 IM 登录超时，请检查网络。"}
                    msg=details.get(v,"腾讯 IM 登录失败，错误码 "+v[3:] if v.startswith("im_") else msg)
                note(msg)
                if t.startswith("qr_") or t=="login_failed":messagebox.showwarning("手机登录",msg,parent=app.root)
        if m.linked and app.radio.armed():
            m.stop();note("手机自动联动已结束。")
        previous_status=getattr(m.tail,"status",None)
        for msg in m.events():note(msg)
        if previous_status!=getattr(m.tail,"status",None):note(m.tail.status)
        queue_title.config(text=f"等待发送 {len(m.cool.pending)} 条")
        rows=list(m.cool.status(time.monotonic(),m.labels))
        if rows:
            if not timers.winfo_manager():timers.pack(side="bottom",fill="x",before=logs)
            offset=timers.nearest(0)
            timers.delete(0,"end")
            timers.insert("end",*rows)
            timers.yview(offset)
        elif timers.winfo_manager():timers.pack_forget()
        status.config(text="IM 在线" if m.online else "连接中…" if m.proc else "未登录",fg=ui.GREEN if m.online else ui.SUB)
        waiting=m.realtime and m.preview and not m.tail.status.startswith("DDNet 实时读取中") and not m.tail.status.startswith("实时读取中")
        badge.config(text=("联动中 · 等待游戏数据" if m.linked else "预览 · 等待游戏数据") if waiting else ("联动中" if m.linked else "联动已关闭"),fg=ui.RED if m.linked else ui.SUB)
        prev.config(text="停止预览" if m.preview and not m.linked else "仅预览" if m.linked else "离线预览")
        live.config(text="关闭联动" if m.linked else "开始联动",bg=ui.RED if m.linked else ui.BLUE)
    refresh()
