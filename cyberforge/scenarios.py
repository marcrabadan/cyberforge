"""Contextual defensive exercises derived from immutable snapshots."""
from .core import impact

def build(snapshot, template, target):
    assets=snapshot["assets"]
    asset=next((a for a in assets if a["asset_id"]==target),None)
    if asset is None: raise ValueError("Unknown scenario target")
    result=impact(assets,snapshot["relationships"],[target])
    count=len(result["affected"])
    objectives={
        "patch-storm": "Plan a staged maintenance window; verify dependencies and recovery.",
        "endpoint-containment": "Contain the suspect asset; preserve evidence and validate business continuity.",
        "dmz-outage": "Diagnose dependency impact before restoring the affected service.",
        "phishing-triage": "Preserve the message, validate indicators offline and scope affected accounts.",
        "malware-triage": "Preserve evidence, isolate the suspect asset and validate recovery.",
    }
    return {"target":target,"hostname":asset["hostname"],"zone":asset["zone"],"criticality":asset["criticality"],"objective":objectives[template],
            "simulated_affected":count,"affected":result["affected"],"paths":result["paths"],"assumptions":result["assumptions"]}
