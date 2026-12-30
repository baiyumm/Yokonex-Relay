"""Offline setup instructions and event reference for the selected profile."""
import csv
import os
import tkinter as tk
from tkinter import ttk
from game_cards import draw_game_icon
from pathlib import Path

BASE=Path(__file__).resolve().parent
GAMES={
    "isaac":("以撒的结合：忏悔+","单人  ·  Lua 插件","#a84371","#fcebf3"),
    "ddnet":("DDNet","本机角色  ·  20.3 / 0.6 协议","#13776f","#e2f6f2"),
    "rabbit":("Rabbit and Steel","单人 1P  ·  中继水晶","#6950b4","#f0ecff"),
    "lines":("自定义游戏","独立日志","#495bc0","#edf0ff"),
}
STEPS={
    "isaac":[
        ("安装插件","退出游戏，在 Steam 库右键游戏 → 管理 → 浏览本地文件。解压 yokonex_isaac.zip，把其中的 yokonex_isaac 文件夹放到游戏的 mods 下。"),
        ("检查目录并启用",r"确认文件为 mods\yokonex_isaac\main.lua。已有同名插件请先备份，只保留一份。重启游戏，在 Mods 菜单启用 Yokonex Isaac Link。新存档请留意成就禁用标志。"),
        ("走进新房间","点「离线预览」后进入单人局，走进本局没去过的房间。联动记录出现「进入房间」即成功。手机指令可用 room_entered，在电脑选中事件后保存相同 ID。"),
    ],
    "rabbit":[
        ("放入 Mod",r"退出游戏，解压 YokonexRelay.zip，把 YokonexRelay 文件夹放到游戏的 Mods 下。检查 Mods\YokonexRelay\SheetList.csv 是否存在，避免多套一层目录。"),
        ("启用中继水晶","进入游戏设置 → MODS，启用 YokonexRelay 并应用，然后退出游戏。新局会占一个战利品格，所有伤害 +20%。关闭 Mod 后新开一局恢复。"),
        ("带日志启动并验证","点「启动游戏」，首次选择 RabbitSteel.exe，以后直接启动。可点「更改路径」重选。也可把下方参数粘贴到 Steam 属性 → 通用 → 启动选项。开「离线预览」，进入单人战斗并使用技能。"),
    ],
    "auto":[
        ("启用自动录像","这是默认模式，无需插件。按 F1 打开 DDNet 控制台，输入 cl_auto_demo_record 1 并回车。若当前在实时模式，先关闭游戏里的调试记录，再切回自动录像。"),
        ("开启离线预览",r"点「离线预览」后重新进服，检查联动记录。中继读取 %APPDATA%\DDNet\demos\auto 中正在增长的录像，旧录像不会重放。"),
        ("验证事件和延迟","进图后尝试普通冻结。游戏会分批写入录像，事件可能延迟数秒甚至更久，解冻后也可能集中到达。需要更低延迟时可查看「实时记录」。"),
    ],
    "live":[
        ("先了解日志风险",r"DDNet 会持续写入 %APPDATA%\DDNet\dumps，收发记录可能含聊天和认证信息。不要分享文件或在记录时输入密码。不希望生成日志时请用自动录像。"),
        ("先开预览，再进服","切到实时记录并点「离线预览」。进服前按 F1，输入一次 dbg_lognetwork 并回车，再进入服务器。看到「实时读取中」后触发一次冻结，确认记录。"),
        ("结束后关闭记录","再次输入 dbg_lognetwork 停止记录。关闭中继不会停止游戏写日志。退出游戏后可用「清理调试日志」永久删除未占用的收发记录，包括以前的日志。"),
    ],
    "lines":[
        ("定义事件","点「编辑」，每行填写英文 ID、空格和事件名，例如 hit 受到伤害。ID 以字母开头，可含数字、下划线、点和短横线。"),
        ("让游戏插件写入日志","复制下方专属路径，让插件按 UTF-8 无 BOM 追加文本，每行只写一个完整事件 ID，例如 hit，并以换行结束。大小写必须一致。"),
        ("验证映射","开启「离线预览」，在游戏里触发一次新事件。记录里出现对应名称后，再把事件绑定到手机上的指令。"),
    ],
}
HELP={
    "isaac":[
        ("完全没有记录","检查游戏版本为忏悔+，并启用 1.2.0 版插件。点下方「复制日志路径」，检查该文件是否随游戏更新。换存档或更新游戏后检查插件是否仍启用。"),
        ("进房、交易或受击缺了一条","旧房间不会重复触发。新层优先于进房，成交优先于拾取，刺门扣血和进房会合并，致命伤优先记录死亡。"),
        ("事件出现但未绑定","打开「事件对照」查看建议 ID，或在主界面点「填入空缺建议 ID」。已有绑定会保留，请以手机上的实际配置为准。"),
    ],
    "ddnet":[
        ("没有新事件","重启或切换指令集会恢复自动录像。实时模式要先开始预览再开记录、进服。两种方式都支持 10 项事件。传送优先用本地地图缓存，缺失时尝试同图录像。"),
        ("命中误判或分身触发","命中、完赛依赖位置和特效，重叠、反弹或自伤可能误判。录像跟随当前操控角色，切到分身也可能上报。实时模式建议只用单角色。"),
        ("解冻后还在发送","普通冻结每 3 秒一次。解冻会停止新增提醒，已排队的指令仍会发送。可点「关闭联动」清空。设置冷却时注意左侧等待条数。"),
    ],
    "rabbit":[
        ("拿到水晶但没有记录","普通启动不会生成联动日志。先退出已运行的游戏，再从「启动游戏」进入，或核对 Steam 启动参数。默认 ModDebug 日志不含联动事件。"),
        ("格挡或宝石没有触发","开战前先开预览，建立战利品计数。单纯无敌不算格挡。格挡由护盾检查和受击顺序推断，宝石按剩余次数归零识别。仅监听 1P。"),
        ("检查日志","点下方复制日志路径，确认文件在触发技能后更新。日志可能包含其他 Mod 的输出，请勿公开分享。退出游戏后可删除。"),
    ],
    "lines":[
        ("文件不存在","复制路径后让插件创建文件并追加事件。新建指令集会生成新的日志路径。"),
        ("事件没有出现","检查是否已换行、及时写入磁盘。不要附加时间戳、空格、中文名称或其他前缀。预览会跳过旧记录。"),
        ("没有插件","中继无法自动识别未接入的游戏。可先配置绑定，核对设备后再手动测试。"),
    ],
}
RULES={
    "hammered":"结合其他玩家的挥锤动作和命中位置推断。",
    "teleported":"匹配地图出入口，短距离、高速通过可能漏判。",
    "frozen":"立即一次，每 3 秒重复，出水未解冻继续。",
    "died":"含 K 自杀，以服务器死亡通知为主。",
    "deep_frozen":"进入深冻一次，停止普通冻结提醒。",
    "laser_hit":"匹配步枪光束终点与角色位置。",
    "grenade_hit":"匹配爆炸位置、声音和范围，含自炸。",
    "shotgun_hit":"匹配散弹光束终点与角色位置。",
    "map_entered":"新地图或新录像首次出现角色，复活不重复。",
    "finished":"匹配完赛彩带，组队时可能要等全队。",
    "battle_start":"每场战斗即将允许攻击时触发。",
    "hit":"角色实际受伤。致命一击还会触发阵亡。",
    "block":"护盾检查后未受伤，如石肤或绿宝石甲。",
    "death":"受击后生命归零。",
    "gem_break":"红、黄、绿、紫、蓝宝石战利品次数归零。",
}

def event_rows(profile):
    rules={}
    if profile.source=="isaac":
        with (BASE/"以撒事件表.csv").open(encoding="utf-8-sig",newline="") as f:
            rules={row["GameHub 事件键"]:row["触发条件"] for row in csv.DictReader(f)}
    for key,name in profile.events.items():
        if profile.source=="lines":rule="日志单独一行写入此 ID。"
        elif profile.source=="isaac":rule=rules.get(key,"")
        else:rule=RULES.get(key,"角色成功"+name+"时触发。")
        yield name,profile.suggestion(key),rule


def show_guide(root,ui,m,set_mode,emergency):
    px,box,label,button=ui.px,ui.box,ui.label,ui.Button
    profile=m.profile
    game=profile.source
    name,desc,accent,tint=GAMES[game]
    if game=="lines":name=profile.name
    win=tk.Toplevel(root)
    win.title(name+" · 接入方式")
    win.transient(root)
    win.configure(bg=ui.BG)
    width,height=px(746),px(578)
    x=max(0,root.winfo_rootx()+(root.winfo_width()-width)//2)
    y=max(0,root.winfo_rooty()+(root.winfo_height()-height)//2)
    win.geometry(f"{width}x{height}+{x}+{y}")
    win.minsize(width,px(430))
    def stop(event):
        emergency()
        win.destroy()
    win.bind("<Escape>",stop)
    header=box(win,bg=tint)
    header.pack(fill="x")
    icon=tk.Canvas(header,width=px(55),height=px(56),bg=tint,highlightthickness=0)
    icon.pack(side="left",padx=px((13,0)),pady=px(13))
    draw_game_icon(icon,ui,game)
    title=box(header)
    title.pack(side="left")
    label(title,name,15,ui.INK,True,wraplength=px(400)).pack(anchor="w")
    label(title,f"{desc}  ·  {len(profile.events)} 项事件",10,accent).pack(anchor="w")
    code=box(header)
    code.pack(side="right",padx=px(24))
    label(code,"当前游戏唯一码",9,accent,True).pack(anchor="e")
    value=profile.code or "未设置"
    label(code,value if len(value)<=31 else value[:28]+"…",10,ui.INK,False,True).pack(anchor="e")
    nav=box(win)
    nav.pack(fill="x",padx=px(24),pady=px(14))
    footer=box(win,bg=ui.CARD)
    footer.pack(side="bottom",fill="x")
    actions=box(footer)
    actions.pack(side="right",padx=px(20),pady=px(14))
    status=label(footer,"",9,ui.SUB,wraplength=px(332),justify="left")
    status.pack(side="left",padx=px((24,0)))
    body=box(win)
    body.pack(fill="both",expand=True,padx=px(24),pady=px((0,12)))

    def copy(text):
        win.clipboard_clear()
        win.clipboard_append(text)
        status.config(text="已复制到剪贴板",fg=ui.GREEN)

    def action(text,func,primary=False):
        button(actions,text,func,accent if primary else ui.SOFT,"white" if primary else ui.INK,
               width=112,height=32,sz=9).pack(side="left",padx=px(3))

    def copy_path():
        try:
            if game=="lines":m.log.parent.mkdir(parents=True,exist_ok=True)
            copy(str(m.log))
        except (OSError,tk.TclError):
            status.config(text="无法创建日志目录或复制路径。",fg=ui.RED)

    def open_table():
        try:os.startfile(BASE/"以撒事件表.csv")
        except OSError:status.config(text="请在安装目录打开以撒事件表.csv",fg=ui.RED)

    def table(frame):
        for i,values in enumerate([("事件","建议指令 ID","触发条件"),*event_rows(profile)]):
            row=box(frame,bg=tint if not i else ui.CARD if i%2 else ui.BG)
            row.pack(fill="x")
            for j,text in enumerate(values):
                w=(174,190,302)[j]
                cell=box(row,width=w)
                cell.grid(row=0,column=j,sticky="nsw")
                cell.grid_propagate(False)
                item=label(cell,text,9,accent if not i or j==1 else ui.INK,
                           not i,bool(i and j==1),wraplength=px(w-18),justify="left")
                item.grid(sticky="w",padx=px(8),pady=px(7))
                cell.configure(height=item.winfo_reqheight()+px(14))
                if i and j==1:
                    item.configure(cursor="hand2")
                    item.bind("<Button-1>",lambda e,v=text:copy(v))

    def show(tab):
        for k,b in tabs.items():
            b.config(bg=accent if tab==k else ui.SOFT,fg="white" if tab==k else ui.INK)
        for area in (body,actions):
            for child in area.winfo_children():child.destroy()
        canvas=tk.Canvas(body,bg=ui.BG,highlightthickness=0,width=1,height=1)
        scroll=ttk.Scrollbar(body,command=canvas.yview)
        canvas.pack(side="left",fill="both",expand=True)
        def scrollbar(first,last):
            scroll.set(first,last)
            if float(first)<=0 and float(last)>=1:
                scroll.pack_forget()
            elif not scroll.winfo_manager():
                scroll.pack(side="right",fill="y",before=canvas)
        canvas.configure(yscrollcommand=scrollbar)
        content=box(canvas)
        slot=canvas.create_window(0,0,anchor="nw",window=content)
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(slot,width=e.width))
        content.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        def wheel(event):
            if scroll.winfo_manager():canvas.yview_scroll(-int(event.delta/120),"units")
        win.bind("<MouseWheel>",wheel)
        status.config(text="先离线验证，看到事件后再连接手机。",fg=ui.SUB)
        if tab=="events":
            table(content)
            status.config(text="点击建议 ID 即可复制，绑定时以手机配置为准。")
            if game=="isaac":action("打开事件表",open_table)
        else:
            steps=HELP[game] if tab=="help" else STEPS[tab]
            for i,(heading,details) in enumerate(steps,1):
                card=box(content,bg=ui.CARD,highlightthickness=1,highlightbackground=ui.LINE)
                card.pack(fill="x",pady=px((0,9)),padx=px((0,7)))
                marker=label(card,f" {i:02} ",11,accent,True,True)
                marker.configure(bg=tint,pady=px(4))
                marker.pack(side="left",anchor="n",padx=px(15),pady=px(15))
                text=box(card)
                text.pack(fill="x",padx=px((0,14)),pady=px(13))
                label(text,heading,11,ui.INK,True).pack(anchor="w")
                detail=label(text,details,10,"#505878",wraplength=px(576),justify="left")
                detail.pack(anchor="w",pady=px((5,0)))
                text.bind("<Configure>",lambda e,d=detail:d.configure(wraplength=e.width))
            if tab in ("auto","live","rabbit"):
                command={"auto":"cl_auto_demo_record 1","live":"dbg_lognetwork",
                         "rabbit":f'-output "{m.log}"'}[tab]
                strip=box(content,bg=tint)
                strip.pack(fill="x",padx=px((0,7)))
                label(strip,"Steam 启动参数" if tab=="rabbit" else "F1 控制台",9,accent,True).pack(
                    side="left",padx=px(14),pady=px(10))
                label(strip,command,10,ui.INK,False,True,wraplength=px(520),justify="left").pack(
                    side="left",pady=px(8))
            if tab in ("auto","live"):
                live=tab=="live"
                action("复制命令",lambda:copy(command))
                if live!=m.realtime:
                    status.config(text="切换会停止预览和联动，并清空等待队列。",fg=ui.RED)
                    def switch():
                        set_mode(live)
                        show(tab)
                    action("切到实时记录" if live else "切到自动录像",switch,True)
                else:
                    status.config(text="正在使用"+("实时记录（实验）" if live else "自动录像")+" · 请在主界面开启预览",fg=accent)
            elif tab=="rabbit":
                action("复制启动参数",lambda:copy(command))
            else:
                action("复制日志路径",copy_path)
        action("完成",win.destroy,True)

    pages=[("auto","自动录像"),("live","实时记录")] if game=="ddnet" else [(game,"快速接入")]
    pages.extend([("events","事件对照"),("help","排查问题")])
    tabs={}
    for key,title in pages:
        tabs[key]=button(nav,title,lambda k=key:show(k),width=115,height=33)
        tabs[key].pack(side="left",padx=px((0,7)))
    if profile.code:
        button(nav,"复制唯一码",lambda:copy(profile.code),width=105,height=33,sz=9).pack(side="right")
    show("live" if game=="ddnet" and m.realtime else pages[0][0])
    return win
