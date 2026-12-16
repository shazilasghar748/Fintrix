#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ "${1:-}" = "--reset" ]; then
  echo "Deleting the demo database and uploaded demo documents."
  rm -f db.sqlite3
  rm -rf media
fi

[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
python -m pip install -q --upgrade pip
pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env

python manage.py check
python manage.py makemigrations --check --dry-run >/dev/null
python manage.py migrate --noinput
python manage.py seed_demo
# After pocs/run_all.py the ledger is deliberately inconsistent (V11, V12), so report it rather than stop.
python manage.py check_ledger || echo "NOTE: the ledger has issues. This is expected after the PoCs. Use ./run.sh --reset for clean data."

if [ "${1:-}" = "test" ]; then
  python manage.py test
  exit 0
fi

echo "Starting FINTRIX on http://127.0.0.1:8000 (Ctrl+C to stop)"
exec python manage.py runserver 127.0.0.1:8000 --noreload
