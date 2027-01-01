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
    "rabbit":("Rabbit and Steel","单人 1P  ·  魔锁联动","#6950b4","#f0ecff"),
    "lines":("自定义游戏","独立日志","#495bc0","#edf0ff"),
}
# Each guide step can supply one or more (button title, download target) pairs.
RELEASE="https://github.com/baiyumm/Yokonex-Relay/releases/latest/download/"
def package(name,version):
    return f"https://packages.sewer56.moe/v3/package/{name}/{version}/{name}.{version}.nupkg"

DODECA=BASE/"Yokonex.Dodeca.html"
STEPS={
    "isaac":[
        ("安装插件","退出游戏，在 Steam 库右键游戏 → 管理 → 浏览本地文件。解压 yokonex_isaac.zip，把其中的 yokonex_isaac 文件夹放到游戏的 mods 下。",("下载以撒插件",RELEASE+"yokonex_isaac.zip")),
        ("检查目录并启用",r"确认文件为 mods\yokonex_isaac\main.lua。已有同名插件请先备份，只保留一份。重启游戏，在 Mods 菜单启用 Yokonex Isaac Link。新存档请留意成就禁用标志。"),
        ("走进新房间","先为「进入房间」绑定指令 ID，点「离线预览」后进入单人局，走进本局没去过的房间。联动记录出现「进入房间」即成功。手机指令可用 room_entered，在电脑选中事件后保存相同 ID。"),
    ],
    "rabbit":[
        ("安装 Reloaded-II","已有加载器可以跳过。首次使用请下载并运行 Setup.exe，按提示完成安装。先在游戏设置 → MODS 关闭旧版 YokonexRelay，应用后退出游戏。",
         ("下载 Reloaded-II","https://github.com/Reloaded-Project/Reloaded-II/releases/latest/download/Setup.exe")),
        ("添加魔锁插件",r"本地测试版随附魔锁插件 0.30.2，适用于离线单人 1P。点击下载后浏览器会保存随中继提供的 ZIP。解压到加载器的 Mods 目录，确认 Mods\Yokonex.Dodeca\ModConfig.json 存在。更新前请退出游戏。",
         ("下载魔锁插件",DODECA)),
        ("安装依赖","推荐在加载器里搜索 RNSReloaded 并安装，按提示补齐依赖。若自动安装失败，可用下方按钮分别下载三个依赖包。仅需安装一次。",
         ("RNSReloaded",package("rnsreloaded","1.1.23")),("SigScan",package("reloaded.memory.sigscan.reloadedii","1.2.14")),("Shared Hooks",package("reloaded.sharedlib.hooks","1.16.3"))),
        ("手动安装依赖时",r"将每个 .nupkg 当作 ZIP 解压，分别把 contentFiles\any\Sewer56.Update 内的文件放入 Mods 下对应的文件夹。按上方按钮顺序，文件夹名为 RNSReloaded、Reloaded.Memory.SigScan.ReloadedII、reloaded.sharedlib.hooks。每个文件夹内应直接看到 ModConfig.json。"),
        ("可选 · 役次元战利品",r"请配合魔锁插件 0.30.2 使用，更新时同时替换插件和战利品表格。将 ZIP 解压到游戏的 Mods 目录，检查 Mods\YokonexLoot\SheetList.csv。进游戏在 MODS 启用 YokonexLoot 并重载，保留中继水晶关闭。新开一局，战利品在各色宝箱中随机获取，贪婪、暴怒、暴食、傲慢、色域、懒惰和嫉妒药水在商店随机出售，持续至本区域结束。第一组装备数字为距下次惩罚的剩余次数，项链的小技能栏显示好运冷却。",("下载役次元战利品",BASE/"YokonexLoot.html")),
        ("第二组战利品","魔药坩埚每成功购药一瓶叠 1 层，仅在购药时按新总层数每 3 层惩罚 1 次。凯旋战旗每赢一场叠 1 层，战后按总层数每 3 层惩罚 1 次。两者每层均提高 8% 伤害。金兔存钱罐战后获得 5 枚金粒，每持有 40 枚惩罚 1 次，另每花费 20 枚惩罚 1 次。星羽笔记战后获得 200 XP，每 15 级惩罚 1 次。四件物品的进度跨区域保留，新开局清零。坩埚和战旗角标显示层数，存钱罐显示还需花费的金粒，笔记显示当前等级。"),
        ("毛球球","四种可叠加。每场首次因首领普通攻击掉血时，已选的每种各惩罚 1 次，白色还会清空剩余生命。此后金色每触发 10 次概率效果、彩虹每再因首领普通攻击掉血一次、月光每过 20 秒，各惩罚 1 次。复活不重置，新战斗重新计数。狂暴和插件扣血不会触发毛球球或使傲慢失效。"),
        ("圣符与画刷","魔锁插件 0.19.0 起，圣符每获得 5 次增益、画刷每对敌人施加 5 次减益，各触发 1 次惩罚。成功刷新也计数。两件饰品分别累计，同一局内跨战斗保留进度，取消选中或新开一局时清零。无需佩戴中继魔锁。"),
        ("区域药水","暴食每恢复 3 点生命触发 1 次惩罚，不死魔锁复活按生命上限计。傲慢每场首次因首领普通攻击掉血触发 2 次，此后每 10 秒触发 1 次。色域每触发 10 次概率效果、懒惰每移动 20 步、嫉妒在首领高于半血时每累计 10 秒，各触发 1 次。"),
        ("启动单人游戏","在兔铁卡点「启动 MOD 加载器」。首次选择 Reloaded-II.exe，之后自动记住。加载器中添加或选中游戏目录的 RabbitSteel.exe，启用 Yokonex Dodeca 和依赖，再点「启动应用程序」。无需 Steam 启动参数。"),
        ("验证中继魔锁","在中继开「离线预览」，进入单机准备区 → 小装饰，佩戴十二面中继魔锁。进入战斗并使用技能，确认已绑定的开战和技能事件出现记录。魔锁不占战利品格，无水晶增伤。此模式限制联机，可能影响解锁。"),
        ("饰品效果多选与魔锁跟随","魔锁插件 0.12.2 起，点击已解锁的饰品选中效果，再点取消。原版佩戴框和光标框保留。普通饰品与浮空圆环按原版显示。当前佩戴魔锁时，其他已选魔锁一起跟随。换成普通饰品后，已选魔锁隐藏，效果继续生效。"),
        ("查看已选效果","顶部列出原版佩戴的饰品和跟随魔锁。格子下方绿色表示已选且展示，蓝色表示只保留效果。取消效果不会卸下原版外观。选择「无装饰」清空组合，F7 只留当前饰品，F8 切换实伤统计。多选仅保留在本次游戏中。"),
        ("二十面命运魔锁","魔锁插件 0.14.0 起，单人战斗每 10 秒投一次骰子。右上角显示点数、下次投掷和剩余效果。F8 隐藏伤害统计时保留骰子面板。11 点连续四轮半屏刀和圆形攻击，每轮预警 3 秒。20 点刷新技能并获得 10 秒兔兔好运。0.15.1 起，命运惩罚逐次发送到中继，包括随机抽到的惩罚。其他随机事件只在游戏内提示和记录。"),
        ("浮空小鱼","在图鉴中选中后，小鱼每 10 秒发动一次攻击，有效命中触发一次惩罚。击败小鱼会扣除对应首领最大生命的 5%，小鱼在 10 秒后重生。"),
        ("四面破碎魔锁","魔锁插件 0.13.0 起，半屏刀每隔 9～14 秒落下，两刀之间随机出现 3～5 个圆。两种攻击均提前 3 秒预警。避开红色区域，圆内亮圈缩至圆心时结算。按原版护盾与无敌帧判定，有效命中触发惩罚。单戴不扣血，搭配不死魔锁固定扣 1 血，可复活。不会触发狂暴魔锁反伤。"),
        ("八面不死魔锁与六面狂暴魔锁","不死魔锁使承伤翻倍，致命时满血复活并报告阵亡。狂暴魔锁使输出减半，超时狂暴每次转为「狂暴」并反扣 Boss 最大生命的 5%。两者同戴时狂暴固定扣玩家 1 血。要接收基础事件请同时佩戴中继魔锁。"),
    ],
    "native":[
        ("放入 Mod",r"退出游戏，解压 YokonexRelay.zip，把 YokonexRelay 文件夹放到游戏的 Mods 下。检查 Mods\YokonexRelay\SheetList.csv 是否存在，避免多套一层目录。",("下载中继水晶",RELEASE+"YokonexRelay.zip")),
        ("启用中继水晶","进入游戏设置 → MODS，启用 YokonexRelay 并应用，然后退出游戏。新局会占一个战利品格，所有伤害 +20%。关闭 Mod 后新开一局恢复。"),
        ("从原生入口启动","在兔铁卡点「原生备用」→「启动原生版」，首次选择 RabbitSteel.exe。此入口自动带日志参数，不需要加载器或修改 Steam。切回魔锁前先关闭水晶。"),
        ("验证基础事件","先开「离线预览」，单人开局确认拿到水晶，战斗中使用技能。原生版支持 9 项基础事件，不含狂暴、魔锁组合和实伤面板。两种入口共用指令绑定，各自记住启动路径。"),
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
        ("验证映射","先为事件保存指令 ID，再开启「离线预览」并触发该事件。未绑定的事件不会出现在联动记录中。"),
    ],
}
HELP={
    "isaac":[
        ("完全没有记录","检查游戏版本为忏悔+，并启用 1.2.0 版插件。点下方「复制日志路径」，检查该文件是否随游戏更新。换存档或更新游戏后检查插件是否仍启用。"),
        ("进房、交易或受击缺了一条","旧房间不会重复触发。新层优先于进房，成交优先于拾取，刺门扣血和进房会合并，致命伤优先记录死亡。"),
        ("未绑定的事件没有记录","打开「事件对照」查看建议 ID，或在主界面点「填入空缺建议 ID」。已有绑定会保留，请以手机上的实际配置为准。"),
    ],
    "ddnet":[
        ("没有新事件","重启或切换指令集会恢复自动录像。实时模式要先开始预览再开记录、进服。两种方式都支持 10 项事件。传送优先用本地地图缓存，缺失时尝试同图录像。"),
        ("命中误判或分身触发","命中、完赛依赖位置和特效，重叠、反弹或自伤可能误判。录像跟随当前操控角色，切到分身也可能上报。实时模式建议只用单角色。"),
        ("解冻后还在发送","普通冻结每 3 秒一次。解冻会停止新增提醒，已排队的指令仍会发送。可点「关闭联动」清空。设置冷却时注意左侧等待条数。"),
    ],
    "rabbit":[
        ("加载器启动后没有事件","在加载器中选中 RabbitSteel.exe，确认魔锁插件及 RNSReloaded 已启用。基础事件需要中继魔锁。不要同时启用水晶或使用旧版 -output 参数。更改路径只影响卡片当前模式。"),
        ("拿到水晶但没有记录","普通启动不会生成联动日志。先退出已运行的游戏，再从「原生备用」→「启动原生版」进入，或核对 Steam 启动参数。默认 ModDebug 日志不含联动事件。"),
        ("格挡或战利品次数耗尽没有触发","开战前先开预览，建立战利品计数。单纯无敌不算格挡。格挡由护盾检查和受击顺序推断，战利品剩余次数从正数降到零时触发。仅监听 1P。"),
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
    "death":"生命归零或八面不死魔锁触发复活时，记录一次阵亡。",
    "penalty":"贪婪药水每场战斗结束时额外获得 8 金币并触发 2 次惩罚。暴怒药水使所有伤害提高 30%，每场战斗对同一首领每累计造成其最大生命值 33% 的伤害触发 1 次。插件 0.16.0 起，选中钱袋后每成功购买一件商品触发 1 次惩罚，技能升级也算，角色升级除外。插件 0.20.0 起，四种毛球球可叠加，每场首次因首领普通攻击掉血时各触发 1 次。命运魔锁按实际次数触发。与破碎魔锁命中、役次元战利品共用同一事件。连续惩罚至少间隔 0.35 秒，逐条发送。枪每 5 次主技能、匕首每 3 次次技能、刀每次特殊、盾每次防御、怀表每 10 次技能、披风战斗中每 20 步、沙漏每 5 次带冷却战利品触发、项链获得兔兔好运或每 10 次几率效果成功，各发一次。无需佩戴中继魔锁。",
    "enrage":"狂暴魔锁将每次超时狂暴全屏伤害转为一次狂暴事件，扣除来源 Boss 最大生命值的 5%。与不死魔锁同戴时玩家另扣 1 点，无翻倍。",
    "gem_break":"单件战利品的剩余次数从正数降到零时触发一次。支持五种宝石战利品和不死鸟护符。",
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


def show_guide(root,ui,m,set_mode,emergency,native=False):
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

    def download(title,target):
        try:
            if isinstance(target,Path):
                if not target.is_file():
                    status.config(text="缺少随包下载页，请重新完整解压中继中心。",fg=ui.RED)
                    return
                os.startfile(str(target))
            else:
                os.startfile(target)
            status.config(text="已请求浏览器下载，请查看下载列表。",fg=ui.GREEN)
        except OSError:
            try:
                copy(target.as_uri() if isinstance(target,Path) else target)
                status.config(text="打开失败，已复制地址，请粘贴到浏览器。",fg=ui.RED)
            except tk.TclError:
                status.config(text="请检查默认浏览器和剪贴板。",fg=ui.RED)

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
            for i,(heading,details,*downloads) in enumerate(steps,1):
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
                if downloads:
                    bar=box(text)
                    bar.pack(anchor="w",pady=px((9,0)))
                    for caption,target in downloads:
                        button(bar,"↓ "+caption,lambda c=caption,t=target:download(c,t),
                               accent,"white",width=max(105,54+len(caption)*9),height=31,sz=9).pack(
                                   side="left",padx=px((0,7)))
            if tab in ("auto","live","native"):
                command={"auto":"cl_auto_demo_record 1","live":"dbg_lognetwork",
                         "native":f'-output "{m.log}"'}[tab]
                strip=box(content,bg=tint)
                strip.pack(fill="x",padx=px((0,7)))
                label(strip,"可选 · Steam 参数" if tab=="native" else "F1 控制台",9,accent,True).pack(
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
            elif tab=="native":
                action("复制启动参数",lambda:copy(command))
            else:
                action("复制日志路径",copy_path)
        action("完成",win.destroy,True)

    pages=[("auto","自动录像"),("live","实时记录")] if game=="ddnet" else [(game,"快速接入")]
    if game=="rabbit":pages=[("rabbit","魔锁加载器"),("native","原生备用")]
    pages.extend([("events","事件对照"),("help","排查问题")])
    tabs={}
    for key,title in pages:
        tabs[key]=button(nav,title,lambda k=key:show(k),width=115,height=33)
        tabs[key].pack(side="left",padx=px((0,7)))
    if profile.code:
        button(nav,"复制唯一码",lambda:copy(profile.code),width=105,height=33,sz=9).pack(side="right")
    show("native" if game=="rabbit" and native else "live" if game=="ddnet" and m.realtime else pages[0][0])
    return win
