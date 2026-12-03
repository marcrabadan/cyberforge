"""Offline SQLite to PostgreSQL migration; no overwrite, atomic and idempotent."""
import argparse
import json
from pathlib import Path
from . import store

def migrate(source,apply=False):
    if not store.postgres(): raise ValueError("Set CYBERFORGE_DATABASE_URL")
    uri=Path(source).resolve().as_uri()+"?mode=ro"
    # The source is a SQLite file, so this tool runs from a source install, not the container image.
    with store.sqlite().connect(uri,uri=True) as db:
        rows=db.execute("SELECT id,data FROM projects ORDER BY id").fetchall()
    for ident,raw in rows:
        p=json.loads(raw)
        if p["id"]!=ident or not isinstance(p["assets"],list): raise ValueError("Invalid source project")
    if not apply: return {"source_projects":len(rows),"applied":False}
    inserted=0
    with store.connection() as dst:
        dst.execute("LOCK TABLE projects IN EXCLUSIVE MODE")
        for ident,raw in rows:
            existing=dst.execute("SELECT data FROM projects WHERE id=?",(ident,)).fetchone()
            if existing:
                if json.loads(existing[0])!=json.loads(raw): raise ValueError("Conflicting destination project: "+ident)
                continue
            dst.execute("INSERT INTO projects VALUES (?,?)",(ident,raw))
            inserted+=1
    return {"source_projects":len(rows),"inserted":inserted,"applied":True}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    print(json.dumps(migrate(args.source,args.apply)))

if __name__=="__main__": main()
