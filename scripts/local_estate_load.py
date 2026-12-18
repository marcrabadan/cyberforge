"""Disposable PostgreSQL and HTTP latency smoke. Run from the repository root on Linux."""
import asyncio
import hashlib
import json
import math
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from contextlib import AsyncExitStack, contextmanager

import httpx
from psycopg.conninfo import make_conninfo


@contextmanager
def sandbox(keys, workers):
    # No caller-supplied DSN, lab controller, token or upstream configuration.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ}
    with tempfile.TemporaryDirectory(dir="/tmp") as root, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(256)
        db = root + "/db"
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        password = secrets.token_urlsafe(32)
        with open(root + "/pw", "x") as handle:
            handle.write(password + "\n")
        subprocess.run(["initdb", "--locale=C", "-E", "UTF8", "-D", db, "-A", "scram-sha-256",
                        "--pwfile=" + root + "/pw"],
                       env=env, stdout=subprocess.DEVNULL, check=True)
        pg = ["pg_ctl", "-D", db, "-w", "-s"]
        subprocess.run(pg + ["-l", root + "/postgres.log", "-o",
                             f"-p {port} -k '' -c listen_addresses=127.0.0.1", "start"], env=env, check=True)
        try:
            principals = [{"tenant": "synthetic", "user": f"user-{i}", "role": "editor",
                           "sha256": hashlib.sha256(key.encode()).hexdigest()} for i, key in enumerate(keys)]
            api_env = dict(env, CYBERFORGE_PRINCIPALS_JSON=json.dumps(principals),
                           CYBERFORGE_ENV="development", CYBERFORGE_LAB_MODE="local",
                           CYBERFORGE_DATABASE_URL=make_conninfo(host="127.0.0.1", port=port,
                                                               password=password, dbname="postgres"))
            api = subprocess.Popen([sys.executable, "-m", "uvicorn", "cyberforge.api:app",
                                    "--fd", str(sock.fileno()), "--workers", str(workers),
                                    "--no-access-log", "--log-level", "warning"],
                                   pass_fds=(sock.fileno(),), env=api_env)
            try:
                yield f"http://127.0.0.1:{sock.getsockname()[1]}"
            finally:
                api.terminate()
                api.wait()
        finally:
            subprocess.run(pg + ["stop"], env=env, check=True)


async def measure(url, keys):
    async with AsyncExitStack() as stack:
        clients = [await stack.enter_async_context(httpx.AsyncClient(
            base_url=url, trust_env=False, timeout=20, headers={"Authorization": "Bearer " + key}
        )) for key in keys]
        for _ in range(30):
            try:
                if (await clients[0].get("/ready", timeout=1)).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            await asyncio.sleep(.2)
        else:
            raise RuntimeError("API did not start")

        async def post(path, body):
            response = await clients[0].post(path, json=body)
            response.raise_for_status()
            return response.json()

        labs = []
        projects = []
        elapsed = defaultdict(list)

        async def read(i, measured):
            base, sid, lab = labs[i % 20]
            operations = [
                ("project", base, lambda r: r["id"] == base.split("/")[-1]),
                ("inventory", base + "/design", lambda r: len(r["assets"]) == 28),
                ("impact", base + "/simulations/" + sid,
                 lambda r: r["id"] == sid and r["model_status"] == "current"),
                ("status", lab, lambda r: r["state"] == "active" and r["id"] == lab.split("/")[-1]),
            ]
            for step in range(4):
                name, path, valid = operations[(step + i) % 4]
                start = time.monotonic()
                response = await clients[i].get(path)
                ms = (time.monotonic() - start) * 1000
                response.raise_for_status()
                if not valid(response.json()):
                    raise RuntimeError(f"Incorrect {name} response")
                if measured:
                    elapsed[name].append(ms)

        try:
            for i in range(7):
                base = "/api/projects/" + (await post("/api/projects", {"name": f"Estate {i}"}))["id"]
                snap = await post(base + "/examples/order-platform", {})
                sim = await post(base + "/simulations", {"snapshot_id": snap["id"], "failed": ["k8s-node-1"]})
                projects.append((base, sim["id"]))
            for i in range(20):
                base, sid = projects[i % 7]
                run = await post(base + "/recovery", {"template": "connected-range"})
                if run["mode"] != "local" or run["state"] != "active":
                    raise RuntimeError("Expected an active logical lab")
                labs.append((base, sid, base + "/recovery/" + run["id"]))
            for cycle in range(4):
                async with asyncio.TaskGroup() as group:
                    for i in range(len(keys)):
                        group.create_task(read(i, cycle > 0))
        finally:
            for _, _, path in labs:
                if (await post(path + "/stop", {}))["state"] != "stopped":
                    raise RuntimeError("Logical lab cleanup failed")
        return {name: sorted(values)[math.ceil(.95 * len(values)) - 1] for name, values in elapsed.items()}


if __name__ == "__main__":
    tokens = [secrets.token_urlsafe(32) for _ in range(100)]
    with sandbox(tokens, 4) as local_url:
        results = asyncio.run(measure(local_url, tokens))
    print(json.dumps({"profile": "local development", "workers": 4, "subjects": len(tokens),
                      "logical_labs_stopped": 20, "measured_reads": 1200,
                      "p95_ms": {k: round(v, 2) for k, v in results.items()}}))
    raise SystemExit(0 if max(results.values()) < 500 else 1)
