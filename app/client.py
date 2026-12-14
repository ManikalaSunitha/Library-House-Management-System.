"""Browser-facing server. Session tickets travel in HttpOnly cookies."""
import argparse
import json
import os
import webbrowser
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from protocol import request

STATIC=Path(__file__).with_name("static")
class Website(BaseHTTPRequestHandler):
    timeout=10
    def log_message(self,*args): pass
    def reply(self,status,body,kind="application/json",cookie=None):
        self.send_response(status);self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if cookie is not None:
            value=f"library_session={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age={28800 if cookie else 0}"
            if self.server.origin.startswith("https://"):value+="; Secure"
            self.send_header("Set-Cookie",value)
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        assets={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),
                "/style.css":("style.css","text/css; charset=utf-8")}
        if self.headers.get("Host")!=self.server.host or self.path not in assets:return self.send_error(404)
        name,kind=assets[self.path];self.reply(200,(STATIC/name).read_bytes(),kind)
    def do_POST(self):
        if (self.path!="/api" or self.headers.get("Host")!=self.server.host or
            self.headers.get("Origin")!=self.server.origin or self.headers.get_content_type()!="application/json"):
            return self.send_error(403)
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=8192:raise ValueError()
            body=json.loads(self.rfile.read(size))
            if not isinstance(body,dict):raise ValueError()
            jar=SimpleCookie();jar.load(self.headers.get("Cookie",""))
            item=jar.get("library_session")
            reply=request({"action":body.get("action"),"form":body.get("form",{}),"ticket":item.value if item else ""},self.server.service_port)
            result=reply.get("result",{})
            cookie=result.pop("ticket",None)
            if reply.get("expired") or (body.get("action")=="logout" and reply["ok"]):cookie=""
            self.reply(200,json.dumps(reply).encode(),cookie=cookie)
        except (ValueError,TypeError):self.reply(400,b'{"ok":false,"error":"Invalid request."}')
        except OSError:self.reply(503,b'{"ok":false,"error":"Start server.py and check the service port."}')

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--port",type=int,default=8000)
    parser.add_argument("--server-port",type=int,default=5000);args=parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Website) as web:
        web.origin=os.getenv("LIB_PUBLIC_ORIGIN",f"http://127.0.0.1:{args.port}").rstrip("/")
        web.host=urlsplit(web.origin).netloc;web.service_port=args.server_port
        print("Open "+web.origin,flush=True);webbrowser.open(web.origin)
        try:web.serve_forever()
        except KeyboardInterrupt:pass

