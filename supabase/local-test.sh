#!/usr/bin/env bash
# Ograničeno na nove lokalne kontejnere. Nema objavljenih portova ni produkcionih URL-ova.
set -euo pipefail
cd "$(dirname "$0")"
network="ms095-test-$$"
docker network create --internal "$network" >/dev/null
containers=()
cleanup() {
  for id in "${containers[@]}"; do docker stop "$id" >/dev/null || true; done
  docker network rm "$network" >/dev/null || true
}
trap cleanup EXIT
start() {
  local id
  id=$(docker run --rm -d --network "$network" "$@")
  containers+=("$id")
}
export GOTRUE_JWT_SECRET="$(openssl rand -hex 48)"
export PGRST_JWT_SECRET="$GOTRUE_JWT_SECRET"
start --network-alias ms095db -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16-alpine
db=${containers[0]}
sql() { docker exec -i "$db" psql -v ON_ERROR_STOP=1 -U postgres "$@"; }
for i in {1..60}; do docker exec "$db" pg_isready -h 127.0.0.1 -U postgres >/dev/null && break; sleep 1; done
sql <<'SQL'
create role authenticated nologin;
create role anon nologin;
create role authenticator login noinherit;
grant anon,authenticated to authenticator;
create schema auth;
create function auth.uid() returns uuid language sql stable as $$select (current_setting('request.jwt.claims',true)::jsonb ->> 'sub')::uuid$$;
grant usage on schema auth to authenticated;
SQL
start --network-alias ms095auth -e GOTRUE_JWT_SECRET -e GOTRUE_JWT_AUD=authenticated \
  -e GOTRUE_JWT_DEFAULT_GROUP_NAME=authenticated -e GOTRUE_DB_DRIVER=postgres \
  -e 'GOTRUE_DB_DATABASE_URL=postgres://postgres@ms095db:5432/postgres?sslmode=disable&search_path=auth' \
  -e GOTRUE_API_HOST=0.0.0.0 -e GOTRUE_API_PORT=9999 -e API_EXTERNAL_URL=http://127.0.0.1:49095/auth/v1 \
  -e GOTRUE_SITE_URL=http://127.0.0.1:49095 -e GOTRUE_MAILER_AUTOCONFIRM=true \
  -e GOTRUE_EXTERNAL_EMAIL_ENABLED=true supabase/gotrue:v2.197.0
for i in {1..60}; do
  if [[ $(sql -Atc "select to_regclass('auth.users') is not null") == t ]]; then break; fi
  sleep 1
done
sql <test-schema.sql
start --network-alias ms095rest -e PGRST_DB_URI=postgres://authenticator@ms095db:5432/postgres \
  -e PGRST_DB_ANON_ROLE=anon -e PGRST_JWT_SECRET postgrest/postgrest:v16.5
docker run --rm --network "$network" -i python:3.12-alpine python - <integration.py
