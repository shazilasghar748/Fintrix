# FINTRIX — Digital Banking Simulation ( Phase 1)
UMAMAH SYED 231346
SHAZIL ASGHAR 231324

## start ( Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python manage.py check
python manage.py migrate
python manage.py seed_demo
python manage.py test
python manage.py runserver 127.0.0.1:8000
```

Open <http://127.0.0.1:8000/>. To stop the server, press Ctrl+C. The included `setup.sh` automates installation, checks, migrations and seeding. On macOS/Linux, `./setup.sh` may need execute permission (`chmod +x setup.sh`).

## Demo people and access

All demo records are synthetic. These five named people are seeded; their access role is an internal authorization attribute and is not used as their display name in the banking interface.

| Person | Username | Internal access | Password |
|---|---|---|---|
| Shazil Asghar| `shazil` | Personal account | `FintrixDemo!2026` |
| Umamah Syed | `umamah` | Personal account | `FintrixDemo!2026` |
| Rayyan Malik | `rayyan` | Personal account | `FintrixDemo!2026` |
| Areeba Khan | `areeba` | Risk operations | `FintrixDemo!2026` |
| Hamza Siddiqui | `hamza` | Platform administration | `FintrixDemo!2026` |

These are public demonstration credentials, not secrets. 

## What is operational in this phase (skeleton)

- Public landing page, customer registration, login and POST logout.
- Django password hashing and session authentication.
- Customer, Investigator and Admin application roles with server-side checks.
- Customer dashboard with wallet balance, recent transaction history and account holder names.
- Investigator risk-review dashboard with synthetic alerts.
- Admin directory showing named people and their internal access roles.
- Session-authenticated API for current profile, wallets, transactions, alerts and admin user summaries.
- SQLite local development and PostgreSQL configuration support.
- Idempotent demo seed command (creates missing fixture records; does not overwrite existing balances/passwords/transactions).

## Important scope boundaries

This is not a finished banking platform. There is no transfer/deposit/withdrawal workflow, card issuance, external bank connection, payment gateway, double-entry ledger, atomic balance movement, MFA, rate limiting, full audit trail, or production deployment configuration. The customer UI deliberately does not show fake transfer buttons for workflows that do not exist.

## Useful commands

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py migrate
python manage.py seed_demo
python manage.py test
python manage.py runserver 127.0.0.1:8000
```


## Database configuration

SQLite is selected by default in `.env.example`. To use PostgreSQL, set `DB_ENGINE=postgres` and configure `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` and `DB_PORT` in `.env`; create the database and role separately before migrating. PostgreSQL support is provided by `psycopg[binary]`.

## Security notes

- `SESSION_COOKIE_HTTPONLY`, `SameSite=Lax`, CSRF middleware, clickjacking protection and content-type sniffing protection are configured.
- Session cookies become Secure when `DEBUG=False`; production use must also configure HTTPS, allowed hosts, secret management, static hosting and deployment hardening.
- API login is explicitly CSRF-protected; browser API clients must obtain and submit a CSRF token.
- Customer wallet and transaction querysets are scoped to the authenticated owner/participant.
- Investigator alert and Admin user endpoints enforce server-side role permissions.
- `.env`, `.venv`, SQLite databases, static build output and Python bytecode are excluded by `.gitignore`.

All seeded balances and transaction values are synthetic. Monetary amounts are stored as integer paisa (100 paisa = 1 PKR); they are not floating-point values.
