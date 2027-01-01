"""Run the actual Tk entry points hidden, with isolated relay and fake GameHub."""
import runpy, sys, tkinter as tk, unittest, tempfile
from tkinter import ttk
from mobile import Mobile
from pathlib import Path
from unittest.mock import patch,Mock
import receiver, connection

class StartupTests(unittest.TestCase):
    def test_manual_start(self):
        for args,page in [(['--home'],0),(['--connect'],2),(['--connect','--radio'],3),(['--phone'],4),([],0)]:
            with self.subTest(args=args):
                tmp=tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                mobile=Mobile(Path(tmp.name)/"bindings.json")
                root=tk.Tk()
                root.withdraw()
                wake=Mock(return_value=False)
                with patch('phone_view.Mobile',return_value=mobile),patch.object(sys,'argv',['simulator.pyw',*args]),patch.object(tk,'Tk',return_value=root),patch.object(root,'mainloop'),patch('connection.instance',return_value=wake),patch('connection.open_relay',side_effect=receiver.listen),patch('connection.start_gamehub',return_value='') as start,patch('connection.sync',return_value=connection.Link('OK','ready',4,5)) as sync,patch('bluetooth_link.direct_idle',return_value=True):
                    app=runpy.run_path(str(Path(__file__).with_name('simulator.pyw')),run_name='__main__')['app']
                    try:
                        self.assertEqual(app.current,page)
                        self.assertEqual(len(app.tabs),5)
                        self.assertFalse(hasattr(app,"guide"))
                        self.assertFalse(app.mobile.linked)
                        self.assertFalse(app.link_active or app.auto.get() or app.start_requested or app.checking)
                        if args==["--phone"]:
                            self.check_profiles(root,app)
                        if app.wake:
                            app.wake.return_value=True
                            app.wake.phone=app.wake.radio=False
                            app.wake.connect=True
                            with patch.object(root,'deiconify'),patch.object(root,'lift'),patch.object(root,'focus_force'):
                                app.check_link()
                            app.wake.return_value=False
                        start.assert_not_called()
                        sync.assert_not_called()
                        if page not in (0,2):continue
                        button=app.link if page==0 else app.gateway_button
                        button.run()
                        self.assertTrue(app.auto.get() and app.start_requested)
                        for _ in range(2):
                            app.link_due=0
                            app.check_link()
                            app.link_results.put(app.link_results.get(timeout=3))
                            app.check_link()
                        start.assert_called_once()
                        self.assertEqual(sync.call_count,2)
                        self.assertEqual(app.mode.text,'虚拟 4/4 台')
                        app.auto_box.invoke()
                        app.check_link()
                        self.assertFalse(app.link_active)
                        self.assertEqual(sync.call_count,2)
                    finally:
                        for timer in root.tk.call('after','info'):root.tk.call('after','cancel',timer)
                        root.update_idletasks()
                        app.close()


    def check_profiles(self,root,app):
        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)
        def press(widget,text):
            next(c for c in walk(widget) if getattr(c,"text",None)==text).run()
        page=app.pages[4]
        pick=next(c for c in walk(page) if isinstance(c,ttk.Combobox))
        with patch.object(app.mobile,"connect") as connect:
            secret=next(c for c in walk(page) if type(c) is tk.Entry and c["show"])
            secret.insert(0,"test-secret")
            press(page,"生成二维码")
            self.assertIsNone(root.grab_current())
            self.assertFalse(any(isinstance(c,tk.Toplevel) for c in root.winfo_children()))
            game=next(c for c in walk(page) if type(c) is tk.Entry and c.get()==app.mobile.profile.code)
            self.assertFalse(game["show"])
            press(page,"取消扫码")
            self.assertEqual(secret.get(),"test-secret")
            press(page,"生成二维码")
            game.delete(0,"end")
            press(page,"确认生成")
            connect.assert_not_called()
            game.insert(0,"example.game")
            press(page,"确认生成")
            connect.assert_called_once_with({"game_code":"example.game"})
            self.assertEqual(secret.get(),"")
            press(page,"生成二维码")
        self.assertNotIn("DDNet",pick["values"])
        press(page,"DDNet")
        self.assertEqual(pick.get(),"DDNet")
        self.assertEqual(game.get(),"")
        press(page,"生成二维码")
        self.assertEqual(game.get(),"com.baiyumao.ddnet")
        press(page,"取消扫码")
        self.assertEqual(len(pick["values"]),1)
        with patch("game_cards.logs",return_value={}),patch("game_cards.messagebox.showinfo") as info:
            press(page,"清理调试日志")
            info.assert_called_once()
        press(page,"以撒 · 忏悔+")
        # Simulate focus on the Tcl-only list during a button redraw.
        popup=root.tk.call("ttk::combobox::PopdownWindow",pick)
        button=next(c for c in walk(page) if getattr(c,"text",None)=="离线预览")
        root.tk.call("rename","focus","original_focus")
        try:
            root.tk.call("proc","focus","args","return "+str(popup)+".f.l")
            with patch.object(button,"winfo_width",return_value=110):
                button.paint()
                self.assertTrue(button.find_all())
        finally:
            root.tk.call("rename","focus","")
            root.tk.call("rename","original_focus","focus")
        press(page,"›")
        press(page,"Rabbit & Steel")
        self.assertEqual(len(app.mobile.labels),11)
        self.assertEqual(pick.get(),"Rabbit and Steel")
        self.assertEqual(app.mobile.profile.code,"com.baiyumao.rabbitandsteel")
        self.check_rabbit_launch(app.mobile,lambda text:press(page,text))
        def guide():
            press(page,"接入方式")
            win=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel))
            self.assertIsNone(root.grab_current())
            press(page,"接入方式")
            self.assertEqual(sum(isinstance(c,tk.Toplevel) for c in root.winfo_children()),1)
            press(win,"事件对照")
            root.update_idletasks()
            labels=[c.cget("text") for c in walk(win) if type(c) is tk.Label]
            for key in app.mobile.labels:
                self.assertIn(app.mobile.profile.suggestion(key),labels)
            press(win,"排查问题")
            root.update_idletasks()
            return win
        win=guide()
        press(win,"魔锁加载器")
        with patch("access_guide.os.startfile") as opened,patch("access_guide.Path.is_file",return_value=True):
            for button,ending in [("↓ 下载 Reloaded-II","Setup.exe"),("↓ 下载魔锁插件","Yokonex.Dodeca.html"),
                                  ("↓ 下载役次元战利品","YokonexLoot.html"),
                                  ("↓ RNSReloaded","rnsreloaded.1.1.23.nupkg"),("↓ SigScan","1.2.14.nupkg"),
                                  ("↓ Shared Hooks","1.16.3.nupkg")]:
                press(win,button)
                self.assertTrue(opened.call_args.args[0].endswith(ending))
        press(win,"原生备用")
        with patch("access_guide.os.startfile") as opened:
            press(win,"↓ 下载中继水晶")
            self.assertTrue(opened.call_args.args[0].endswith("YokonexRelay.zip"))
        with patch.object(tk.Toplevel,"clipboard_clear"),patch.object(tk.Toplevel,"clipboard_append") as copy:
            press(win,"复制启动参数")
            copy.assert_called_once_with(f'-output "{app.mobile.log}"')
        press(win,"完成")
        press(page,"＋ 添加游戏")
        win=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel))
        name,code=[c for c in walk(win) if type(c) is tk.Entry]
        name.insert(0,"测试游戏")
        code.insert(0,"demo.game")
        press(win,"保存并切换")
        self.assertEqual(pick.get(),"测试游戏")
        self.assertEqual(app.mobile.profile.code,"demo.game")
        press(guide(),"完成")
        press(page,"填入空缺建议 ID")
        self.assertEqual(app.mobile.mapping,{"hit":"hit","win":"win"})
        press(page,"设置冷却")
        win=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel))
        duration,groups=[c for c in walk(win) if type(c) is tk.Entry]
        duration.delete(0,"end")
        duration.insert(0,"2.5")
        groups.insert(0,"A，B")
        press(win,"保存冷却")
        self.assertEqual(app.mobile.cool.rules,{"hit":[2.5,["A","B"]]})
        press(page,"‹")
        press(page,"以撒 · 忏悔+")
        root.update_idletasks()
        self.assertEqual(len(app.mobile.labels),14)
        win=guide()
        press(win,"快速接入")
        with patch("access_guide.os.startfile") as opened:
            press(win,"↓ 下载以撒插件")
            self.assertTrue(opened.call_args.args[0].endswith("yokonex_isaac.zip"))
        press(win,"完成")
        press(guide(),"完成")
        self.assertEqual(app.mobile.mapping,{})

        press(page,"DDNet")
        press(page,"新建")
        win=next(c for c in root.winfo_children() if isinstance(c,tk.Toplevel))
        name=next(c for c in walk(win) if type(c) is tk.Entry)
        name.insert(0,"DDNet 备用")
        source=next(c for c in walk(win) if isinstance(c,ttk.Combobox))
        self.assertEqual(source.current(),2)
        source.event_generate("<<ComboboxSelected>>")
        press(win,"保存并切换")
        self.assertEqual(len(pick["values"]),2)
        press(page,"以撒 · 忏悔+")
        press(page,"DDNet")
        self.assertEqual(pick.get(),"DDNet 备用")
        self.assertEqual(len(app.mobile.labels),10)
        self.assertEqual(list(app.mobile.labels.values())[:3],["被锤击","进入传送门","变成黑蛋"])
        win=guide()
        press(win,"实时记录")
        self.assertFalse(app.mobile.realtime)
        press(win,"切到实时记录")
        press(win,"自动录像")
        self.assertTrue(app.mobile.realtime)
        press(win,"切到自动录像")
        self.assertFalse(app.mobile.realtime)
        press(win,"实时记录")
        press(win,"切到实时记录")
        press(win,"完成")
        self.assertTrue(app.mobile.realtime)
        self.assertFalse(app.mobile.preview or app.mobile.linked)


    def check_rabbit_launch(self,mobile,press):
        from rabbit_events import saved_game
        base=mobile.base_path.parent
        config=base/"rabbit-steel.path"
        def install(name):
            folder=base/name
            mod=folder/"Mods"/"YokonexRelay"
            mod.mkdir(parents=True)
            (mod/"SheetList.csv").touch()
            exe=folder/"RabbitSteel.exe"
            exe.touch()
            return exe
        first=install("兔铁 1")
        second=install("兔铁 2")
        with patch("tkinter.filedialog.askopenfilename") as choose,patch("subprocess.Popen") as launch:
            loader=base/"Reloaded-II"/"Reloaded-II.exe"
            loader.parent.mkdir()
            loader.touch()
            rt=base/"runtime9"
            (rt/"shared"/"Microsoft.WindowsDesktop.App").mkdir(parents=True)
            (rt/"dotnet.exe").touch()
            choose.return_value=str(loader)
            press("启动 MOD 加载器")
            press("启动 MOD 加载器")
            choose.assert_called_once()
            self.assertEqual(launch.call_count,2)
            self.assertEqual(launch.call_args.args[0],[str(loader)])
            self.assertEqual(launch.call_args.kwargs["env"]["DOTNET_ROOT_X64"],str(rt))
            self.assertFalse(config.exists())
            press("原生备用")
            launch.reset_mock()
            choose.reset_mock()
            choose.return_value=str(first)
            press("启动原生版")
            launch.assert_called_once_with([str(first),"-output",str(mobile.log)],cwd=first.parent)
            self.assertEqual(saved_game(config),first)
            press("启动原生版")
            self.assertEqual(launch.call_count,2)
            choose.assert_called_once()
            choose.return_value=""
            press("更改路径")
            self.assertEqual(saved_game(config),first)
            first.unlink()
            press("启动原生版")
            self.assertEqual(launch.call_count,2)
            choose.return_value=str(second)
            press("启动原生版")
            self.assertEqual(saved_game(config),second)
            launch.side_effect=[OSError("not executable"),None]
            first.touch()
            choose.return_value=str(first)
            press("启动原生版")
            self.assertEqual(saved_game(config),first)
            self.assertEqual(launch.call_count,5)
            (first.parent/"Mods"/"YokonexRelay"/"SheetList.csv").unlink()
            press("启动原生版")
            self.assertEqual(launch.call_count,5)
            choose.return_value=str(second)
            press("更改路径")
            self.assertEqual(saved_game(config),second)
            self.assertEqual(launch.call_count,5)

            launch.side_effect=None
            press("切回魔锁")
            press("启动 MOD 加载器")
            self.assertEqual(launch.call_args.args[0],[str(loader)])
            self.assertEqual(saved_game(config),second)
