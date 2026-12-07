#!/usr/bin/env bash
# Start or stop throwaway, loopback-only database engines for the example tests.
# Usage: scripts/engines.sh up | down
# "up" writes .engines.env (git-ignored) with generated, single-use passwords.
# Never point these tests at a shared or production database: they create and drop objects.
set -euo pipefail
cd "$(dirname "$0")/.."

PG_IMAGE="${PG_IMAGE:-postgres:19}"
MYSQL_IMAGE="${MYSQL_IMAGE:-mysql:9.7}"
MONGO_IMAGE="${MONGO_IMAGE:-mongo:9.0}"
REDIS_IMAGE="${REDIS_IMAGE:-redis:8.12}"
NAMES=(es-db-postgres es-db-mysql es-db-mongo es-db-redis)

down() {
  for name in "${NAMES[@]}"; do docker rm -f "$name" >/dev/null 2>&1 || true; done
  rm -f .engines.env
}

wait_for() {
  local label="$1"; shift
  for _ in $(seq 1 90); do
    if "$@" >/dev/null 2>&1; then echo "$label ready"; return 0; fi
    sleep 2
  done
  echo "$label did not become ready" >&2
  docker logs "es-db-$label" 2>&1 | tail -20 >&2 || true
  return 1
}

up() {
  down
  local pg_pw mysql_pw mongo_pw redis_pw
  pg_pw="$(openssl rand -hex 16)"; mysql_pw="$(openssl rand -hex 16)"
  mongo_pw="$(openssl rand -hex 16)"; redis_pw="$(openssl rand -hex 16)"

  docker run -d --name es-db-postgres -p 127.0.0.1:55432:5432 \
    -e POSTGRES_PASSWORD="$pg_pw" "$PG_IMAGE" >/dev/null
  docker run -d --name es-db-mysql -p 127.0.0.1:53306:3306 \
    -e MYSQL_ROOT_PASSWORD="$mysql_pw" "$MYSQL_IMAGE" >/dev/null
  # A single-node replica set: MongoDB multi-document transactions require one.
  # Authentication plus a replica set requires a keyfile; it is generated inside the container.
  docker run -d --name es-db-mongo -p 127.0.0.1:57017:27017 \
    -e MONGO_INITDB_ROOT_USERNAME=root -e MONGO_INITDB_ROOT_PASSWORD="$mongo_pw" \
    --entrypoint bash "$MONGO_IMAGE" -c \
    'openssl rand -base64 756 > /tmp/keyfile && chmod 400 /tmp/keyfile && chown mongodb /tmp/keyfile &&
     exec docker-entrypoint.sh mongod --replSet rs0 --keyFile /tmp/keyfile --bind_ip_all' >/dev/null
  docker run -d --name es-db-redis -p 127.0.0.1:56379:6379 "$REDIS_IMAGE" \
    redis-server --requirepass "$redis_pw" --save "" --appendonly no >/dev/null

  wait_for postgres docker exec es-db-postgres pg_isready -U postgres -h 127.0.0.1
  wait_for mysql docker exec es-db-mysql mysql -uroot -p"$mysql_pw" -h127.0.0.1 -e "SELECT 1"
  wait_for mongo docker exec es-db-mongo mongosh --quiet -u root -p "$mongo_pw" \
    --eval 'db.runCommand({ping: 1}).ok'
  docker exec es-db-mongo mongosh --quiet -u root -p "$mongo_pw" --eval \
    'try { rs.status().ok } catch (e) { rs.initiate({_id: "rs0", members: [{_id: 0, host: "127.0.0.1:27017"}]}).ok }' >/dev/null
  wait_for mongo-primary docker exec es-db-mongo mongosh --quiet -u root -p "$mongo_pw" \
    --eval 'if (!db.hello().isWritablePrimary) { quit(1) }'
  wait_for redis docker exec es-db-redis redis-cli -a "$redis_pw" --no-auth-warning ping

  umask 077
  cat > .engines.env <<ENV
ES_PG_DSN=host=127.0.0.1 port=55432 user=postgres password=$pg_pw dbname=postgres
ES_MYSQL_PASSWORD=$mysql_pw
ES_MYSQL_PORT=53306
ES_MONGO_URI=mongodb://root:$mongo_pw@127.0.0.1:57017/?directConnection=true&authSource=admin
ES_REDIS_PASSWORD=$redis_pw
ES_REDIS_PORT=56379
ENV
  echo "Wrote .engines.env"
}

case "${1:-}" in
  up) up ;;
  down) down ;;
  *) echo "usage: $0 up|down" >&2; exit 2 ;;
esac
