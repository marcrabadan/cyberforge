"""SIM-01 reference model: effective-state binding, fact ownership, ordering, stale rejection, replay.

Contract (SIMULATION_ENGINE §5.2 and SIMULATION_FIDELITY §5.2.2 as corrected in Project Phase 3.1):
  * Fact ownership: exactly one producer writes each fact kind (OWNERS). Any other write is refused.
  * Effective-state digest: sha256 over the canonical {manifest_id, operational overlay, assumptions}.
    A link cut changes the digest although the manifest is unchanged.
  * Result identity: (question, effective digest, engine version). A cached or delivered result is
    usable only for a request with the same identity. Reuse across equal identities is correct.
  * Ordering: events at one instant are applied together as one tick, ordered by the content key
    (time, priority, kind, target) -- never by input enumeration or worker arrival order.
  * Barrier: an epoch is sealed only when every requested question has a matching answer, or its
    deadline passes; then the missing answers are NOT_EVALUATED and the service state for the
    interval is NOT_EVALUATED (never assumed UP). Results arriving after the seal are rejected.
  * Replay: the canonical log (events, evaluations, intervals) of a cold run, a warm-cache run and a
    checkpoint/resume run are identical.

Project Phase 4 simplification: one synchronous kernel, no inter-step cache except the
identity-keyed one above, intervals half-open [t_i, t_{i+1}).
"""
import copy
import hashlib
import json

from .scope import reachable
from .verdict import valid_verdict

OWNERS = {"link_state": "kernel", "node_state": "kernel", "flow_verdict": "l3", "service_state": "f1"}
PRIORITY = {"link_down": 10, "link_up": 20}
ENGINE_VERSION = "ref-l3@1"


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def digest(obj):
    return hashlib.sha256(canon(obj).encode()).hexdigest()


class OwnershipError(Exception):
    pass


class Facts:
    def __init__(self):
        self.data = {}

    def write(self, producer, kind, key, value):
        if OWNERS.get(kind) != producer:
            raise OwnershipError(f"{producer} may not write {kind}")
        self.data[(kind, key)] = value


class Kernel:
    def __init__(self, scenario):
        self.sc = scenario
        self.manifest_id = digest({"links": scenario["links"], "flows": scenario["flows"]})
        self.overlay = {lid: "up" for lid in scenario["links"]}
        self.facts = Facts()
        self.clock = 0
        self.queue = sorted(scenario["events"], key=lambda e: (e["t"], PRIORITY[e["kind"]], e["kind"], e["target"]))
        self.log = []
        self.epochs = []
        self.rejected = []

    # -- state ------------------------------------------------------------------------------------
    def effective_digest(self):
        return digest({"manifest": self.manifest_id, "overlay": self.overlay, "assumptions": self.sc.get("assumptions", {})})

    def effective_topology(self):
        return {"links": [[*ends, self.overlay[lid]] for lid, ends in sorted(self.sc["links"].items())]}

    def requests(self):
        d = self.effective_digest()
        return [{"question": f["id"], "digest": d, "engine": ENGINE_VERSION} for f in self.sc["flows"]]

    def answer(self, req):
        """The reference L3 producer: computes from the effective state it was asked about."""
        flow = next(f for f in self.sc["flows"] if f["id"] == req["question"])
        ok = reachable(self.effective_topology(), flow)
        return {**req, "verdict": "PASS" if ok else "FAIL"}

    # -- execution --------------------------------------------------------------------------------
    def run(self, deliver=None, cache=None, stop_at=None):
        """deliver(kernel, requests) -> list of answers in arrival order, or None for synchronous.
        cache: dict keyed by result identity. stop_at: return a checkpoint before applying t >= stop_at."""
        if not self.epochs:
            self._epoch(deliver, cache)
        while self.queue:
            t = self.queue[0]["t"]
            if stop_at is not None and t >= stop_at:
                return self.checkpoint()
            tick = [e for e in self.queue if e["t"] == t]
            self.queue = self.queue[len(tick):]
            self.clock = t
            for e in tick:
                self.facts.write("kernel", "link_state", e["target"], "down" if e["kind"] == "link_down" else "up")
                self.overlay[e["target"]] = "down" if e["kind"] == "link_down" else "up"
                self.log.append(["event", t, e["kind"], e["target"]])
            self._epoch(deliver, cache)
        return None

    def _epoch(self, deliver, cache):
        reqs = self.requests()
        identity = lambda r: (r["question"], r["digest"], r["engine"])
        settled = {}
        for r in reqs:
            if cache is not None and identity(r) in cache:
                settled[r["question"]] = cache[identity(r)]
        pending = [r for r in reqs if r["question"] not in settled]
        arrivals = [self.answer(r) for r in pending] if deliver is None else deliver(self, pending)
        for a in arrivals:
            if a is None:            # deadline reached: the barrier closes
                break
            if not valid_verdict(a.get("verdict")):   # Project Phase 3.2: never settle a malformed answer
                self.rejected.append({"t": self.clock, "question": a.get("question"), "reason": "malformed"})
                continue
            match = next((r for r in pending if identity(r) == identity(a)), None)
            if match is None or a["question"] in settled:
                self.rejected.append({"t": self.clock, "question": a["question"], "reason": "stale-or-unrequested"})
                continue
            settled[a["question"]] = a["verdict"]
            if cache is not None:
                cache[identity(a)] = a["verdict"]
        verdicts = {r["question"]: settled.get(r["question"], "NOT_EVALUATED") for r in reqs}
        for q, v in sorted(verdicts.items()):
            self.facts.write("l3", "flow_verdict", (q, reqs[0]["digest"]), v)
            self.log.append(["eval", self.clock, q, v])
        vs = set(verdicts.values())
        state = "NOT_EVALUATED" if "NOT_EVALUATED" in vs else ("DOWN" if "FAIL" in vs else "UP")
        self.facts.write("f1", "service_state", self.clock, state)
        self.epochs.append({"t": self.clock, "digest": reqs[0]["digest"], "state": state})
        self.log.append(["seal", self.clock, state])

    # -- results, checkpoint, replay -------------------------------------------------------------
    def intervals(self):
        out, horizon = [], self.sc["horizon"]
        for i, ep in enumerate(self.epochs):
            end = self.epochs[i + 1]["t"] if i + 1 < len(self.epochs) else horizon
            if end == ep["t"]:
                continue
            if out and out[-1][2] == ep["state"]:
                out[-1][1] = end
            else:
                out.append([ep["t"], end, ep["state"]])
        return out

    def log_digest(self):
        return digest({"log": self.log, "intervals": self.intervals()})

    def checkpoint(self):
        return json.loads(canon({"clock": self.clock, "overlay": self.overlay, "queue": self.queue,
                                 "log": self.log, "epochs": self.epochs, "manifest": self.manifest_id,
                                 "engine": ENGINE_VERSION}))

    @classmethod
    def resume(cls, scenario, cp):
        if cp["engine"] != ENGINE_VERSION:
            raise RuntimeError("replay refused: pinned engine version unavailable")
        k = cls(scenario)
        if k.manifest_id != cp["manifest"]:
            raise RuntimeError("replay refused: manifest mismatch")
        k.clock, k.overlay, k.queue = cp["clock"], cp["overlay"], cp["queue"]
        k.log, k.epochs = copy.deepcopy(cp["log"]), copy.deepcopy(cp["epochs"])
        return k


def naive_manifest_cache_run(scenario):
    """The Phase 2 counterexample: results keyed by manifest and question only."""
    k = Kernel(scenario)
    cache = {}

    def deliver(kern, pending):
        out = []
        for r in pending:
            key = (r["question"], kern.manifest_id)
            if key not in cache:
                cache[key] = kern.answer(r)["verdict"]
            out.append({**r, "verdict": cache[key]})
        return out
    k.run(deliver=deliver)
    return k
