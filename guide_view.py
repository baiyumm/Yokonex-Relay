"""Local web guide page for the Relay desktop."""
import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import ttk
from lan_guide import Guide, PAGE, adapters, hotspot_tls
import ssl

def qr_image(master, url, width):
    from mobile_lib import segno
    code = segno.make(url, micro=False, error="m")
    scale = max(1, width // code.symbol_size()[0])
    pixels = list(code.matrix_iter(scale=scale, border=4))
    image = tk.PhotoImage(master=master, width=len(pixels), height=len(pixels))
    image.put(" ".join("{" + " ".join("#191938" if dot else "#ffffff" for dot in line)
                       + "}" for line in pixels))
    return image

class GuideView:
    def __init__(self, app, page, ui):
        self.app, self.ui, self.page = app, ui, page
        self.server = None
        self.networks = []
        self.pending = False
        self.auto = False
        b, l, btn, px = ui.box, ui.label, ui.Button, ui.px
        row = ui.title_row(page, "LOCAL WEB", "网页服务")
        self.state = l(row, "●  未启动", 10, ui.SUB, True)
        self.state.pack(side="right", padx=px(8))
        area = b(page)
        area.pack(fill="both", expand=True)
        area.columnconfigure(0, weight=3, uniform="guide")
        area.columnconfigure(1, weight=2, uniform="guide")
        area.rowconfigure(0, weight=1)
        card, left = ui.panel(area, 21)
        card.grid(row=0, column=0, sticky="news", padx=px((0,7)))
        card, right = ui.panel(area, 18)
        card.grid(row=0, column=1, sticky="news", padx=px((7,0)))
        l(left, "以撒游戏控制台与教程", 15, ui.INK, True).pack(anchor="w")
        l(left, "连接步骤   /   14 项事件   /   指令配置", 10, ui.SUB).pack(anchor="w", pady=px((5,18)))
        l(left, "共享网络", 10, ui.INK, True).pack(anchor="w")
        bar = b(left)
        bar.pack(fill="x", pady=px((8,6)))
        self.reload = btn(bar, "刷新网络", self.scan, width=88)
        self.reload.pack(side="right", padx=px((10,0)))
        self.pick = ttk.Combobox(bar, state="readonly", font=(ui.F,10), width=10)
        self.pick.pack(fill="x", expand=True, ipady=px(5))
        self.pick.bind("<<ComboboxSelected>>", lambda e:self.hint())
        self.tip = l(left, "", 9, ui.SUB, wraplength=px(438), justify="left")
        self.tip.pack(anchor="w")
        line = b(left)
        line.pack(fill="x", pady=px((16,19)))
        self.power = btn(line, "启动服务", self.toggle, ui.BLUE, width=116, height=39)
        self.power.pack(side="left")
        btn(line, "电脑预览", self.preview, width=102, height=39).pack(side="left", padx=px(10))
        b(left, bg=ui.LINE, height=1).pack(fill="x")
        self.address_title = l(left, "本次访问地址", 10, ui.INK, True)
        self.address_title.pack(anchor="w", pady=px((16,6)))
        self.address = l(left, "启动后生成临时网址", 11, ui.SUB, mono=True)
        self.address.pack(anchor="w")
        self.copy_button = btn(left, "复制地址", self.copy, width=100)
        self.copy_button.pack(anchor="w", pady=px((10,8)))
        self.visit = l(left, "", 9, ui.GREEN)
        self.visit.pack(anchor="w")
        self.note = l(left, "", 9, ui.SUB, wraplength=px(435), justify="left")
        self.note.pack(side="bottom", anchor="w")
        l(right, "手机扫码查看", 13, ui.INK, True).pack(pady=px((5,6)))
        l(right, "用系统相机或浏览器扫一扫", 10, ui.SUB).pack()
        btn(right, "前往手机联动  →", lambda:app.page(4), width=170, height=37).pack(side="bottom", pady=px((0,6)))
        l(right, "登录请到「手机联动」生成另一张二维码", 9, ui.SUB).pack(side="bottom", pady=px((0,12)))
        self.qr = tk.Label(right, bg=ui.CARD, fg=ui.BLUE, font=(ui.F,11,"bold"), bd=0)
        self.qr.pack(expand=True)
        self.reset()
        self.watch()

    def watch(self):
        if self.server and self.server.last_visit:
            self.visit.config(text="其他设备最近访问   " + self.server.last_visit)
        self.page.after(1000, self.watch)

    def hint(self):
        i = self.pick.current()
        if i < 0:
            return
        name, interface = self.networks[i]
        tip = ("手机请连接这台电脑的移动热点。" if name == "移动热点"
               else "手机请连同一路由器的 Wi-Fi，访客网络可能无法互访。")
        self.tip.config(text=tip, fg=self.ui.SUB)

    def scan(self, auto=False):
        if self.pending or self.server:
            return
        self.pending = True
        self.auto = auto
        previous = self.pick.get()
        self.pick.set("正在查找网络…")
        self.pick.config(state="disabled")
        self.reload.config(state="disabled")
        self.power.config(state="disabled")
        self.tip.config(text="")
        result = queue.Queue()
        def worker():
            try:
                result.put(adapters())
            except (OSError, ValueError, TypeError, subprocess.SubprocessError):
                result.put(None)
        def finish():
            if result.empty():
                self.page.after(80, finish)
                return
            rows = result.get()
            self.networks = rows or []
            self.pending = False
            self.reload.config(state="normal")
            choices = [f"{name}   ·   {net.ip}" for name, net in self.networks]
            self.pick.config(values=choices)
            if not rows:
                self.pick.set("暂无可用网络")
                self.tip.config(text="网络读取失败，请刷新重试。" if rows is None else
                                "请打开电脑移动热点或连接家庭网络，再刷新。", fg=self.ui.RED)
                return
            self.pick.config(state="readonly")
            self.pick.current(choices.index(previous) if previous in choices else 0)
            self.power.config(state="normal")
            self.hint()
            if self.auto:
                self.toggle()
        threading.Thread(target=worker, daemon=True).start()
        finish()

    def reset(self):
        ui = self.ui
        self.state.config(text="●  未启动", fg=ui.SUB)
        self.qr.config(image="", text="启动服务后显示二维码", bg=ui.SOFT, padx=ui.px(18), pady=ui.px(76))
        self.qr.image = None
        self.pick.config(state="readonly")
        self.power.config(text="启动服务", bg=ui.BLUE, fg="white", state="normal" if self.networks else "disabled")
        self.reload.config(state="normal")
        self.copy_button.config(state="disabled", text="复制地址")
        self.address_title.config(text="本次访问地址")
        self.note.config(text="只有显示 HTTPS 启动地址时，才可填入役次元。临时 HTTP 地址仅供浏览器查看。")
        self.address.config(text="启动后显示网址", fg=ui.SUB)
        self.visit.config(text="")
        self.app.tabs[5].config(text="网页服务")
        self.hint()

    def toggle(self):
        if self.server:
            self.stop()
            return
        index = self.pick.current()
        if index < 0 or self.pending:
            return
        ui = self.ui
        try:
            name, interface = self.networks[index]
            try:
                tls = hotspot_tls(name, interface)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                self.tip.config(text="请检查热点地址、证书和私钥配置。HTTPS 未启动。", fg=ui.RED)
                return
            self.server = Guide(interface, tls, self.app.launch_login)
            if tls:self.app.launch_login.enabled=True
            image = qr_image(self.page, self.server.url, ui.px(248))
        except Exception as exc:
            self.stop()
            msg = ("HTTPS 证书校验失败，请检查证书有效期和系统时间。" if isinstance(exc, ssl.SSLError)
                   else "HTTPS 端口 443 已被占用。" if getattr(exc, "winerror", None) == 10048
                   else "缺少网页文件，请重新解压程序。" if isinstance(exc, FileNotFoundError)
                   else "无法启动，请刷新网络后重试。" if isinstance(exc, OSError)
                   else "二维码生成失败，请检查 mobile_lib 文件夹。")
            self.tip.config(text=msg, fg=ui.RED)
            return
        self.qr.config(image=image, text="", bg=ui.CARD, padx=0, pady=0)
        self.qr.image = image
        self.power.config(text="停止服务", bg=ui.PALE, fg=ui.RED)
        self.reload.config(state="disabled")
        self.pick.config(state="disabled")
        self.copy_button.config(state="normal")
        self.state.config(text="●  热点 HTTPS 运行中" if tls else "●  局域网服务运行中", fg=ui.GREEN)
        if tls:
            self.address_title.config(text="役次元启动地址   ·   仅限本机热点")
            self.note.config(text=f"役次元点「开始游戏」登录 IM，首次请在电脑确认。证书到期日 {self.server.expiry}，请提前续期。")
        self.address.config(text=self.server.url, fg=ui.BLUE)
        self.visit.config(text="等待其他设备访问")
        self.app.tabs[5].config(text="网页服务 •")

    def stop(self):
        self.auto = False
        if self.server:
            self.server.stop()
            self.app.launch_login.cancel(disable=True)
            self.server = None
            self.reset()

    def preview(self):
        try:
            os.startfile(self.server.url if self.server else str(PAGE))
        except OSError:
            self.tip.config(text="无法打开默认浏览器，请复制网址。", fg=self.ui.RED)

    def copy(self):
        if self.server:
            self.page.clipboard_clear()
            self.page.clipboard_append(self.server.url)
            self.copy_button.config(text="已复制")
            self.page.after(1600, lambda:self.copy_button.config(text="复制地址"))
