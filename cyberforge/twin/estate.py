"""Build kernel inputs for the Project Phase 4 reference estate from the twin model and its
configurations. Values are taken from: inventory (devices, interfaces, links, services),
configuration (switchport and sub-interface VLANs) and operator declaration (clients, gateway
mapping). The provenance of each is recorded in `provenance`."""
from pathlib import Path

from . import model
from .canon import digest
from .engines import l2

REF = Path(__file__).resolve().parents[2] / "tests" / "reference" / "phase4" / "estate"


def load_inventory(path=None):
    import json
    return json.loads(Path(path or REF / "inventory.json").read_text())["pages"]


def configs(overrides=None):
    cfg = {"s1": (REF / "configs/s1.cfg").read_text(), "fw1": (REF / "configs/fw1.cfg").read_text(),
           "r1": (REF / "configs/r1.frr.conf").read_text()}
    cfg.update(overrides or {})
    return cfg


def kernel_estate(state, cfg, *, clients=("c1",), extra_ports=None, extra_links=None):
    v = model.view(state)
    ports = {}
    ports.update(l2.extract_eos("s1", cfg["s1"]))
    ports.update(l2.extract_panos_subifs("fw1", cfg["fw1"]))
    hosts = [n for n, a in v["devices"].items() if a.get("role") in ("workstation", "linux-server")]
    for h in hosts:
        ports[f"{h}:eth0"] = {"mode": "host"}
    ports.update(extra_ports or {})
    links = [list(l) for l in v["links"]] + [list(l) for l in (extra_links or [])]
    host_port, host_vlan = {}, {}
    for a, b in links:
        for x, y in ((a, b), (b, a)):
            if x.split(":")[0] in hosts and y.startswith("s1:"):
                host_port[x.split(":")[0]] = x
                if ports.get(y, {}).get("mode") == "access":
                    host_vlan[x.split(":")[0]] = ports[y]["vlan"]
    gateway = {}
    for p, d in ports.items():
        if d.get("mode") == "subifs":
            for vlan in d["vlans"]:
                gateway[str(vlan)] = p
    services = {}
    for name, s in v["services"].items():
        key = {"branch-app": "app", "branch-dns": "dns", "branch-dhcp": "dhcp"}.get(name, name)
        services[key] = {"providers": s["providers"], "quorum": s["quorum"], "proto": s["proto"], "port": s["port"]}
    services.pop("dhcp", None)   # an established lease does not depend on DHCP during the interval (estate predicate)
    return {"ports": ports, "links": links, "host_port": host_port, "host_vlan": host_vlan, "gateway": gateway,
            "services": services, "clients": list(clients), "served_requires": ["app", "dns"],
            "provenance": {"ports": "configuration (s1 EOS, fw1 PAN-OS units)", "links": "inventory", "services": "inventory",
                           "clients": "operator", "gateway": "configuration (fw1 sub-interface tags)"}}


def scenario(state, cfg, events, horizon=5, **kw):
    est = kernel_estate(state, cfg, **kw)
    return {"estate": est, "events": events, "horizon": horizon, "manifest": state.manifest_digest(),
            "assumptions": {"config_digest": digest(cfg)}}
