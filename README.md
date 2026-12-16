# FINTRIX Phase 3: hardened build

This is the hardened version of the Phase 2 vulnerable build. The same 19 flaws (V1 to V19) and the two chains (A and B) were fixed in code. The proof-of-concept suite in `pocs/` runs the same attacks against this build, and each one should report NOT REPRODUCED.

**Training use only.** All data is synthetic. The app binds to `127.0.0.1`, and the proofs of concept refuse any non-local host. Do not deploy it or expose it to a network.

## Run it on Kali Linux

Open a terminal in the folder you unzipped (the one that holds `run.sh`).

```bash
chmod +x run.sh
./run.sh
```

`run.sh` creates `.venv`, installs `requirements.txt`, applies migrations, loads the demo data and starts the server on http://127.0.0.1:8000. If `python3 -m venv` fails on a fresh Kali, install the venv package once:

```bash
sudo apt install -y python3-venv
```

Leave that terminal running. In a second terminal, from the same folder:

```bash
source .venv/bin/activate
python pocs/run_all.py
```

Expected result: every line reads NOT REPRODUCED, and the script exits with code 1 (it exits 0 only when every finding reproduces).

## Demo accounts

Password for every seeded account: `FintrixDemo!2026`

Transfer PIN for the seeded customers (shazil, umamah, rayyan): `1234`.

| Username | Role | Notes |
|---|---|---|
| `shazil` | Customer | |
| `umamah` | Customer | |
| `rayyan` | Customer | |
| `areeba` | Investigator | Opens the investigator dashboard |
| `hamza` | Administrator | Approves refunds and manages users |

The PoCs register their own customers with the password `PocPassphrase!2026`.

## Tests

```bash
python manage.py test   # or ./run.sh test
```

The current package contains 132 test methods across the functional, feature-coverage, report, attack-blocking and PostgreSQL concurrency test modules. The PostgreSQL concurrency tests are conditional and are skipped when the project is run with SQLite. Run the command above in the project's virtual environment and review the test runner output for the actual pass, failure and skip counts. Do not treat a test failure as evidence that an attack was blocked; attack-blocking results are reported separately by the PoC suite.

## Reset

Stop the server (Ctrl+C), then:

```bash
./run.sh --reset
```

This deletes `db.sqlite3` and `media/` and reseeds. Run a reset before a clean proof-of-concept run.

## Where each fix is

| Finding | Main location |
|---|---|
| V1 session fixation and logout | `accounts/session.py` |
| V2, V15 object-level authorization | `wallets/views.py`, `transactions/views.py`, `beneficiaries/api.py` |
| V3 function-level authorization | `wallets/views.py`, `investigations/views.py`, `disputes/views.py` |
| V4, V12 dispute workflow and refund cap | `disputes/views.py`, `disputes/services.py` |
| V5 mass assignment and response fields | `accounts/api_views.py`, `transactions/serializers.py` |
| V6 SQL injection | `transactions/views.py` |
| V7 stored XSS | `templates/core/investigator_dashboard.html` |
| V8 CSRF | `accounts/api_views.py` (the CSRF-exempt authentication class was removed) |
| V9 CORS | `core/middleware.py`, `config/settings.py` |
| V10 uploads and media | `documents/views.py`, `documents/urls.py`, `config/urls.py` |
| V11 transfer race | `transactions/services.py`, `transactions/views.py` |
| V13, V18 clickjacking | `core/views.py` |
| V14 CSV injection | `core/views.py` |
| V16 risk-rule ranges | `transactions/limits_api.py` |
| V17 audit of customer searches | `core/views.py` |
| V19 PIN attempt limit | `transactions/views.py` |

The write-up, with the reasons, trade-offs and residual risks, is in the Phase 3 report.
