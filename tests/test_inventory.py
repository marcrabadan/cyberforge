"""Deep inventory: asset attributes, placement (runs_on), network attachment and their cascades."""
import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from cyberforge import core,designer
from cyberforge.api import app

def asset(i,kind,**extra): return core.validate_asset({"asset_id":i,"type":kind,"hostname":i,"zone":"z","criticality":4,**extra})
def link(s,t,kind,group=""): return core.relation(s,t,kind,group)

class AssetValidationTest(unittest.TestCase):
    def test_new_fields_are_validated_and_normalized(self):
        seg=asset("net","network_segment",ip_address="10.0.20.7/24",vlan="20",environment="Production")
        self.assertEqual((seg["ip_address"],seg["vlan"],seg["environment"]),("10.0.20.0/24","20","production"))
        self.assertEqual(asset("vm","virtual_machine",ip_address="2001:db8::5")["ip_address"],"2001:db8::5")
        for bad in ({"ip_address":"10.0.0.300"},{"vlan":"4095"},{"environment":"prod-ish"},{"type":"mainframe"},{"criticality":"6"}):
            with self.assertRaises(ValueError): core.validate_asset({"asset_id":"x","type":"server","hostname":"x","zone":"z","criticality":3,**bad})

    def test_common_spellings_from_other_tools_are_normalized(self):
        a=core.validate_asset({"asset_id":"x","type":"server","hostname":"h"*255,"zone":"z","criticality":3,"environment":"UAT","vlan":"VLAN 10","ip_address":"10.0.0.1; 10.0.1.1 2001:db8::1"})
        self.assertEqual((a["environment"],a["vlan"],a["ip_address"]),("test","10","10.0.0.1, 10.0.1.1, 2001:db8::1"))
        self.assertEqual(core.validate_asset({"asset_id":"x","type":"server","hostname":"x","zone":"z","criticality":3,"environment":"prod"})["environment"],"production")
        with self.assertRaises(ValueError): core.validate_asset({"asset_id":"x","type":"server","hostname":"x","zone":"z","criticality":3,"ip_address":",".join("10.0.0.%d"%i for i in range(9))})

    def test_legacy_csv_still_imports_and_new_columns_are_read(self):
        legacy,errors=core.assets_csv("asset_id,type,hostname,zone,criticality\napp,server,app,dmz,5\n")
        self.assertEqual((errors,legacy[0]["software"],legacy[0]["environment"]),([],"",""))
        rows,errors=core.assets_csv("asset_id,type,hostname,zone,criticality,software,software_version,site\ndb,database,orders-db,Data,5,ExampleDB,16.2,dc-1\n")
        self.assertEqual((errors,rows[0]["software"],rows[0]["site"]),([],"ExampleDB","dc-1"))

    def test_software_advisories_match_software_fields(self):
        db=asset("db","database",software="ExampleDB",software_version="16.2")
        adv={"id":"DEMO","component":"software","product":"exampledb","affected_version":"16.2","fixed_version":"16.4","severity":8,"known_exploited":False,"source":"fixture"}
        self.assertEqual([f["asset_id"] for f in core.findings([db,asset("vm","virtual_machine",os="ExampleDB",os_version="16.2")],[adv])],["db"])

class PlacementRulesTest(unittest.TestCase):
    def setUp(self):
        self.assets={a["asset_id"]:a for a in (asset("hv","hypervisor"),asset("vm","virtual_machine"),asset("db","database"),asset("app","service"),asset("net","network_segment"),asset("n1","kubernetes_node"),asset("n2","kubernetes_node"),asset("k8s","kubernetes_cluster"))}
    def errors(self,rels): return [m for _,m in core.placement_errors(rels,self.assets)]

    def test_hosts_must_be_able_to_host(self):
        self.assertTrue(self.errors([link("app","db","runs_on")]))
        self.assertFalse(self.errors([link("db","vm","runs_on"),link("vm","hv","runs_on")]))

    def test_network_attachment_targets_segments(self):
        self.assertTrue(self.errors([link("vm","hv","attached_to")]))
        self.assertFalse(self.errors([link("vm","net","attached_to")]))

    def test_several_hosts_need_one_redundancy_group(self):
        self.assertTrue(self.errors([link("k8s","n1","runs_on"),link("k8s","n2","runs_on")]))
        self.assertFalse(self.errors([link("k8s","n1","runs_on","nodes"),link("k8s","n2","runs_on","nodes")]))

    def test_placement_loops_are_rejected(self):
        self.assertTrue(any("loop" in m for m in self.errors([link("vm","n1","runs_on"),link("n1","vm","runs_on")])))
        with self.assertRaises(ValueError): core.normalize_relations([link("vm","n1","runs_on"),link("n1","vm","runs_on")],self.assets)

    def test_loop_errors_name_only_the_loop_and_deep_chains_are_safe(self):
        assets=dict(self.assets,**{a["asset_id"]:a for a in (asset("vm1","virtual_machine"),asset("vm2","virtual_machine"))})
        rels=[link("app","vm1","runs_on"),link("vm1","vm2","runs_on"),link("vm2","vm1","runs_on")]
        self.assertEqual(sorted(n for n,m in core.placement_errors(rels,assets) if "loop" in m),[1,2])
        chain={f"n{i}":asset(f"n{i}","virtual_machine") for i in range(3001)}
        self.assertEqual(core.placement_errors([link(f"n{i}",f"n{i+1}","runs_on") for i in range(3000)],chain),[])

    def test_groups_cannot_mix_relation_types(self):
        with self.assertRaises(ValueError): core.normalize_relations([link("app","db","depends_on","g"),link("app","k8s","runs_on","g")],self.assets)

    def test_csv_reports_placement_problems_per_row(self):
        assets=list(self.assets.values())
        _,errors=core.relations_csv("source_id,target_id,relation_type,group\napp,db,runs_on,\nvm,net,attached_to,\nvm,hv,runs_on,\n",assets)
        self.assertEqual([e["row"] for e in errors],[2])

class CascadeTest(unittest.TestCase):
    def test_host_failure_cascades_through_placement_and_dependencies(self):
        assets=[asset("hv","hypervisor"),asset("vm","virtual_machine"),asset("db","database"),asset("app","service"),asset("net","network_segment"),asset("sw1","switch"),asset("sw2","switch")]
        rels=[link("vm","hv","runs_on"),link("db","vm","runs_on"),link("app","db","depends_on"),link("vm","net","attached_to"),link("net","sw1","depends_on","core"),link("net","sw2","depends_on","core")]
        self.assertEqual(core.impact(assets,rels,["hv"])["affected"],["app","db","hv","vm"])
        self.assertEqual(core.impact(assets,rels,["sw1"])["affected"],["sw1"])
        self.assertEqual(core.impact(assets,rels,["sw1","sw2"])["affected"],["app","db","net","sw1","sw2","vm"])
        self.assertEqual(core.impact(assets,rels,["net"])["paths"]["app"],["net","vm","db","app"])

    def test_sample_environment(self):
        import re
        from datetime import date,timedelta
        sample=json.loads((Path(core.__file__).parent/"static"/"samples"/"environment.json").read_text())
        text=re.sub(r"\{\{days_ago:(\d+)\}\}",lambda m:(date.today()-timedelta(days=int(m.group(1)))).isoformat(),sample["assets_csv"])
        assets,errors=core.assets_csv(text);self.assertEqual(errors,[])
        rels,errors=core.relations_csv(sample["relationships_csv"],assets);self.assertEqual(errors,[])
        from cyberforge import correlation
        components,errors=correlation.parse_components(sample["components_csv"],assets);self.assertEqual(errors,[])
        self.assertEqual(len(correlation.findings({"assets":assets,"advisories":sample["advisories"],"components":components})),17)
        esx2=core.impact(assets,rels,["esx-02"])
        self.assertTrue({"vm-db-01","orders-db","orders-api","storefront"}<=set(esx2["affected"]))
        self.assertIn("k8s-prod",{x["asset_id"] for x in esx2["redundancy"]["reduced"]})
        self.assertEqual(core.impact(assets,rels,["k8s-node-1"])["affected"],["k8s-node-1"])
        shared=[f for f in designer.validate({"assets":assets,"relationships":rels,"controls":{}})["findings"] if f["rule"]=="shared-prerequisite"]
        self.assertEqual(sorted(f["asset_id"] for f in shared),["k8s-prod","payments-api","sso"])

class ReviewRuleTest(unittest.TestCase):
    def test_unplaced_rule_waits_for_placement_and_respects_legacy_hosts_links(self):
        assets={a["asset_id"]:a for a in (asset("srv","server"),asset("api","service"),asset("db","database"),asset("web","application"),asset("vm","virtual_machine"))}
        rules=lambda rels:sorted(f["asset_id"] for f in designer.validate({"assets":list(assets.values()),"relationships":rels,"controls":{}})["findings"] if f["rule"]=="unplaced-workload")
        self.assertEqual(rules([link("api","db","depends_on")]),[])
        self.assertEqual(rules([link("db","vm","runs_on"),link("web","srv","hosts")]),["api"])

class InventoryApiTest(unittest.TestCase):
    def test_design_save_with_placement_and_review(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"CYBERFORGE_DB":d+"/db","CYBERFORGE_DATABASE_URL":"","CYBERFORGE_ENV":"development","CYBERFORGE_PRINCIPALS_JSON":"","CYBERFORGE_OIDC_ISSUER":"","CYBERFORGE_TOKEN":"x"*32}):
            c=TestClient(app,headers={"Authorization":"Bearer "+"x"*32})
            base="/api/projects/"+c.post("/api/projects",json={"name":"Inventory"}).json()["id"]
            design=c.get(base+"/design").json()
            design["assets"]=[{"asset_id":"hv","type":"hypervisor","hostname":"esx-01","zone":"Infra","criticality":5,"os":"ExampleHV","os_version":"8.0"},
                              {"asset_id":"vm","type":"virtual_machine","hostname":"vm-db","zone":"Data","criticality":5,"ip_address":"10.0.30.11"},
                              {"asset_id":"db","type":"database","hostname":"orders-db","zone":"Data","criticality":5,"software":"ExampleDB","software_version":"16.2"},
                              {"asset_id":"api","type":"service","hostname":"orders-api","zone":"App","criticality":5}]
            design["relationships"]=[{"source_id":"vm","target_id":"hv","relation_type":"runs_on"},{"source_id":"db","target_id":"vm","relation_type":"runs_on"},{"source_id":"api","target_id":"db","relation_type":"depends_on"}]
            bad=dict(design,relationships=design["relationships"]+[{"source_id":"api","target_id":"db","relation_type":"runs_on"}])
            self.assertEqual(c.put(base+"/design",json=bad).status_code,422)
            saved=c.put(base+"/design",json=design)
            self.assertEqual(saved.status_code,200,saved.text)
            self.assertEqual(saved.json()["assets"][2]["software_version"],"16.2")
            sid=c.post(base+"/snapshots").json()["id"]
            self.assertEqual(c.post(base+"/simulations",json={"snapshot_id":sid,"failed":["hv"]}).json()["affected"],["api","db","hv","vm"])
            rules={f["rule"]:f["asset_id"] for f in c.get(base+"/architecture-review").json()["findings"]}
            self.assertEqual(rules.get("unplaced-workload"),"api")

if __name__=="__main__": unittest.main()
