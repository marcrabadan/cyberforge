"""Engine contract and static capability registry (ADR-0014; AC-1.21, AC-1.38).

An engine declares a name, a version and the capabilities (check IDs) it answers. The registry is a static
table compiled into the release (no plugin loading, Phase 4 simplification). The orchestrator never calls an
engine directly: ``invoke`` maps every engine failure to ``NOT_EVALUATED (engine-failure: ...)``, never to
PASS or UNKNOWN."""
import threading

class Engine:
    name = "engine"
    version = "0"
    capabilities = frozenset()
    fidelity = "F0"
    assumptions = ()   # what the engine takes as given; listed on report page 1 (AC-1.10)
    def answer(self, check, baseline, candidate, params):
        raise NotImplementedError
    @property
    def digest(self):
        """Identity of the engine build for cache keys (AC-1.32)."""
        return self.name + "@" + self.version

class LogicalEngine(Engine):
    from . import logical as _logical
    name, version, capabilities = _logical.NAME, _logical.VERSION, frozenset(_logical.CAPABILITIES)
    fidelity = "F1"
    assumptions = ("Dependencies are the declared relationships; undeclared dependencies are not inferred.",
                   "Failures are single and total (an asset is UP or DOWN); partial degradation is not modelled.",
                   "Redundancy groups fail over instantly unless a scenario declares a failover timer.")
    def answer(self, check, baseline, candidate, params):
        return self._logical.answer(check, baseline, candidate, params.get("budget"))

class Registry:
    def __init__(self, engines=()):
        self.engines = {}
        self.versions = {}   # every (name, version) ever registered in this process, for pinned runs (AC-1.37)
        for e in engines:
            self.register(e)
    def register(self, engine):
        clash = [c for c in engine.capabilities if self.provider(c) is not None and self.provider(c).name != engine.name]
        if clash:
            raise ValueError("Capability already provided: " + ", ".join(sorted(clash)))
        self.engines[engine.name] = engine
        self.versions[(engine.name, engine.version)] = engine
    def unregister(self, name):
        self.engines.pop(name, None)
    def provider(self, capability):
        return next((e for e in self.engines.values() if capability in e.capabilities), None)
    def resolve(self, capability, pins):
        """The engine a pinned run must use for ``capability``: the pinned version of the engine that provided it
        when the run was planned, even after a newer version was registered. None when that version is gone."""
        for (name, version), engine in self.versions.items():
            if pins.get(name) == version and capability in engine.capabilities:
                return engine
        return None
    def pinned(self):
        """Versions for the run envelope; a run uses these for its whole life (AC-1.37)."""
        return {e.name: e.version for e in self.engines.values()}

DEFAULT = Registry([LogicalEngine()])
FAILURES = {"crash": "engine-failure: crash", "oom": "engine-failure: out of memory", "timeout": "engine-failure: timeout",
            "unavailable": "engine-failure: unavailable", "malformed": "engine-failure: malformed result"}

class EngineUnavailable(Exception):
    pass

def invoke(engine, check, baseline, candidate, params, timeout=None):
    """Call an engine and normalize its answer. Never raises for an engine fault."""
    if engine is None:
        return {"verdict": "NOT_EVALUATED", "evaluated": 0, "total": 0, "reason": "engine not available"}
    def call():
        return engine.answer(check, baseline, candidate, params)
    try:
        r = call() if timeout is None else _bounded(call, timeout)
    except TimeoutError:
        return _failed("timeout")
    except MemoryError:
        return _failed("oom")
    except EngineUnavailable:
        return _failed("unavailable")
    except Exception:
        return _failed("crash")
    if not isinstance(r, dict) or r.get("verdict") not in ("PASS", "FAIL", "UNKNOWN", "NOT_EVALUATED", "NOT_APPLICABLE"):
        return _failed("malformed")
    return r

def _bounded(fn, timeout):
    """Run ``fn`` in a daemon thread and return at the deadline whether or not it finished. A timed-out engine
    is abandoned, never awaited, so the caller's latency is bounded by ``timeout``."""
    box = {}
    def run():
        try:
            box["value"] = fn()
        except BaseException as e:   # re-raised in the caller's thread
            box["error"] = e
    t = threading.Thread(target=run, name="engine-call", daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError
    if "error" in box:
        raise box["error"]
    return box["value"]

def _failed(kind):
    return {"verdict": "NOT_EVALUATED", "evaluated": 0, "total": 0, "reason": FAILURES[kind]}

def conformance(engine, samples):
    """Conformance kit: every declared capability answers each sample with a well-formed result,
    deterministically. Returns a list of problems (empty when the engine conforms)."""
    problems = []
    if not engine.name or not engine.version or not engine.capabilities:
        problems.append("engine must declare name, version and capabilities")
    for cap in sorted(engine.capabilities):
        for baseline, candidate in samples:
            a = invoke(engine, cap, baseline, candidate, {})
            b = invoke(engine, cap, baseline, candidate, {})
            if a != b:
                problems.append(cap + ": not deterministic")
            if a["verdict"] == "NOT_EVALUATED" and str(a.get("reason", "")).startswith("engine-failure"):
                problems.append(cap + ": " + a["reason"])
            if a["verdict"] == "FAIL" and not a.get("witness"):
                problems.append(cap + ": FAIL without witness")
            ev, tot = a.get("evaluated"), a.get("total")
            if type(ev) is not int or type(tot) is not int or not 0 <= ev <= tot:
                problems.append(cap + ": invalid coverage")
    return problems
