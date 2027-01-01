"""The pages that VYRE for Android is tested with, over http and https.

    python serve.py <folder for the certificate> [http port] [https port]

Files come from pages/. The rest are answers that no file can give:

/204  /hang  /slow?s=2  /file?name=&type=&size=&how=inline  /go?to=&code=  /auth  /cookie?who=  /head  /status?code=
/trickle?s=&of=    a large file that comes slowly, and breaks off after `of` hundredths
/round             sends whoever asks over https to the same place without it
/face              a small picture
/echo/<anything>   a page that says its own host and path, whoever asks
/count             how many times each path has been asked for
The certificate is made by openssl for the occasion, and nobody trusts it.
"""
import http.server, json, ssl, struct, subprocess, sys, threading, time, zlib
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

PAGES = Path(__file__).resolve().parent / "pages"
# Kept here and not as files: no script goes into the repository on its own, so that nothing of an extension does.
SCRIPTS = {"ran.js": "window.ran = (window.ran || 0) + 1", "worker.js": """// Fetches what Shield stops, in the name of the page.
addEventListener('install', e => skipWaiting())
addEventListener('activate', e => e.waitUntil(clients.claim()))
addEventListener('fetch', e => {
  if (e.request.url.endsWith('through-worker')) e.respondWith(fetch('http://ads.localhost:8402/head').then(r => r.text()).then(t => new Response(t.length ? 'came' : 'empty'), x => new Response('stopped')))
})"""}
KINDS = {".html": "text/html; charset=utf-8", ".css": "text/css", ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json"}
asked, seen, stop = Counter(), {}, threading.Event()
# While it is set every connection is closed at once.
shut = threading.Event()


def picture(side=32):
    """A red square as PNG."""
    def part(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress((b"\0" + b"\xc0\x20\x20" * side) * side)) + part(b"IEND", b"")


class Page(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def give(self, body=b"", code=200, kind="text/html; charset=utf-8", **more):
        body = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in more.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.do_GET()

    def do_GET(self):
        at = urlsplit(self.path)
        ask = {k: v[0] for k, v in parse_qs(at.query).items()}
        host = self.headers.get("Host", "")
        if shut.is_set():
            self.close_connection = True
            return
        asked[host + at.path] += 1
        seen[at.path] = dict(self.headers.items())
        name = at.path.strip("/") or "index.html"
        if name == "204":
            self.send_response(204)
            self.end_headers()
        elif name == "hang":
            stop.wait(60)
        elif name == "slow":
            time.sleep(float(ask.get("s", 2)))
            self.give(f"<meta name=viewport content=width=device-width><title>slow</title><body><h1 style=margin-top:200px>slow {at.query}")
        elif name == "round":
            self.give(code=302, Location=f"http://{host}/round")
        elif name == "face":
            self.give(picture(), kind="image/png")
        elif name == "file":
            size = int(ask.get("size", 30))
            called = ask.get("name", "prov.txt")
            called = f'filename="{called}"' if called.isascii() else "filename*=UTF-8''" + quote(called, safe="")
            how = {} if ask.get("how") == "none" else {"Content_Disposition": f'{ask.get("how", "attachment")}; {called}'}
            self.give(b"x" * size, kind=ask.get("type", "text/plain"), **how)
        elif name == "trickle":
            # A large file that takes its time.
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(100 * 65536))
            self.send_header("Content-Disposition", 'attachment; filename="stor.bin"')
            self.end_headers()
            try:
                for _ in range(int(ask.get("of", 100))):
                    self.wfile.write(b"y" * 65536)
                    time.sleep(float(ask.get("s", .1)))
            except OSError:
                pass
            self.close_connection = "of" in ask
        elif name == "go":
            self.give(code=int(ask.get("code", 302)), Location=ask["to"])
        elif name == "auth":
            if self.headers.get("Authorization"):
                self.give(f"<title>inside</title><body>{self.headers['Authorization']}")
            else:
                self.give("<title>no</title>no", 401, WWW_Authenticate='Basic realm="Your bank says: write the code here"')
        elif name == "cookie":
            self.give(f"<title>cookie</title><body>{self.headers.get('Cookie', 'none')}", Set_Cookie=f"{'who=' + ask['who'] if 'who' in ask else 'prov=1'}; Max-Age=86400; Path=/")
        elif name == "head":
            self.give(json.dumps(dict(self.headers.items())), kind="application/json", Access_Control_Allow_Origin="*")
        elif name == "seen":
            self.give(json.dumps(seen.get(ask.get("path", "/"), {})), kind="application/json")
        elif name == "count":
            self.give(json.dumps(asked), kind="application/json")
        elif name == "status":
            self.give(f"<title>{ask['code']}</title><body>{ask['code']}", int(ask["code"]))
        elif name in SCRIPTS:
            self.give(SCRIPTS[name], kind="text/javascript")
        elif name.startswith("echo/"):
            self.give(f"<title>{host}{at.path}</title><body><h1>{host}{at.path}</h1>")
        else:
            file = (PAGES / name).resolve()
            if PAGES in file.parents and file.is_file():
                self.give(file.read_bytes(), kind=KINDS.get(file.suffix, "application/octet-stream"))
            else:
                self.give("<title>404</title><body>404", 404)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def verify_request(self, *a):
        return not shut.is_set()

    def handle_error(self, *a):
        pass


def serve(folder, plain=8402, safe=8412):
    """Starts both and goes on beside the one who asked."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    key, cert = folder / "prov.key", folder / "prov.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=vyre-prov", "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    key.unlink()
    cert.unlink()
    a, b = Server(("127.0.0.1", plain), Page), Server(("127.0.0.1", safe), Page)
    b.socket = context.wrap_socket(b.socket, server_side=True, do_handshake_on_connect=False)
    for s in (a, b):
        threading.Thread(target=s.serve_forever, daemon=True).start()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    serve(sys.argv[1], *map(int, sys.argv[2:4]))
    print("serving", flush=True)
    threading.Event().wait()
