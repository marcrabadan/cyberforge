"""Evidence-backed internal control checklist; framework themes, not legal determinations."""
THEMES={"NIS2":["incident-response","continuity","access","monitoring"],"DORA":["continuity","incident-response","third-party","monitoring"],"CRA":["vulnerability","secure-change","incident-response"],"ISO 27001":["access","continuity","monitoring","secure-change"],"CIS Controls":["access","monitoring","vulnerability","continuity"],"NIST CSF":["access","monitoring","incident-response","continuity","secure-change","third-party","vulnerability"]}
CONTROLS={"access":"Review privileged access and authentication","continuity":"Demonstrate tested backup and recovery","monitoring":"Demonstrate monitoring coverage and review","incident-response":"Document incident response exercises","third-party":"Document supplier risk review","vulnerability":"Document vulnerability triage and remediation","secure-change":"Document controlled changes and review"}
# Curated related references, not an assertion of coverage/equivalence.
REFERENCES={
 "NIS2":{"url":"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32022L2555","edition":"Directive (EU) 2022/2555","refs":{"incident-response":"Article 21(2)(b)","continuity":"Article 21(2)(c)","access":"Article 21(2)(i), (j)","monitoring":"Article 21(2)(b), (f)"}},
 "DORA":{"url":"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32022R2554","edition":"Regulation (EU) 2022/2554","refs":{"continuity":"Articles 11–12","incident-response":"Article 17","third-party":"Article 28","monitoring":"Article 10"}},
 "CRA":{"url":"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32024R2847","edition":"Regulation (EU) 2024/2847","refs":{"vulnerability":"Annex I, Part II","secure-change":"Annex I, Parts I–II","incident-response":"Article 14; Annex I, Part II"}},
 "ISO 27001":{"url":"https://www.iso.org/standard/27001","edition":"ISO/IEC 27001:2022","refs":{}},
 "CIS Controls":{"url":"https://www.cisecurity.org/controls/cis-controls-list","edition":"CIS Controls v8.1","refs":{"access":"Controls 5–6","monitoring":"Controls 8, 13","vulnerability":"Control 7","continuity":"Control 11"}},
 "NIST CSF":{"url":"https://www.nist.gov/cyberframework","edition":"NIST CSF 2.0","refs":{"access":"PR.AA","monitoring":"DE.CM","incident-response":"RS.MA","continuity":"PR.IR, RC.RP","secure-change":"PR.PS","third-party":"GV.SC","vulnerability":"ID.RA, PR.PS"}}
}
def report(p,framework):
    if framework not in THEMES: raise ValueError("Unknown framework")
    entries=p.get("control_evidence",{})
    reference=REFERENCES[framework]
    rows=[]
    for key in THEMES[framework]:
        entry=entries.get(key,{})
        rows.append({"control":key,"reference":reference["refs"].get(key,"Review licensed standard; no clause mapping supplied"),"objective":CONTROLS[key],"status":entry.get("status","unknown"),"evidence":entry.get("evidence",""),"reviewed_by":entry.get("actor",""),"at":entry.get("at",""),"remediation":CONTROLS[key] if entry.get("status")!="reviewed" else "Revalidate periodically"})
    return {"framework":framework,"edition":reference["edition"],"source_url":reference["url"],"controls":rows,"reviewed":sum(r["status"]=="reviewed" for r in rows),"limitations":"Selected related references only, not a complete clause-level coverage or legal mapping. Reviewed means operator attested, not independently verified or compliant."}
