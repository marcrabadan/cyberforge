"""Reviewable bounded text-only scenario drafts. The model cannot define executable behavior."""
import json
from pydantic import BaseModel, ConfigDict, Field
from . import mentor,settings

class ScenarioText(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    title: str=Field(min_length=3,max_length=100)
    topic: str=Field(min_length=3,max_length=120)
    initial: str=Field(min_length=10,max_length=1000)
    events: list[str]=Field(min_length=2,max_length=2)
    goal: str=Field(min_length=10,max_length=500)
    protect: str=Field(min_length=10,max_length=200)
    pressure: str=Field(min_length=10,max_length=400)

def validate(value):
    draft=ScenarioText.model_validate(value)
    if any(not 10<=len(e.strip())<=500 for e in draft.events): raise ValueError("Events must be 10–500 characters")
    return draft.model_dump()

def generate(topic,sector,ask=None):
    if settings.production(): raise ValueError("AI authoring is disabled in production; use reviewed manual authoring")
    ask=ask or mentor.ask
    response=ask("Create a fictional defensive tabletop training scenario. Return only a JSON object with string fields title, topic, initial, goal, protect, pressure, and events (exactly two strings). No commands, exploit details, real target names, credentials or executable content. Focus on detection, containment, authorized recovery and business continuity. Topic: "+topic+"; sector: "+sector)
    try: result=validate(json.loads(response["answer"]))
    except (ValueError,TypeError,KeyError) as e: raise ValueError("Model did not return valid scenario JSON; retry or author manually") from e
    return {"draft":result,"model":response["model"],"review_required":True,"warning":"Untrusted generated draft; review before publishing. Only typed topic and sector were sent to local Ollama."}

def spec(draft):
    return validate(draft)|{"difficulty":"custom","actions":["isolate","preserve","protect","restore","communicate"]}
