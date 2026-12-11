"""Spike R1 (TECHNICAL_FEASIBILITY_PLAN §6): tenancy and redaction primitives on PostgreSQL 16.

Four parts, each with its own pass condition stated before the run:

  rls_overhead   1,000,000 entity versions in two tenants. Point lookups and 1,000-row manifest reads
                 as the application role, on an RLS-forced table and on an identical table without RLS
                 (queries filter by tenant in both). Go: p95 overhead <= 20 % on each read path.
  ac_1_31        Concurrent identical inserts in two tenants: one row per tenant, the other tenant's row
                 is invisible, and tenant A never waits on tenant B's uncommitted identical row.
                 Positive control: a second insert of the same key in the *same* tenant does wait.
  ac_1_33        200 materializations that deduplicate onto old unreferenced content, interleaved with
                 continuous GC sweeps (grace period + per-tenant shared/exclusive advisory lock).
                 Go: zero dangling references; only unreferenced objects older than the grace period
                 collected. Negative control: the same race without the lock must produce dangling
                 references, or the stress does not exercise the race. AC-1.53: deleting tenant B's
                 identical object leaves tenant A's readable.
  ac_2_11        Dictionary attacker holding every stored value but not the key cannot match any token
                 with SHA-256, a SHA-256 prefix, or HMAC keyed with any stored value. Positive control:
                 the same attacker with the derived workspace key matches every token.

Usage: CYBERFORGE_DATABASE_URL=... python spikes/phase4/run_r1.py OUT.json
"""
import base64
import hashlib
import hmac
import json
import os
import random
import statistics
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import psycopg  # noqa: E402

from cyberforge.twin import redaction  # noqa: E402
from cyberforge.twin.store import APP_ROLE, default_dsns, migrate  # noqa: E402

N_PER_TENANT = 500_000
REVISIONS = 200
MANIFEST = 1000
SAMPLES_POINT = 4000
SAMPLES_MANIFEST = 400

DDL = f"""
DROP SCHEMA IF EXISTS r1 CASCADE;
CREATE SCHEMA r1;
CREATE TABLE r1.ev_rls(tenant text NOT NULL, hash text NOT NULL, body text NOT NULL, PRIMARY KEY(tenant, hash));
CREATE TABLE r1.ev_plain(tenant text NOT NULL, hash text NOT NULL, body text NOT NULL, PRIMARY KEY(tenant, hash));
CREATE TABLE r1.mf_rls(tenant text NOT NULL, revision int NOT NULL, hash text NOT NULL, PRIMARY KEY(tenant, revision, hash));
CREATE TABLE r1.mf_plain(tenant text NOT NULL, revision int NOT NULL, hash text NOT NULL, PRIMARY KEY(tenant, revision, hash));
CREATE TABLE r1.rev_rls(tenant text NOT NULL, id int NOT NULL, parent int, PRIMARY KEY(tenant, id));
CREATE TABLE r1.gc_blob(tenant text NOT NULL, hash text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY(tenant, hash));
CREATE TABLE r1.gc_ref(tenant text NOT NULL, id bigserial, hash text NOT NULL, PRIMARY KEY(tenant, id));
CREATE TABLE r1.gc_log(tenant text NOT NULL, hash text NOT NULL, created_at timestamptz NOT NULL, swept_at timestamptz NOT NULL);
GRANT USAGE ON SCHEMA r1 TO {APP_ROLE};
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA r1 TO {APP_ROLE};
GRANT USAGE ON ALL SEQUENCES IN SCHEMA r1 TO {APP_ROLE};
"""
RLS = ["ev_rls", "mf_rls", "rev_rls", "gc_blob", "gc_ref", "gc_log"]


def setup(owner):
    with psycopg.connect(owner, autocommit=True) as c:
        c.execute(DDL)
        for t in RLS:
            c.execute(f"ALTER TABLE r1.{t} ENABLE ROW LEVEL SECURITY")
            c.execute(f"ALTER TABLE r1.{t} FORCE ROW LEVEL SECURITY")
            c.execute(f"CREATE POLICY t ON r1.{t} USING (tenant = current_setting('cf.tenant', true)) "
                      f"WITH CHECK (tenant = current_setting('cf.tenant', true))")


def load(owner):
    t0 = time.monotonic()
    with psycopg.connect(owner, autocommit=True) as c:
        # The owner is subject to FORCE RLS too; bind each tenant for its own rows.
        for tenant in ("A", "B"):
            c.execute("SELECT set_config('cf.tenant', %s, false)", (tenant,))
            for tbl in ("ev_rls", "ev_plain"):
                c.execute(f"INSERT INTO r1.{tbl} SELECT %s, md5(%s || g::text), repeat(md5(g::text), 4) "
                          f"FROM generate_series(1, %s) g", (tenant, tenant, N_PER_TENANT))
            c.execute("INSERT INTO r1.rev_rls SELECT %s, r, NULLIF(r - 1, 0) FROM generate_series(1, %s) r", (tenant, REVISIONS))
            for tbl in ("mf_rls", "mf_plain"):
                c.execute(f"INSERT INTO r1.{tbl} SELECT %s, r, md5(%s || (1 + ((r * 7919 + e * 104729) %% %s))::text) "
                          f"FROM generate_series(1, %s) r, generate_series(1, %s) e ON CONFLICT DO NOTHING",
                          (tenant, tenant, N_PER_TENANT, REVISIONS, MANIFEST))
        c.execute("ANALYZE r1.ev_rls; ANALYZE r1.ev_plain; ANALYZE r1.mf_rls; ANALYZE r1.mf_plain")
        counts = {t: c.execute(f"SELECT count(*) FROM r1.{t}").fetchone()[0] for t in ("ev_plain", "mf_plain")}
    return {"seconds": round(time.monotonic() - t0, 1), "entity_versions_per_table": counts["ev_plain"] * 2 // 2,
            "manifest_rows_per_table": counts["mf_plain"]}


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def rls_overhead(app):
    rnd = random.Random(20261211)
    point = {"rls": [], "plain": []}
    manifest = {"rls": [], "plain": []}
    rows_seen = {"rls": 0, "plain": 0}
    with psycopg.connect(app, autocommit=False) as c:
        c.execute("SELECT set_config('cf.tenant', 'A', false)")
        c.commit()
        # Cross-tenant visibility check on the RLS table and its control.
        vis_b_rls = c.execute("SELECT count(*) FROM r1.ev_rls WHERE tenant='B'").fetchone()[0]
        vis_b_plain = c.execute("SELECT count(*) FROM r1.ev_plain WHERE tenant='B'").fetchone()[0]
        c.commit()
        work = [("point", k) for k in ("rls", "plain") for _ in range(SAMPLES_POINT)]
        work += [("manifest", k) for k in ("rls", "plain") for _ in range(SAMPLES_MANIFEST)]
        rnd.shuffle(work)
        # Warm-up: one pass over every manifest per table, then 2,000 point reads.
        for k in ("rls", "plain"):
            for r in range(1, REVISIONS + 1, 10):
                c.execute(f"SELECT count(*) FROM r1.mf_{k} m JOIN r1.ev_{k} e ON e.tenant=m.tenant AND e.hash=m.hash "
                          f"WHERE m.tenant=%s AND m.revision=%s", ("A", r), prepare=True).fetchone()
            for _ in range(1000):
                c.execute(f"SELECT body FROM r1.ev_{k} WHERE tenant=%s AND hash=md5(%s)",
                          ("A", "A" + str(rnd.randint(1, N_PER_TENANT))), prepare=True).fetchone()
        c.commit()
        for kind, k in work:
            if kind == "point":
                key = "A" + str(rnd.randint(1, N_PER_TENANT))
                t0 = time.perf_counter_ns()
                row = c.execute(f"SELECT body FROM r1.ev_{k} WHERE tenant=%s AND hash=md5(%s)", ("A", key), prepare=True).fetchone()
                point[k].append((time.perf_counter_ns() - t0) / 1e6)
                assert row is not None
            else:
                r = rnd.randint(1, REVISIONS)
                t0 = time.perf_counter_ns()
                rows = c.execute(f"SELECT e.hash, e.body FROM r1.mf_{k} m JOIN r1.ev_{k} e ON e.tenant=m.tenant AND e.hash=m.hash "
                                 f"WHERE m.tenant=%s AND m.revision=%s", ("A", r), prepare=True).fetchall()
                manifest[k].append((time.perf_counter_ns() - t0) / 1e6)
                rows_seen[k] += len(rows)
        c.commit()
        plans = {k: [r[0] for r in c.execute(
            f"EXPLAIN SELECT e.hash FROM r1.mf_{k} m JOIN r1.ev_{k} e ON e.tenant=m.tenant AND e.hash=m.hash "
            f"WHERE m.tenant='A' AND m.revision=7")] for k in ("rls", "plain")}
        c.commit()

    def summary(d):
        out = {k: {"n": len(v), "p50_ms": round(statistics.median(v), 4), "p95_ms": round(pct(v, 95), 4)} for k, v in d.items()}
        out["p95_overhead_pct"] = round(100 * (out["rls"]["p95_ms"] / out["plain"]["p95_ms"] - 1), 1)
        out["p50_overhead_pct"] = round(100 * (out["rls"]["p50_ms"] / out["plain"]["p50_ms"] - 1), 1)
        return out
    p, m = summary(point), summary(manifest)
    return {"point_lookup": p, "manifest_read_1000": m, "rows_read": rows_seen,
            "tenant_B_rows_visible_to_A": {"rls": vis_b_rls, "plain_control": vis_b_plain},
            "plans": plans,
            "go": p["p95_overhead_pct"] <= 20 and m["p95_overhead_pct"] <= 20 and vis_b_rls == 0 and vis_b_plain > 0}


def ac_1_31(app):
    """Tenant B holds an uncommitted insert of hash X; tenant A inserts X with a 2 s lock timeout."""
    x = hashlib.sha256(b"identical-content").hexdigest()
    res = {}
    b = psycopg.connect(app, autocommit=False)
    a = psycopg.connect(app, autocommit=False)
    a2 = psycopg.connect(app, autocommit=False)
    try:
        b.execute("SELECT set_config('cf.tenant','B',true)")
        b.execute("INSERT INTO r1.ev_rls VALUES ('B', %s, 'same') ON CONFLICT DO NOTHING", (x,))
        a.execute("SELECT set_config('cf.tenant','A',true)")
        a.execute("SET LOCAL lock_timeout = '2s'")
        t0 = time.monotonic()
        a.execute("INSERT INTO r1.ev_rls VALUES ('A', %s, 'same') ON CONFLICT DO NOTHING", (x,))
        res["tenant_A_insert_wait_s"] = round(time.monotonic() - t0, 4)
        res["tenant_A_insert_error"] = None
        # Positive control: A's own uncommitted row now blocks a second A insert of the same key.
        a2.execute("SELECT set_config('cf.tenant','A',true)")
        a2.execute("SET LOCAL lock_timeout = '500ms'")
        t0 = time.monotonic()
        try:
            a2.execute("INSERT INTO r1.ev_rls VALUES ('A', %s, 'same') ON CONFLICT DO NOTHING", (x,))
            res["control_same_tenant_blocked"] = False
        except psycopg.errors.LockNotAvailable:
            res["control_same_tenant_blocked"] = True
        res["control_wait_s"] = round(time.monotonic() - t0, 3)
        a2.rollback()
        a.commit()
        b.commit()
    finally:
        for c in (a, a2, b):
            c.close()
    with psycopg.connect(app, autocommit=True) as c:
        for t in ("A", "B"):
            c.execute("SELECT set_config('cf.tenant', %s, false)", (t,))
            res[f"rows_for_hash_visible_as_{t}"] = c.execute("SELECT array_agg(tenant ORDER BY tenant) FROM r1.ev_rls WHERE hash=%s", (x,)).fetchone()[0]
    with psycopg.connect(default_dsns()[0], autocommit=True) as c:
        # The owner may be a superuser (RLS bypassed); filter by tenant explicitly either way.
        own = {}
        for t in ("A", "B"):
            c.execute("SELECT set_config('cf.tenant', %s, false)", (t,))
            own[t] = c.execute("SELECT count(*) FROM r1.ev_rls WHERE tenant=%s AND hash=%s", (t, x)).fetchone()[0]
        own_a, own_b = own["A"], own["B"]
    res["one_row_per_tenant"] = own_a == 1 and own_b == 1
    res["go"] = (res["tenant_A_insert_wait_s"] < 0.5 and res["one_row_per_tenant"]
                 and res["rows_for_hash_visible_as_A"] == ["A"] and res["rows_for_hash_visible_as_B"] == ["B"]
                 and res["control_same_tenant_blocked"])
    return res


GRACE_S = 600
BATCH = 3


def gc_round(app, locked, seed):
    """Seed old orphans (dedup targets and true garbage) and young orphans, then race."""
    rnd = random.Random(seed)
    tenant = "A"
    targets = [f"old-target-{seed}-{i}" for i in range(200)]
    garbage = [f"old-garbage-{seed}-{i}" for i in range(50)]
    young = [f"young-{seed}-{i}" for i in range(20)]
    with psycopg.connect(app, autocommit=True) as c:
        c.execute("SELECT set_config('cf.tenant', %s, false)", (tenant,))
        c.execute("DELETE FROM r1.gc_ref; DELETE FROM r1.gc_blob; DELETE FROM r1.gc_log")
        for h in targets + garbage:
            c.execute("INSERT INTO r1.gc_blob VALUES (%s, %s, clock_timestamp() - interval '1 hour')", (tenant, h))
        for h in young:
            c.execute("INSERT INTO r1.gc_blob VALUES (%s, %s, clock_timestamp())", (tenant, h))
    stop = threading.Event()
    stats = {"sweeps": 0, "dedup_hits": 0, "fresh_inserts": 0}
    lock = threading.Lock()

    def sweeper():
        # A batched sweeper (bounded transactions): each sweep collects at most BATCH objects, so old
        # unreferenced content stays a live deduplication target throughout the round.
        with psycopg.connect(app, autocommit=False) as c:
            while True:
                c.execute("SELECT set_config('cf.tenant', %s, true)", (tenant,))
                if locked:
                    c.execute("SELECT pg_advisory_xact_lock(hashtext('gc:' || %s))", (tenant,))
                n = c.execute("WITH v AS (SELECT b.hash FROM r1.gc_blob b WHERE b.tenant=%s AND b.created_at < clock_timestamp() - make_interval(secs => %s) "
                              "AND NOT EXISTS (SELECT 1 FROM r1.gc_ref r WHERE r.tenant=b.tenant AND r.hash=b.hash) ORDER BY random() LIMIT %s), "
                              "d AS (DELETE FROM r1.gc_blob b USING v WHERE b.tenant=%s AND b.hash=v.hash RETURNING b.tenant, b.hash, b.created_at) "
                              "INSERT INTO r1.gc_log SELECT tenant, hash, created_at, clock_timestamp() FROM d",
                              (tenant, GRACE_S, BATCH, tenant)).rowcount
                c.commit()
                with lock:
                    stats["sweeps"] += 1
                if stop.is_set() and n == 0:
                    return
                time.sleep(0.001)

    jobs = list(targets)
    rnd.shuffle(jobs)
    q = list(enumerate(jobs))

    def materializer(wid):
        r = random.Random(seed * 100 + wid)
        with psycopg.connect(app, autocommit=False) as c:
            while True:
                with lock:
                    if not q:
                        return
                    _, h = q.pop()
                c.execute("SELECT set_config('cf.tenant', %s, true)", (tenant,))
                if locked:
                    c.execute("SELECT pg_advisory_xact_lock_shared(hashtext('gc:' || %s))", (tenant,))
                hit = c.execute("SELECT 1 FROM r1.gc_blob WHERE tenant=%s AND hash=%s", (tenant, h)).fetchone()
                if hit:
                    with lock:
                        stats["dedup_hits"] += 1
                else:
                    c.execute("INSERT INTO r1.gc_blob(tenant, hash) VALUES (%s, %s) ON CONFLICT DO NOTHING", (tenant, h))
                    with lock:
                        stats["fresh_inserts"] += 1
                time.sleep(r.uniform(0, 0.015))  # widen the window between dedup check and reference
                c.execute("INSERT INTO r1.gc_ref(tenant, hash) VALUES (%s, %s)", (tenant, h))
                c.commit()

    sw = threading.Thread(target=sweeper)
    sw.start()
    ws = [threading.Thread(target=materializer, args=(i,)) for i in range(8)]
    for w in ws:
        w.start()
    for w in ws:
        w.join()
    stop.set()
    sw.join()
    with psycopg.connect(app, autocommit=True) as c:
        c.execute("SELECT set_config('cf.tenant', %s, false)", (tenant,))
        dangling = c.execute("SELECT count(*) FROM r1.gc_ref r WHERE NOT EXISTS (SELECT 1 FROM r1.gc_blob b WHERE b.tenant=r.tenant AND b.hash=r.hash)").fetchone()[0]
        refs = c.execute("SELECT count(*) FROM r1.gc_ref").fetchone()[0]
        collected = [r[0] for r in c.execute("SELECT hash FROM r1.gc_log")]
        young_collected = c.execute("SELECT count(*) FROM r1.gc_log WHERE created_at >= swept_at - make_interval(secs => %s)", (GRACE_S,)).fetchone()[0]
        referenced_now_collected_still_missing = dangling
    garbage_collected = sum(1 for h in collected if h in set(garbage))
    return {"locked": locked, "materializations": refs, "dangling_references": dangling,
            "collected": len(collected), "true_garbage_collected": garbage_collected,
            "young_collected": young_collected, "collected_outside_seeded_old_set": sum(1 for h in collected if h not in set(targets + garbage)),
            "unrecovered_dangling": referenced_now_collected_still_missing, **stats}


def ac_1_33(app):
    with_lock = [gc_round(app, True, s) for s in (1, 2, 3)]
    without = [gc_round(app, False, s) for s in (11, 12, 13)]
    # AC-1.53: identical object in two tenants; delete tenant B's, tenant A's stays readable.
    with psycopg.connect(app, autocommit=True) as c:
        for t in ("A", "B"):
            c.execute("SELECT set_config('cf.tenant', %s, false)", (t,))
            c.execute("INSERT INTO r1.gc_blob(tenant, hash) VALUES (%s, 'shared-object') ON CONFLICT DO NOTHING", (t,))
        c.execute("SELECT set_config('cf.tenant', 'B', false)")
        c.execute("DELETE FROM r1.gc_blob WHERE tenant='B'")
        b_left = c.execute("SELECT count(*) FROM r1.gc_blob").fetchone()[0]
        c.execute("SELECT set_config('cf.tenant', 'A', false)")
        a_has = c.execute("SELECT count(*) FROM r1.gc_blob WHERE hash='shared-object'").fetchone()[0]
    go = (all(r["dangling_references"] == 0 and r["materializations"] == 200 and r["young_collected"] == 0
              and r["collected_outside_seeded_old_set"] == 0 and r["true_garbage_collected"] == 50 for r in with_lock)
          and any(r["dangling_references"] > 0 for r in without) and a_has == 1 and b_left == 0)
    return {"grace_s": GRACE_S, "with_lock": with_lock, "negative_control_without_lock": without,
            "ac_1_53_delete_B_leaves_A": {"tenant_B_rows_after_delete": b_left, "tenant_A_identical_object_readable": a_has == 1},
            "go": go}


def ac_2_11():
    """Dictionary attack on stored redaction tokens; secrets deliberately low-entropy."""
    master = bytes(range(32))  # synthetic master key, held outside the "dump"
    secrets = {"snmp-community": b"public", "panos-secret": b"Summer2026!"}
    cfg = ("hostname fw-dict\nsnmp-server community public RO\n"
           "set network ike gateway gw1 authentication pre-shared-key key Summer2026!\n")
    epoch = 1
    key = redaction.workspace_key(master, "ws-dict", epoch)
    red, n = redaction.redact(cfg, key, epoch)
    tokens = redaction.TOKEN.findall(red)
    tags = [t[2] for t in tokens]
    # Everything the attacker holds: the redacted config, workspace id, epoch, every token and line,
    # and a digest of the stored blob (as the store would keep it).
    dump_values = set(red.split()) | set(red.splitlines()) | {"ws-dict", str(epoch), hashlib.sha256(red.encode()).hexdigest()}
    dump_values |= {t for t in tags}
    dictionary = [b"public", b"private", b"cisco", b"Summer2026!", b"password", b"admin", b"secret", b"Winter2026!"]
    kinds = ["snmp-community", "panos-secret"]

    def b32(b):
        return base64.b32encode(b).decode().rstrip("=")

    def candidates(word):
        out = set()
        for kind in kinds:
            msg = b"cf-redact-v1\x00" + kind.encode() + b"\x00" + word
            for m in (word, msg):
                h = hashlib.sha256(m).digest()
                out |= {b32(h[:16]), b32(h)[:26], hashlib.sha256(m).hexdigest()[:26].upper()}
            for k in dump_values:
                h = hmac.new(k.encode(), msg, hashlib.sha256).digest()
                out.add(b32(h[:16]))
        return out
    t0 = time.monotonic()
    attempts, matched = 0, 0
    for w in dictionary:
        c = candidates(w)
        attempts += len(c)
        matched += sum(1 for t in tags if t in c)
    # Positive control: with the derived key the same attacker matches every token.
    ctrl = 0
    for w in dictionary:
        for kind in kinds:
            tk = redaction.token(key, kind, epoch, w)
            ctrl += sum(1 for t in tokens if f"<<redacted:v1:{t[0]}:k{t[1]}:{t[2]}>>" == tk)
    secret_in_dump = any(s.decode() in red for s in secrets.values())
    return {"tokens": len(tags), "redactions": n, "dictionary_words": len(dictionary),
            "candidate_tags_tried": attempts, "matches_without_key": matched,
            "matches_with_key_positive_control": ctrl, "plaintext_secret_in_dump": secret_in_dump,
            "seconds": round(time.monotonic() - t0, 3),
            "go": n == 2 and matched == 0 and ctrl == len(tags) and not secret_in_dump}


def main(out):
    owner, app, pw = default_dsns()
    if not owner:
        sys.exit("needs CYBERFORGE_DATABASE_URL")
    migrate(owner, pw)
    setup(owner)
    with psycopg.connect(owner) as c:
        server = c.execute("SHOW server_version").fetchone()[0]
    result = {"spike": "R1", "postgres": server, "load": load(owner)}
    result["rls_overhead"] = rls_overhead(app)
    print("rls", json.dumps(result["rls_overhead"]["point_lookup"]), json.dumps(result["rls_overhead"]["manifest_read_1000"]), flush=True)
    result["ac_1_31"] = ac_1_31(app)
    print("ac_1_31", result["ac_1_31"]["go"], flush=True)
    result["ac_1_33"] = ac_1_33(app)
    print("ac_1_33", result["ac_1_33"]["go"], flush=True)
    result["ac_2_11"] = ac_2_11()
    print("ac_2_11", result["ac_2_11"]["go"], flush=True)
    result["go"] = all(result[k]["go"] for k in ("rls_overhead", "ac_1_31", "ac_1_33", "ac_2_11"))
    with open(out, "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    print("R1 go:", result["go"])


if __name__ == "__main__":
    main(sys.argv[1])
