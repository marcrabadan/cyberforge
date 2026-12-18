"""Participant-controlled, simulated PostgreSQL flow on the temporal kernel.

One declared dependency, one assumed enforcement point. No socket or device access.
Times are logical seconds. Only the operator's decisions advance the queue.
"""
from ..engines import logical
from ..model.canon import digest
from ..model.legacy import entities_from_legacy
from .kernel import Kernel, ReplayRefused

VERSION = "postgres-flow/1"
SAMPLE = {"app": "checkout", "database": "postgres", "firewall": "edge-fw"}
ROLES = {"app": ("application", "service", "server"), "database": ("database", "server"),
         "firewall": ("firewall",)}


def specification(project, revision, seed, delay, duration, max_events, selection):
    assets = selection or SAMPLE
    if len(set(assets.values())) != 3:
        raise ValueError("Choose three distinct assets")
    known = True
    if selection:
        types = {a["asset_id"]: a["type"] for a in project["assets"]}
        for role, allowed in ROLES.items():
            if types.get(assets[role]) not in allowed:
                raise ValueError("Select a compatible project asset for " + role)
        known = any(r["source_id"] == assets["app"] and r["target_id"] == assets["database"]
                    and r["relation_type"] == "depends_on" and not r.get("group")
                    for r in project["relationships"])
    return {"scenario": VERSION, "engine": logical.VERSION, "revision": revision, "seed": seed,
            "delay": delay, "duration": duration, "max_events": max_events,
            "assets": assets, "source": "project" if selection else "sample",
            "dependency": "mandatory" if known else "unknown",
            "assumptions": "Single PostgreSQL connection path over TCP 5432 via the selected firewall. "
                           "Only the selected dependency is modeled. Timings and workload are synthetic."}


class Flow(Kernel):
    @classmethod
    def open(cls, spec, checkpoint=None):
        if spec["scenario"] != VERSION or spec["engine"] != logical.VERSION:
            raise ReplayRefused("Scenario or engine version differs")
        names = spec["assets"]
        nodes = [{"asset_id": name, "hostname": name, "zone": "exercise",
                  "criticality": 4, "type": ROLES[role][0]} for role, name in names.items()]
        links = [{"source_id": names["app"], "target_id": names["database"],
                  "relation_type": "depends_on"}] if spec["dependency"] == "mandatory" else []
        entities = entities_from_legacy(nodes, links)
        event = {"t": 0, "kind": "schedule", "target": names["firewall"]}
        scenario = {"manifest_id": digest(spec), "seed": spec["seed"], "flow": spec,
                    "bounds": {"max_events": spec["max_events"]}, "events": [event]}
        if checkpoint is not None:
            return cls.restore(scenario, entities, checkpoint)
        kernel = cls(scenario, entities)
        kernel.overlay["metrics"] = {"policy": "allow", "connection": "available", "waiting": 0,
                                     "pool": "available", "errors": 0, "retries": 0, "alert": False}
        kernel.run(until=0)
        if spec["dependency"] == "unknown":
            kernel.status = "INCOMPLETE"
            kernel.coverage = {"reason": "Missing mandatory app → database dependency. Check the inventory "
                                         "and start a new run. Redundant paths require a different model."}
        return kernel

    @property
    def metrics(self):
        return self.overlay["metrics"]

    def evaluate(self):
        states = super().evaluate()
        app = self.sc["flow"]["assets"]["app"]
        if self.sc["flow"]["dependency"] == "unknown":
            states[app] = ("UNKNOWN", self.seq or None)
        elif self.metrics["connection"] != "available" and app not in self.overlay["down"]:
            states[app] = ("DEGRADED", self.overlay["blocked"])
        return states

    def _apply(self, ev):
        spec = self.sc["flow"]
        app, fw = spec["assets"]["app"], spec["assets"]["firewall"]
        t, kind, m = ev["t"], ev["kind"], self.metrics
        seq = self.seq + 1
        if kind == "schedule":
            if spec["dependency"] == "unknown":
                kind = "awaiting_dependency"
                m.update(policy="unknown", connection="unknown", pool="unknown",
                         waiting=None, retries=None, errors=None, alert=None)
            else:
                self._schedule(spec["delay"], "block", fw, seq)
        elif kind == "block":
            self.overlay["blocked"] = seq
            m.update(policy="deny", connection="blocked")
            self._schedule(t + 1, "connection_failed", app, seq)
            self._schedule(t + spec["duration"], "restore_flow", fw, seq)
        elif kind == "connection_failed":
            m["connection"] = "failed"
            self._schedule(t + 1, "waiting", app, seq)
        elif kind == "waiting":
            m["waiting"] = 1 + spec["seed"] % 3
            self._schedule(t + 1, "retry", app, seq)
        elif kind == "retry":
            m["retries"] += 1
            m["waiting"] += 1
            self._schedule(t + 1, "pool_exhausted", app, seq)
        elif kind == "pool_exhausted":
            m["pool"] = "exhausted"
            self._schedule(t + 1, "service_error", app, seq)
        elif kind == "service_error":
            self._down(t, app, seq)
            m["errors"] += 1
            self._schedule(t + 1, "alert", app, seq)
        elif kind == "alert":
            m["alert"] = True
        elif kind in ("restore_flow", "restore_early"):
            # A restored path supersedes any queued failure timer, including the scheduled restore.
            self.queue.clear()
            m.update(policy="allow", connection="reconnecting")
            self._schedule(t + 1, "reconnected", app, seq)
        elif kind == "reconnected":
            m.update(connection="draining", pool="available")
            self._schedule(t + 1, "drain", app, seq)
        elif kind == "drain":
            m["waiting"] = max(0, m["waiting"] - 1)
            self._schedule(t + 1, "drain" if m["waiting"] else "recovered", app, seq)
        elif kind == "recovered":
            self.overlay["down"].pop(app, None)
            m.update(connection="available", alert=False)
        else:
            raise ReplayRefused("Unsupported flow event")
        return self._emit(t, kind, ev["target"], ev["cause"])

    def _emit(self, t, kind, target, cause=None, **detail):
        # Include the last known metrics even on a kernel-generated cancellation.
        return super()._emit(t, kind, target, cause, metrics=self.metrics.copy(), source="modeled",
                             evidence=self.sc["flow"]["dependency"], **detail)

    def decide(self, action):
        if self.status != "RUNNING" or not self.queue:
            raise ReplayRefused("This attempt is closed. Branch from an earlier checkpoint.")
        if action == "cancel":
            self.run(cancel_at=self.log[-1]["t"])
            self.queue.clear()
        elif action == "restore":
            if self.metrics["policy"] != "deny":
                raise ReplayRefused("The flow is not blocked")
            self.queue.clear()
            self._schedule(self.log[-1]["t"] + 1, "restore_early", self.sc["flow"]["assets"]["firewall"],
                           self.overlay["blocked"])
            self.run(until=self.queue[0]["t"])
        elif action in ("step", "finish"):
            self.run(until=self.queue[0]["t"] if action == "step" else None)
        else:
            raise ReplayRefused("Unsupported decision")
