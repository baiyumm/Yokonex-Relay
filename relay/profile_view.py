"""Modal editor for the local mobile event sets."""
import tkinter as tk
from tkinter import ttk,messagebox
from uuid import uuid4
from profiles import Profile, DEFAULT, parse_events, validate

def editor(app,ui,apply,new=False,game=False):
    m=app.mobile
    old=m.profile
    px=ui.px
    win=tk.Toplevel(app.root)
    win.title("添加游戏" if game else "新建指令集" if new else "编辑指令集")
    win.transient(app.root)
    win.configure(bg=ui.CARD)
    win.resizable(False,False)
    body=ui.box(win)
    body.pack(padx=px(22),pady=px(18))
    def caption(text):
        ui.label(body,text,10,ui.INK,True).pack(anchor="w",pady=px((9,4)))
    def field(title,value):
        caption(title)
        widget=tk.Entry(body,width=42,relief="flat",bg=ui.BG,font=(ui.F,10),fg=ui.INK)
        widget.pack(fill="x",ipady=px(6))
        widget.insert(0,value)
        return widget
    name=field("指令集名称","" if new else old.name)
    code=field("役次元游戏唯一码（可选，扫码时使用）","" if game else old.code)
    caption("事件来源")
    source=ttk.Combobox(body,values=["自定义事件 · 独立日志","以撒：忏悔+ · 14 项事件","DDNet · 10 项事件","Rabbit and Steel · 9 项事件"],state="readonly" if game else "disabled",font=(ui.F,10))
    source.current(0 if game else ("lines","isaac","ddnet","rabbit").index(old.source))
    source.pack(fill="x")
    panel=ui.box(body)
    panel.pack(fill="x")
    ui.label(panel,"每行一个事件，格式为「英文ID  中文名称」",9,ui.SUB).pack(anchor="w",pady=px((10,4)))
    rows=tk.Text(panel,height=6,width=42,bg=ui.BG,fg=ui.INK,relief="flat",font=(ui.F,10),wrap="none",undo=True)
    rows.pack(fill="x")
    if game:
        rows.insert("1.0","hit  受到伤害\nwin  取得胜利")
    else:
        rows.insert("1.0","\n".join(f"{k}  {v}" for k,v in old.rows.items()))
    hint=ui.label(body,"",9,ui.SUB,wraplength=px(380),justify="left")
    hint.pack(anchor="w",pady=px(10))
    def update(evt=None):
        if source.current()==0:
            panel.pack(fill="x",before=hint)
            hint.config(text="可先绑定并单次发送。自动联动需要游戏插件向专属日志逐行写入事件 ID。")
        else:
            panel.pack_forget()
            if source.current()==3:
                hint.config(text="启用 YokonexRelay 并从联动游戏页启动游戏。单人 1P，开局占一格，全伤害 +20%。")
                return
            if source.current()==2:
                hint.config(text="读取 DDNet 自动录像。支持进图、死亡、终点及武器命中等。普通冻结立即触发，之后每 3 秒一次，深冻只报一次。录像写入可能延迟。")
                return
            hint.config(text="使用以撒 Mod 的事件和游戏日志。每套指令集分别保存绑定和游戏唯一码。")
    source.bind("<<ComboboxSelected>>",update)
    update()
    bar=ui.box(body)
    bar.pack(fill="x")
    def save():
        try:
            custom=source.current()==0
            p=Profile(uuid4().hex if new else old.id,name.get().strip(),code.get().strip(),
                      ("lines","isaac","ddnet","rabbit")[source.current()],parse_events(rows.get("1.0","end")) if custom else {},
                      old.game if custom and not game else "")
            validate(p,m.profiles.all)
            if not new and p==old:
                win.destroy()
                return
            if apply(p,parent=win):
                win.destroy()
        except ValueError as exc:
            messagebox.showwarning("请检查指令集",str(exc),parent=win)
    def remove():
        target=next((p for p in m.profiles.for_game(old.game) if p.id!=old.id),m.profiles.all[DEFAULT])
        if messagebox.askyesno("移除指令集",f"移除「{old.name}」并切换到「{target.name}」？原日志文件会保留。",parent=win,default="no"):
            if apply(target,remove=old.id,parent=win):
                win.destroy()
    if not new and old.id!=DEFAULT:
        ui.Button(bar,"移除",remove,ui.PALE,ui.RED,width=65).pack(side="left")
    ui.Button(bar,"保存并切换" if new else "保存",save,ui.BLUE,width=110).pack(side="right")
    ui.Button(bar,"取消",win.destroy,width=70).pack(side="right",padx=px(8))
    win.update_idletasks()
    win.geometry(f"+{max(0,app.root.winfo_rootx()+(app.root.winfo_width()-win.winfo_reqwidth())//2)}+{max(0,app.root.winfo_rooty()+(app.root.winfo_height()-win.winfo_reqheight())//2)}")
    win.grab_set()
    name.focus_set()
