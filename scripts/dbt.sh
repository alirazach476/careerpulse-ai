#!/usr/bin/env bash
# Runs dbt with the database password from .env. Usage: scripts/dbt.sh build --select path:models/master
cd "$(dirname "$0")/.." || exit 1
POSTGRES_PASSWORD="$(grep -E '^POSTGRES_PASSWORD=' .env | cut -d= -f2- | tr -d '\r"')"
export POSTGRES_PASSWORD DBT_PROFILES_DIR=.
cd data_platform/dbt && exec ../../.venv-dbt/Scripts/dbt "$@"
