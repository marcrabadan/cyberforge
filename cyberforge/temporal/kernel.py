"""Deterministic temporal kernel over model revisions (Increment 1 slice 5; AC-1.18, 1.19, 1.20, 1.36 scenario
part, 1.40).

* Time is discrete. Every event at one instant forms one tick, applied in content order
  (time, priority, kind, target), never in input or arrival order. Events the kernel schedules itself
  (completions, failover timers, seeded failures) enter the same queue.
* Service state comes from the F1 logical engine on the revision's entities: after each tick the kernel computes
  every asset's state (UP, DEGRADED, DOWN) and opens an interval only when a state changes. Intervals are
  half-open [from, to).
* Every log entry names its cause (the sequence number of the entry that produced it), and every interval names
  the entry that opened it, so each interval has a causal chain back to an input event or injection.
* Seeded elements (``random_failures``) are generated from the scenario seed with a private generator, and are
  marked ``seeded`` in the log: another seed changes only them and their consequences.
* Bounds: past ``bounds.max_events`` processed events the run stops ``INCOMPLETE`` with its coverage.
* A checkpoint carries everything needed to continue; a fresh kernel restored from it continues to the identical
  canonical log. Restore, branch and replay are refused when the manifest, the scenario or an engine version
  differs, or when a pinned engine version is not installed.

Event kinds: ``fail`` / ``restore`` (an asset), ``firmware_upgrade`` (an asset; params ``duration``, optional
``inject: "boot_loop"`` and ``rollback_after``), ``random_failures`` (params ``count``, ``window``, ``repair``).
``scenario.failover`` declares failover timers per redundancy group (``"<dependent>|<group>": seconds``): losing
the active member of such a group takes the dependent down until the standby has taken over.
"""
import copy
import json
import random

from ..engines import contract, logical
from ..model.canon import canon, digest

PRIORITY = {"restore": 10, "upgrade_complete": 10, "rollback_complete": 10, "failover_complete": 15,
            "fail": 20, "firmware_upgrade": 20, "random_failures": 5}
INTERNAL = {"upgrade_complete", "rollback_complete", "failover_complete"}


class ReplayRefused(Exception):
    pass


def _key(ev):
    return (ev["t"], PRIORITY.get(ev["kind"], 50), ev["kind"], str(ev["target"]), canon(ev.get("params") or {}))


class Kernel:
    def __init__(self, scenario, entities, *, registry=None):
        """scenario: {"manifest_id", "events": [{"t", "kind", "target", "params"?}], "horizon", "seed",
        "bounds": {"max_events"}, "failover": {"dep|group": seconds}, "engines": {name: version}}"""
        self.sc = copy.deepcopy(scenario)
        self.entities = entities
        self.registry = registry or contract.DEFAULT
        self.sc.setdefault("engines", {logical.NAME: logical.VERSION})
        self._require()
        self.model = logical.Model(entities)
        self.queue = sorted(({**e, "cause": None} for e in self.sc["events"]), key=_key)
        self.overlay = {"down": {}, "failover": {}, "active": {}}   # down: asset -> cause seq
        self.log, self.intervals, self.current = [], [], {}
        self.seq, self.processed, self.status, self.coverage, self.parent = 0, 0, "RUNNING", None, None

    # ---- identity and pins ---------------------------------------------------------------------
    def _require(self):
        for name, version in sorted(self.sc["engines"].items()):
            if (name, version) not in self.registry.versions:
                raise ReplayRefused("pinned engine " + name + "@" + version + " is not installed")

    def identity(self):
        return digest({k: self.sc.get(k) for k in ("manifest_id", "events", "horizon", "seed", "bounds", "failover", "engines")})

    # ---- log -----------------------------------------------------------------------------------
    def _emit(self, t, kind, target, cause=None, **detail):
        self.seq += 1
        e = {"seq": self.seq, "t": t, "kind": kind, "target": target, "cause": cause}
        e.update({k: v for k, v in sorted(detail.items()) if v is not None})
        self.log.append(e)
        return self.seq

    def _schedule(self, t, kind, target, cause, **params):
        ev = {"t": t, "kind": kind, "target": target, "params": params, "cause": cause}
        self.queue.append(ev)
        self.queue.sort(key=_key)

    # ---- events --------------------------------------------------------------------------------
    def _down(self, t, asset, cause):
        if asset not in self.model.by_id:
            raise ValueError("unknown asset " + str(asset))
        self.overlay["down"][asset] = cause

    def _failovers(self, t, cause):
        """Start a takeover for every failover group whose active member has just become effectively DOWN, directly
        or through a mandatory dependency (state from the F1 engine on the overlay, not from the event target)."""
        eff = set(self.model.state({a: logical.DOWN for a in self.overlay["down"]})["paths"])
        prev = set(self.overlay.get("eff_down", []))
        for key, timer in sorted((self.sc.get("failover") or {}).items()):
            dep, _, g = key.partition("|")
            if (dep, g) not in self.model.groups:
                continue
            active = self.overlay["active"].get(key, self._active(dep, g))
            if active not in eff or active in prev:
                continue
            standby = [m for m in sorted(self.model.groups[(dep, g)]) if m != active and m not in eff]
            if not standby:
                continue
            s = self._emit(t, "failover_start", key, cause, standby=standby[0], timer=timer)
            self.overlay["failover"][key] = s
            self.overlay["active"][key] = standby[0]
            self._schedule(t + timer, "failover_complete", key, s)
        self.overlay["eff_down"] = sorted(eff)

    def _active(self, dep, g):
        return sorted(self.model.groups[(dep, g)])[0]

    def _apply(self, ev):
        t, kind, target, p = ev["t"], ev["kind"], ev["target"], ev.get("params") or {}
        # A completion whose takeover was superseded by a newer one must not end the newer takeover.
        stale = kind == "failover_complete" and self.overlay["failover"].get(target) != ev.get("cause")
        s = self._emit(t, kind, target, ev.get("cause"), seeded=ev.get("seeded"), stale=True if stale else None)
        cause = s
        if kind == "fail":
            self._down(t, target, s)
        elif kind in ("restore", "upgrade_complete", "rollback_complete"):
            self.overlay["down"].pop(target, None)
        elif kind == "failover_complete":
            if not stale:
                self.overlay["failover"].pop(target, None)
        elif kind == "firmware_upgrade":
            if p.get("inject") == "boot_loop":
                i = cause = self._emit(t, "inject", target, s, fault="boot_loop")
                self._down(t, target, i)
                self._schedule(t + int(p["rollback_after"]), "rollback_complete", target, i)
            else:
                self._down(t, target, s)
                self._schedule(t + int(p.get("duration", 1)), "upgrade_complete", target, s)
        elif kind == "random_failures":
            rng = random.Random(canon({"seed": self.sc.get("seed", 0), "event": s}))
            lo, hi = p["window"]
            for asset in sorted(rng.sample(sorted(self.model.ids), min(int(p["count"]), len(self.model.ids)))):
                at = rng.randint(lo, hi)
                self.queue.append({"t": at, "kind": "fail", "target": asset, "params": {}, "cause": s, "seeded": True})
                self.queue.append({"t": at + int(p["repair"]), "kind": "restore", "target": asset, "params": {}, "cause": s, "seeded": True})
            self.queue.sort(key=_key)
        else:
            raise ValueError("unknown event kind " + str(kind))
        self._failovers(t, cause)
        return s

    # ---- evaluation ----------------------------------------------------------------------------
    def evaluate(self):
        """{asset: (state, cause seq)} from the F1 engine on the overlay."""
        seeds = dict(self.overlay["down"])
        for key, cause in self.overlay["failover"].items():
            seeds.setdefault(key.split("|")[0], cause)
        paths = self.model.state({a: logical.DOWN for a in seeds})["paths"]
        out = {}
        for a in self.model.ids:
            if a in paths:
                out[a] = ("DOWN", seeds[paths[a][0]])
                continue
            reduced = [m for (dep, g), members in self.model.groups.items() if dep == a for m in members if m in paths]
            out[a] = ("DEGRADED", seeds[paths[sorted(reduced)[0]][0]]) if reduced else ("UP", None)
        return out

    def _record(self, t, tick_cause, recovered=None):
        """recovered: {asset: seq of the event in this tick after which the asset last changed state}; a recovered
        (UP) interval names that event, not whichever event happened to run last in the tick."""
        recovered = recovered or {}
        for a, (state, cause) in sorted(self.evaluate().items()):
            cur = self.current.get(a)
            if cur is not None and self.intervals[cur][3] == state:
                continue
            if cur is not None:
                self.intervals[cur][2] = t
            self.intervals.append([a, t, None, state, cause if cause is not None else recovered.get(a, tick_cause)])
            self.current[a] = len(self.intervals) - 1

    def run(self, until=None, cancel_at=None):
        horizon = self.sc.get("horizon")
        bound = (self.sc.get("bounds") or {}).get("max_events")
        if not self.log and not self.intervals:
            self._record(0, None)
        while self.queue:
            t = self.queue[0]["t"]
            if horizon is not None and t > horizon:
                break
            if cancel_at is not None and t >= cancel_at:
                self.status = "CANCELLED"
                self._emit(cancel_at, "cancelled", "run")
                return self.result(checkpoint=True)
            if until is not None and t > until:
                return self.result()
            last, changed = None, {}
            before = {a: st for a, (st, _) in self.evaluate().items()}
            while self.queue and self.queue[0]["t"] == t:
                if bound is not None and self.processed >= bound:
                    self.status = "INCOMPLETE"
                    self.coverage = {"events_processed": self.processed, "events_pending": len(self.queue), "until": t,
                                     "reason": "max_events bound reached"}
                    self._record(t, last, changed)
                    return self.result()
                ev = self.queue.pop(0)
                applied = self._apply(ev)
                self.processed += 1
                last = self.seq
                after = {a: st for a, (st, _) in self.evaluate().items()}
                for a in sorted(after):
                    if after[a] != before[a]:
                        changed[a] = applied
                before = after
            self._record(t, last, changed)
        self.status = "COMPLETED"
        return self.result()

    def result(self, checkpoint=False):
        out = {"status": self.status, "log": self.log, "intervals": self.intervals,
               "aggregate": "COMPLETE" if self.status == "COMPLETED" else "INCOMPLETE",
               "coverage": self.coverage, "engines": self.sc["engines"], "parent": self.parent}
        if checkpoint:
            out["checkpoint"] = self.checkpoint()
        return out

    def canonical_log(self):
        return canon({"log": self.log, "intervals": self.intervals})

    # ---- checkpoint, resume, branch, replay ----------------------------------------------------
    def checkpoint(self):
        return canon({"engines": self.sc["engines"], "manifest_id": self.sc.get("manifest_id"), "scenario": self.identity(),
                      "queue": self.queue, "overlay": self.overlay, "log": self.log, "intervals": self.intervals,
                      "current": sorted(self.current.items()), "seq": self.seq, "processed": self.processed,
                      "status": self.status, "parent": self.parent,
                      **({"coverage": self.coverage} if self.coverage is not None else {})})

    @classmethod
    def restore(cls, scenario, entities, blob, *, registry=None):
        cp = json.loads(blob)
        k = cls(scenario, entities, registry=registry)
        if cp["engines"] != k.sc["engines"]:
            raise ReplayRefused("engine versions differ from the checkpoint")
        if cp["manifest_id"] != k.sc.get("manifest_id"):
            raise ReplayRefused("manifest differs from the checkpoint")
        if cp["scenario"] != k.identity():
            raise ReplayRefused("scenario differs from the checkpoint")
        k.queue, k.overlay, k.log, k.intervals = cp["queue"], cp["overlay"], cp["log"], cp["intervals"]
        k.current, k.seq, k.processed, k.parent = dict(cp["current"]), cp["seq"], cp["processed"], cp["parent"]
        k.coverage = cp.get("coverage")
        k.status = "RUNNING" if cp["status"] in ("RUNNING", "CANCELLED") else cp["status"]
        return k

    @classmethod
    def branch(cls, scenario, entities, blob, extra_events, *, registry=None):
        """A new run that continues from a checkpoint with additional events; it records its parent."""
        k = cls.restore(scenario, entities, blob, registry=registry)
        k.parent = {"scenario": json.loads(blob)["scenario"], "checkpoint": digest(json.loads(blob)), "seq": k.seq}
        k.queue = sorted(k.queue + [{**e, "cause": None} for e in extra_events], key=_key)
        k.sc["events"] = k.sc["events"] + list(extra_events)
        return k


def replay(scenario, entities, expected_log, *, registry=None):
    """Re-run a completed scenario with its pinned inputs. Returns (identical, result); refuses when a pinned
    engine version is not installed."""
    k = Kernel(scenario, entities, registry=registry)
    result = k.run()
    return k.canonical_log() == expected_log, result
