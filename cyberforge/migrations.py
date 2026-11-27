"""Transactional, forward-only schema migrations. Production runtime never performs DDL."""
MIGRATIONS=(
    (1,(
        "CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, data TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS audit_events (project_id TEXT NOT NULL, event_id TEXT PRIMARY KEY, actor TEXT NOT NULL, tenant TEXT NOT NULL, operation TEXT NOT NULL, created TEXT NOT NULL)",
        "CREATE INDEX IF NOT EXISTS audit_project_idx ON audit_events(project_id,created)",
        "CREATE TABLE IF NOT EXISTS request_limits (subject TEXT NOT NULL, window_id BIGINT NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(subject,window_id))",
    )),
    (2,("CREATE INDEX IF NOT EXISTS request_limits_window_idx ON request_limits(window_id)",)),
    (3,("CREATE TABLE IF NOT EXISTS scim_users (id TEXT PRIMARY KEY, tenant TEXT NOT NULL, subject TEXT NOT NULL, username TEXT NOT NULL, active INTEGER NOT NULL, deleted INTEGER NOT NULL, created TEXT NOT NULL, modified TEXT NOT NULL, UNIQUE(tenant,subject), UNIQUE(tenant,username))",)),
)
LATEST=MIGRATIONS[-1][0]

def apply(db):
    db.execute("CREATE TABLE IF NOT EXISTS schema_versions (version INTEGER PRIMARY KEY)")
    done={r[0] for r in db.execute("SELECT version FROM schema_versions")}
    if not done<=set(range(1,LATEST+1)) or done!=set(range(1,max(done,default=0)+1)):
        raise ValueError("Unsupported or incomplete schema migration history")
    for version,statements in MIGRATIONS:
        if version in done: continue
        for sql in statements: db.execute(sql)
        db.execute("INSERT INTO schema_versions(version) VALUES (?)",(version,))

def require_current(db):
    done={r[0] for r in db.execute("SELECT version FROM schema_versions")}
    if done!=set(range(1,LATEST+1)): raise ValueError("Schema migration required before startup")
