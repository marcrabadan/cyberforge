"""Project Phase 4 product-slice experiments E01, E02, E03, E07, E09, E10 and E11 on the twin
package, against the hand-written oracle tests/reference/phase4/estate/EXPECTED.json (committed in
c9745b1 before the slice existed) and the frozen Project Phase 3.1 truth table.

PostgreSQL cases need CYBERFORGE_DATABASE_URL (a disposable database whose role may create roles);
they are skipped without it, like the other PostgreSQL suites.
"""
import concurrent.futures as cf
import json
import os
import random
import threading
import time
import unittest
import uuid
from pathlib import Path

from cyberforge.twin import authz, estate, kernel, model, redaction, worker
from cyberforge.twin import store as S
from cyberforge.twin.verdict import project

ROOT = Path(__file__).resolve().parents[1]
EXP = json.loads((ROOT / "tests/reference/phase4/estate/EXPECTED.json").read_text())
TABLE = json.loads((ROOT / "tests/fixtures/phase3_1/verdict_truth_table.json").read_text())
PG = os.getenv("CYBERFORGE_DATABASE_URL")
CFG = estate.configs()
PAGES = estate.load_inventory()


def imported():
    return model.import_pages(model.State(), PAGES, revision_label="r1")


def l3_table(rows):
    return lambda fid, eff: ({"verdict": rows[fid][0], "witness": rows[fid][1] if len(rows[fid]) > 1 else None} if fid in rows else None)


BASE_L3 = {f"c1->{p} {pr}/{po}": ("PERMIT",) for p, pr, po in [("a1", "tcp", 443), ("a2", "tcp", 443), ("d1", "udp", 53), ("d2", "udp", 53)]}
TIMELINE = [[1, "maintenance_start", "a1"], [2, "vlan_prune", "s1:Ethernet48:120"], [3, "vlan_restore", "s1:Ethernet48:120"], [4, "maintenance_end", "a1"]]


# ------------------------------------------------------------------------------------------- E01
class E01Identity(unittest.TestCase):
    def test_counts_and_edges_match_handwritten_manifest(self):
        st, rep = imported()
        self.assertEqual(rep["status"], "COMPLETE")
        kinds = {}
        for f in st.facts.values():
            kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
        c = EXP["estate"]["counts"]
        self.assertEqual((kinds["device"], kinds["interface"], kinds["link"], kinds["service"]),
                         (c["devices"], c["interfaces"], c["links"], c["services"]))
        self.assertEqual(sorted(model.view(st)["links"]), sorted(sorted(e) for e in EXP["estate"]["edge_list"]))

    def test_reorder_gives_identical_content(self):
        st, _ = imported()
        rng = random.Random(7)
        pages = json.loads(json.dumps(PAGES))[::-1]
        for p in pages:
            rng.shuffle(p["items"])
        st2, rep = model.import_pages(model.State(), pages, revision_label="r1")
        self.assertEqual(rep["status"], "COMPLETE")
        self.assertEqual(st.manifest_digest(), st2.manifest_digest())
        self.assertEqual(sorted(st.facts), sorted(st2.facts))

    def test_rename_preserves_identity_with_name_history(self):
        st, _ = imported()
        pages = json.loads(json.dumps(PAGES))
        for p in pages:
            for i in p["items"]:
                if i["key"] == "dev:a1":
                    i["name"] = "a1-app"
        st2, rep = model.import_pages(st, pages, revision_label="r2")
        aid = model.asset_id("cmdb-synthetic", "dev:a1")
        self.assertEqual(rep["renamed"], [aid])
        self.assertEqual(st2.facts[aid]["name"], "a1-app")
        self.assertEqual(st2.meta[aid]["names"], [["a1", "r1", "r2"], ["a1-app", "r2", None]])

    def test_same_address_in_other_context_is_a_distinct_asset(self):
        st, _ = imported()
        page = {"source": "lab-cmdb", "snapshot": "s", "scope": "site:lab-1", "page": 1, "pages": 1, "authoritative": True, "total": 1,
                "items": [{"key": "dev:a1", "kind": "device", "name": "a1", "attrs": {"address": "10.120.0.11", "site": "site:lab-1"}}]}
        st2, rep = model.import_pages(st, [page], revision_label="r2")
        self.assertEqual(len(rep["created"]), 1)
        branch = model.asset_id("cmdb-synthetic", "dev:a1")
        self.assertNotEqual(rep["created"][0], branch)
        self.assertEqual(st2.facts[branch], st.facts[branch])

    def test_ambiguous_observation_requires_resolution(self):
        st, _ = imported()
        lab = {"source": "lab-cmdb", "snapshot": "s", "scope": "site:lab-1", "page": 1, "pages": 1, "authoritative": True, "total": 1,
               "items": [{"key": "dev:a1", "kind": "device", "name": "a1", "attrs": {"address": "10.120.0.11", "site": "site:lab-1"}}]}
        st, _ = model.import_pages(st, [lab], revision_label="r2")
        scan = {"source": "scanner", "snapshot": "s", "scope": "net:10.120.0.0/24", "page": 1, "pages": 1, "authoritative": False, "total": 1,
                "items": [{"key": None, "kind": "device", "name": "host-10-120-0-11", "attrs": {"address": "10.120.0.11"}}]}
        st2, rep = model.import_pages(st, [scan], revision_label="r3")
        self.assertEqual(len(rep["resolution_required"]), 1)
        self.assertEqual(len(rep["resolution_required"][0]["candidates"]), 2)
        self.assertEqual(st2.facts, st.facts)

    def _without_link(self, pages, drop_total=True):
        pages = json.loads(json.dumps(pages))
        for p in pages:
            p["items"] = [i for i in p["items"] if i["key"] != "link:s1:Ethernet3|a2:eth0"]
            if drop_total:
                p["total"] -= 1
        return pages

    def test_partial_collection_marks_unobserved_and_proposes_nothing(self):
        st, _ = imported()
        pages = self._without_link(PAGES)[:1]
        st2, rep = model.import_pages(st, pages, revision_label="r2")
        link = model.asset_id("cmdb-synthetic", "link:s1:Ethernet3|a2:eth0")
        self.assertEqual(rep["status"], "PARTIAL")
        self.assertEqual(rep["removal_proposals"], [])
        self.assertIn(link, rep["unobserved"])
        self.assertEqual(st2.meta[link]["state"], "UNOBSERVED")
        self.assertIn(link, st2.facts)

    def test_authoritative_complete_collection_proposes_exactly_one_removal(self):
        st, _ = imported()
        st2, rep = model.import_pages(st, self._without_link(PAGES), revision_label="r2")
        link = model.asset_id("cmdb-synthetic", "link:s1:Ethernet3|a2:eth0")
        self.assertEqual(rep["status"], "COMPLETE")
        self.assertEqual(rep["removal_proposals"], [link])
        self.assertIn(link, st2.facts)                # still present until approved
        self.assertNotIn(link, model.approve_removal(st2, [link]).facts)

    def test_duplicate_pages_are_partial(self):
        st, _ = imported()
        pages = json.loads(json.dumps(PAGES))
        dup = [pages[0], json.loads(json.dumps(pages[0]))]
        dup[1]["page"] = 2
        _, rep = model.import_pages(st, dup, revision_label="r2")
        self.assertEqual(rep["status"], "PARTIAL")
        self.assertEqual(rep["removal_proposals"], [])

    def test_empty_authoritative_snapshot_needs_confirmation(self):
        st, _ = imported()
        empty = [{"source": "cmdb-synthetic", "snapshot": "later", "scope": "site:branch-1", "page": 1, "pages": 1,
                  "authoritative": True, "total": 0, "items": []}]
        st2, rep = model.import_pages(st, empty, revision_label="r2")
        self.assertEqual(rep["status"], "CONFIRMATION_REQUIRED")
        self.assertEqual(len(rep["listed_removals"]), 40)
        self.assertEqual(rep["removal_proposals"], [])
        self.assertTrue(all(st2.meta[a].get("state") == "OBSERVED" for a in st2.facts))
        _, rep2 = model.import_pages(st, empty, revision_label="r2", confirm_mass_removal=True)
        self.assertEqual(len(rep2["removal_proposals"]), 40)

    def test_manual_construction_equals_import(self):
        st, _ = imported()
        items = [i for p in PAGES for i in p["items"]]
        manual = model.manual_build(items, source="cmdb-synthetic", scope="site:branch-1")
        self.assertEqual(manual.manifest_digest(), st.manifest_digest())


# ------------------------------------------------------------------------------------------- E03
class E03Kernel(unittest.TestCase):
    def scenario(self, events=TIMELINE, st=None, cfg=CFG, **kw):
        st = st or imported()[0]
        return estate.scenario(st, cfg, events, **kw)

    def intervals(self, res, svc):
        return [[i[2], i[3], i[4]] + ([sorted(i[5])] if svc == "app" else []) for i in res["intervals"] if i[0] == "c1" and i[1] == svc]

    def test_three_interval_timeline_matches_paper_oracle(self):
        r = kernel.Kernel(self.scenario(), l3=l3_table(BASE_L3)).run()
        self.assertEqual(self.intervals(r, "app"), [list(x) for x in EXP["E03"]["timeline"]["app_for_c1"]])
        self.assertEqual(self.intervals(r, "served"), [list(x) for x in EXP["E03"]["timeline"]["served_c1"]])

    def test_same_tick_order_is_independent_of_input_order(self):
        events = TIMELINE + [[2, "node_down", "d1"]]
        logs = set()
        for seed in range(20):
            ev = list(events); random.Random(seed).shuffle(ev)
            logs.add(kernel.Kernel(self.scenario(ev), l3=l3_table(BASE_L3)).run() and None or
                     kernel.Kernel(self.scenario(ev), l3=l3_table(BASE_L3)).canonical_log() if False else
                     self._log(ev))
        self.assertEqual(len(logs), 1)

    def _log(self, ev):
        k = kernel.Kernel(self.scenario(ev), l3=l3_table(BASE_L3)); k.run(); return k.canonical_log()

    def test_derived_event_names_its_cause(self):
        r = kernel.Kernel(self.scenario(), l3=l3_table(BASE_L3)).run()
        prune = next(e for e in r["log"] if e["kind"] == "vlan_prune")
        derived = next(e for e in r["log"] if e["kind"] == "vlan_gateway_reach" and e["t"] == 2)
        self.assertEqual(derived["cause"], prune["seq"])
        self.assertEqual(derived["detail"], "NO")

    def test_checkpoint_restore_continues_to_identical_log(self):
        full = kernel.Kernel(self.scenario(), l3=l3_table(BASE_L3)); full.run()
        part = kernel.Kernel(self.scenario(), l3=l3_table(BASE_L3)); part.run(until=2)
        blob = part.checkpoint()
        resumed = kernel.Kernel.restore(self.scenario(), blob, l3=l3_table(BASE_L3)); resumed.run()
        self.assertEqual(resumed.canonical_log(), full.canonical_log())

    def test_replay_with_unregistered_engine_is_refused(self):
        part = kernel.Kernel(self.scenario(), l3=l3_table(BASE_L3)); part.run(until=2)
        blob = json.loads(part.checkpoint()); blob["versions"]["l3"] = "l3-batfish@0000"
        with self.assertRaises(kernel.ReplayRefused):
            kernel.Kernel.restore(self.scenario(), json.dumps(blob), l3=l3_table(BASE_L3))
        with self.assertRaises(kernel.ReplayRefused):
            other = imported()[0]; other.facts.pop(next(iter(other.facts)))
            kernel.Kernel.restore(self.scenario(st=other), part.checkpoint(), l3=l3_table(BASE_L3))

    def test_checkpoint_from_another_configuration_or_event_list_is_refused(self):
        part = kernel.Kernel(self.scenario(), l3=l3_table(BASE_L3)); part.run(until=2)
        blob = part.checkpoint()
        pruned = estate.configs({"s1": (estate.REF / "candidates/vlan120-pruned/s1.cfg").read_text()})
        with self.assertRaises(kernel.ReplayRefused):
            kernel.Kernel.restore(self.scenario(cfg=pruned), blob, l3=l3_table(BASE_L3))
        with self.assertRaises(kernel.ReplayRefused):
            kernel.Kernel.restore(self.scenario(events=TIMELINE[:2]), blob, l3=l3_table(BASE_L3))

    def test_provider_without_attachment_is_not_up(self):
        st = imported()[0]
        for key in ("link:s1:Ethernet2|a1:eth0", "link:s1:Ethernet3|a2:eth0"):
            st.facts.pop(model.asset_id("cmdb-synthetic", key))
        r = kernel.Kernel(self.scenario(events=[], st=st), l3=l3_table(BASE_L3)).run()
        app = [i for i in r["intervals"] if i[0] == "c1" and i[1] == "app"][-1]
        self.assertEqual(app[4], "UNKNOWN")
        self.assertTrue(any("no resolved attachment" in c for c in app[6]))

    def test_cancellation_is_never_complete(self):
        r = kernel.Kernel(self.scenario(), l3=l3_table(BASE_L3)).run(cancel_at=3)
        self.assertEqual(r["status"], "CANCELLED")
        self.assertNotEqual(r["aggregate"], "COMPLETE")

    def test_answer_for_an_older_effective_state_is_stale(self):
        # Without the VLAN cut, so that only the binding of L3 answers to the effective state can
        # make [2,3) anything but UP: the answer computed for the [1,2) state arrives after t=2.
        events = [[1, "maintenance_start", "a1"], [2, "node_down", "d1"], [3, "node_up", "d1"]]
        probe = kernel.Kernel(self.scenario(events), l3=l3_table(BASE_L3)); probe.run(until=1)
        eff_1_2 = probe.effective_digest()
        d = kernel.DelayedL3(BASE_L3)
        for fid, v in BASE_L3.items():
            d.release(fid, eff_1_2, {"verdict": v[0]})
        r = kernel.Kernel(self.scenario(events), l3=d).run()
        app = {(i[0], i[1]): i[2] for i in self.intervals(r, "app")}
        self.assertEqual(app[(1, 2)], "UP")          # the answer is valid for the state it was computed for
        self.assertNotEqual(app[(2, 3)], "UP")       # ... and rejected as stale for the next one
        self.assertTrue(d.stale)

    def test_missing_vlan_membership_gives_unknown(self):
        cfg = dict(CFG)
        cfg["s1"] = cfg["s1"].replace("   switchport mode trunk\n", "   switchport mode dot1q-tunnel\n")
        r = kernel.Kernel(self.scenario(events=[], cfg=cfg), l3=l3_table(BASE_L3)).run()
        self.assertEqual(self.intervals(r, "app")[0][2], "UNKNOWN")


# ------------------------------------------------------------------------------------------- E05 (model level)
class E05Layer2(unittest.TestCase):
    def ports(self, cfg):
        from cyberforge.twin.engines import l2
        st = imported()[0]
        return estate.kernel_estate(st, cfg), l2

    def test_cases(self):
        est, l2 = self.ports(CFG)
        P, L, gw = est["ports"], est["links"], est["gateway"]
        exp = EXP["E05"]
        self.assertEqual(l2.members(P, 120, "s1"), exp["baseline"]["vlan120_members_s1"])
        self.assertEqual(l2.reach(P, L, "a1:eth0", gw["120"], 120), exp["baseline"]["a1_reaches_gateway"])
        self.assertEqual(l2.reach(P, L, "a1:eth0", "a2:eth0", 120), exp["baseline"]["a1_reaches_a2"])
        pruned = (ROOT / "tests/reference/phase4/estate/candidates/vlan120-pruned/s1.cfg").read_text()
        est, _ = self.ports({**CFG, "s1": pruned}); P = est["ports"]
        e = exp["vlan120-pruned"]
        self.assertEqual(l2.members(P, 120, "s1"), e["vlan120_members_s1"])
        self.assertEqual(l2.reach(P, L, "a1:eth0", gw["120"], 120), e["a1_reaches_gateway"])
        self.assertEqual(l2.reach(P, L, "a2:eth0", gw["120"], 120), e["a2_reaches_gateway"])
        self.assertEqual(l2.reach(P, L, "a1:eth0", "a2:eth0", 120), e["a1_reaches_a2"])
        self.assertEqual(l2.reach(P, L, "c1:eth0", gw["110"], 110), e["c1_reaches_gateway"])
        self.assertEqual(l2.reach(P, L, "d1:eth0", gw["130"], 130), e["d1_reaches_gateway"])
        # alternate trunk: s1 Ethernet47 to fw1 ethernet1/3 carrying 120
        alt = pruned.replace("interface Ethernet48", "interface Ethernet47\n   switchport mode trunk\n   switchport trunk allowed vlan 120\n!\ninterface Ethernet48")
        est, _ = self.ports({**CFG, "s1": alt})
        P = dict(est["ports"]); P["fw1:ethernet1/3"] = {"mode": "subifs", "vlans": [120]}
        L2 = L + [["fw1:ethernet1/3", "s1:Ethernet47"]]
        self.assertEqual(l2.reach(P, L2, "a1:eth0", "fw1:ethernet1/3", 120), exp["alternate_trunk"]["a1_reaches_gateway"])
        unk = CFG["s1"].replace("   switchport mode trunk\n", "   switchport mode dot1q-tunnel\n")
        est, _ = self.ports({**CFG, "s1": unk}); P = est["ports"]
        self.assertEqual(l2.reach(P, L, "a1:eth0", gw["120"], 120), exp["unknown_mode"]["a1_reaches_gateway"])
        self.assertEqual(l2.reach(P, L, "c1:eth0", gw["110"], 110), exp["unknown_mode"]["c1_reaches_gateway"])


# ------------------------------------------------------------------------------------------- E06
class E06Coupling(unittest.TestCase):
    """L3 inputs are the product Batfish adapter's recorded answers from E04
    (docs/reviews/phase-4/artifacts/e04-batfish.json), not values written for this test."""
    E04 = json.loads((ROOT / "docs/reviews/phase-4/artifacts/e04-batfish.json").read_text())["answers"]

    def run_case(self, cand="baseline", events=(), cfg=CFG):
        ans = self.E04[cand]
        l3 = lambda fid, eff: ans.get(fid)
        sc = estate.scenario(imported()[0], cfg, [list(e) for e in events])
        return kernel.Kernel(sc, l3=l3).run()

    def final(self, r, svc="served"):
        return [i for i in r["intervals"] if i[0] == "c1" and i[1] == svc][-1]

    def test_cases(self):
        exp = EXP["E06"]
        r = self.run_case("fw-rule-removed")
        last = self.final(r)
        self.assertEqual(last[4], exp["fw-rule-removed"]["served_c1"])
        app = self.final(r, "app")
        chain = " | ".join(app[6])
        self.assertIn("L3 c1->a1 tcp/443: DENY", chain); self.assertIn("L3 c1->a2 tcp/443: DENY", chain)
        self.assertEqual(self.final(self.run_case(events=[[1, "node_down", "a1"]]))[4], exp["a1_down_only"]["served_c1"])
        self.assertEqual(self.final(self.run_case(events=[[1, "node_down", "d1"]]))[4], exp["d1_down_only"]["served_c1"])
        self.assertEqual(self.final(self.run_case(events=[[1, "node_down", "d1"], [1, "node_down", "d2"]]))[4], exp["d1_and_d2_down"]["served_c1"])
        self.assertEqual(self.final(self.run_case("app-id"))[4], exp["app-id"]["served_c1"])

    def test_dhcp_outage_keeps_existing_lease(self):
        from cyberforge.twin.engines import f1
        exp = EXP["E06"]["h1_down"]
        r = self.run_case(events=[[1, "node_down", "h1"]])
        self.assertEqual(self.final(r)[4], exp["served_c1_existing_lease"])
        state, _, _ = f1.service_state({"h1": f1.conj([(f1.NO, "h1 not running")])}, 1)
        self.assertEqual(state, exp["new_client_lease"])


# ------------------------------------------------------------------------------------------- E10
class E10Redaction(unittest.TestCase):
    def test_epochs_are_incomparable_and_equality_holds_within_one(self):
        master = os.urandom(32)
        k1, k2 = redaction.workspace_key(master, "t1/w1", 1), redaction.workspace_key(master, "t1/w1", 2)
        a = redaction.token(k1, "bgp-password", 1, b"CANARY-X")
        self.assertEqual(redaction.compare(a, redaction.token(k1, "bgp-password", 1, b"CANARY-X")), "EQUAL")
        self.assertEqual(redaction.compare(a, redaction.token(k1, "bgp-password", 1, b"CANARY-Y")), "DIFFERENT")
        self.assertEqual(redaction.compare(a, redaction.token(k2, "bgp-password", 2, b"CANARY-X")), "INCOMPARABLE")

    def test_product_token_matches_the_frozen_sec04_vectors(self):
        vec = json.loads((ROOT / "tests/fixtures/phase3_1/redaction_vectors.json").read_text())
        checked = 0
        for v in vec["vectors"]:
            if "tag" in v and "secret_utf8" in v:
                tok = redaction.token(bytes.fromhex(vec["keys"][v["key"]]), v["kind"], v["epoch"], v["secret_utf8"].encode())
                self.assertEqual(tok, f"<<redacted:v1:{v['kind']}:k{v['epoch']}:{v['tag']}>>", v["id"])
                checked += 1
        self.assertGreater(checked, 0)

    def test_no_canary_survives_redaction(self):
        text = (ROOT / "tests/reference/phase4/t-redact/fw-iosxe/fw-iosxe.cfg").read_text()
        out, n = redaction.redact(text, os.urandom(32), 1)
        self.assertEqual(n, 3)
        self.assertNotIn("CANARY-", out)


# ------------------------------------------------------------------------------------------- PostgreSQL
@unittest.skipUnless(PG, "needs CYBERFORGE_DATABASE_URL")
class PgBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        owner, app, pw = S.default_dsns()
        S.migrate(owner, pw)
        cls.admin = S.owner_admin(owner)
        cls.twin = S.Twin(app, pool_size=8)
        cls.tag = uuid.uuid4().hex[:8]

    @classmethod
    def tearDownClass(cls):
        cls.twin.close(); cls.admin.close()

    def ws(self, name, tenant="t1", principals=(("alice", "editor"),)):
        w = f"{tenant}/{name}-{self.tag}"
        authz.create_workspace(self.admin, w, tenant)
        for p, r in principals:
            authz.grant(self.admin, f"{p}-{self.tag}", w, r)
        return w


class E02Revisions(PgBase):
    def test_a_b_a_and_ancestry(self):
        ws = self.ws("e02a")
        a, _ = imported()
        b = a.copy(); b.facts.pop(model.asset_id("cmdb-synthetic", "link:s1:Ethernet3|a2:eth0"))
        r1 = self.twin.commit(ws, a, "A", expected_head=None)
        r2 = self.twin.commit(ws, b, "B", expected_head=r1)
        r3 = self.twin.commit(ws, a, "A again", expected_head=r2)
        self.assertEqual(len({r1, r2, r3}), 3)
        x1, x2, x3 = (self.twin.revision(ws, r) for r in (r1, r2, r3))
        self.assertEqual(x3["parent"], r2)
        self.assertEqual(x3["content_digest"], x1["content_digest"])
        self.assertNotEqual(x2["content_digest"], x1["content_digest"])
        self.assertEqual(self.twin.ancestry(ws, r3), [r3, r2, r1])

    def test_fifty_contenders_one_winner(self):
        ws = self.ws("e02b")
        a, _ = imported()
        r0 = self.twin.commit(ws, a, "base", expected_head=None)
        def attempt(i):
            st = a.copy(); st.facts["x"] = {"kind": "device", "name": f"x{i}", "attrs": {}, "source": "t", "source_key": f"x{i}", "scope": "s"}
            try:
                return self.twin.commit(ws, st, f"c{i}", expected_head=r0)
            except S.HeadMoved:
                return "HEAD_MOVED"
        with cf.ThreadPoolExecutor(16) as ex:
            out = list(ex.map(attempt, range(50)))
        wins = [o for o in out if o != "HEAD_MOVED"]
        self.assertEqual(len(wins), 1)
        self.assertEqual(out.count("HEAD_MOVED"), 49)
        self.assertEqual(self.twin.head(ws), wins[0])
        self.assertEqual(self.twin.ancestry(ws, wins[0]), [wins[0], r0])

    def test_interrupted_import_changes_nothing(self):
        ws = self.ws("e02c")
        a, _ = imported()
        r0 = self.twin.commit(ws, a, "base", expected_head=None)
        sid = None
        with self.assertRaises(RuntimeError):
            with self.twin.staged(ws) as sid:
                b = a.copy(); b.facts.pop(next(iter(b.facts)))
                raise RuntimeError("import worker died before commit")
        self.assertEqual(self.twin.head(ws), r0)
        self.assertEqual(self.twin.staging_state(ws, sid), "ABANDONED")

    def test_pinned_reader_survives_rollback_gc_and_restart(self):
        ws = self.ws("e02d")
        a, _ = imported()
        b = a.copy(); b.facts.pop(model.asset_id("cmdb-synthetic", "link:s1:Ethernet3|a2:eth0"))
        r1 = self.twin.commit(ws, a, "A", expected_head=None)
        r2 = self.twin.commit(ws, b, "B", expected_head=r1)
        self.twin.pin(ws, r2, "reader-1")
        self.twin.commit(ws, a, "rollback to A", expected_head=r2)
        rep = self.twin.gc_report(ws)
        self.assertEqual(rep["deleted"], 0)
        self.assertIn(self.twin.revision(ws, r2)["content_digest"], rep["pinned"])
        owner, app, pw = S.default_dsns()
        fresh = S.Twin(app)
        try:
            self.assertEqual(fresh.read(ws, r2).manifest_digest(), b.manifest_digest())
            self.assertEqual(fresh.read(ws, r1).manifest_digest(), a.manifest_digest())
        finally:
            fresh.close()


class E07Orchestration(PgBase):
    def replay(self, ws, case):
        plan = TABLE["_plans"][case["plan"]]
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", plan)
        jobs, outcomes, rejected = {}, {}, []
        for i, ev in enumerate(case["events"]):
            if ev[0] == "publish":
                q, v = ev[1], ev[2]
                opts = ev[3] if len(ev) > 3 else {}
                if q not in jobs:
                    jobs[q] = worker.claim(self.twin, ws, "w1", question=q, run=run)
                j = jobs[q]
                if j is None:
                    outcomes[str(i)] = "rejected:terminal" if worker.sealed(self.twin, ws, run) else "rejected:unplanned"
                    continue
                cov = opts.get("coverage")
                outcomes[str(i)] = worker.publish(self.twin, ws, j["job"], j["attempt"], verdict=v, witness=opts.get("witness"),
                                                  evaluated=cov[0] if cov else None, total=cov[1] if cov else None, digest=opts.get("digest"))
            else:
                state = {"cancel": "CANCELLED", "finalize": "COMPLETED", "error": "ERROR"}[ev[0]]
                before = worker.sealed(self.twin, ws, run)
                worker.terminal(self.twin, ws, run, state)
                if before is not None:
                    rejected.append(state)
        return run, outcomes, rejected

    def test_frozen_truth_table_on_product_code(self):
        ws = self.ws("e07t")
        for case in TABLE["cases"]:
            with self.subTest(case["id"]):
                run, outcomes, rejected = self.replay(ws, case)
                s = worker.sealed(self.twin, ws, run)
                e = case["expect"]
                self.assertEqual((s["state"], s["aggregate"], s["exit_code"]), (e["terminal_state"], e["aggregate"], e["exit_code"]))
                for k, v in e.get("publish_outcomes", {}).items():
                    self.assertEqual(outcomes[k], v)
                self.assertEqual(rejected, e.get("rejected_terminal", []))

    PLAN = [{"id": "G-app", "gating": True, "questions": ["c1->a1 tcp/443", "c1->a2 tcp/443"]},
            {"id": "G-dns", "gating": True, "questions": ["c1->d1 udp/53"]},
            {"id": "O-admin", "gating": False, "questions": ["c1->a1 tcp/22"]}]

    def answer_all(self, ws, run, skip=(), verdicts=None):
        while True:
            j = worker.claim(self.twin, ws, "w1", run=run)
            if not j:
                return
            if j["question"] in skip:
                continue
            v = (verdicts or {}).get(j["question"], "PASS")
            worker.publish(self.twin, ws, j["job"], j["attempt"], verdict=v, witness="w" if v == "FAIL" else None)

    def test_proven_empty_scope_survives_sealing(self):
        ws = self.ws("e07s")
        plan = [{"id": "G", "gating": True, "questions": [{"id": "q-empty", "total": 0, "scope_proof": "no-vlan-130-ports"}, "q-ok"]}]
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", plan)
        for _ in range(2):
            j = worker.claim(self.twin, ws, "w1", run=run)
            if j["question"] == "q-empty":
                res = worker.publish(self.twin, ws, j["job"], j["attempt"], verdict="NOT_APPLICABLE", evaluated=0, total=0,
                                     scope_proof="no-vlan-130-ports")
            else:
                res = worker.publish(self.twin, ws, j["job"], j["attempt"], verdict="PASS")
            self.assertEqual(res, "accepted")
        self.assertEqual(worker.terminal(self.twin, ws, run, "COMPLETED")["aggregate"], "PASS")

    def test_estate_orchestration_cases(self):
        ws = self.ws("e07e"); exp = EXP["E07"]
        # late answer after seal
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
        late = worker.claim(self.twin, ws, "w1", question="c1->a1 tcp/22", run=run)
        self.answer_all(ws, run)
        seal = worker.terminal(self.twin, ws, run, "COMPLETED")
        self.assertEqual(worker.publish(self.twin, ws, late["job"], late["attempt"], verdict="FAIL", witness="late"), "rejected:terminal")
        self.assertEqual(worker.sealed(self.twin, ws, run), seal)
        # stale epoch
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
        old = worker.claim(self.twin, ws, "w1", question="c1->a1 tcp/443", run=run)
        worker.advance_epoch(self.twin, ws, run)
        self.assertEqual(worker.publish(self.twin, ws, old["job"], old["attempt"], verdict="PASS"), "rejected:stale-epoch")
        self.answer_all(ws, run, skip={"c1->a1 tcp/443"})
        self.assertEqual(worker.terminal(self.twin, ws, run, "COMPLETED")["aggregate"], "INCOMPLETE")
        # conflicting duplicates
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
        j = worker.claim(self.twin, ws, "w1", question="c1->a1 tcp/443", run=run)
        worker.publish(self.twin, ws, j["job"], j["attempt"], verdict="PASS", digest="l3")
        self.assertEqual(worker.publish(self.twin, ws, j["job"], j["attempt"], verdict="PASS", digest="l2"), "conflict")
        self.answer_all(ws, run)
        s = worker.terminal(self.twin, ws, run, "COMPLETED")
        self.assertEqual((s["aggregate"], s["exit_code"]), ("INCOMPLETE", 3))
        # missing engine and one-of-two answered: nothing publishes for those questions
        for skip in ({"c1->d1 udp/53"}, {"c1->a2 tcp/443"}):
            run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
            self.answer_all(ws, run, skip=skip)
            s = worker.terminal(self.twin, ws, run, "COMPLETED")
            self.assertEqual((s["aggregate"], s["exit_code"]), ("INCOMPLETE", 3))
        # optional check interrupted
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
        self.answer_all(ws, run, skip={"c1->a1 tcp/22"})
        s = worker.terminal(self.twin, ws, run, "COMPLETED")
        self.assertEqual((s["aggregate"], s["exit_code"]), ("PASS", 0))
        # gating FAIL dominates a missing gating answer
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
        self.answer_all(ws, run, skip={"c1->d1 udp/53"}, verdicts={"c1->a1 tcp/443": "FAIL"})
        s = worker.terminal(self.twin, ws, run, "COMPLETED")
        self.assertEqual((s["aggregate"], s["exit_code"]), ("FAIL", 1))
        # projections
        api, cli, rep = (project(s, x) for x in ("api", "cli", "report"))
        self.assertEqual(api["aggregate"], cli["aggregate"]); self.assertEqual(api["aggregate"], rep["aggregate"])
        self.assertEqual(cli["exit_code"], 1)


class E11Recovery(PgBase):
    PLAN = [{"id": "G", "gating": True, "questions": [f"q{i}" for i in range(4)]}]

    def test_crash_points_and_two_workers(self):
        ws = self.ws("e11")
        interleavings = 0
        for cut in ("after_claim", "after_work_before_settle", "partial_write"):
            for seed in range(10):
                run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
                rng = random.Random(seed)
                crashed = worker.claim(self.twin, ws, "w1", lease_s=0.05, run=run)
                if cut == "partial_write":
                    def boom():
                        raise RuntimeError("crash during settlement")
                    with self.assertRaises(RuntimeError):
                        worker.publish(self.twin, ws, crashed["job"], crashed["attempt"], verdict="PASS", fail_before_commit=boom)
                time.sleep(0.06)  # lease expires: the crashed attempt is now stale
                done = set()
                def drain(name):
                    while True:
                        j = worker.claim(self.twin, ws, name, lease_s=5, run=run)
                        if not j:
                            return
                        if rng.random() < 0.3:   # duplicate delivery of the same task
                            worker.publish(self.twin, ws, j["job"], j["attempt"], verdict="PASS")
                        worker.publish(self.twin, ws, j["job"], j["attempt"], verdict="PASS")
                        done.add(j["question"])
                ts = [threading.Thread(target=drain, args=(n,)) for n in ("w2", "w3")]
                [t.start() for t in ts]; [t.join() for t in ts]
                if cut == "after_work_before_settle":
                    self.assertEqual(worker.publish(self.twin, ws, crashed["job"], crashed["attempt"], verdict="FAIL", witness="stale"),
                                     "rejected:stale-attempt")
                led = worker.ledger(self.twin, ws, run)
                self.assertEqual(sorted(q for q, *_ in led), [f"q{i}" for i in range(4)])     # exactly one per question
                s = worker.terminal(self.twin, ws, run, "COMPLETED")
                self.assertEqual(s["aggregate"], "PASS")
                self.assertEqual(worker.publish(self.twin, ws, crashed["job"], crashed["attempt"], verdict="FAIL", witness="x"), "rejected:terminal")
                interleavings += 1
        self.assertEqual(interleavings, 30)

    def test_cancel_before_and_after_finalization(self):
        ws = self.ws("e11c")
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
        s = worker.terminal(self.twin, ws, run, "CANCELLED")
        self.assertEqual((s["state"], s["aggregate"]), ("CANCELLED", "INCOMPLETE"))
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
        while (j := worker.claim(self.twin, ws, "w", run=run)):
            worker.publish(self.twin, ws, j["job"], j["attempt"], verdict="PASS")
        s = worker.terminal(self.twin, ws, run, "COMPLETED")
        self.assertEqual(worker.terminal(self.twin, ws, run, "CANCELLED"), s)

    def test_database_unavailable_during_settlement_retries_to_one_seal(self):
        ws = self.ws("e11d")
        run = worker.create_run(self.twin, ws, f"alice-{self.tag}", self.PLAN)
        while (j := worker.claim(self.twin, ws, "w", run=run)):
            worker.publish(self.twin, ws, j["job"], j["attempt"], verdict="PASS")
        # Terminate every application backend mid-flight, then retry the settlement.
        self.admin.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename=%s AND pid<>pg_backend_pid()", (S.APP_ROLE,))
        seals = []
        for _ in range(5):
            try:
                seals.append(worker.terminal(self.twin, ws, run, "COMPLETED")); break
            except Exception:
                time.sleep(0.2)
        seals.append(worker.terminal(self.twin, ws, run, "COMPLETED"))
        self.assertEqual(seals[0], seals[-1])
        self.assertEqual(seals[0]["aggregate"], "PASS")


class E09Isolation(PgBase):
    def setUp(self):
        type(self).tag = uuid.uuid4().hex[:8]
        self.w1 = self.ws("w1", "t1", (("alice", "editor"), ("dave", "viewer")))
        self.w2 = self.ws("w2", "t1", (("bob", "editor"),))
        self.w3 = self.ws("w3", "t2", (("carol", "editor"),))
        self.names = {"t1/w1": self.w1, "t1/w2": self.w2, "t2/w3": self.w3}
        a, _ = imported()
        self.revs = {w: self.twin.commit(w, a, "base", expected_head=None) for w in (self.w1, self.w2, self.w3)}

    def outcome(self, principal, ws, action):
        try:
            authz.authorize(self.twin, f"{principal}-{self.tag}", ws, action)
            return "ALLOW"
        except PermissionError:
            return "DENY"
        except S.NotFound:
            return "NOT_FOUND"

    def test_permission_matrix(self):
        for principal, row in EXP["E09"]["matrix"].items():
            for wsname, ops in row.items():
                ws = self.names[wsname]
                if isinstance(ops, str):
                    for action in ("read", "import", "run", "export", "delete"):
                        self.assertEqual(self.outcome(principal, ws, action), ops, (principal, wsname, action))
                else:
                    for action, want in ops.items():
                        self.assertEqual(self.outcome(principal, ws, action), want, (principal, wsname, action))

    def test_foreign_object_is_indistinguishable_from_missing(self):
        with self.assertRaises(S.NotFound) as foreign:
            self.twin.read(self.w2, self.revs[self.w1])
        with self.assertRaises(S.NotFound) as missing:
            self.twin.read(self.w2, str(uuid.uuid4()))
        self.assertEqual(str(foreign.exception), str(missing.exception))

    def test_revocation(self):
        run = worker.create_run(self.twin, self.w1, f"alice-{self.tag}", [{"id": "G", "gating": True, "questions": ["q1", "q2"]}])
        inflight = worker.claim(self.twin, self.w1, "w1", run=run)          # control: claim works while granted
        self.assertIsNotNone(inflight)
        authz.revoke(self.admin, f"alice-{self.tag}", self.w1)
        for action in ("read", "import", "run", "export", "delete"):
            self.assertEqual(self.outcome("alice", self.w1, action), "NOT_FOUND")
        # Revocation during execution: the in-flight result cannot publish, the queued job cannot be claimed.
        self.assertEqual(worker.publish(self.twin, self.w1, inflight["job"], inflight["attempt"], verdict="PASS"), "rejected:revoked")
        self.assertIsNone(worker.claim(self.twin, self.w1, "w2", run=run))
        with self.assertRaises(S.NotFound):
            worker.create_run(self.twin, self.w1, f"alice-{self.tag}", [{"id": "G", "gating": True, "questions": ["q"]}])
        # A viewer cannot run either.
        with self.assertRaises(S.NotFound):
            worker.create_run(self.twin, self.w1, f"dave-{self.tag}", [{"id": "G", "gating": True, "questions": ["q"]}])

    def test_rls_and_pooled_rebinding_and_delete(self):
        import psycopg
        owner, app, pw = S.default_dsns()
        with psycopg.connect(app) as c:
            for t in S.RLS_TABLES:
                c.execute("SELECT set_config('cf.workspace', %s, false)", (self.w1,))
                n_other = c.execute(f"SELECT count(*) FROM twin.{t} WHERE workspace <> %s", (self.w1,)).fetchone()[0]
                self.assertEqual(n_other, 0, t)
            c.execute("SELECT set_config('cf.workspace', %s, false)", (self.w3,))
            self.assertEqual(c.execute("SELECT count(*) FROM twin.revision WHERE workspace=%s", (self.w1,)).fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT count(DISTINCT workspace) FROM twin.revision").fetchone()[0], 1)
            c.execute("SELECT set_config('cf.workspace', '', false)")
            self.assertEqual(c.execute("SELECT count(*) FROM twin.blob").fetchone()[0], 0)
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                c.execute("INSERT INTO twin.audit(workspace, actor, action) VALUES (%s,'x','y')", (self.w1,))
        def counts():
            return {w: self.admin.execute("SELECT count(*) FROM twin.revision WHERE workspace=%s", (w,)).fetchone()[0] for w in (self.w1, self.w3)}
        before = counts()
        authz.delete_workspace(self.twin, self.admin, f"bob-{self.tag}", self.w2)
        self.assertEqual(counts(), before)
        self.assertEqual(self.admin.execute("SELECT count(*) FROM twin.revision WHERE workspace=%s", (self.w2,)).fetchone()[0], 0)

    def test_cached_results_are_not_shared_across_workspaces(self):
        plan = [{"id": "G", "gating": True, "questions": ["c1->a1 tcp/443"]}]
        r1 = worker.create_run(self.twin, self.w1, f"alice-{self.tag}", plan)
        j = worker.claim(self.twin, self.w1, "w", run=r1)
        worker.publish(self.twin, self.w1, j["job"], j["attempt"], verdict="PASS", digest="same-identity")
        r3 = worker.create_run(self.twin, self.w3, f"carol-{self.tag}", plan)
        self.assertEqual(worker.ledger(self.twin, self.w3, r3), [])
        self.assertIsNone(worker.claim(self.twin, self.w3, "w", run=r1))


if __name__ == "__main__":
    unittest.main()
