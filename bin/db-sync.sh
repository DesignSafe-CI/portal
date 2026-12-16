#! /bin/bash
export DATABASE_HOST="op://WMA_Developers/DesignSafe PPRD Database Credentials/DATABASE_HOST"
export DATABASE_NAME="op://WMA_Developers/DesignSafe PPRD Database Credentials/DATABASE_NAME"
export DATABASE_PASSWORD="op://WMA_Developers/DesignSafe PPRD Database Credentials/DATABASE_PASSWORD"

echo "Stopping containers and removing Postgres volume..."
make stop
docker volume rm docker_des_postgres_data
docker compose -f conf/docker/docker-compose-dev.all.debug.yml up -d postgres
echo "syncing database from PPRD..."
op run -- \
docker run -e DATABASE_HOST -e DATABASE_NAME -e DATABASE_PASSWORD --init --rm -i \
postgres:16.16 /bin/bash -s <<'EOF'
    set -o pipefail
    pg_dump --verbose -Fc postgresql://${DATABASE_NAME}:${DATABASE_PASSWORD}@${DATABASE_HOST}:5432/${DATABASE_NAME} | \
    pg_restore --verbose --no-owner --role=ds_user -d postgres://ds_user:taccforever@host.docker.internal:5432/ds_database
EOF
echo "Sync complete, cleaning up..."
make stop
