"""ENG-01 reference model: sealed plan, single terminal transition, total verdict function.

Contract (SIMULATION_FIDELITY §5.2 as corrected in Project Phase 3.1):
  * A run's plan is sealed before dispatch: the exact set of checks, each with `gating` and a
    finite universe of question IDs (or a NOT_APPLICABLE proof).
  * A run has exactly one terminal transition, RUNNING -> {COMPLETED, CANCELLED, ERROR}, applied
    by compare-and-set. A later terminal request returns the existing terminal record.
  * Results are accepted only for planned questions, only while the run is RUNNING. A FAIL must
    carry a witness. A non-identical duplicate marks the question CONFLICT.
  * `aggregate()` is the single total verdict function used by API, CLI, reports and webhooks.
  * Project Phase 3.2: a verdict outside QUESTION_VERDICTS (a typo, None, a non-string) is rejected
    at publication. Aggregation is defensive: an invalid stored verdict counts as NOT_EVALUATED and
    an unknown run state as ERROR, so corrupted data can never produce PASS.
"""
from dataclasses import dataclass, field

PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE = "PASS", "FAIL", "UNKNOWN", "NOT_EVALUATED", "NOT_APPLICABLE"
QUESTION_VERDICTS = {PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE}
RUNNING, COMPLETED, CANCELLED, ERROR = "RUNNING", "COMPLETED", "CANCELLED", "ERROR"
TERMINAL_STATES = {COMPLETED, CANCELLED, ERROR}
EXIT_CODES = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2, "INCOMPLETE": 3, "ERROR": 10}


@dataclass(frozen=True)
class Check:
    id: str
    gating: bool
    questions: tuple = ()
    not_applicable_proof: str = ""


@dataclass
class Run:
    plan: tuple
    state: str = RUNNING
    results: dict = field(default_factory=dict)
    conflicts: set = field(default_factory=set)
    log: list = field(default_factory=list)
    sealed: dict = None
    invalid: set = field(default_factory=set)   # stored rows that failed validation

    def planned_questions(self):
        return {q for c in self.plan for q in c.questions}

    # -- events --------------------------------------------------------------------------------
    def publish(self, question, verdict, *, witness=None, coverage=None, digest=None):
        """Accept a question result. Returns 'accepted', 'duplicate' or a rejection reason."""
        if self.state != RUNNING:
            return self._note("rejected:terminal", question)
        if question not in self.planned_questions():
            return self._note("rejected:unplanned", question)
        if not valid_verdict(verdict):
            return self._note("rejected:malformed", question)
        if verdict == FAIL and not witness:
            return self._note("rejected:fail-without-witness", question)
        if verdict == PASS and partial(coverage):
            verdict = NOT_EVALUATED  # partial coverage without a violation is never PASS
        record = (verdict, digest or (verdict, witness, coverage))
        prior = self.results.get(question)
        if prior is not None:
            if prior == record:
                return self._note("duplicate", question)
            self.conflicts.add(question)
            return self._note("conflict", question)
        self.results[question] = record
        return self._note("accepted", question)

    def cancel(self):
        return self._terminal(CANCELLED)

    def finalize(self):
        """Seal the run. Outstanding planned questions become NOT_EVALUATED (budget)."""
        return self._terminal(COMPLETED)

    def system_error(self):
        return self._terminal(ERROR)

    def _terminal(self, state):
        if state not in TERMINAL_STATES:
            return self._note("rejected:invalid-state", None) and None
        if self.state != RUNNING:  # compare-and-set lost: report the existing seal
            self._note(f"terminal-rejected:{state}", None)
            return self.sealed
        self.state = state
        self.sealed = {"state": state, **aggregate(self)}
        self._note(f"terminal:{state}", None)
        return self.sealed

    def _note(self, what, question):
        self.log.append((what, question))
        return what


def valid_verdict(v):
    return isinstance(v, str) and v in QUESTION_VERDICTS


def partial(coverage):
    return coverage is not None and coverage[0] < coverage[1]


def question_verdict(run, q):
    if q in run.conflicts or q in run.invalid:
        return NOT_EVALUATED
    rec = run.results.get(q)
    if not isinstance(rec, tuple) or not rec or not valid_verdict(rec[0]):
        return NOT_EVALUATED   # missing or corrupted: never PASS
    return rec[0]


def check_verdict(run, check):
    if not check.questions:
        return NOT_APPLICABLE if check.not_applicable_proof else NOT_EVALUATED  # 0/0 needs a proof
    vs = [question_verdict(run, q) for q in check.questions]
    if FAIL in vs:
        return FAIL
    if NOT_EVALUATED in vs:
        return NOT_EVALUATED
    if UNKNOWN in vs:
        return UNKNOWN
    if all(v == NOT_APPLICABLE for v in vs):
        return NOT_APPLICABLE
    return PASS


def aggregate(run):
    """Total verdict function. Order matters; the first matching rule wins."""
    checks = {c.id: check_verdict(run, c) for c in run.plan}
    gating = [checks[c.id] for c in run.plan if c.gating]
    if run.state == ERROR or run.state not in (RUNNING, COMPLETED, CANCELLED):
        verdict = "ERROR"   # an unknown state is corrupted data, never a success
    elif FAIL in gating:
        verdict = "FAIL"
    elif run.state == CANCELLED:
        verdict = "INCOMPLETE"
    elif run.state == RUNNING:
        verdict = "INCOMPLETE"  # never reported as final; included for totality
    elif NOT_EVALUATED in gating:
        verdict = "INCOMPLETE"
    elif UNKNOWN in gating:
        verdict = "UNKNOWN"
    elif not gating or all(v == NOT_APPLICABLE for v in gating):
        verdict = "INCOMPLETE"
    else:
        verdict = "PASS"
    return {"aggregate": verdict, "exit_code": EXIT_CODES[verdict], "checks": checks}


def render(sealed, surface):
    """API, CLI, report and webhook all project the same sealed record; none recomputes it."""
    if sealed is None:
        raise ValueError("no terminal record: a non-terminal run has no verdict to render")
    projection = {"aggregate": sealed["aggregate"], "terminal_state": sealed["state"]}
    if surface == "cli":
        projection["exit_code"] = sealed["exit_code"]
    return projection
