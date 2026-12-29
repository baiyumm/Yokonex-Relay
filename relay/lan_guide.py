"""Read-only local dashboard. No login or control endpoint."""
import ipaddress
import json
from pathlib import Path
import secrets
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import subprocess
import threading
import time

PAGE = Path(__file__).with_name("guide.html")
CONSOLE = PAGE.with_name("console.html")
PRIVATE = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
# Keep Wi-Fi Direct (Windows hotspot), but skip VPNs and other virtual adapters.
QUERY = """
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$addresses=Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred
foreach ($adapter in Get-NetAdapter -IncludeHidden) {
    $direct=$adapter.InterfaceDescription -like '*Wi-Fi Direct*'
    if ($adapter.Status -ne 'Up' -or !($adapter.HardwareInterface -or $direct)) {continue}
    foreach ($a in $addresses) {
        if ($a.InterfaceIndex -eq $adapter.ifIndex -and !$a.SkipAsSource) {
            @($direct,$a.InterfaceAlias,$a.IPAddress,$a.PrefixLength) | ConvertTo-Json -Compress
        }
    }
}
"""

def local_network(interface):
    return any(interface.network.subnet_of(net) for net in PRIVATE)

def adapters():
    exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", QUERY],
                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
                            timeout=12, check=True)
    choices = []
    for line in result.stdout.decode("utf-8-sig").splitlines():
        if not line.strip():
            continue
        direct, name, address, prefix = json.loads(line)
        interface = ipaddress.IPv4Interface(f"{address}/{prefix}")
        if local_network(interface):
            choices.append((not direct, "移动热点" if direct else name, interface))
    return [(name, interface) for _, name, interface in sorted(choices)]

class Reader(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, *args):
        self.close_connection = True
        self.send_response_only(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        server = self.server
        hosts = self.headers.get_all("Host", [])
        path = self.path
        if (len(hosts)!=1 or hosts[0].lower() != server.authority
                or path not in server.routes or server.closed.is_set()):
            return self.send_error(404)
        payload = server.routes[path]
        mime = "text/html"
        if path == server.route+"status":
            payload = server.snapshot
            mime = "application/json"
        self.send_response_only(200)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(payload)
            if path!=server.route+"status" and self.client_address[0] != server.server_address[0]:
                server.last_visit = time.strftime("%H:%M:%S")

    do_HEAD = do_GET

class Guide(ThreadingHTTPServer):
    allow_reuse_address = False
    def __init__(self, interface):
        if not local_network(interface):
            raise ValueError("请选择局域网地址")
        self.page = CONSOLE.read_bytes()
        self.network = interface.network
        self.route = "/" + secrets.token_urlsafe(24) + "/"
        self.snapshot = b'{"state":"offline"}'
        self.routes = {self.route:self.page, self.route+"guide":PAGE.read_bytes(), self.route+"status":b""}
        self.closed = threading.Event()
        self.slots = threading.BoundedSemaphore(8)
        self.last_visit = ""
        super().__init__((str(interface.ip), 0), Reader)
        self.authority = f"{self.server_address[0]}:{self.server_port}"
        self.url = "http://" + self.authority + self.route
        self.worker = threading.Thread(target=self.serve_forever, args=(0.1,), daemon=True)
        self.worker.start()

    def publish(self,m):
        data = {"state":"connecting" if m.proc else "offline"}
        if m.online:
            data = dict(state="online", bound=len(m.mapping), preview=m.preview,
                        linked=m.linked, **m.receipts.web())
        self.snapshot = json.dumps(data).encode()

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # Avoid HTTPServer's reverse DNS lookup on the UI thread.
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_name, self.server_port = self.server_address

    def verify_request(self, request, client_address):
        return ipaddress.ip_address(client_address[0]) in self.network

    def process_request(self, request, client_address):
        if not self.slots.acquire(False):
            return self.shutdown_request(request)
        try:
            request.settimeout(4)
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        # A scanner may disconnect before reading the response.
        pass

    def stop(self):
        if not self.closed.is_set():
            self.closed.set()
            self.shutdown()
            self.server_close()
            self.worker.join()
