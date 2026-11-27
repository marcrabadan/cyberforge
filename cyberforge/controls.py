"""Evidence-backed internal control checklist; framework themes, not legal determinations."""
THEMES={"NIS2":["incident-response","continuity","access","monitoring"],"DORA":["continuity","incident-response","third-party","monitoring"],"CRA":["vulnerability","secure-change","incident-response"],"ISO 27001":["access","continuity","monitoring","secure-change"],"CIS Controls":["access","monitoring","vulnerability","continuity"],"NIST CSF":["access","monitoring","incident-response","continuity","secure-change","third-party","vulnerability"]}
CONTROLS={"access":"Review privileged access and authentication","continuity":"Demonstrate tested backup and recovery","monitoring":"Demonstrate monitoring coverage and review","incident-response":"Document incident response exercises","third-party":"Document supplier risk review","vulnerability":"Document vulnerability triage and remediation","secure-change":"Document controlled changes and review"}
def report(p,framework):
    if framework not in THEMES: raise ValueError("Unknown framework")
    entries=p.get("control_evidence",{})
    rows=[]
    for key in THEMES[framework]:
        entry=entries.get(key,{})
        rows.append({"control":key,"objective":CONTROLS[key],"status":entry.get("status","unknown"),"evidence":entry.get("evidence",""),"reviewed_by":entry.get("actor",""),"at":entry.get("at",""),"remediation":CONTROLS[key] if entry.get("status")!="reviewed" else "Revalidate periodically"})
    return {"framework":framework,"controls":rows,"reviewed":sum(r["status"]=="reviewed" for r in rows),"limitations":"Illustrative internal themes only, not a clause-level or legal mapping. Reviewed means operator attested, not independently verified or compliant."}
