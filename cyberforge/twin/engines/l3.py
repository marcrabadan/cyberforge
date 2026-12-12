"""L3 configuration analysis behind the engine contract (ADR-0004, ADR-0014; E04).

Two adapters with one normalized answer type, FLOW(PERMIT|DENY|UNKNOWN, witness):
* `l3-table@1`, a deterministic table adapter (orchestration experiments, CI without Batfish);
* `l3-batfish@3660/54cb0ed`, the pinned Batfish pair from spike S4, with the coverage gate that
  spikes S1/S2 require:
    - any red-flag init issue makes every answer UNKNOWN;
    - an unrecognized line in a used stanza (routing, zones, interfaces, security rules) on a node
      the flow traverses makes the answer UNKNOWN;
    - an undefined reference on a traversed node makes the answer UNKNOWN;
    - a PAN-OS rule whose application is not `any` and which the trace matches makes it UNKNOWN.
A required flow is PERMIT only when the forward flow is delivered and its reply is delivered.
The reply is traced with Batfish's bidirectional traceroute, so a stateful firewall's session
admits it; tracing the reply as a new, independent flow would wrongly deny it (found in E04).
"""
import re

TABLE_VERSION = "l3-table@1"
BATFISH_VERSION = "l3-batfish@2026.8.19.3660/sha256:54cb0ed94fd9"
DELIVERED = {"ACCEPTED", "DELIVERED_TO_SUBNET", "EXITS_NETWORK"}
USED_STANZA = re.compile(r"^(set (rulebase security|zone|network (interface|virtual-router))|interface |router |ip route|ip access-list)")


def table_answer(table, flow_id):
    v = table.get(flow_id)
    if v is None:
        return {"verdict": "UNKNOWN", "witness": "flow not in table"}
    return {"verdict": v[0], "witness": v[1] if len(v) > 1 else None}


class BatfishAdapter:
    """Answers flows on one snapshot. `locations` maps host -> (node, ingress interface, address)."""

    def __init__(self, session, snapshot, configs, locations):
        self.bf, self.snap, self.locations = session, snapshot, locations
        self.app_id_rules = set()
        for text in configs.values():
            for m in re.finditer(r"set rulebase security rules (\S+) application (\S+)", text):
                if m.group(2) != "any":
                    self.app_id_rules.add(m.group(1))
        from ..bfutil import frame_rows
        issues = frame_rows(self.bf.q.initIssues().answer(snapshot=snapshot).frame())
        self.red_flag = [i["Details"][:200] for i in issues if "redflag" in str(i["Type"]).lower()]
        warns = frame_rows(self.bf.q.parseWarning().answer(snapshot=snapshot).frame())
        self.bad_lines = {}
        for w in warns:
            if USED_STANZA.match(w["Text"] or ""):
                node = w["Filename"].rsplit("/", 1)[-1].split(".")[0]
                self.bad_lines.setdefault(node, []).append(w["Text"])
        refs = frame_rows(self.bf.q.undefinedReferences().answer(snapshot=snapshot).frame())
        self.undefined = {}
        for r in refs:
            node = r["File_Name"].rsplit("/", 1)[-1].split(".")[0]
            self.undefined.setdefault(node, []).append(f"{r['Struct_Type']} {r['Ref_Name']}")

    def _bidir(self, src, dst, proto, sport, dport):
        from pybatfish.datamodel.flow import HeaderConstraints
        node, iface, sip = self.locations[src]
        dip = self.locations[dst][2]
        hc = HeaderConstraints(srcIps=sip, dstIps=dip, ipProtocols=[proto], srcPorts=str(sport), dstPorts=str(dport))
        fr = self.bf.q.bidirectionalTraceroute(startLocation=f"@enter({node}[{iface}])", headers=hc).answer(snapshot=self.snap).frame()
        fwd = [t for r in fr.itertuples() for t in r.Forward_Traces]
        rev = [t for r in fr.itertuples() for t in (r.Reverse_Traces or [])]
        def summary(traces):
            return sorted({h.node for t in traces for h in t.hops}), "\n".join(str(t) for t in traces)
        return fwd, rev, summary(fwd), summary(rev)

    def _matched_rules(self, src, dst, proto, sport, dport, nodes):
        from pybatfish.datamodel.flow import HeaderConstraints
        hc = HeaderConstraints(srcIps=self.locations[src][2], dstIps=self.locations[dst][2], ipProtocols=[proto],
                               srcPorts=str(sport), dstPorts=str(dport))
        out = set()
        for n in nodes:
            fr = self.bf.q.testFilters(headers=hc, nodes=n, filters="/^zone~.*~to~zone~/").answer(snapshot=self.snap).frame()
            out |= {str(r.Line_Content) for r in fr.itertuples()}
        return out

    def flow(self, src, dst, proto, dport):
        if self.red_flag:
            return {"verdict": "UNKNOWN", "witness": "snapshot red flag: " + self.red_flag[0]}
        fwd, rev, (nodes_f, text_f), (nodes_r, text_r) = self._bidir(src, dst, proto, 49152, dport)
        for n in sorted(set(nodes_f) | set(nodes_r)):
            if n in self.bad_lines:
                return {"verdict": "UNKNOWN", "witness": f"unrecognized configuration on {n}: {self.bad_lines[n][0]}"}
            if n in self.undefined:
                return {"verdict": "UNKNOWN", "witness": f"undefined reference on {n}: {self.undefined[n][0]}"}
        if self.app_id_rules:
            # Traces do not name PAN-OS security rules, so ask which rule each zone-pair policy
            # would match for this flow. Conservative: any matching App-ID rule makes it UNKNOWN.
            matched = self._matched_rules(src, dst, proto, 49152, dport, nodes_f)
            hit = sorted(matched & self.app_id_rules)
            if hit:
                return {"verdict": "UNKNOWN", "witness": f"rule {hit[0]} matches on application identity, which configuration cannot decide"}
        ok_f = bool(fwd) and all(t.disposition in DELIVERED for t in fwd)
        ok_r = bool(rev) and all(t.disposition in DELIVERED for t in rev)
        if ok_f and ok_r:
            return {"verdict": "PERMIT", "witness": None}
        which, text = ("forward", text_f) if not ok_f else ("return", text_r)
        return {"verdict": "DENY", "witness": f"{which}: " + " | ".join(l.strip() for l in text.splitlines() if l.strip())[:600]}
