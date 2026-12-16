# Verification sequence

Run these in the package folder. Expected results are in the comments.

## 1. Clean start

```bash
./run.sh --reset        # Ctrl+C any running server first
```

Expected: `System check identified no issues`, migrations applied, `FINTRIX demo data ready`, and
`Ledger consistent: 3 wallets, 6 transactions, 11 ledger legs.` Then the server starts on http://127.0.0.1:8000.

## 2. Automated tests

In a second terminal (the server can keep running):

```bash
source .venv/bin/activate
python manage.py test
```

Expected: `Ran 58 tests`, `OK`. Functional tests cover the intended behaviour. Exploit tests assert that each flaw is
present (V1 to V18 and the audit trail).

## 3. Proofs of concept

```bash
python pocs/run_all.py
```

Expected: 20 lines ending `REPRODUCED` (V1 to V18, CHAIN-A, CHAIN-B), a summary table, and exit code 0.
Each PoC can also run alone, for example `python pocs/v06_sql_injection.py`.

Known variation: V11 is a timing race. The PoC runs up to three rounds of five concurrent transfers and stops at the
first lost update. On a very slow machine it may need a second run. The ledger check that follows is deterministic.

## 4. Evidence and index

```bash
python evidence/build_findings.py
```

Expected: `Wrote findings.json, FINDINGS_LOG.md, FINDINGS_INDEX.md, CHAIN-A.md, CHAIN-B.md (18/18 findings reproduced)`.

Check the output folders:

- `evidence/results/` holds one JSON per finding and chain (`V1.json` to `V18.json`, `CHAIN-A.json`, `CHAIN-B.json`).
- `evidence/raw/<ID>/` holds the request and response text for each step.
- `evidence/requests/` holds the same requests as `.http` files for Burp or curl.

## 5. Ledger state

```bash
python manage.py check_ledger
```

Expected after step 3: `CommandError: ... ledger issue(s) found` with `BALANCE MISMATCH` and `REFUND EXCEEDS TRANSFER`
lines. This is the evidence left by V11 and V12. It is not a build fault. Run `./run.sh --reset` to get a clean ledger.

## What was verified in this package

| Check | Result |
|---|---|
| `manage.py check` | No issues |
| Migrations generated for every app and applied | Yes |
| Seed and ledger consistency on a clean database | Yes (3 wallets, 6 transactions, 11 legs) |
| `manage.py test` | 58 of 58 pass |
| `pocs/run_all.py` against the running server | 20 of 20 reproduced |
| `evidence/build_findings.py` | 18 of 18 findings and both chains reproduced |

**Not verified in this package:** the `run.sh` script was not executed on a Kali host. The commands were checked
against the script text and the Windows run of the Python steps. The Chain B and Chain A attacker steps are emulated
with the same requests a browser would send; they were not run in a real browser.
