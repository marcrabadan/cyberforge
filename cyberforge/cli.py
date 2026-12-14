"""Command line for change validation (Increment 1 slice 6; AC-1.15, AC-1.16).

    python -m cyberforge.cli validate --url URL --workspace WS --change ID [--allow-incomplete]
    python -m cyberforge.cli reproduce --url URL --workspace WS --run RUN

The token comes from ``CYBERFORGE_CLI_TOKEN``. The command validates the change synchronously and prints the
sealed report. Its exit code is the sealed aggregate's: PASS 0, FAIL 1, UNKNOWN 2, INCOMPLETE 3, ERROR 10. A
profile that cannot run without ``--allow-incomplete`` exits 4 and prints the missing capabilities; any other
refusal exits 5. The CLI never computes a verdict itself.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

NOT_RUNNABLE, REFUSED, DIFFERENT = 4, 5, 6


def http(method, url, token, body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def validate(base, workspace, change, token, allow_incomplete=False, send=http, out=sys.stdout):
    status, body = send("POST", base.rstrip("/") + "/api/v2/workspaces/" + workspace + "/changes/" + change + "/validate", token,
                        {"allow_incomplete": allow_incomplete, "sync": True})
    if status == 422 and isinstance(body, dict) and isinstance(body.get("detail"), dict) and body["detail"].get("error") == "profile-not-runnable":
        out.write(json.dumps(body["detail"], indent=2) + "\n")
        return NOT_RUNNABLE
    if status != 200 or not (body or {}).get("verdict"):
        out.write(json.dumps({"status": status, "body": body}, indent=2) + "\n")
        return REFUSED
    out.write(json.dumps({"change": body["id"], "run": body["run"], "state": body["state"], **body["verdict"]}, indent=2) + "\n")
    return int(body["verdict"]["exit_code"])


def reproduce(base, workspace, run, token, send=http, out=sys.stdout):
    """Re-run a sealed run's pinned inputs and compare verdict bodies; exit 0 when identical, 6 when not."""
    status, body = send("POST", base.rstrip("/") + "/api/v2/workspaces/" + workspace + "/runs/" + run + "/reproduce", token, {})
    out.write(json.dumps(body if status == 200 else {"status": status, "body": body}, indent=2) + "\n")
    if status != 200:
        return REFUSED
    return 0 if body["identical"] else DIFFERENT


def main(argv=None):
    p = argparse.ArgumentParser(prog="cyberforge")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="validate a change and exit with its verdict")
    v.add_argument("--url", required=True)
    v.add_argument("--workspace", required=True)
    v.add_argument("--change", required=True)
    v.add_argument("--allow-incomplete", action="store_true")
    r = sub.add_parser("reproduce", help="re-run a sealed run and check that its verdict body is identical")
    r.add_argument("--url", required=True)
    r.add_argument("--workspace", required=True)
    r.add_argument("--run", required=True)
    a = p.parse_args(argv)
    token = os.environ.get("CYBERFORGE_CLI_TOKEN", "")
    if a.cmd == "reproduce":
        return reproduce(a.url, a.workspace, a.run, token)
    return validate(a.url, a.workspace, a.change, token, a.allow_incomplete)


if __name__ == "__main__":
    sys.exit(main())
