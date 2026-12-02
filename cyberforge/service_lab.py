"""Fixed isolated training protocols. No external targets, credentials or user commands."""
import argparse
import json
import socket
import socketserver
import sqlite3
import struct
import threading
import ipaddress
from urllib.request import build_opener, ProxyHandler
from .mentor import NoRedirect
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROFILES=("http","dns","database","broker","identity")
def profile(asset):
    name=(asset.get("hostname","")+" "+asset.get("asset_id","")).lower()
    if any(x in name for x in ("dns","resolver")): return "dns"
    if any(x in name for x in ("database","postgres","ledger","db")): return "database"
    if any(x in name for x in ("broker","queue","message","rabbit","kafka","event")): return "broker"
    if any(x in name for x in ("identity","auth","sso","ldap")): return "identity"
    return "http"

def dns_answer(data):
    # Only a single fixed fictional training name; never forwards or recurses.
    if len(data)<12 or len(data)>512: return b""
    ident,flags,qd,an,ns,ar=struct.unpack("!6H",data[:12])
    question=b"\x08training\x07invalid\x00\x00\x01\x00\x01"
    if flags&0x8000 or qd!=1 or an or ns or ar or data[12:]!=question: return b""
    return struct.pack("!6H",ident,0x8400,1,1,0,0)+question+b"\xc0\x0c"+struct.pack("!HHIH",1,1,30,4)+socket.inet_aton("192.0.2.10")

class DNSHandler(socketserver.BaseRequestHandler):
    def handle(self):
        data,sock=self.request
        answer=dns_answer(data)
        if answer: sock.sendto(answer,self.client_address)

def check(kind,dns_port=1053):
    if kind=="database":
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, label TEXT)")
            db.execute("INSERT INTO sample VALUES (1,'fictional')")
            return db.execute("SELECT label FROM sample WHERE id=1").fetchone()[0]=="fictional"
    if kind=="broker":
        q=deque(maxlen=8);q.append("synthetic-event");return q.popleft()=="synthetic-event"
    if kind=="identity":
        # Fixed in-memory identity directory lookup, not an authentication provider.
        return {"training-reader":"viewer"}.get("training-reader")=="viewer"
    if kind=="dns":
        query=struct.pack("!6H",1,0,1,0,0,0)+b"\x08training\x07invalid\x00\x00\x01\x00\x01"
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.settimeout(1);sock.sendto(query,("127.0.0.1",dns_port));return sock.recv(512)==dns_answer(query)
    return kind=="http"

def handler(kind,dns_port,peer=None):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in ("/health","/sample","/live"): self.send_error(404);return
            try:
                ok=True if self.path=="/live" else check(kind,dns_port)
                if peer and self.path!="/live":
                    with build_opener(ProxyHandler({}),NoRedirect()).open("http://"+str(ipaddress.IPv4Address(peer))+":8080/health",timeout=1) as response:
                        ok=ok and json.loads(response.read(4096)).get("ok") is True
            except (OSError,sqlite3.Error,ValueError): ok=False
            payload=json.dumps({"profile":kind,"ok":ok,"data":"fictional training fixture","protocol":"DNS UDP loopback" if kind=="dns" else "HTTP + local "+kind+" fixture"}).encode()
            self.send_response(200 if ok else 503);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(payload)));self.end_headers();self.wfile.write(payload)
        def log_message(self,fmt,*args):
            print(json.dumps({"event":"training_service_request","profile":kind,"status":str(args[1]) if len(args)>1 else "unknown"}),flush=True)
    return Handler

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",choices=PROFILES,required=True)
    parser.add_argument("--port",type=int,default=8080)
    parser.add_argument("--peer",type=ipaddress.IPv4Address)
    args=parser.parse_args()
    dns=None
    if args.profile=="dns":
        dns=socketserver.UDPServer(("127.0.0.1",1053),DNSHandler)
        threading.Thread(target=dns.serve_forever,daemon=True).start()
    try:
        with ThreadingHTTPServer(("0.0.0.0",args.port),handler(args.profile,1053,args.peer)) as server: server.serve_forever()
    finally:
        if dns: dns.shutdown();dns.server_close()

if __name__=="__main__": main()
