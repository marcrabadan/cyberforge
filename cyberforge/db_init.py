"""Explicit schema bootstrap; run using a migration credential, not the API role."""
from . import store
if __name__=="__main__":
    if not store.postgres(): raise SystemExit("Set CYBERFORGE_DATABASE_URL to PostgreSQL")
    store.initialize()
    print("CyberForge schema initialized")
