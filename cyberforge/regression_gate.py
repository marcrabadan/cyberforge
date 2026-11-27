"""Offline CI gate: fail on missing, stale or failed modeled regression evidence."""
import argparse,json
from datetime import datetime,timezone,timedelta
from pathlib import Path
def check(report,ident,max_age_minutes,now=None,*,project,candidate,candidate_sha256,baseline_sha256):
    now=now or datetime.now(timezone.utc)
    if report.get("schema")!="cyberforge/report/v1": raise ValueError("Unsupported integration report")
    entries=[x for x in report.get("regression",[]) if x.get("id")==ident]
    if len(entries)!=1: raise ValueError("Expected exactly one matching plan")
    latest=entries[0].get("latest")
    if report.get("project")!=project or not latest or any(latest.get(k)!=v for k,v in {"project":project,"plan":ident,"candidate":candidate,"candidate_sha256":candidate_sha256,"baseline_sha256":baseline_sha256}.items()): raise ValueError("Regression result does not match expected project, plan or snapshot content")
    import re
    if not all(re.fullmatch(r"[a-f0-9]{64}",v) for v in (candidate_sha256,baseline_sha256)): raise ValueError("Expected SHA256 snapshot digests")
    if not latest or latest.get("passed") is not True: raise ValueError("Regression gate failed or has no result")
    if not latest.get("cases") or not all(c.get("passed") is True for c in latest["cases"]): raise ValueError("Missing or failed cases")
    at=datetime.fromisoformat(latest["at"])
    if at.tzinfo is None or at>now+timedelta(seconds=30) or now-at>timedelta(minutes=max_age_minutes): raise ValueError("Result stale or invalid timestamp")
    return len(latest["cases"])
def main():
    p=argparse.ArgumentParser()
    p.add_argument("report",type=Path);p.add_argument("--plan",required=True);p.add_argument("--max-age-minutes",type=int,default=120)
    p.add_argument("--project",required=True);p.add_argument("--candidate",required=True);p.add_argument("--candidate-sha256",required=True);p.add_argument("--baseline-sha256",required=True)
    a=p.parse_args()
    try:
        if not 1<=a.max_age_minutes<=10080 or a.report.stat().st_size>10000000: raise ValueError("Invalid input limit")
        n=check(json.loads(a.report.read_text()),a.plan,a.max_age_minutes,project=a.project,candidate=a.candidate,candidate_sha256=a.candidate_sha256,baseline_sha256=a.baseline_sha256)
    except (ValueError,TypeError,KeyError,OSError) as e:
        print("FAIL:",e);raise SystemExit(1)
    print("PASS:",n,"modeled failure cases")
if __name__=="__main__": main()
