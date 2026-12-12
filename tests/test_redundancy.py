import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge import core,designer,iac,resilience
from cyberforge.api import app

ASSETS="asset_id,type,hostname,zone,criticality\nlb,service,lb,DMZ,5\nw1,server,web-1,DMZ,4\nw2,server,web-2,DMZ,4\napi,application,api,App,5\nsw,switch,switch,Core,5\nother,server,other,Core,2\n"
LINKS="source_id,target_id,relation_type,group\nlb,w1,depends_on,pool\nlb,w2,depends_on,pool\nw1,api,depends_on,\nw2,api,depends_on,\napi,sw,depends_on,\n"

def model():
    assets,errors=core.assets_csv(ASSETS);assert not errors
    rels,errors=core.relations_csv(LINKS,assets);assert not errors,errors
    return assets,rels

class RedundancyEngineTest(unittest.TestCase):
    def test_csv_records_groups_and_stays_backward_compatible(self):
        assets,rels=model()
        self.assertEqual(rels[0],{"source_id":"lb","target_id":"w1","relation_type":"depends_on","group":"pool"})
        self.assertNotIn("group",rels[2])
        legacy,errors=core.relations_csv("source_id,target_id,relation_type\nlb,w1,depends_on\n",assets)
        self.assertEqual((legacy,errors),([{"source_id":"lb","target_id":"w1","relation_type":"depends_on"}],[]))

    def test_csv_rejects_invalid_groups_per_row(self):
        assets,_=model()
        _,errors=core.relations_csv("source_id,target_id,relation_type,group\nlb,w1,depends_on,pool\nw1,api,depends_on,\n",assets)
        self.assertEqual([e["row"] for e in errors],[2]);self.assertIn("at least two",errors[0]["error"])
        _,errors=core.relations_csv("source_id,target_id,relation_type,group\nlb,w1,connects_to,pool\nlb,w2,connects_to,pool\n",assets)
        self.assertEqual(len(errors),2);self.assertIn("only to depends_on",errors[0]["error"])
        _,errors=core.relations_csv("source_id,target_id,relation_type,group\nlb,w1,depends_on,bad group\nlb,w2,depends_on,bad group\n",assets)
        self.assertTrue(all("Invalid redundancy group" in e["error"] for e in errors))

    def test_single_member_failure_is_absorbed_and_reported(self):
        assets,rels=model()
        r=core.impact(assets,rels,["w1"])
        self.assertEqual(r["affected"],["w1"])
        self.assertEqual(r["redundancy"]["reduced"],[{"asset_id":"lb","group":"pool","unavailable":["w1"],"available":["w2"]}])
        self.assertEqual(r["redundancy"]["exhausted"],{})

    def test_group_fails_when_every_member_fails(self):
        assets,rels=model()
        r=core.impact(assets,rels,["w1","w2"])
        self.assertEqual(r["affected"],["lb","w1","w2"])
        self.assertEqual(r["redundancy"]["exhausted"]["lb"],{"group":"pool","members":["w1","w2"]})
        self.assertEqual(r["redundancy"]["reduced"],[])

    def test_shared_prerequisite_defeats_redundancy(self):
        assets,rels=model()
        r=core.impact(assets,rels,["api"])
        self.assertEqual(r["affected"],["api","lb","w1","w2"])
        self.assertEqual(r["paths"]["lb"][0],"api")
        self.assertEqual(core.impact(assets,rels,["sw"])["affected"],["api","lb","sw","w1","w2"])

    def test_mandatory_link_still_fails_dependent_with_group(self):
        assets,rels=model()
        rels=rels+[core.relation("lb","other","depends_on")]
        self.assertIn("lb",core.impact(assets,rels,["other"])["affected"])

    def test_resilience_uses_model_groups_and_what_if_alternatives(self):
        assets,rels=model()
        s={"assets":assets,"relationships":rels,"controls":{}}
        self.assertEqual(resilience.impact(s,["w1"])["affected"],["w1"])
        flat={"assets":assets,"relationships":[{k:v for k,v in r.items() if k!="group"} for r in rels],"controls":{}}
        self.assertEqual(resilience.impact(flat,["w1"])["affected"],["lb","w1"])
        c=resilience.compare(flat,flat,["w1"],[{"dependent":"lb","alternatives":["w1","w2"]}])
        self.assertEqual((c["baseline"]["affected"],c["candidate"]["affected"]),(["lb","w1"],["w1"]))
        with self.assertRaises(ValueError): resilience.impact(s,["w1"],[{"dependent":"lb","alternatives":["w1","w2"]}])
        case={x["failed"]:x for x in resilience.assess(s)["cases"]}
        self.assertEqual(case["w1"]["affected"],1)

    def test_common_mode_rule(self):
        assets,rels=model()
        findings=designer.validate({"assets":assets,"relationships":rels,"controls":{}})["findings"]
        shared=[f for f in findings if f["rule"]=="shared-prerequisite"]
        self.assertEqual(len(shared),1)
        self.assertEqual(shared[0]["asset_id"],"lb");self.assertEqual(shared[0]["severity"],"high")
        self.assertIn("api, sw",shared[0]["evidence"])
        independent=[r for r in rels if r["target_id"]!="api"]
        self.assertFalse([f for f in designer.validate({"assets":assets,"relationships":independent,"controls":{}})["findings"] if f["rule"]=="shared-prerequisite"])

    def test_normalize_and_iac_merge_keep_one_canonical_edge(self):
        assets,rels=model();ids={a["asset_id"] for a in assets}
        out=core.normalize_relations([{**r,"group":r.get("group","")} for r in rels],ids)
        self.assertEqual(out,rels)
        with self.assertRaises(ValueError): core.normalize_relations(rels[:1],ids)
        with self.assertRaises(ValueError): core.normalize_relations(rels+[rels[0]],ids)
        p={"assets":assets,"relationships":rels,"layout":{},"controls":{}}
        iac.apply(p,{"assets":[],"relationships":[{"source_id":"lb","target_id":"w1","relation_type":"depends_on"}]},designer.revision(p))
        self.assertEqual(p["relationships"],rels)

class RedundancyReviewFixesTest(unittest.TestCase):
    def test_what_if_alternatives_never_overwrite_a_model_group(self):
        assets=[{"asset_id":i,"hostname":i,"type":"server","zone":"z","criticality":3} for i in ("s","p","q","u","v")]
        rels=[core.relation("s","p","depends_on","what-if-1"),core.relation("s","q","depends_on","what-if-1"),core.relation("s","u","depends_on"),core.relation("s","v","depends_on")]
        snap={"assets":assets,"relationships":rels,"controls":{}}
        r=resilience.impact(snap,["p","q"],[{"dependent":"s","alternatives":["u","v"]}])
        self.assertIn("s",r["affected"])

    def test_incident_spread_respects_redundancy(self):
        from cyberforge import incidents
        assets=[{"asset_id":i,"hostname":i,"type":"server","zone":"z","criticality":4} for i in ("lb","w1","w2","api")]
        rels=[core.relation("lb","w1","depends_on","pool"),core.relation("lb","w2","depends_on","pool"),core.relation("api","w1","depends_on")]
        run=incidents.start("custom","id","alice","now",snapshot={"assets":assets,"relationships":rels,"controls":{}},target="w1")
        for n in range(4): incidents.decide(run,n,"wait")  # escalation spreads one dependent at revisions 2 and 4
        self.assertIn("api",run["compromised"])
        self.assertNotIn("lb",run["compromised"])

    def test_patch_plan_lists_each_reduced_dependent_once(self):
        from cyberforge import training
        def asset(i,os=""): return {"asset_id":i,"hostname":i,"type":"server","zone":"z","criticality":4,"os":os,"os_version":"1" if os else "","vendor":"","model":"","firmware_version":""}
        assets=[asset("a","DemoOS")]+[asset(i) for i in ("s","x1","x2","y1","y2")]
        # Failing a takes down x1 and y1, so s loses part of two different groups.
        rels=[core.relation("s","x1","depends_on","g1"),core.relation("s","x2","depends_on","g1"),core.relation("s","y1","depends_on","g2"),core.relation("s","y2","depends_on","g2"),core.relation("x1","a","depends_on"),core.relation("y1","a","depends_on")]
        adv=[{"id":"DEMO","component":"os","product":"DemoOS","affected_version":"1","fixed_version":"2","severity":7,"known_exploited":False,"source":"fixture"}]
        plan=training.patch_plan({"assets":assets,"relationships":rels,"advisories":adv,"components":[]})["items"]
        self.assertEqual(len(core.impact(assets,rels,["a"])["redundancy"]["reduced"]),2)
        self.assertEqual(plan[0]["reduced_redundancy"],["s"])
        self.assertEqual(plan[0]["affected_if_offline"],["a","x1","y1"])

    def test_common_mode_budget_reports_truncation(self):
        assets,rels=model()
        out,truncated=designer.common_mode({a["asset_id"]:a for a in assets},rels,budget=1)
        self.assertTrue(truncated)
        out,truncated=designer.common_mode({a["asset_id"]:a for a in assets},rels)
        self.assertFalse(truncated);self.assertEqual(out[0][3],["api","sw"])

class RedundancyApiTest(unittest.TestCase):
    def test_import_simulate_design_and_review(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_PRINCIPALS_JSON":"","CYBERFORGE_OIDC_ISSUER":"","CYBERFORGE_TOKEN":"x"*32}):
            c=TestClient(app,headers={"Authorization":"Bearer "+"x"*32})
            base="/api/projects/"+c.post("/api/projects",json={"name":"Redundancy"}).json()["id"]
            self.assertTrue(c.post(base+"/assets/import",json={"text":ASSETS,"commit":True}).json()["committed"])
            bad=c.post(base+"/relationships/import",json={"text":"source_id,target_id,relation_type,group\nlb,w1,depends_on,pool\n","commit":True,"revision":c.get(base).json()["revision"]}).json()
            self.assertFalse(bad["committed"])
            self.assertTrue(c.post(base+"/relationships/import",json={"text":LINKS,"commit":True,"revision":c.get(base).json()["revision"]}).json()["committed"])
            sid=c.post(base+"/snapshots").json()["id"]
            r=c.post(base+"/simulations",json={"snapshot_id":sid,"failed":["w1"]}).json()
            self.assertEqual(r["affected"],["w1"]);self.assertEqual(r["redundancy"]["reduced"][0]["available"],["w2"])
            design=c.get(base+"/design").json()
            self.assertEqual(design["relationships"][0]["group"],"pool")
            design["relationships"][1]["group"]=""
            self.assertEqual(c.put(base+"/design",json=design).status_code,422)
            design["relationships"][1]["group"]="pool"
            saved=c.put(base+"/design",json=design)
            self.assertEqual(saved.status_code,200)
            self.assertNotIn("group",saved.json()["relationships"][2])
            review=c.get(base+"/architecture-review").json()["findings"]
            self.assertTrue(any(f["rule"]=="shared-prerequisite" for f in review))

if __name__=="__main__": unittest.main()
