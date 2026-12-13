"""Canonical serialization and content hashing (Increment 1 task 1)."""
import hashlib
import json

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def digest(obj):
    return "sha256:" + hashlib.sha256(canon(obj).encode()).hexdigest()
