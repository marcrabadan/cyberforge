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
from typing import NamedTuple

PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE = "PASS", "FAIL", "UNKNOWN", "NOT_EVALUATED", "NOT_APPLICABLE"
QUESTION_VERDICTS = {PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE}
RUNNING, COMPLETED, CANCELLED, ERROR = "RUNNING", "COMPLETED", "CANCELLED", "ERROR"
TERMINAL_STATES = {COMPLETED, CANCELLED, ERROR}
EXIT_CODES = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2, "INCOMPLETE": 3, "ERROR": 10}


@dataclass(frozen=True)
class Question:
    id: str
    total: int = 1
    scope_proof: str | None = None

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("question needs an identity")
        if type(self.total) is not int or not 0 <= self.total <= 2**63 - 1:
            raise ValueError("invalid planned cardinality")
        if self.scope_proof is not None and (self.total != 0 or not nonempty_text(self.scope_proof)):
            raise ValueError("a scope proof must identify a planned empty scope")


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


@dataclass(frozen=True)
class Check:
    id: str
    gating: bool
    questions: tuple = ()
    not_applicable_proof: str = ""

    def __post_init__(self):
        # A plain question ID in existing plans denotes one atomic evaluation.
        object.__setattr__(self, "questions", tuple(
            Question(q) if isinstance(q, str) else q for q in self.questions))

    @classmethod
    def from_spec(cls, spec):
        questions = tuple(Question(**q) if isinstance(q, dict) else q for q in spec["questions"])
        return cls(spec["id"], spec["gating"], questions,
                   spec.get("not_applicable_proof", spec.get("na", "")))


class Result(NamedTuple):
    verdict: str
    digest: str | None
    witness: str | None
    evaluated: int
    total: int
    scope_proof: str | None

    def effective(self, question):
        """Validate both at publication and when reading persisted evidence to seal."""
        if not valid_verdict(self.verdict) or (self.digest is not None and not nonempty_text(self.digest)):
            raise ValueError("rejected:malformed")
        if self.witness is not None and not isinstance(self.witness, str):
            raise ValueError("rejected:malformed")
        if (type(self.evaluated) is not int or type(self.total) is not int
                or not 0 <= self.evaluated <= self.total or self.total != question.total):
            raise ValueError("rejected:invalid-coverage")
        if self.verdict == NOT_APPLICABLE:
            if self.total or not nonempty_text(self.scope_proof) or self.scope_proof != question.scope_proof:
                raise ValueError("rejected:unproven-scope")
        elif self.scope_proof is not None:
            raise ValueError("rejected:unproven-scope")
        if self.verdict == FAIL and not nonempty_text(self.witness):
            raise ValueError("rejected:fail-without-witness")
        if self.verdict == FAIL and self.evaluated == 0:
            raise ValueError("rejected:invalid-coverage")
        if self.verdict == PASS:
            if self.total == 0:
                raise ValueError("rejected:invalid-coverage")
            if self.evaluated < self.total:
                return NOT_EVALUATED
        return self.verdict

    @classmethod
    def from_publication(cls, question, verdict, digest, witness, coverage, scope_proof):
        if coverage is None:
            # Only an atomic answer can witness its entire universe implicitly.
            evaluated = int(question.total == 1 and verdict in (PASS, FAIL))
            coverage = (evaluated, question.total)
        if not isinstance(coverage, (tuple, list)) or len(coverage) != 2:
            raise ValueError("rejected:invalid-coverage")
        record = cls(verdict, digest, witness, *coverage, scope_proof)
        return record._replace(verdict=record.effective(question))


@dataclass
class Run:
    plan: tuple
    state: str = RUNNING
    results: dict = field(default_factory=dict)
    conflicts: set = field(default_factory=set)
    log: list = field(default_factory=list)
    sealed: dict = None

    def __post_init__(self):
        self.plan = tuple(self.plan)
        self._questions = {}
        seen_checks = set()
        for check in self.plan:
            if check.id in seen_checks:
                raise ValueError("duplicate check identity")
            seen_checks.add(check.id)
            for question in check.questions:
                if self._questions.setdefault(question.id, question) != question:
                    raise ValueError("one question identity has conflicting planned scopes")

    def planned_questions(self):
        return set(self._questions)

    # -- events --------------------------------------------------------------------------------
    def publish(self, question, verdict, *, witness=None, coverage=None, digest=None, scope_proof=None):
        """Accept a question result. Returns 'accepted', 'duplicate' or a rejection reason."""
        if self.state != RUNNING:
            return self._note("rejected:terminal", question)
        scope = self._questions.get(question) if isinstance(question, str) else None
        if scope is None:
            return self._note("rejected:unplanned", question)
        try:
            record = Result.from_publication(scope, verdict, digest, witness, coverage, scope_proof)
        except ValueError as exc:
            return self._note(str(exc), question)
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


def question_verdict(run, q):
    if q.id in run.conflicts:
        return NOT_EVALUATED
    record = run.results.get(q.id)
    if not isinstance(record, Result):
        return NOT_EVALUATED
    try:
        return record.effective(q)
    except ValueError:
        return NOT_EVALUATED


def check_verdict(run, check):
    if not check.questions:
        return NOT_APPLICABLE if nonempty_text(check.not_applicable_proof) else NOT_EVALUATED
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
