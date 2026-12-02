#!/usr/bin/env bash
# Docker Compose V2. Run from any directory on macOS, Linux or WSL.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f .env ]]; then
  cp .env.example .env
  # Use a local, randomly generated PostgreSQL password on first run.
  db_secret=$(openssl rand -hex 24)
  sed "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$db_secret/" .env > .env.tmp
  mv .env.tmp .env
  chmod 600 .env
fi
docker compose config -q
db_name=$(sed -n 's/^ODOO_DB_NAME=//p' .env | tr -d '\r')
db_name=${db_name:-odoo_app}
docker compose up -d --wait db
docker compose stop web
addon=rbl_capacity
if [[ -f custom_addons/rbl_monitor/__manifest__.py ]]; then
  addon=rbl_monitor
fi
docker compose run --rm -T web odoo -d "$db_name" -i "$addon" --without-demo=all --stop-after-init
if [[ "${1:-}" == "--demo" ]]; then
  export RBL_DEMO_PASSWORD=${RBL_DEMO_PASSWORD:-DemoRBL-17-lokal}
  docker compose run --rm -T -e RBL_DEMO_PASSWORD web odoo shell -d "$db_name" --no-http < scripts/seed_rbl.py
fi
docker compose up -d web
echo 'Buka http://localhost:8069/web/login (sesuaikan port jika .env diubah).'
