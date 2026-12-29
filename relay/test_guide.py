import http.client
import ipaddress
import json
import re
import socket
import unittest
from unittest.mock import patch

from lan_guide import Guide, PAGE, local_network
from phone_events import EVENTS

class GuideTests(unittest.TestCase):
    def test_split_pages(self):
        from lan_guide import CONSOLE
        console = CONSOLE.read_text("utf8")
        guide = PAGE.read_text("utf8")
        for anchor in ("connect","events","settings"):
            self.assertIn('guide#'+anchor,console)
        self.assertNotIn("const data=",console)
        self.assertNotIn("fetch(",guide)
        self.assertEqual(guide.count("<section"),3)
        self.assertIn('href="./"',guide)
        self.assertGreaterEqual(guide.count("<details>"),20)

    def test_status_is_scoped(self):
        from mobile import ReceiptLog
        from unittest.mock import Mock
        g=self.start()
        m=Mock(online=True,preview=True,linked=True,mapping={"test":"private"},receipts=ReceiptLog())
        g.publish(m)
        for path,code in [(g.route+"guide",200),(g.route+"status",200),("/status",404),(g.route+"status?token=test",404)]:
            c=http.client.HTTPConnection(*g.server_address,timeout=2)
            c.request("GET",path)
            r=c.getresponse()
            self.assertEqual(r.status,code)
            body=r.read()
            if path==g.route+"status":
                self.assertTrue(json.loads(body)["linked"])
                self.assertNotIn(b"private",body)
            c.close()
        m.online=False
        m.proc=None
        g.publish(m)
        self.assertEqual(json.loads(g.snapshot),{"state":"offline"})

    def test_only_private_subnets(self):
        for value in ("192.168.137.1/24", "10.51.1.2/24", "172.16.0.1/16"):
            self.assertTrue(local_network(ipaddress.IPv4Interface(value)))
        for value in ("0.0.0.0/0", "26.2.3.4/8", "169.254.1.2/16", "192.168.1.2/8"):
            with self.assertRaises(ValueError):
                Guide(ipaddress.IPv4Interface(value))

    def test_guide_data(self):
        html = PAGE.read_text(encoding="utf-8")
        events = json.loads(re.search(r"const data=(.*);", html)[1])
        self.assertEqual([(name, key.split(".")[1]) for key, name in EVENTS.items()],
                         [(name, key) for name, key, tip in events])

    def start(self):
        with patch("lan_guide.local_network", return_value=True):
            guide = Guide(ipaddress.IPv4Interface("127.0.0.1/24"))
        self.addCleanup(guide.stop)
        return guide

    def test_static_only(self):
        g = self.start()
        self.assertFalse(g.verify_request(None, ("127.0.1.1", 50000)))
        for method, path, status, headers in [
            ("GET", g.route, 200, {}), ("HEAD", g.route, 200, {}),
            ("GET", "/", 404, {}), ("GET", "/../mobile.py", 404, {}),
            ("GET", g.route + "?token=dummy", 404, {}),
            ("GET", g.route, 404, {"Host":"example.org"}),
            ("POST", "/v1/play", 501, {}), ("GET", "/v1/status", 404, {})
        ]:
            c = http.client.HTTPConnection(*g.server_address, timeout=3)
            try:
                c.request(method, path, headers=headers)
                res = c.getresponse()
                self.assertEqual(res.status, status)
                self.assertEqual(res.read(), g.page if status == 200 and method == "GET" else b"")
                if status == 200:
                    self.assertEqual(res.getheader("Cache-Control"), "no-store")
            finally:
                c.close()
        g.stop()
        with self.assertRaises(OSError):
            socket.create_connection(g.server_address, timeout=0.3)
        self.assertNotEqual(g.route, self.start().route)
