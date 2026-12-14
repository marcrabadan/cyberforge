"""Workspace-scoped authorization (contract C13; E09). Checked at the API, at job claim, at
publication and at access. An unauthorized request is answered exactly like a missing object."""
from .store import NotFound

ACTIONS = {"read": "viewer", "export": "viewer", "import": "editor", "run": "editor", "delete": "editor", "edit": "editor"}
RANK = {"viewer": 1, "editor": 2}


def role_of(twin, principal, workspace):
    if not isinstance(workspace, str) or not workspace:
        return None
    # Bound to the workspace like every runtime query: the directory tables are row-level scoped (Track O-1).
    with twin.tx(workspace) as c:
        r = c.execute("SELECT g.role FROM twin.grants g JOIN twin.workspace w ON w.id=g.workspace "
                      "WHERE g.principal=%s AND g.workspace=%s AND NOT w.deleted", (principal, workspace)).fetchone()
    return r[0] if r else None


def authorize(twin, principal, workspace, action):
    """Return the role, or raise PermissionError (known workspace, insufficient role) / NotFound."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action}")
    role = role_of(twin, principal, workspace)
    if role is None:
        raise NotFound("workspace")
    if RANK[role] < RANK[ACTIONS[action]]:
        raise PermissionError(action)
    return role


# ---- administration (migration/owner identity) ---------------------------------------------
def create_workspace(admin, workspace, tenant):
    admin.execute("INSERT INTO twin.workspace(id, tenant) VALUES (%s,%s) ON CONFLICT (id) DO UPDATE SET deleted=false", (workspace, tenant))


def grant(admin, principal, workspace, role):
    admin.execute("INSERT INTO twin.grants VALUES (%s,%s,%s) ON CONFLICT (principal, workspace) DO UPDATE SET role=excluded.role",
                  (principal, workspace, role))


def revoke(admin, principal, workspace):
    admin.execute("DELETE FROM twin.grants WHERE principal=%s AND workspace=%s", (principal, workspace))


APPEND_ONLY = ("audit", "decision")


def delete_workspace(twin, admin, principal, workspace):
    """Delete one workspace's rows through the application identity (RLS-bound), then retire it."""
    authorize(twin, principal, workspace, "delete")
    from .store import RLS_TABLES
    with twin.tx(workspace) as c:
        for t in reversed(RLS_TABLES):
            if t not in APPEND_ONLY:
                c.execute(f"DELETE FROM twin.{t} WHERE workspace=%s", (workspace,))
    # The application identity cannot delete audit rows or decisions (AC-1.27); erasing a deleted workspace's
    # record is an operator action through the migration identity.
    for t in APPEND_ONLY:
        admin.execute(f"DELETE FROM twin.{t} WHERE workspace=%s", (workspace,))
    if admin.execute("SELECT to_regclass('twin.redaction_key')").fetchone()[0]:
        from ..redaction_keys import destroy
        destroy(admin, workspace)          # crypto-shredding (AC-2.15)
    admin.execute("DELETE FROM twin.grants WHERE workspace=%s", (workspace,))
    admin.execute("UPDATE twin.workspace SET deleted=true WHERE id=%s", (workspace,))
