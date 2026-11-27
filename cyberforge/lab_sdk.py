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
def parse(text):
    docs=iac.documents(text)
    if len(docs)!=1: raise ValueError("One SDK document required")
    try:
        lab=Lab.model_validate(docs[0])
        authoring.validate(lab.scenario.model_dump())
        return lab.model_dump()
    except ValueError: raise ValueError("Invalid SDK schema") from None
