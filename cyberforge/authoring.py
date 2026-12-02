"""Reviewable bounded text-only scenario drafts. The model cannot define executable behavior."""
import json
from urllib.request import build_opener, ProxyHandler, Request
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

def provider_ask(prompt,provider):
    url,model,token=provider
    data={"model":model,"stream":False,"format":"json","options":{"num_predict":1200},"messages":[{"role":"system","content":"Return only a fictional defensive training draft in JSON. Do not execute anything or use tools."},{"role":"user","content":prompt}]}
    opener=build_opener(ProxyHandler({}),mentor.NoRedirect())
    req=Request(url,data=json.dumps(data).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+token})
    with opener.open(req,timeout=45) as response:
        raw=response.read(500001)
    if len(raw)>500000: raise ValueError("Provider response exceeds limit")
    answer=json.loads(raw)["message"]["content"]
    if not isinstance(answer,str): raise ValueError("Invalid provider response")
    return {"answer":answer,"model":model}

def generate(topic,sector,ask=None,consent=False,configured=False):
    provider=settings.authoring_provider()
    if provider and not consent: raise ValueError("Explicit consent to send the fictional topic to the configured provider is required")
    if settings.production() and not provider and not configured: raise ValueError("AI authoring is disabled until a trusted provider is configured; use reviewed manual authoring")
    ask=ask or (lambda prompt: provider_ask(prompt,provider)) if provider else (ask or mentor.ask)
    response=ask("Create a fictional defensive tabletop training scenario. Return only a JSON object with string fields title, topic, initial, goal, protect, pressure, and events (exactly two strings). No commands, exploit details, real target names, credentials or executable content. Focus on detection, containment, authorized recovery and business continuity. Topic: "+topic+"; sector: "+sector)
    try: result=validate(json.loads(response["answer"]))
    except (ValueError,TypeError,KeyError) as e: raise ValueError("Model did not return valid scenario JSON; retry or author manually") from e
    return {"draft":result,"provider":response.get("provider","legacy"),"model":response["model"],"review_required":True,"warning":"Untrusted generated draft; review before publishing. Only the typed fictional topic and sector were sent to the configured model."}

def spec(draft):
    return validate(draft)|{"difficulty":"custom","actions":["isolate","preserve","protect","restore","communicate"]}
