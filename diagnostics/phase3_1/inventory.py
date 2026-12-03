"""DOM-01, DOM-02 and DOM-03 reference models (INFRASTRUCTURE_DOMAIN_MODEL §3.0, §3.2.1 and
CHANGE_VALIDATION §3 as corrected in Project Phase 3.1).

DOM-01  A logical asset has a stable asset_id. Source identity is (system, instance, native_id).
        Display names are attributes with validity intervals, never keys. A physical incarnation
        (serial, interfaces) has its own interval. Unknown source keys create new assets; names never
        merge records. A serial change without an explicit replacement operation is queued for
        review. Replacement requires a port map covering every linked interface.
DOM-02  Authority and completeness are independent. A deletion is proposed only from an explicit
        tombstone of an authoritative source, or from a complete collection (terminal marker, all
        pages, count equals declared total) over a scope that covers the entity, by a source
        authoritative for that scope. Otherwise absent entities become `unobserved`.
DOM-03  Installed, boot target, active (running), health and rollback are distinct facts. The active
        kernel is the one observed booted after the latest reboot; without that observation it is
        UNKNOWN. Exposure is computed on the active version, never on the installed set.
"""
from dataclasses import dataclass, field

INF = float("inf")


# ---------------------------------------------------------------------------------------------- DOM-01
@dataclass
class Asset:
    asset_id: str
    names: list = field(default_factory=list)          # [name, from, to]
    incarnations: list = field(default_factory=list)   # {serial, interfaces, from, to}
    evidence: list = field(default_factory=list)       # {t, what, serial}


class Registry:
    def __init__(self):
        self.assets, self.index, self.review, self._n = {}, {}, [], 0
        self.links = []   # (asset_id, interface, peer, from, to)

    def _new(self):
        self._n += 1
        return f"ast-{self._n:04d}"

    def observe(self, rec, t):
        if not rec.get("native_id"):
            self.review.append({"t": t, "reason": "no-native-identity", "name": rec.get("name")})
            return None
        key = (rec["system"], rec["instance"], rec["native_id"])
        aid = self.index.get(key)
        if aid is None:
            aid = self._new()
            self.index[key] = aid
            a = self.assets[aid] = Asset(aid)
            a.names.append([rec["name"], t, INF])
            a.incarnations.append({"serial": rec.get("serial"), "interfaces": list(rec.get("interfaces", [])), "from": t, "to": INF})
            return aid
        a = self.assets[aid]
        if a.names[-1][0] != rec["name"]:
            a.names[-1][2] = t
            a.names.append([rec["name"], t, INF])
        cur = a.incarnations[-1]
        if rec.get("serial") and cur["serial"] and rec["serial"] != cur["serial"]:
            self.review.append({"t": t, "reason": "possible-replacement", "asset_id": aid, "observed_serial": rec["serial"]})
        return aid

    def name_collisions(self):
        seen = {}
        for a in self.assets.values():
            seen.setdefault(a.names[-1][0], set()).add(a.asset_id)
        return {n: len(ids) for n, ids in seen.items() if len(ids) > 1}

    def attach_evidence(self, aid, t, what):
        self.assets[aid].evidence.append({"t": t, "what": what, "serial": self.at(aid, t)["serial"]})

    def link(self, aid, iface, peer, t):
        self.links.append([aid, iface, peer, t, INF])

    def replace_hardware(self, aid, new_serial, port_map, t, new_interfaces=None):
        a = self.assets[aid]
        cur = a.incarnations[-1]
        linked = {l[1] for l in self.links if l[0] == aid and l[4] == INF}
        missing = sorted(linked - set(port_map))
        if missing:
            return {"accepted": False, "reason": "unmapped linked interface " + ", ".join(missing)}
        cur["to"] = t
        new_ifaces = new_interfaces or [port_map.get(i, i) for i in cur["interfaces"]]
        a.incarnations.append({"serial": new_serial, "interfaces": new_ifaces, "from": t, "to": INF})
        for l in [l for l in self.links if l[0] == aid and l[4] == INF]:
            l[4] = t
            self.links.append([aid, port_map[l[1]], l[2], t, INF])
        self.review = [r for r in self.review if not (r.get("asset_id") == aid and r.get("observed_serial") == new_serial)]
        return {"accepted": True}

    def at(self, aid, t):
        a = self.assets[aid]
        name = next(n for n, f, to in a.names if f <= t < to)
        inc = next(i for i in a.incarnations if i["from"] <= t < i["to"])
        links = sorted((l[1], l[2]) for l in self.links if l[0] == aid and l[3] <= t < l[4])
        return {"asset_id": aid, "name": name, "serial": inc["serial"], "interfaces": inc["interfaces"], "links": links}


# ---------------------------------------------------------------------------------------------- DOM-02
def completeness(batch):
    c = batch["completeness"]
    in_scope = [i for i in batch["items"] if i["scope"] in c["scope"]]
    complete = (c["terminal_marker"] and sorted(c["pages_received"]) == list(range(1, c["pages_expected"] + 1))
                and len(in_scope) == c["declared_total"])
    return "COMPLETE" if complete else "PARTIAL"


def import_batch(existing, batch):
    """existing: {entity_id: scope}. Returns proposals; it never deletes anything itself."""
    status = completeness(batch)
    seen = {i["id"] for i in batch["items"]}
    auth = set(batch["authority_scope"])
    cscope = set(batch["completeness"]["scope"])
    out = {"completeness": status, "proposed_deletions": [], "unobserved": [], "warnings": []}
    for eid, scope in sorted(existing.items()):
        if eid in seen:
            continue
        if eid in batch.get("tombstones", []) and scope in auth:
            out["proposed_deletions"].append({"id": eid, "rule": "explicit-tombstone", "batch": batch["id"]})
        elif scope in auth and status == "COMPLETE" and scope in cscope:
            out["proposed_deletions"].append({"id": eid, "rule": "complete-scoped-absence", "batch": batch["id"]})
        elif scope in cscope and scope in auth:
            out["unobserved"].append(eid)
        elif scope in cscope:
            out["warnings"].append(eid)
    return out


# ---------------------------------------------------------------------------------------------- DOM-03
def software_state(observations):
    obs = sorted(observations, key=lambda o: o["t"])
    installed, target, rollback = set(), None, False
    last_reboot = max([o["t"] for o in obs if o["kind"] == "reboot"], default=None)
    active = health = None
    for o in obs:
        k = o["kind"]
        if k == "package_installed":
            installed.add(o["version"])
        elif k == "boot_target_set":
            target = o["version"]
        elif k == "fallback":
            rollback = True
        after = last_reboot is None or o["t"] > last_reboot
        if k in ("booted", "fallback") and after:
            active = o["version"]
        if k == "health" and after:
            health = o["status"]
    return {"installed": sorted(installed), "boot_target": target, "active": active,
            "health": health or "UNKNOWN", "rollback": rollback}


def exposure(state, fixed_version, order):
    if state["active"] is None:
        return "UNKNOWN"
    return "REMEDIATED" if order.index(state["active"]) >= order.index(fixed_version) else "VULNERABLE"


def naive_package_exposure(state, fixed_version):
    return "REMEDIATED" if fixed_version in state["installed"] else "VULNERABLE"


def quorum(states, k):
    confirmed = sum(1 for s in states if s["health"] == "OK")
    possible = sum(1 for s in states if s["health"] in ("OK", "UNKNOWN"))
    return "UP" if confirmed >= k else "DOWN" if possible < k else "UNKNOWN"
