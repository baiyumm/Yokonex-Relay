"""Run the actual Tk entry points hidden, with isolated relay and fake GameHub."""
import runpy, sys, tkinter as tk, unittest
from pathlib import Path
from unittest.mock import patch,Mock
import receiver, connection

class StartupTests(unittest.TestCase):
    def test_manual_start(self):
        for args,page in [(['--home'],0),(['--connect'],2),(['--connect','--radio'],3),(['--phone'],4),([],0)]:
            with self.subTest(args=args):
                root=tk.Tk()
                root.withdraw()
                wake=Mock(return_value=False)
                with patch.object(sys,'argv',['simulator.pyw',*args]),patch.object(tk,'Tk',return_value=root),patch.object(root,'mainloop'),patch('connection.instance',return_value=wake),patch('connection.open_relay',side_effect=receiver.listen),patch('connection.start_gamehub',return_value='') as start,patch('connection.sync',return_value=connection.Link('OK','ready',4,5)) as sync,patch('bluetooth_link.direct_idle',return_value=True):
                    app=runpy.run_path(str(Path(__file__).with_name('simulator.pyw')),run_name='__main__')['app']
                    try:
                        self.assertEqual(app.current,page)
                        self.assertEqual(len(app.tabs),5)
                        self.assertFalse(hasattr(app,"guide"))
                        self.assertFalse(app.mobile.linked)
                        self.assertFalse(app.link_active or app.auto.get() or app.start_requested or app.checking)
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
                        app.close()

