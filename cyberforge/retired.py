"""Feature removal per ADR-0013 and MIGRATION_STRATEGY §5.

Release N (stage "deprecated"): the route still works, is hidden in the console, and answers with a
`Deprecation` header and a `Link` to the project export. Release N+1 (stage "gone"): the route answers
410 Gone with the export link and release notes; its code and tests are then deleted.

The stage of each feature is set here, in code, so a release changes it with a reviewed commit."""
import json
import re

RELEASE_NOTES = "docs/roadmap/MIGRATION_STRATEGY.md#5-feature-removal-procedure"
FEATURES = {
    "quick_drills": {"title": "Quick drills", "export": ["labs"], "stage": "deprecated", "decision": "ADR-0013, audit A17"},
    "ai_mentor": {"title": "AI mentor", "export": [], "stage": "deprecated", "decision": "ADR-0013, audit A20"},
    "evidence_triage": {"title": "Email, file and behaviour triage", "export": ["evidence"], "stage": "deprecated", "decision": "ADR-0013, audit A22"},
    "framework_views": {"title": "Compliance framework views", "export": ["control_evidence"], "stage": "deprecated", "decision": "ADR-0013, audit A21"},
}
# Routes of each feature: (method, path pattern). Matched by middleware, so a route keeps answering 410
# after its code is deleted.
ROUTES = {
    "quick_drills": [("GET", r"/api/lab-templates"), ("POST", r"/api/projects/(?P<pid>[^/]+)/labs"),
                     ("GET", r"/api/projects/(?P<pid>[^/]+)/labs/[^/]+"), ("POST", r"/api/projects/(?P<pid>[^/]+)/labs/[^/]+/(answer|stop)")],
    "ai_mentor": [("POST", r"/api/projects/(?P<pid>[^/]+)/mentor")],
    "evidence_triage": [("POST", r"/api/projects/(?P<pid>[^/]+)/evidence"), ("POST", r"/api/projects/(?P<pid>[^/]+)/evidence/behavior")],
    "framework_views": [("GET", r"/api/control-frameworks"), ("GET", r"/api/projects/(?P<pid>[^/]+)/controls"),
                        ("PUT", r"/api/projects/(?P<pid>[^/]+)/controls/[^/]+")],
}
COMPILED = [(f, m, re.compile(p + r"\Z")) for f, rows in ROUTES.items() for m, p in rows]

# Project document fields each export section reads; data stays in the project until it is migrated or deleted.
EXPORTS = {"labs": "labs", "evidence": "evidence", "control_evidence": "control_evidence", "recovery": "recovery"}

def export_link(pid, feature):
    include = ",".join(FEATURES[feature]["export"]) or "none"
    return "/api/projects/" + (pid or "{pid}") + "/export?include=" + include

def match(method, path):
    """(feature, project ID) for a retired route, or None."""
    for feature, m, pattern in COMPILED:
        hit = pattern.match(path)
        if hit and m == method:
            return feature, hit.groupdict().get("pid")
    return None

def gone(feature, pid):
    """Status, headers and body of the 410 answer of release N+1."""
    spec = FEATURES[feature]
    link = export_link(pid, feature) if spec["export"] else None
    body = {"detail": {"message": spec["title"] + " was removed (" + spec["decision"] + ").", "export": link, "release_notes": RELEASE_NOTES}}
    headers = {"Link": "<" + link + ">; rel=\"alternate\"" if link else "<" + RELEASE_NOTES + ">; rel=\"help\""}
    return 410, headers, json.dumps(body).encode()

def deprecation_headers(feature, pid):
    """Headers of release N: the route still answers, with a pointer to the export and the removal notes."""
    spec = FEATURES[feature]
    link = ("<" + export_link(pid, feature) + ">; rel=\"alternate\", " if spec["export"] else "") + "<" + RELEASE_NOTES + ">; rel=\"deprecation\""
    return {"Deprecation": "true", "Link": link}

def export(project, include):
    sections = [] if include == "none" else [x for x in include.split(",") if x] if include else list(EXPORTS)
    unknown = sorted(set(sections) - set(EXPORTS))
    if unknown:
        raise ValueError("Unknown export section: " + ", ".join(unknown) + " (choose from " + ", ".join(sorted(EXPORTS)) + ")")
    return {"schema": "cyberforge/retired-export/v1", "project": project["id"], "name": project["name"],
            "sections": {s: project.get(EXPORTS[s], {} if s == "control_evidence" else []) for s in sections},
            "notes": "Data of features retired under ADR-0013. It stays in the project until the project is migrated or deleted."}
