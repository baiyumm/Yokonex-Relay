"""Per-game selection cards and DDNet's local log maintenance."""
import ctypes
import re
import stat
from tkinter import messagebox
from ddnet_events import directory

LOG_NAME = re.compile(r"network_(recv|sent)_[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}-[0-9]{2}\.txt")


def logs(folder):
    result = {}
    if not folder.exists() or folder.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return result
    for path in folder.iterdir():
        if not LOG_NAME.fullmatch(path.name):continue
        try:
            info = path.lstat()
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode) and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            result[path] = (info.st_size,info.st_mtime_ns,info.st_ino)
    return result


def remove_closed(path):
    # An exclusive handle keeps active writers safe. Mark this exact file
    # for deletion on close instead of reopening its name.
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32",use_last_error=True)
    create = k.CreateFileW
    create.argtypes = [w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE]
    create.restype = w.HANDLE
    handle = create(str(path),0x10000,0,None,3,0x00200000,None)
    if handle==w.HANDLE(-1).value:return False
    try:
        flag = w.BOOL(True)
        return bool(k.SetFileInformationByHandle(w.HANDLE(handle),4,ctypes.byref(flag),ctypes.sizeof(flag)))
    finally:
        k.CloseHandle(w.HANDLE(handle))


def cleanup(root,note):
    folder = directory().parent.parent/"dumps"
    try:
        files = logs(folder)
        if not files:
            messagebox.showinfo("清理调试日志","没有找到 DDNet 收发日志。",parent=root)
            return
        size = sum(v[0] for v in files.values())/1048576
        if not messagebox.askokcancel("清理调试日志",
            f"找到 {len(files)} 个 DDNet 收发日志，共 {size:.2f} MiB。\n{folder}\n\n"
            "永久删除其中未被占用的日志？包括以前的调试记录。地图、录像和设置均保留。",
            parent=root,default="cancel",icon="warning"):return
        current = logs(folder)
        removed = [p for p,v in files.items() if current.get(p)==v and remove_closed(p)]
        freed = sum(files[p][0] for p in removed)/1048576
        note(f"清理了 {len(removed)} 个日志，释放 {freed:.2f} MiB，跳过 {len(files)-len(removed)} 个。")
    except OSError:
        note("无法读取 DDNet 日志目录，请检查权限。")


def game_card(ui,parent,title,subtitle,game,active,command):
    px=ui.px
    class Card(ui.Button):
        def paint(self):
            self.delete("all")
            w,h=self.winfo_width(),self.winfo_height()
            if w<px(70):return
            focus=str(self.tk.call("focus"))==str(self)
            ui.rounded(self,1,1,w-2,h-2,px(10),ui.SOFT if active or self.over else ui.CARD,
                       ui.BLUE if active or focus else ui.LINE)
            color={"isaac":"#ba587f","ddnet":"#288584","rabbit":"#7561ba"}.get(game,ui.B)
            self.create_oval(px(11),px(12),px(43),px(44),fill=color,outline="")
            if game=="isaac":
                for x in (21,33):
                    self.create_oval(px(x-3),px(22),px(x+3),px(28),fill="white",outline="")
                    self.create_line(px(x),px(28),px(x),px(35),fill="#bdeaff",width=px(2))
                self.create_arc(px(23),px(31),px(31),px(38),start=0,extent=180,style="arc",outline="white")
            elif game=="rabbit":
                for x in (23,31):
                    self.create_oval(px(x-3),px(15),px(x+3),px(29),fill="white",outline="")
                self.create_oval(px(17),px(24),px(37),px(39),fill="white",outline="")
                for x in (23,31):
                    self.create_oval(px(x-1),px(30),px(x+1),px(33),fill=color,outline="")
            elif game=="ddnet":
                for x in (24,35):
                    self.create_oval(px(x-5),px(19),px(x+5),px(32),fill="white",outline="")
                    self.create_oval(px(x),px(23),px(x+4),px(28),fill=ui.INK,outline="")
                self.create_arc(px(24),px(29),px(36),px(37),start=180,extent=180,style="arc",outline="white")
            else:
                self.create_text(px(27),px(28),text="✦",fill="white",font=(ui.F,14))
            for y,text,size,weight,fg in [(17,title,10,"bold",ui.BLUE if active else ui.INK),
                                           (38,subtitle,9,"normal",ui.SUB)]:
                item=self.create_text(px(53),px(y),anchor="w",text=text,font=(ui.F,size,weight),fill=fg)
                while len(text)>1 and self.bbox(item)[2]>w-px(10):
                    text=text[:-1]
                    self.itemconfigure(item,text=text+"…")
    return Card(parent,title,command,width=100,height=56)
