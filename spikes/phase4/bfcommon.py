"""Shared helpers for the Phase 4 Batfish spikes. Packaging only: no configuration line is changed."""
import json, os, shutil, tempfile, time
from pathlib import Path

REF = Path(__file__).resolve().parents[2] / "tests" / "reference" / "phase4"
BF_HOST = os.environ.get("BF_HOST", "172.18.0.2")


def session(network):
    from pybatfish.client.session import Session
    bf = Session(host=BF_HOST)
    bf.set_network(network)
    return bf


def frr_concatenated(hostname, frr_conf):
    """Cumulus/FRR concatenated format: hostname, interfaces section, ports.conf section, frr.conf.
    Interfaces are declared without addresses; addresses stay in frr.conf exactly as written."""
    ifaces = sorted({l.split()[1] for l in frr_conf.splitlines() if l.startswith("interface ")})
    parts = [hostname, "# This file describes the network interfaces"]
    for i in ifaces:
        parts += [f"auto {i}", f"iface {i}" + (" inet loopback" if i == "lo" else ""), ""]
    # Batfish starts the FRR section at the "frr version" line that `show running-config` emits.
    # Prepending it adds the header a real running-config carries; the configuration lines are unchanged.
    parts += ["# ports.conf --", "", "frr version 8.4.4", frr_conf]
    return "\n".join(parts)


def build_frr_snapshot(node_dirs, extra=None):
    """node_dirs: {hostname: path to frr.conf}. Returns a temp snapshot directory."""
    d = Path(tempfile.mkdtemp(prefix="snap-"))
    (d / "configs").mkdir()
    for host, p in node_dirs.items():
        (d / "configs" / f"{host}.cfg").write_text(frr_concatenated(host, Path(p).read_text()))
    for name, src in (extra or {}).items():
        shutil.copy(src, d / "configs" / name)
    return d


def build_cfg_snapshot(files):
    d = Path(tempfile.mkdtemp(prefix="snap-"))
    (d / "configs").mkdir()
    for f in files:
        shutil.copy(f, d / "configs" / Path(f).name)
    return d


def frame_records(df):
    return json.loads(df.to_json(orient="records", default_handler=str))


class Timer:
    def __enter__(self):
        self.t = time.monotonic(); return self
    def __exit__(self, *a):
        self.s = round(time.monotonic() - self.t, 3)
