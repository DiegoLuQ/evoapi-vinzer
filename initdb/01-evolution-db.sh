#!/bin/sh
# Crea la base del motor Evolution junto a la del gateway (POSTGRES_DB).
# Solo corre la primera vez, con el volumen de datos vacío.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
SELECT 'CREATE DATABASE "${POSTGRES_EVO_DB:-evolution_api}"'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${POSTGRES_EVO_DB:-evolution_api}')\gexec
SQL
