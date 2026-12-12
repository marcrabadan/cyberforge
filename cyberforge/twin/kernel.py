"""Deterministic synchronous temporal kernel (SIMULATION_ENGINE §5, §5.2; contracts C6 – C9; E03, K1).

* Time is discrete. All events at one instant form one tick, applied in the content order
  (time, priority, kind, target), never in input or arrival order.
* After each tick the kernel recomputes the effective state digest
  sha256{manifest, overlay, assumptions} and re-evaluates every declared client/service pair.
  State intervals are half-open [t_i, t_{i+1}); an interval opens only when a state changes.
* Engine answers are bound to the effective digest. An answer for another digest is stale and
  rejected; an answer that is missing at the barrier makes the dependent fact NOT_EVALUATED, which
  the F1 engine propagates as UNKNOWN, never UP.
* One writer per fact kind: overlay facts belong to the kernel, flow verdicts to L3, membership to
  L2, service states to F1.
* A checkpoint carries everything needed to continue; restoring it in a fresh kernel continues to
  the identical canonical log. Restore and replay are refused when an engine version or the
  manifest digest differs.
"""
import copy

from .canon import canon, digest
from .engines import f1, l2, require

PRIORITY = {"maintenance_end": 10, "node_up": 10, "link_up": 10, "vlan_restore": 10,
            "maintenance_start": 20, "node_down": 20, "link_down": 20, "vlan_prune": 20, "noop": 90}


class ReplayRefused(Exception):
    pass


class Kernel:
    def __init__(self, scenario, l3=None, versions=None):
        """scenario: {"estate": {...}, "events": [[t, kind, target], ...], "horizon": int, "manifest": digest}
        estate: ports, links, host_port {host: port}, gateway {vlan: port}, host_vlan {host: vlan},
                services {name: {providers, quorum, proto, port}}, clients [host]
        l3: callable(flow_id, effective_digest) -> {"verdict": PERMIT|DENY|UNKNOWN, "witness"} or None."""
        self.sc = copy.deepcopy(scenario)
        self.versions = dict(versions or {"l2": l2.VERSION, "f1": f1.VERSION, "l3": "l3-table@1"})
        for v in self.versions.values():
            require(v)
        self.l3 = l3
        self.events = sorted((list(e) for e in self.sc["events"]), key=lambda e: (e[0], PRIORITY.get(e[1], 50), e[1], str(e[2])))
        self.pos = 0
        self.overlay = {"pruned": [], "down_ports": [], "down_nodes": [], "maintenance": []}
        self.log, self.intervals, self.current, self.seq = [], [], {}, 0
        self.status = "RUNNING"
        self.stale = []
        self._memo = {}   # evaluation keyed by effective-state identity (C6); valid for one kernel

    # ---- canonical state -------------------------------------------------------------------
    def effective_digest(self):
        return digest({"manifest": self.sc.get("manifest"), "overlay": self.overlay, "assumptions": self.sc.get("assumptions", {})})

    def _emit(self, t, kind, target, cause=None, detail=None):
        self.seq += 1
        e = {"seq": self.seq, "t": t, "kind": kind, "target": target, "cause": cause}
        if detail is not None:
            e["detail"] = detail
        self.log.append(e)
        return self.seq

    def _apply(self, t, ev):
        kind, target = ev[1], ev[2]
        sid = self._emit(t, kind, target)
        o = self.overlay
        if kind == "maintenance_start":
            o["maintenance"] = sorted(set(o["maintenance"]) | {target})
        elif kind == "maintenance_end":
            o["maintenance"] = sorted(set(o["maintenance"]) - {target})
        elif kind == "node_down":
            o["down_nodes"] = sorted(set(o["down_nodes"]) | {target})
        elif kind == "node_up":
            o["down_nodes"] = sorted(set(o["down_nodes"]) - {target})
        elif kind in ("vlan_prune", "vlan_restore"):
            port, vlan = target.rsplit(":", 1)
            pair = [port, int(vlan)]
            if kind == "vlan_prune" and pair not in o["pruned"]:
                o["pruned"] = sorted(o["pruned"] + [pair])
            if kind == "vlan_restore":
                o["pruned"] = [p for p in o["pruned"] if p != pair]
            # Derived fact owned by L2: does the VLAN still reach its gateway from the switch?
            est = self.sc["estate"]
            gw = est["gateway"].get(str(pair[1]))
            if gw:
                ports = l2.apply_overlay(est["ports"], o)
                sw_ports = [p for p in ports if p.startswith(port.split(":")[0] + ":") and l2.carriage(ports[p], pair[1]) == "untagged"]
                state = l2.reach(ports, est["links"], sw_ports[0], gw, pair[1]) if sw_ports else l2.NO
                self._emit(t, "vlan_gateway_reach", f"vlan{pair[1]}@{gw.split(':')[0]}", cause=sid, detail=state)
        elif kind in ("link_down", "link_up"):
            o["down_ports"] = sorted(set(o["down_ports"]) | set(target.split("|"))) if kind == "link_down" else \
                sorted(set(o["down_ports"]) - set(target.split("|")))
        elif kind != "noop":
            raise ValueError(f"unknown event kind {kind}")

    # ---- evaluation ------------------------------------------------------------------------
    def evaluate(self, t):
        eff = self.effective_digest()
        if eff in self._memo and not getattr(self.l3, "time_dependent", False):
            return self._memo[eff]
        self._memo[eff] = out = self._evaluate(t)
        return out

    def _evaluate(self, t):
        est = self.sc["estate"]
        ports = l2.apply_overlay(est["ports"], self.overlay)
        eff = self.effective_digest()
        out = {}
        for client in est["clients"]:
            states = {}
            for sname, svc in sorted(est["services"].items()):
                if client in svc.get("not_for", []):
                    continue
                prov = {}
                for p in svc["providers"]:
                    facts = []
                    running = p not in self.overlay["maintenance"] and p not in self.overlay["down_nodes"]
                    facts.append((f1.YES if running else f1.NO, f"{p} {'running' if running else 'not running'}"))
                    for h in (client, p):
                        if h in est["host_port"]:
                            v = est["host_vlan"].get(h)
                            r = l2.reach(ports, est["links"], est["host_port"][h], est["gateway"][str(v)], v) if v is not None else l2.UNKNOWN
                            facts.append((r, f"L2 {h} -> gateway vlan {v}: {r}"))
                        else:
                            # No resolved attachment: an L3 permit cannot stand in for missing connectivity.
                            facts.append((l2.UNKNOWN, f"L2 {h}: no resolved attachment: {l2.UNKNOWN}"))
                    fid = f"{client}->{p} {svc['proto']}/{svc['port']}"
                    ans = self.l3(fid, eff) if self.l3 else None
                    if ans is None:
                        facts.append((f1.UNKNOWN, f"L3 {fid}: NOT_EVALUATED"))
                    else:
                        v = {"PERMIT": f1.YES, "DENY": f1.NO}.get(ans["verdict"], f1.UNKNOWN)
                        facts.append((v, f"L3 {fid}: {ans['verdict']}" + (f" ({ans['witness']})" if ans.get("witness") else "")))
                    prov[p] = f1.conj(facts)
                st, serving, causes = f1.service_state(prov, svc["quorum"])
                states[sname] = {"state": st, "serving": serving, "causes": causes}
            states["served"] = {"state": f1.both(*[s["state"] for k, s in states.items() if k in est.get("served_requires", states)])}
            out[client] = states
        return out

    def _record(self, t, view):
        for client, svcs in view.items():
            for s, v in svcs.items():
                key = (client, s)
                sig = (v["state"], tuple(v.get("serving", [])))
                if self.current.get(key, (None, None))[0] != sig:
                    if key in self.current:
                        self.intervals[self.current[key][1]][3] = t
                    self.intervals.append([client, s, t, None, v["state"], list(v.get("serving", [])), v.get("causes", [])])
                    self.current[key] = (sig, len(self.intervals) - 1)

    def run(self, until=None, cancel_at=None):
        horizon = self.sc.get("horizon", 0)
        if self.pos == 0 and not self.log:
            self._record(0, self.evaluate(0))
        while self.pos < len(self.events):
            t = self.events[self.pos][0]
            if cancel_at is not None and t >= cancel_at:
                self.status = "CANCELLED"
                self._emit(cancel_at, "cancelled", "run")
                return self.result()
            if until is not None and t > until:
                return self.result()
            while self.pos < len(self.events) and self.events[self.pos][0] == t:
                self._apply(t, self.events[self.pos]); self.pos += 1
            self._record(t, self.evaluate(t))
        self.status = "COMPLETED"
        return self.result()

    def result(self):
        return {"status": self.status, "log": self.log, "intervals": self.intervals,
                "aggregate": "INCOMPLETE" if self.status != "COMPLETED" else "COMPLETE"}

    def canonical_log(self):
        return canon({"log": self.log, "intervals": self.intervals})

    # ---- checkpoint --------------------------------------------------------------------------
    def scenario_identity(self):
        """Everything a resumed run depends on: inventory manifest, estate, assumptions (including the
        configuration digest), events and horizon."""
        return digest({k: self.sc.get(k) for k in ("manifest", "estate", "assumptions", "events", "horizon")})

    def checkpoint(self):
        return canon({"versions": self.versions, "manifest": self.sc.get("manifest"), "scenario": self.scenario_identity(),
                      "pos": self.pos, "overlay": self.overlay,
                      "log": self.log, "intervals": self.intervals, "seq": self.seq, "status": self.status,
                      "current": [[list(k), v[0][0], list(v[0][1]), v[1]] for k, v in sorted(self.current.items())]})

    @classmethod
    def restore(cls, scenario, blob, l3=None, versions=None):
        import json
        cp = json.loads(blob)
        for v in cp["versions"].values():
            try:
                require(v)
            except LookupError as e:
                raise ReplayRefused(str(e))
        k = cls(scenario, l3=l3, versions=versions or cp["versions"])
        if k.versions != cp["versions"]:
            raise ReplayRefused("engine versions differ from the checkpoint")
        if scenario.get("manifest") != cp["manifest"]:
            raise ReplayRefused("manifest differs from the checkpoint")
        if k.scenario_identity() != cp.get("scenario"):
            raise ReplayRefused("scenario (configuration, assumptions or events) differs from the checkpoint")
        for v in cp["versions"].values():
            try:
                require(v)
            except LookupError as e:
                raise ReplayRefused(str(e))
        k.pos, k.overlay, k.log, k.intervals, k.seq, k.status = cp["pos"], cp["overlay"], cp["log"], cp["intervals"], cp["seq"], cp["status"]
        k.current = {tuple(key): ((state, tuple(serving)), idx) for key, state, serving, idx in cp["current"]}
        return k


class DelayedL3:
    """Deterministic delayed adapter for E03/E07: answers are computed for one effective digest and
    released at a given time; an answer is usable only for the digest it was computed for."""

    def __init__(self, table):
        self.table, self.released, self.now, self.stale = table, {}, 0, []

    def release(self, flow_id, eff, answer):
        self.released[(flow_id, eff)] = answer

    def __call__(self, flow_id, eff):
        ans = self.released.get((flow_id, eff))
        if ans is None and any(f == flow_id for f, _ in self.released):
            self.stale.append((flow_id, eff))
        return ans
