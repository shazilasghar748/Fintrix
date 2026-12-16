#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Python 3 is required."; exit 1; }
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; echo "Created .env from .env.example. Review credentials before continuing."; fi
if grep -q '^DB_ENGINE=postgres' .env; then
  command -v pg_isready >/dev/null || echo "PostgreSQL client tools not found. Install postgresql-client."
  if command -v pg_isready >/dev/null && ! pg_isready -h "$(grep '^DB_HOST=' .env | cut -d= -f2)" -p "$(grep '^DB_PORT=' .env | cut -d= -f2)" >/dev/null 2>&1; then
    echo "PostgreSQL is not accepting connections. Start it and create the DB/user; see README.md."
    exit 1
  fi
fi
python manage.py check
python manage.py migrate
python manage.py seed_demo
echo "Setup complete. Start with ./run.sh"
