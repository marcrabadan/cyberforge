"""Total verdict function (contract C1) for sealed run plans. Product implementation; the
Project Phase 3.1 diagnostic model and its frozen truth table are the oracle for it.

Question verdicts: PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE.
Aggregate, first match wins: ERROR > gating FAIL > CANCELLED/RUNNING (INCOMPLETE) > gating
NOT_EVALUATED (INCOMPLETE) > gating UNKNOWN > nothing gating evaluated (INCOMPLETE) > PASS.
"""
PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE = "PASS", "FAIL", "UNKNOWN", "NOT_EVALUATED", "NOT_APPLICABLE"
VERDICTS = {PASS, FAIL, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE}
EXIT = {"PASS": 0, "FAIL": 1, "UNKNOWN": 2, "INCOMPLETE": 3, "ERROR": 10}


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def validate_plan(plan):
    """plan = [{"id", "gating", "questions": [{"id", "total", "scope_proof"?}], "not_applicable_proof"?}]"""
    checks, questions = set(), {}
    for ch in plan:
        if not _text(ch.get("id")) or ch["id"] in checks or not isinstance(ch.get("gating"), bool):
            raise ValueError("invalid or duplicate check")
        checks.add(ch["id"])
        for q in ch.get("questions", []):
            if isinstance(q, str):
                q = {"id": q}
            if not _text(q.get("id")) or type(q.get("total", 1)) is not int or q.get("total", 1) < 0:
                raise ValueError("invalid question")
            q = {"id": q["id"], "total": q.get("total", 1), "scope_proof": q.get("scope_proof")}
            if q["scope_proof"] is not None and (q["total"] != 0 or not _text(q["scope_proof"])):
                raise ValueError("a scope proof must identify a planned empty scope")
            if questions.setdefault(q["id"], q) != q:
                raise ValueError("conflicting question scopes")
    return questions


def effective(q, r):
    """Validate a stored or published result against its planned question; raises ValueError."""
    v, ev, tot = r.get("verdict"), r.get("evaluated"), r.get("total")
    if v not in VERDICTS:
        raise ValueError("rejected:malformed")
    if r.get("witness") is not None and not isinstance(r.get("witness"), str):
        raise ValueError("rejected:malformed")
    if type(ev) is not int or type(tot) is not int or not 0 <= ev <= tot or tot != q["total"]:
        raise ValueError("rejected:invalid-coverage")
    if v == NOT_APPLICABLE:
        if tot or not _text(r.get("scope_proof")) or r.get("scope_proof") != q["scope_proof"]:
            raise ValueError("rejected:unproven-scope")
    elif r.get("scope_proof") is not None:
        raise ValueError("rejected:unproven-scope")
    if v == FAIL and (not _text(r.get("witness")) or ev == 0):
        raise ValueError("rejected:fail-without-witness")
    if v == PASS:
        if tot == 0:
            raise ValueError("rejected:invalid-coverage")
        if ev < tot:
            return NOT_EVALUATED
    return v


def check_verdict(check, results, conflicts, questions):
    qs = [q if isinstance(q, dict) else {"id": q} for q in check.get("questions", [])]
    if not qs:
        return NOT_APPLICABLE if _text(check.get("not_applicable_proof")) else NOT_EVALUATED
    vs = []
    for q in qs:
        qid = q["id"]
        if qid in conflicts or qid not in results:
            vs.append(NOT_EVALUATED); continue
        try:
            vs.append(effective(questions[qid], results[qid]))
        except ValueError:
            vs.append(NOT_EVALUATED)
    if FAIL in vs:
        return FAIL
    if NOT_EVALUATED in vs:
        return NOT_EVALUATED
    if UNKNOWN in vs:
        return UNKNOWN
    if all(v == NOT_APPLICABLE for v in vs):
        return NOT_APPLICABLE
    return PASS


def aggregate(plan, state, results, conflicts):
    questions = validate_plan(plan)
    checks = {c["id"]: check_verdict(c, results, conflicts, questions) for c in plan}
    gating = [checks[c["id"]] for c in plan if c["gating"]]
    if state not in ("RUNNING", "COMPLETED", "CANCELLED") or state == "ERROR":
        agg = "ERROR"
    elif FAIL in gating:
        agg = "FAIL"
    elif state in ("CANCELLED", "RUNNING"):
        agg = "INCOMPLETE"
    elif NOT_EVALUATED in gating:
        agg = "INCOMPLETE"
    elif UNKNOWN in gating:
        agg = "UNKNOWN"
    elif not gating or all(v == NOT_APPLICABLE for v in gating):
        agg = "INCOMPLETE"
    else:
        agg = "PASS"
    return {"aggregate": agg, "exit_code": EXIT[agg], "checks": checks}


def project(sealed, surface):
    """Every surface renders the sealed record; none recomputes it."""
    if sealed is None:
        raise ValueError("no terminal record")
    out = {"aggregate": sealed["aggregate"], "terminal_state": sealed["state"], "checks": sealed["checks"]}
    if surface == "cli":
        out["exit_code"] = sealed["exit_code"]
    if surface == "report":
        out["lines"] = [f"{k}: {v}" for k, v in sorted(sealed["checks"].items())]
    return out
