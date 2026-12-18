"""Opt-in post-practice question selection. No free text crosses the provider boundary."""
import json
import os

from fastapi import HTTPException
from pydantic import Field

from . import ai_providers
from .temporal.sessions import Inputs

QUESTIONS = {
    "evidence": "Which observation could falsify your diagnosis? Name a second source with an independent clock.",
    "change": "Which change would limit impact while preserving a tested way back?",
    "handover": "Who owns the unresolved risk, what is still uncertain and when will you check again?",
    "verification": "Which service check and which data integrity check would prove the recovery?",
}
TOPICS = {
    "diagnosis": ("evidence", "verification"), "root_cause": ("evidence", "change"),
    "logs": ("evidence", "verification"), "correlation": ("evidence", "verification"),
    "security": ("change", "handover"), "resolution": ("verification", "change"),
    "availability": ("verification", "change"), "efficiency": ("change", "evidence"),
    "communication": ("handover", "evidence"), "documentation": ("handover", "verification"),
    "risk": ("handover", "change"),
}


class Request(Inputs):
    provider: str = Field(pattern=r"^[a-z0-9-]{1,40}$")
    consent: bool


def enabled():
    return os.getenv("CYBERFORGE_CASE_COACH") == "1"


def topic(run):
    return next((k for k in run["result"]["next"] if k in TOPICS), "verification")


def select(run, body):
    if not enabled() or run["mode"] != "practice" or run["state"] != "completed":
        raise HTTPException(403, "Coaching requires an enabled, submitted practice session")
    if not body.consent:
        raise HTTPException(422, "Approve sending the displayed competency first")
    try:
        provider = ai_providers.select(run["tenant"], body.provider)
    except ValueError:
        raise HTTPException(403, "Provider unavailable for this tenant") from None
    focus = topic(run)
    keys = TOPICS.get(focus, ("verification", "handover"))
    prompt = ("Select one reflection question for a defensive training exercise. Competency: " + focus +
              ". Reply with one JSON object with only a key named question, whose value is one of " +
              json.dumps({k: QUESTIONS[k] for k in keys}) + " (return the identifier only).")
    try:
        value = json.loads(ai_providers.ask(provider, prompt, json_mode=True)["answer"])
        if not isinstance(value, dict) or set(value) != {"question"} or value["question"] not in keys:
            raise ValueError()
        return {"source": "provider selection", "question": QUESTIONS[value["question"]]}
    except (ValueError, KeyError, TypeError, RuntimeError, OSError, RecursionError):
        return {"source": "local fallback", "question": QUESTIONS[keys[0]]}
