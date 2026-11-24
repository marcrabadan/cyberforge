"""Local inventory persistence, isolated from lab state."""
import json
import os
import sqlite3
from pathlib import Path
from .core import normalize

def path():
    return Path(os.environ.get("CYBERFORGE_DATA", str(Path.home()/".cyberforge")))

def connect():
    folder=path()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    db=folder/"workspace.db"
    fd=os.open(db, os.O_CREAT | os.O_RDWR, 0o600)
    os.close(fd)
    return sqlite3.connect(db)

def load():
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY, assets TEXT NOT NULL)")
        row=db.execute("SELECT assets FROM workspace WHERE id=1").fetchone()
        return json.loads(row[0]) if row else []

def save(assets):
    assets=normalize(assets)
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY, assets TEXT NOT NULL)")
        db.execute("INSERT INTO workspace VALUES (1,?) ON CONFLICT(id) DO UPDATE SET assets=excluded.assets",(json.dumps(assets),))
    return assets
