"""Start and stop the digest-pinned Batfish container on an internal (no egress) Docker network."""
import subprocess, time, urllib.request

import os
IMAGE = os.environ.get("BF_IMAGE", "batfish/allinone@sha256:54cb0ed94fd9a3c1ca0985f73e5be479e955cee9b9f6a6799b66be3364fd8e5c")
NET = "bf-internal"


def sh(c):
    return subprocess.run(c, shell=True, text=True, capture_output=True).stdout.strip()


def fresh(name="bf", mem="12g"):
    sh(f"docker rm -f {name}")
    sh(f"docker network inspect {NET} >/dev/null 2>&1 || docker network create --internal {NET}")
    sh(f"docker run -d --name {name} --network {NET} --memory {mem} --memory-swap {mem} {IMAGE}")
    ip = sh(f"docker inspect -f '{{{{range .NetworkSettings.Networks}}}}{{{{.IPAddress}}}}{{{{end}}}}' {name}")
    t0 = time.monotonic()
    while time.monotonic() - t0 < 180:
        try:
            urllib.request.urlopen(f"http://{ip}:9996/", timeout=2); break
        except Exception as e:
            if "HTTP Error" in str(e):
                break
            time.sleep(2)
    return ip, round(time.monotonic() - t0, 1)


def peak_bytes(name="bf"):
    cid = sh(f"docker inspect -f '{{{{.Id}}}}' {name}")
    return int(open(f"/sys/fs/cgroup/memory/docker/{cid}/memory.max_usage_in_bytes").read())


def egress_probe(name="bf"):
    """The image has no curl; use bash's /dev/tcp to try a public address and a DNS name."""
    r = subprocess.run(f"docker exec {name} timeout 5 bash -c 'exec 3<>/dev/tcp/1.1.1.1/443' ", shell=True, capture_output=True, text=True)
    d = subprocess.run(f"docker exec {name} timeout 5 getent hosts pypi.org", shell=True, capture_output=True, text=True)
    return {"tcp_1.1.1.1:443": "connected" if r.returncode == 0 else "blocked", "dns_pypi.org": d.stdout.strip() or "no answer"}
