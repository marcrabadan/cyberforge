"""SIM-01 reference model: effective-state binding, fact ownership, ordering, stale rejection, replay.

Contract (SIMULATION_ENGINE §5.2 and SIMULATION_FIDELITY §5.2.2 as corrected in Project Phase 3.1):
  * Fact ownership: exactly one producer writes each fact kind (OWNERS). Any other write is refused.
  * Effective-state digest: sha256 over the canonical {manifest_id, operational overlay, assumptions}.
    A link cut changes the digest although the manifest is unchanged.
  * Result identity: (question, effective digest, engine version). A cached or delivered result is
    usable only for a request with the same identity. Reuse across equal identities is correct.
  * Ordering: events at one instant are applied together as one tick, ordered by the content key
    (time, priority, kind, target) -- never by input enumeration or worker arrival order.
  * Barrier: missing answers at the deadline are NOT_EVALUATED. A service is UP only when enough
    providers have every required flow positively confirmed. Late results cannot change a seal.
  * Replay: the canonical log (events, evaluations, intervals) of a cold run, a warm-cache run and a
    checkpoint/resume run are identical.

Project Phase 4 simplification: one synchronous kernel, no inter-step cache except the
identity-keyed one above, intervals half-open [t_i, t_{i+1}).
"""
import copy
import hashlib
import json

from .scope import reachable
from .verdict import FAIL, NOT_APPLICABLE, NOT_EVALUATED, PASS, UNKNOWN, valid_verdict

OWNERS = {"link_state": "kernel", "node_state": "kernel", "flow_verdict": "l3", "service_state": "f1"}
PRIORITY = {"link_down": 10, "link_up": 20}
ENGINE_VERSION = "ref-l3@2"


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
        ids = [f["id"] for f in scenario["flows"]]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate flow identity")
        # By default all flows (including the return direction) serve one provider.
        service = scenario.get("service", {"providers": {"primary": ids}, "min_providers": 1})
        self.providers = {name: tuple(flows) for name, flows in service["providers"].items()}
        self.minimum = service["min_providers"]
        if type(self.minimum) is not int or not 1 <= self.minimum <= len(self.providers):
            raise ValueError("invalid service quorum")
        groups = [frozenset(flows) for flows in self.providers.values()]
        if len(set(groups)) != len(groups):
            raise ValueError("providers need distinct flow evidence")
        if set().union(*groups) != set(ids) or (ids and not all(groups)):
            raise ValueError("provider dependencies must cover the declared flows")
        self.manifest_id = digest({"links": scenario["links"], "flows": scenario["flows"], "service": service})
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
        return {**req, "verdict": NOT_EVALUATED if ok is None else (PASS if ok else FAIL)}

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

    def _accept_answer(self, answer, expected, source):
        question = answer.get("question") if isinstance(answer, dict) else None
        if not isinstance(answer, dict) or not valid_verdict(answer.get("verdict")):
            reason = "malformed"
        elif expected is None or any(answer.get(k) != expected[k] for k in ("question", "digest", "engine")):
            reason = "stale-or-unrequested"
        else:
            return True
        self.rejected.append({"t": self.clock, "question": question, "source": source, "reason": reason})
        return False

    def _service_state(self, answers):
        providers = []
        for flows in self.providers.values():
            values = {answers[q] for q in flows}
            if FAIL in values:
                providers.append("DOWN")
            elif values == {PASS}:
                providers.append("UP")
            elif not values or values.intersection({NOT_EVALUATED, NOT_APPLICABLE}):
                providers.append(NOT_EVALUATED)
            else:
                providers.append(UNKNOWN)
        if providers.count("UP") >= self.minimum:
            return "UP"
        if len(providers) - providers.count("DOWN") < self.minimum:
            return "DOWN"
        return NOT_EVALUATED if NOT_EVALUATED in providers else UNKNOWN

    def _epoch(self, deliver, cache):
        reqs = self.requests()
        state_digest = reqs[0]["digest"] if reqs else self.effective_digest()
        requests = {r["question"]: r for r in reqs}
        keys = {q: (q, r["digest"], r["engine"]) for q, r in requests.items()}
        settled = {}
        if cache is not None:
            for q, key in keys.items():
                if key in cache:
                    if self._accept_answer(cache[key], requests[q], "cache"):
                        settled[q] = cache[key]["verdict"]
                    else:
                        del cache[key]
        pending = [r for r in reqs if r["question"] not in settled]
        arrivals = [self.answer(r) for r in pending] if deliver is None else deliver(self, pending)
        for a in arrivals:
            if a is None:            # deadline reached: the barrier closes
                break
            q = a.get("question") if isinstance(a, dict) else None
            expected = requests.get(q) if isinstance(q, str) and q not in settled else None
            if not self._accept_answer(a, expected, "engine"):
                continue
            settled[q] = a["verdict"]
            if cache is not None:
                cache[keys[q]] = {**expected, "verdict": a["verdict"]}
        verdicts = {q: settled.get(q, NOT_EVALUATED) for q in requests}
        for q, v in sorted(verdicts.items()):
            self.facts.write("l3", "flow_verdict", (q, state_digest), v)
            self.log.append(["eval", self.clock, q, v])
        state = self._service_state(verdicts)
        self.facts.write("f1", "service_state", self.clock, state)
        self.epochs.append({"t": self.clock, "digest": state_digest, "state": state})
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
