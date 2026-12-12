"""Increment 0 (trust baseline) acceptance criteria AC-0.1 – AC-0.8, as automated regression tests.

Each test reproduces the audit probe that found the defect (docs/audit/TECHNICAL_DEBT.md, SIMULATION_ACCURACY.md)
and asserts the corrected behaviour."""
import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge import core, correlation, incidents, resilience, retired, training
from cyberforge.api import app

HEADER = "asset_id,type,hostname,zone,criticality\n"

class Client:
    def __enter__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"CYBERFORGE_DB": self.dir.name + "/db", "CYBERFORGE_TOKEN": "x" * 32, "CYBERFORGE_LAB_MODE": "local",
                                           "CYBERFORGE_DATABASE_URL": "", "CYBERFORGE_ENV": "development"})
        self.env.start()
        self.c = TestClient(app, headers={"Authorization": "Bearer " + "x" * 32})
        self.c.__enter__()
        return self
    def __exit__(self, *a):
        self.c.__exit__(*a); self.env.stop(); self.dir.cleanup()
    def project(self, name="p"):
        return "/api/projects/" + self.c.post("/api/projects", json={"name": name}).json()["id"]
    def assets(self, base, text, **kw):
        return self.c.post(base + "/assets/import", json={"text": HEADER + text, "commit": True, **kw})
    def links(self, base, text, revision=None):
        revision = self.c.get(base).json()["revision"] if revision is None else revision
        return self.c.post(base + "/relationships/import", json={"text": "source_id,target_id,relation_type\n" + text, "commit": True, "revision": revision})

class AC01ProspectiveValidation(unittest.TestCase):
    def test_probe_a_retype_rejected_atomically_with_entity_error(self):
        with Client() as t:
            base = t.project()
            self.assertTrue(t.assets(base, "app,service,app,lab,3\nhost,server,host,lab,3\n").json()["committed"])
            self.assertTrue(t.links(base, "app,host,runs_on\n").json()["committed"])
            before = t.c.get(base).json()
            r = t.assets(base, "host,router,host,lab,3\n").json()
            self.assertFalse(r["committed"])
            self.assertEqual(len(r["errors"]), 1)
            e = r["errors"][0]
            self.assertEqual((e["entity"], e["kind"], e["relation_type"], e["row"]), ("app → host", "relationship", "runs_on", 2))
            self.assertIn("host is type router", e["error"])
            after = t.c.get(base).json()
            self.assertEqual(after["assets"], before["assets"])
            self.assertEqual(after["revision"], before["revision"])
            # The project still round-trips through the editor.
            self.assertEqual(t.c.put(base + "/design", json=t.c.get(base + "/design").json()).status_code, 200)
            # And the snapshot still models the workload on a host.
            sid = t.c.post(base + "/snapshots").json()["id"]
            self.assertEqual(t.c.post(base + "/simulations", json={"snapshot_id": sid, "failed": ["host"]}).json()["affected"], ["app", "host"])

    def test_preview_reports_the_same_error_without_writing(self):
        with Client() as t:
            base = t.project()
            t.assets(base, "app,service,app,lab,3\nhost,server,host,lab,3\n"); t.links(base, "app,host,runs_on\n")
            r = t.c.post(base + "/assets/import", json={"text": HEADER + "host,router,host,lab,3\n", "commit": False}).json()
            self.assertFalse(r["committed"]); self.assertEqual(r["errors"][0]["entity"], "app → host")

    def test_model_errors_name_each_entity(self):
        assets = [{"asset_id": "a", "type": "service"}, {"asset_id": "r", "type": "router"}, {"asset_id": "s", "type": "server"}]
        rels = [core.relation("a", "r", "runs_on"), core.relation("a", "s", "attached_to"), core.relation("a", "ghost", "depends_on")]
        errors = core.model_errors(assets, rels)
        self.assertEqual([e["entity"] for e in errors], ["a → ghost"])
        errors = core.model_errors(assets, rels[:2])
        self.assertEqual(sorted(e["entity"] for e in errors), ["a → r", "a → s"])
        self.assertEqual(core.model_errors(assets, []), [])

class AC02RevisionCheckedRelationshipImport(unittest.TestCase):
    def test_stale_or_missing_revision_is_409_and_unchanged(self):
        with Client() as t:
            base = t.project()
            t.assets(base, "a,server,a,z,3\nb,server,b,z,3\nc,server,c,z,3\n")
            stale = t.c.get(base).json()["revision"]
            self.assertTrue(t.links(base, "a,b,depends_on\n", stale).json()["committed"])
            before = t.c.get(base).json()
            for revision in (stale, ""):
                r = t.links(base, "a,c,depends_on\n", revision)
                self.assertEqual(r.status_code, 409, revision)
                after = t.c.get(base).json()
                self.assertEqual(after["relationships"], before["relationships"])
                self.assertEqual(after["revision"], before["revision"])
            # A preview needs no revision and returns the one to commit with.
            preview = t.c.post(base + "/relationships/import", json={"text": "source_id,target_id,relation_type\na,c,depends_on\n"}).json()
            self.assertFalse(preview["committed"]); self.assertEqual(preview["revision"], before["revision"])
            self.assertTrue(t.links(base, "a,c,depends_on\n", preview["revision"]).json()["committed"])

    def test_stale_asset_import_with_revision_is_409(self):
        with Client() as t:
            base = t.project()
            t.assets(base, "a,server,a,z,3\n")
            old = t.c.get(base).json()["revision"]
            t.assets(base, "b,server,b,z,3\n")
            self.assertEqual(t.assets(base, "c,server,c,z,3\n", revision=old).status_code, 409)

class AC03PatchQueue(unittest.TestCase):
    def probe_b(self):
        def asset(i):
            return dict(asset_id=i, type="server", hostname=i, zone="lab", criticality=4, software="Example", software_version="1")
        assets = [asset(f"a{i:03}") for i in range(501)]
        dep = core.relation("a000", "a500", "depends_on")
        adv = dict(id="fixture", component="software", product="Example", affected_version="1", fixed_version="2", severity=6, known_exploited=False, source="fixture")
        return dict(assets=assets, relationships=[dep], advisories=[adv])

    def test_probe_b_full_ranking_before_paging(self):
        p = self.probe_b()
        self.assertEqual(len(correlation.findings(p)), 501)
        plan = training.patch_plan(p, "blast_radius", 0, 10)
        self.assertEqual(plan["total"], 501)
        self.assertEqual(plan["items"][0]["asset_id"], "a500")
        self.assertEqual(plan["items"][0]["critical_affected"], ["a000", "a500"])
        self.assertEqual(len(plan["items"]), 10)
        by_score = training.patch_plan(p)
        self.assertEqual(by_score["total"], 501)
        # Equal scores: ties are broken by critical dependents, so a500 also leads the score order.
        self.assertEqual(by_score["items"][0]["asset_id"], "a500")
        self.assertEqual(len(training.patch_plan(p, "score", 500, 500)["items"]), 1)

    def test_api_pages_and_envelope(self):
        with Client() as t:
            base = t.project()
            t.c.post(base + "/assets/import", json={"text": "asset_id,type,hostname,zone,criticality,software,software_version\na,server,a,z,4,Example,1\nb,server,b,z,4,Example,1\n", "commit": True})
            t.links(base, "a,b,depends_on\n")
            t.c.put(base + "/advisories", json={"items": [{"id": "X", "component": "software", "product": "Example", "affected_version": "1", "severity": 5, "source": "fixture"}]})
            r = t.c.get(base + "/patch-plan?sort=blast_radius&limit=1").json()
            self.assertEqual((r["total"], len(r["items"]), r["items"][0]["asset_id"]), (2, 1, "b"))
            self.assertEqual(r["envelope"]["fidelity"]["service.impact"], "F1")
            self.assertEqual(t.c.get(base + "/patch-plan?limit=0").status_code, 422)
            # Software evidence is an input too: a new component changes the envelope's inputs digest.
            before = r["envelope"]["inputs_digest"]
            t.c.post(base + "/components/import", json={"text": "asset_id,ecosystem,name,version,public\na,Application,Other,2,false\n", "commit": True})
            self.assertNotEqual(t.c.get(base + "/patch-plan?sort=blast_radius&limit=1").json()["envelope"]["inputs_digest"], before)

class AC04EvidencePrecedence(unittest.TestCase):
    def test_unknown_version_plus_exact_component_is_candidate_with_both_observations(self):
        asset = {"asset_id": "h", "type": "server", "hostname": "h", "zone": "z", "criticality": 3, "software": "Example", "software_version": ""}
        adv = {"id": "ADV-1", "component": "software", "product": "Example", "affected_version": "1.2", "fixed_version": "1.3", "severity": 7, "known_exploited": False, "source": "fixture"}
        comp = {"asset_id": "h", "ecosystem": "Application", "name": "Example", "version": "1.2", "public": False}
        found = correlation.findings({"assets": [asset], "advisories": [adv], "components": [comp]})
        self.assertEqual(len(found), 1)
        f = found[0]
        self.assertEqual((f["status"], f["version"]), ("candidate", "1.2"))
        self.assertEqual([(o["basis"], o["status"], o["version"]) for o in f["observations"]],
                         [("asset.software", "unknown_version", ""), ("component", "candidate", "1.2")])
        # Without the component, the weaker finding remains.
        only = correlation.findings({"assets": [asset], "advisories": [adv], "components": []})
        self.assertEqual(only[0]["status"], "unknown_version")

    def test_version_range_rejected_at_import(self):
        with Client() as t:
            base = t.project()
            item = {"id": "R", "component": "software", "product": "Example", "severity": 5, "source": "fixture"}
            for bad in ("<2.0", ">=1.0,<2.0", "1.x", "^1.2", "vers:pypi/<2"):
                r = t.c.put(base + "/advisories", json={"items": [item | {"affected_version": bad}]})
                self.assertEqual(r.status_code, 422, bad)
                self.assertIn("ranges", str(r.json()["detail"]))
            self.assertEqual(t.c.put(base + "/advisories", json={"items": [item | {"affected_version": "1.0.0-rc.1"}]}).status_code, 200)

class AC05HistoricalSimulation(unittest.TestCase):
    def test_result_carries_the_snapshot_model_after_edits(self):
        with Client() as t:
            base = t.project()
            t.assets(base, "app,service,HistoricApp,OldZone,5\ndb,database,Data,DataZone,5\n")
            t.links(base, "app,db,depends_on\n")
            sid = t.c.post(base + "/snapshots").json()["id"]
            design = t.c.get(base + "/design").json()
            for a in design["assets"]:
                if a["asset_id"] == "app": a.update(hostname="CurrentApp", criticality=1, zone="NewZone")
            design["relationships"] = []
            self.assertEqual(t.c.put(base + "/design", json=design).status_code, 200)
            sim = t.c.post(base + "/simulations", json={"snapshot_id": sid, "failed": ["db"]}).json()
            for r in (sim, t.c.get(base + "/simulations/" + sim["id"]).json()):
                app_asset = next(a for a in r["model"]["assets"] if a["asset_id"] == "app")
                self.assertEqual((app_asset["hostname"], app_asset["criticality"], app_asset["zone"]), ("HistoricApp", 5, "OldZone"))
                self.assertEqual(r["model"]["relationships"], [core.relation("app", "db", "depends_on")])
                self.assertEqual(r["model_status"], "historical")
                self.assertEqual(r["envelope"]["inputs"]["snapshot_digest"], r["snapshot_digest"])
            project = t.c.get(base).json()
            snap = next(s for s in project["snapshots"] if s["id"] == sid)
            self.assertNotEqual(snap["digest"], project["model_digest"])
            self.assertEqual(t.c.get(base + "/simulations").json()[0]["id"], sim["id"])
            self.assertEqual(t.c.get(base + "/simulations/missing").status_code, 404)

    def test_layout_only_change_keeps_snapshot_current(self):
        with Client() as t:
            base = t.project()
            t.assets(base, "a,server,a,z,3\n")
            sid = t.c.post(base + "/snapshots").json()["id"]
            design = t.c.get(base + "/design").json(); design["layout"] = {"a": {"x": 10, "y": 20}}
            t.c.put(base + "/design", json=design)
            project = t.c.get(base).json()
            self.assertEqual(next(s for s in project["snapshots"] if s["id"] == sid)["digest"], project["model_digest"])

class AC06NoCompositeScore(unittest.TestCase):
    def snapshot(self):
        assets = [{"asset_id": i, "type": "server", "hostname": i, "zone": "z", "criticality": c} for i, c in (("a", 5), ("b", 3), ("c", 2))]
        return {"assets": assets, "relationships": [core.relation("a", "b", "depends_on")], "controls": {"a": {"backup": "yes"}}}

    def test_assessment_reports_parts_with_units(self):
        r = resilience.assess(self.snapshot())
        self.assertNotIn("score", r)
        m = r["mean_availability_basis"]
        # Failing a: 5 down (5 of 10 up); b: a and b down (2 up); c: 8 up. 15 of 30.
        self.assertEqual((m["numerator"], m["denominator"], m["percent"]), (15, 30, 50))
        self.assertIn("criticality-weighted", m["unit"])
        case = next(c for c in r["cases"] if c["failed"] == "b")
        self.assertEqual((case["availability_basis"]["numerator"], case["availability_basis"]["denominator"]), (2, 10))
        self.assertIn("never combined", r["method"])

    def test_api_and_compare(self):
        with Client() as t:
            base = t.project()
            t.assets(base, "a,server,a,z,5\nb,server,b,z,3\n")
            sid = t.c.post(base + "/snapshots").json()["id"]
            r = t.c.get(base + "/resilience/" + sid).json()
            self.assertNotIn("score", r); self.assertEqual(r["envelope"]["analysis"], "resilience_assessment")
            c = t.c.post(base + "/architecture-compare", json={"baseline": sid, "candidate": sid, "failed": ["b"]}).json()
            self.assertEqual(c["baseline"]["availability_basis"]["denominator"], 8)
            self.assertEqual(c["envelope"]["inputs"]["baseline"]["snapshot_id"], sid)

class AC07DerivedIncidentEvents(unittest.TestCase):
    def assets(self, n):
        return [{"asset_id": i, "type": "server", "hostname": "host-" + i, "zone": "z", "criticality": 3} for i in "ab"[:n]]

    def test_one_asset_custom_incident_has_no_dependent_event(self):
        run = incidents.start("custom", "solo", "auditor", "now", {"assets": self.assets(1), "relationships": []}, "a")
        incidents.decide(run, 0, "wait")
        text = " ".join(e["event"] for e in run["timeline"])
        self.assertNotIn("dependent", text.lower())
        self.assertNotIn("degraded", text.lower())

    def test_two_asset_case_names_the_dependent(self):
        run = incidents.start("custom", "pair", "auditor", "now", {"assets": self.assets(2), "relationships": [core.relation("b", "a", "depends_on")]}, "a")
        incidents.decide(run, 0, "wait")
        derived = [e for e in run["timeline"] if e.get("derived")]
        self.assertEqual(len(derived), 1)
        self.assertEqual(derived[0]["asset"], "b")
        self.assertIn("host-b", derived[0]["event"])

    def test_authored_follow_up_is_labelled_as_prompt(self):
        run = incidents.start("custom", "solo", "auditor", "now", {"assets": self.assets(1), "relationships": []}, "a")
        for step in range(3): incidents.decide(run, step, "wait")
        prompts = [e for e in run["timeline"] if e.get("category") == "prompt"]
        self.assertEqual(len(prompts), 1); self.assertTrue(prompts[0]["authored"])

    def test_catalogue_scenarios_unchanged(self):
        run = incidents.start("black-horizon", "x", "a", "now")
        incidents.decide(run, 0, "wait")
        self.assertIn(incidents.CATALOG["black-horizon"]["events"][0], [e["event"] for e in run["timeline"]])

class AC08RetiredFeatures(unittest.TestCase):
    ROUTES = [("get", "/api/lab-templates", None, "quick_drills"), ("post", "{base}/mentor", {"question": "q"}, "ai_mentor"),
              ("post", "{base}/evidence/behavior", {"events": []}, "evidence_triage"), ("get", "/api/control-frameworks", None, "framework_views"),
              ("get", "{base}/controls", None, "framework_views")]

    def test_release_n_deprecation_headers_and_export(self):
        with Client() as t:
            base = t.project()
            for method, path, body, feature in self.ROUTES:
                r = getattr(t.c, method)(path.format(base=base), **({"json": body} if body is not None else {}))
                self.assertNotEqual(r.status_code, 410, path)
                self.assertEqual(r.headers.get("Deprecation"), "true", path)
                self.assertIn("MIGRATION_STRATEGY", r.headers["Link"])
            r = t.c.get("/api/lab-templates")
            self.assertIn("/export?include=labs", r.headers["Link"])
            export = t.c.get(base + "/export?include=labs,evidence,control_evidence").json()
            self.assertEqual(set(export["sections"]), {"labs", "evidence", "control_evidence"})
            self.assertEqual(t.c.get(base + "/export?include=none").json()["sections"], {})
            self.assertEqual(t.c.get(base + "/export?include=secrets").status_code, 422)
            # Routes that are not retired carry no deprecation header.
            self.assertNotIn("Deprecation", t.c.get(base).headers)

    def test_release_n_plus_1_answers_410_with_export_link(self):
        with Client() as t:
            base = t.project()
            stages = {f: dict(spec, stage="gone") for f, spec in retired.FEATURES.items()}
            with patch.dict(retired.FEATURES, stages):
                for method, path, body, feature in self.ROUTES + [("post", "{base}/labs", {"template": "x"}, "quick_drills")]:
                    r = getattr(t.c, method)(path.format(base=base), **({"json": body} if body is not None else {}))
                    self.assertEqual(r.status_code, 410, path)
                    detail = r.json()["detail"]
                    self.assertIn("removed", detail["message"])
                    self.assertIn("MIGRATION_STRATEGY", detail["release_notes"])
                    if retired.FEATURES[feature]["export"]:
                        self.assertTrue(detail["export"].startswith(base + "/export?include=") or detail["export"].startswith("/api/projects/{pid}/export"), path)
                    self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
                # Data stays exportable after removal.
                self.assertEqual(t.c.get(base + "/export?include=labs").status_code, 200)
                # The console still loads without the drill catalogue.
                self.assertEqual(t.c.get("/").status_code, 200)

if __name__ == "__main__":
    unittest.main()
