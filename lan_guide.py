"""Static LAN guide with an optional HTTPS-only App login handoff."""
from urllib.parse import parse_qs
from http.cookies import SimpleCookie, CookieError
from mobile import credentials
import ipaddress
import json
from pathlib import Path
import secrets
import socket
import ssl
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import subprocess
import threading
import time

PAGE = Path(__file__).with_name("guide.html")
CONSOLE = PAGE.with_name("console.html")
TLS_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Yokonex-Simulator" / "guide-tls"

def hotspot_tls(name, interface):
    config = TLS_DIR / "hotspot.json"
    if name != "移动热点" or not config.exists():
        return None
    settings = json.loads(config.read_text(encoding="utf-8-sig"))
    if str(interface) != settings["interface"]:
        raise ValueError("热点地址变化，请核对 DNS")
    host = settings["hostname"].lower()
    if not host or any(not (s.isascii() and s.replace("-", "").isalnum()) for s in host.split(".")):
        raise ValueError("域名配置错误")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(TLS_DIR / "fullchain.pem", TLS_DIR / "site.pem")
    return host, context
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

def launch_auth(query):
    if len(query)>8192:
        raise ValueError()
    fields=parse_qs(query,keep_blank_values=True,max_num_fields=32,errors="strict")
    if any(len(fields.get(k,[]))>1 for k in ("uid","token","connect_code")):
        raise ValueError()
    if "connect_code" in fields:
        code=fields["connect_code"][0]
    elif "uid" in fields and "token" in fields:
        uid, token=fields["uid"][0],fields["token"][0]
        if not uid or not token or any(c.isspace() for c in uid+token):
            raise ValueError()
        code=uid+" "+token
    else:
        raise ValueError()
    if not code.isprintable():
        raise ValueError()
    return credentials(code)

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
        path, query, _ = self.path.partition("?")
        if (len(hosts) != 1 or hosts[0].lower() not in server.hosts or path not in server.routes
                or (query and (not server.context or path!="/")) or server.closed.is_set()):
            return self.send_error(404)
        if query:
            target = "/"
            viewer = None
            if self.command == "GET" and server.handoff:
                target = "/#im-invalid"
                if (self.headers.get("Sec-Fetch-Site") != "cross-site"
                        and self.headers.get("Sec-Fetch-Dest", "document") == "document"
                        and not self.headers.get("Purpose") and not self.headers.get("Sec-Purpose")):
                    try:
                        auth = launch_auth(self.path.partition("?")[2])
                        sid = secrets.token_urlsafe(32)
                        fields=parse_qs(self.path.partition("?")[2],keep_blank_values=True,max_num_fields=32)
                        if server.handoff.offer(auth,sid,fields.keys()):
                            viewer = sid
                            target = "/#im-start"
                        else:
                            target = "/#im-busy"
                    except ValueError:
                        pass
            self.send_response_only(303)
            if viewer:
                self.send_header("Set-Cookie", f"__Host-relay={viewer}; Path=/; Secure; HttpOnly; SameSite=Strict")
            self.send_header("Location", target)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        payload = server.routes[path]
        mime = "text/html"
        if path == "/status":
            try:
                cookie = SimpleCookie(self.headers.get("Cookie","")).get("__Host-relay")
            except CookieError:
                cookie = None
            payload = json.dumps(server.handoff.status(cookie.value if cookie else None)).encode()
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
            if path!="/status" and self.client_address[0] != server.server_address[0]:
                server.last_visit = time.strftime("%H:%M:%S")

    do_HEAD = do_GET

class Guide(ThreadingHTTPServer):
    allow_reuse_address = False
    def __init__(self, interface, tls=None, handoff=None):
        if not local_network(interface):
            raise ValueError("请选择局域网地址")
        self.page = PAGE.read_bytes()
        self.network = interface.network
        self.context = tls[1] if tls else None
        self.handoff = handoff if self.context else None
        self.route = "/" if tls else "/" + secrets.token_urlsafe(12)
        self.routes = {self.route:self.page}
        if tls:
            self.routes = {"/":CONSOLE.read_bytes(),"/guide":self.page}
            if self.handoff:self.routes["/status"]=b""
        self.closed = threading.Event()
        self.slots = threading.BoundedSemaphore(8)
        self.last_visit = ""
        super().__init__((str(interface.ip), 443 if tls else 0), Reader)
        self.authority = tls[0] if tls else f"{self.server_address[0]}:{self.server_port}"
        self.hosts = {self.authority, self.authority + ":443"} if tls else {self.authority}
        self.url = ("https://" if tls else "http://") + self.authority + self.route
        self.worker = threading.Thread(target=self.serve_forever, args=(0.1,), daemon=True)
        self.worker.start()
        if tls:
            try:
                with socket.create_connection(self.server_address, timeout=3) as conn:
                    with ssl.create_default_context().wrap_socket(conn, server_hostname=self.authority) as secure:
                        seconds = ssl.cert_time_to_seconds(secure.getpeercert()["notAfter"])
                        self.expiry = datetime.date.fromtimestamp(seconds)
            except Exception:
                self.stop()
                raise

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
            if self.context:
                try:
                    request = self.context.wrap_socket(request, server_side=True)
                except OSError:
                    request.close()
                    return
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
