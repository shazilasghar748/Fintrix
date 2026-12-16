# FINTRIX Phase 2: vulnerable build

## Project authorship

**Umamah Syed (231346)**  
**Shazil Asghar (231324)**

This project and its accompanying documentation are submitted under the authorship of the students listed above. Please retain this attribution when the work is shared or referenced.


This is the Phase 2 submission build. It extends the Phase 1 skeleton (same apps, same database, same demo users)
with the Phase 2 modules and with the planted vulnerabilities V1 to V18 and two chains.

**Training use only.** All data is synthetic. The app binds to `127.0.0.1` and the proofs of concept refuse any
non-local host. Do not deploy it or expose it to a network.

## What is in the package

| Area | Where | Notes |
|---|---|---|
| Phase 1 skeleton | `accounts/`, `wallets/`, `transactions/`, `investigations/`, `core/`, `config/` | Same apps and models, extended in place |
| Phase 2 modules | `disputes/`, `documents/`, `audit/` | Disputes and refunds, KYC uploads, audit trail |
| Transfer engine | `transactions/services.py` | Double-entry ledger, risk rules, the V11 race |
| Proofs of concept | `pocs/` | One script per finding plus two chains, and `run_all.py` |
| Findings log | `FINDINGS_INDEX.md`, `evidence/FINDINGS_LOG.md`, `evidence/findings.json` | Generated from the PoC results |
| Raw evidence | `evidence/raw/`, `evidence/requests/`, `evidence/results/` | Every request and response captured by the PoCs |
| Chains | `CHAIN-A.md`, `CHAIN-B.md` | Chain write-ups |
| Tests | `tests/` | Functional tests (intended behaviour) and exploit tests (each flaw is present) |
| Docs | `VERIFY.md`, `docs/API.md`, `docs/ARCHITECTURE.md` | How to verify, API reference, design |

## Run it on Kali Linux

Open a terminal in the folder you unzipped (the one that holds `run.sh`).

```bash
chmod +x run.sh
./run.sh
```

`run.sh` creates `.venv`, installs `requirements.txt`, applies migrations, loads the demo data and starts the server
on http://127.0.0.1:8000. If `python3 -m venv` fails on a fresh Kali, install the venv package once:

```bash
sudo apt install -y python3-venv
```

Leave that terminal running. In a second terminal, from the same folder:

```bash
source .venv/bin/activate
python pocs/run_all.py
```

Each finding prints PASS or FAIL per check. The script exits 0 when all 20 reproduce (18 findings and 2 chains).

Then regenerate the findings documents:

```bash
python evidence/build_findings.py
```

## Demo accounts

Password for every seeded account: `FintrixDemo!2026`

Transfer PIN for the seeded customers (shazil, umamah, rayyan): `1234`. Send money asks for it before any money moves.
A customer account with no transfer PIN cannot send money yet. Run `python manage.py migrate` and
`python manage.py seed_demo` after updating, so the PIN is set on existing accounts too.

| Username | Role | Notes |
|---|---|---|
| `shazil` | Customer | Has a flagged transfer and an open dispute |
| `umamah` | Customer | Has a synthetic uploaded document |
| `rayyan` | Customer | |
| `areeba` | Investigator | Opens the investigator dashboard |
| `hamza` | Administrator | Approves refunds and manages users |

The PoCs register their own customers with the password `PocPassphrase!2026`.

## Tests

```bash
./run.sh test
```

Runs `manage.py test` (58 tests). Functional tests check the intended behaviour. Exploit tests check that each planted
flaw is present, so they pass on this build by design.

## Reset

Stop the server (Ctrl+C) and then:

```bash
./run.sh --reset
```

This deletes `db.sqlite3` and `media/` and reseeds. Use it before a clean demonstration: V11 and V12 deliberately
break the ledger, and `check_ledger` reports the mismatch afterwards.

## Verification

See [VERIFY.md](VERIFY.md) for the exact sequence and the expected results.

## Findings

See [FINDINGS_INDEX.md](FINDINGS_INDEX.md). The full write-up with evidence is in
[evidence/FINDINGS_LOG.md](evidence/FINDINGS_LOG.md).

| ID | Finding | Severity |
|---|---|---|
| V1 | Session fixation and improper session invalidation | High |
| V2 | Broken object-level authorization (IDOR) | High |
| V3 | Broken function-level authorization | Critical |
| V4 | Dispute workflow bypass | High |
| V5 | Mass assignment and excessive data exposure | Critical |
| V6 | SQL injection in transaction search | Critical |
| V7 | Stored XSS in the investigator dashboard | High |
| V8 | CSRF on the profile update endpoint | High |
| V9 | Permissive CORS with credentials | Medium |
| V10 | Insecure file upload and unauthenticated media | High |
| V11 | Race condition (lost update) in the transfer engine | High |
| V12 | Refund abuse: uncapped and repeatable | High |
| V13 | Clickjacking on the approval page | Medium |
| V14 | CSV formula injection in the statement export | Medium |
| V15 | Broken object-level authorization on beneficiary deletion | High |
| V16 | Unvalidated risk configuration: fraud rules can be switched off | High |
| V17 | Insufficient logging of investigator customer lookups | Medium |
| V18 | Clickjacking on the Send money page | Medium |
| Chain A | Stored XSS to inflated refund approval (V7, V3, V4, V12) | Critical |
| Chain B | CORS read plus CSRF forged profile change (V9, V8) | High |

## Layout

```
fintrix_phase2_vulnerable/
  accounts/ wallets/ transactions/ investigations/ disputes/ documents/ audit/ beneficiaries/ core/ config/
  templates/  static/  tests/  pocs/  evidence/  docs/
  run.sh  requirements.txt  .env.example  README.md  VERIFY.md  FINDINGS_INDEX.md  CHAIN-A.md  CHAIN-B.md
```

`db.sqlite3`, `media/`, `.env` and `.venv/` are created at run time and are not part of the zip.
