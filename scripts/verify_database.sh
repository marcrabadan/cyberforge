#!/usr/bin/env bash
# Only intended for the disposable CI PostgreSQL service, not an external server.
set -euo pipefail
: "${CF_CI_POSTGRES_CONTAINER:?Provide the disposable CI PostgreSQL container ID}"
[[ "${CI:-}" = true ]] || { echo "CI only" >&2; exit 2; }
container="$CF_CI_POSTGRES_CONTAINER"
ci_url=postgresql://cyberforge:ci-only-password@localhost:5432
seed=$(CYBERFORGE_DATABASE_URL="$ci_url/cyberforge" python -m scripts.verify_restored_project seed)
read -r pid rid revision <<<"$seed"
docker exec "$container" createdb -U cyberforge cf_backup_restore
trap 'docker exec "$container" dropdb -U cyberforge cf_backup_restore' EXIT
dump=$(mktemp)
trap 'rm -f "$dump"; docker exec "$container" dropdb -U cyberforge cf_backup_restore' EXIT
docker exec "$container" pg_dump -U cyberforge -Fc cyberforge > "$dump"
docker exec -i "$container" pg_restore -U cyberforge -d cf_backup_restore --exit-on-error < "$dump"
for table in projects audit_events request_limits schema_versions scim_users; do
  query="SELECT count(*) || ':' || COALESCE(md5(string_agg(row_to_json(t)::text, ',' ORDER BY row_to_json(t)::text)), '') FROM $table t;"
  original=$(docker exec "$container" psql -U cyberforge -d cyberforge -Atc "$query")
  restored=$(docker exec "$container" psql -U cyberforge -d cf_backup_restore -Atc "$query")
  [[ "$original" = "$restored" ]] || { echo "Restore mismatch: $table" >&2; exit 1; }
  echo "PASS: restore contents match for $table"
done
CYBERFORGE_DATABASE_URL="$ci_url/cf_backup_restore" python -m scripts.verify_restored_project check "$pid" "$rid" "$revision"
