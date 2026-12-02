"""Versioned declarative SDK with fixed engine actions, no executable extensions."""
from pydantic import BaseModel,ConfigDict,Field
from typing import Literal
from . import authoring,iac
class Lab(BaseModel):
    model_config=ConfigDict(extra="forbid")
    apiVersion: Literal["cyberforge/v1"]
    kind: Literal["IncidentLab"]
    name: str=Field(pattern=r"^[a-z][a-z0-9-]{2,62}$")
    version: str=Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$",max_length=30)
    scenario: authoring.ScenarioText
    snapshot_id: str=Field(max_length=64)
    target: str=Field(max_length=64)
    evidence: list[str]=Field(default_factory=list,max_length=10)
    authorization_label: str=Field(default="",max_length=200)
    score_weights: dict[Literal["architecture","detection","investigation","containment","recovery","risk"],int]=Field(default_factory=dict,max_length=6)
def parse(text):
    docs=iac.documents(text)
    if len(docs)!=1: raise ValueError("One SDK document required")
    try:
        lab=Lab.model_validate(docs[0])
        authoring.validate(lab.scenario.model_dump())
        if any(not 1<=len(x.strip())<=500 for x in lab.evidence): raise ValueError("Evidence limit")
        if lab.score_weights and (len(lab.score_weights)!=6 or any(not 0<=x<=100 for x in lab.score_weights.values()) or sum(lab.score_weights.values())!=100): raise ValueError("Six dimension weights must total 100")
        return lab.model_dump()
    except ValueError: raise ValueError("Invalid SDK schema") from None

def engine_spec(lab):
    result=authoring.spec(lab["scenario"])|{"sdk_evidence":lab.get("evidence",[]),"sdk_weights":lab.get("score_weights",{})}
    if lab.get("authorization_label"):
        result["actions"].insert(3,"coordinate")
        result.update(gate="coordinate",gate_label=lab["authorization_label"],gate_feedback="The fictional service owner approves the verified recovery plan.")
    return result
