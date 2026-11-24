import json
import os
from .live import Live
from .missions import Missions, validate
from .providers import osv_lookup, assistant
from .workspace import load, save
import sqlite3
from .intelligence import correlate, plan
from .evidence import email_triage, behavior_triage
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .core import import_csv, normalize, simulate, assess

ROOT = Path(__file__).resolve().parent.parent
def load_scenarios():
    result = {}
    for path in sorted((ROOT / "scenarios").glob("*.json")):
        s = json.loads(path.read_text(encoding="utf-8"))
        s["assets"] = normalize(s["assets"])
        simulate(s["assets"], s["initial_failures"])
        if not s["objectives"] or not set(s["objectives"]) <= {a["id"] for a in s["assets"]} or s["id"] in result:
            raise ValueError("Invalid scenario: " + path.name)
        result[s["id"]] = s
    return result

SCENARIOS = load_scenarios()
LIVE = Live(SCENARIOS)
MISSION_CATALOG={s['id']:validate(s) for p in sorted((ROOT/'missions').glob('*.json')) for s in [json.loads(p.read_text(encoding='utf-8'))]}
MISSIONS=Missions(MISSION_CATALOG)

class Handler(BaseHTTPRequestHandler):
    def reply(self, value, status=200, kind="application/json"):
        data = json.dumps(value).encode() if kind == "application/json" else value
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == '/healthz':
            return self.reply({'status':'ok'})
        if self.headers.get("Host") != "127.0.0.1:8080":
            return self.reply({"error":"Invalid host"},403)
        if self.path == "/api/live/status":
            return self.reply(LIVE.status())
        if self.path == "/api/live/workloads":
            try:
                return self.reply(LIVE.workloads())
            except (ValueError, OSError, KeyError) as e:
                return self.reply({"error":str(e)},503)
        if self.path == "/api/workspace":
            return self.reply(load())
        if self.path == "/api/missions":
            return self.reply([{k:s[k] for k in ("id","title","role")} for s in MISSION_CATALOG.values()])
        if self.path == "/api/scenarios":
            return self.reply(list(SCENARIOS.values()))
        static = {"/": ("index.html","text/html; charset=utf-8"), "/app.js": ("app.js","text/javascript"), "/style.css": ("style.css","text/css")}
        if self.path in static:
            file, kind = static[self.path]
            return self.reply((ROOT / "web" / file).read_bytes(), kind=kind)
        self.reply({"error":"Not found"},404)

    def do_POST(self):
        try:
            if self.headers.get("Host") != "127.0.0.1:8080":
                return self.reply({"error":"Invalid host"},403)
            if self.headers.get("Content-Type") != "application/json":
                raise ValueError("JSON required")
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1000000:
                raise ValueError("Invalid request size")
            p = json.loads(self.rfile.read(size))
            if self.headers.get("Origin") not in (None,"http://127.0.0.1:8080"):
                raise ValueError("Invalid origin")
            if self.path == "/api/live/start":
                if p.get("confirm") is not True:
                    raise ValueError("Explicit cluster creation confirmation required")
                return self.reply(LIVE.submit("start",p["scenario"]),202)
            if self.path == "/api/live/stop":
                if p.get("confirm") is not True:
                    raise ValueError("Explicit cluster deletion confirmation required")
                return self.reply(LIVE.submit("stop"),202)
            if self.path == "/api/mission/start":
                return self.reply(MISSIONS.start(p["scenario"]))
            if self.path == "/api/mission/decide":
                return self.reply(MISSIONS.decide(p["session"],p["step"],p["choice"]))
            if self.path == "/api/workspace":
                return self.reply(save(p["assets"]))
            if self.path == "/api/osv":
                if p.get("consent") is not True:
                    raise ValueError("Explicit consent required to send package names and versions to OSV")
                result=osv_lookup(p["assets"])
                return self.reply(result | {"plan":plan(p["assets"],result["findings"])})
            if self.path == "/api/assistant":
                return self.reply(assistant(p["question"],p.get("context",{})))
            if self.path == "/api/intelligence":
                findings=correlate(p["assets"],p["advisories"])
                return self.reply({"findings":findings,"plan":plan(p["assets"],findings)})
            if self.path == "/api/email":
                return self.reply(email_triage(p["email"]))
            if self.path == "/api/behavior":
                return self.reply(behavior_triage(p["events"]))
            if self.path == "/api/import":
                return self.reply(import_csv(p["csv"]))
            if self.path == "/api/simulate":
                return self.reply(simulate(p["assets"],p["failures"]))
            if self.path == "/api/assess":
                return self.reply(assess(SCENARIOS[p["scenario"]],p["failures"]))
            self.reply({"error":"Not found"},404)
        except sqlite3.Error:
            self.reply({"error":"Local workspace storage unavailable"},500)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            self.reply({"error": str(e)},400)

if __name__ == "__main__":
    print("CyberForge: http://127.0.0.1:8080")
    ThreadingHTTPServer((os.environ.get("CYBERFORGE_BIND","127.0.0.1"),8080),Handler).serve_forever()
