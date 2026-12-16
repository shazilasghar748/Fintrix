# Architecture

## Apps

| App | Responsibility | Key files |
|---|---|---|
| `accounts` | Custom user model (roles CUSTOMER, INVESTIGATOR, ADMIN), sign-in and sign-out helpers, profile, admin user management | `models.py`, `session.py`, `api_views.py`, `permissions.py` |
| `wallets` | One wallet per customer, balance in paisa, status ACTIVE, FROZEN or CLOSED | `models.py`, `views.py` |
| `transactions` | Transfers, the ledger and the risk rules | `models.py`, `services.py`, `views.py` |
| `investigations` | Risk alerts raised by high-value and velocity rules | `models.py`, `views.py` |
| `disputes` | Dispute workflow and refunds | `models.py`, `services.py`, `views.py` |
| `documents` | KYC uploads and review | `models.py`, `views.py` |
| `audit` | Append-only audit events for sensitive actions | `models.py`, `services.py`, `views.py` |
| `beneficiaries` | Saved payees per customer (V15 on delete) | `models.py`, `api.py`, `urls.py` |
| `core` | HTML pages, CORS middleware, management commands (`seed_demo`, `check_ledger`) | `views.py`, `middleware.py` |

## Money and the ledger

- Every amount is an integer number of paisa. Balances are stored on `Wallet`.
- `Transaction` records a transfer. `LedgerEntry` holds the two legs of every posting (DEBIT and CREDIT), plus OPENING
  legs that set each seeded balance and REFUND legs that post a dispute refund.
- `check_ledger` confirms that each wallet's balance equals the sum of its signed legs, that each transfer balances,
  that refunds do not exceed their transfer, and that no leg is zero-valued. It reports `BALANCE MISMATCH`,
  `UNBALANCED POSTING`, `REFUND EXCEEDS TRANSFER` and `ZERO-VALUE LEG`.

## Transfer flow

1. `TransferAPIView` validates the request and finds the sender and receiver wallets.
2. `post_transfer` evaluates the three risk rules (amount above PKR 2,000; five or more transfers in ten minutes; first
   transfer to a new recipient above PKR 500). The findings set the status to `FLAGGED` and create alerts.
3. Balances are read, then the simulated external fraud check runs (`FRAUD_CHECK_SECONDS`), then absolute balances are
   written and the ledger legs are created. The read-before-write gap is V11.
4. The response returns the transaction and the audit event `transfer.create` is written.

## Dispute flow

`OPEN` (customer) then `RECOMMENDED` (investigator recommends REFUND or REJECT) then `APPROVED` (administrator, which
posts the refund). The design requires the recommendation step and separation of duties. The planted flaws (V3, V4,
V12) skip both and remove the cap on the refund amount.

## Request surface

- Session authentication (`SessionAuthentication`) is the default. `ProfileAPIView` uses the subclass
  `CsrfExemptSessionAuthentication` from `accounts/authentication.py` (V8). `TransferAPIView` keeps the CSRF check
  and requires the sender's transfer PIN instead.
- `core/middleware.py` `CorsMiddleware` sits directly after `SecurityMiddleware` and answers preflight requests (V9).
- `config/urls.py` serves `/media/` through Django's static serve view with no authentication (V10).
- Clickjacking protection comes from `XFrameOptionsMiddleware`, which the approval page opts out of (V13).

## Where each planted flaw lives

Every planted flaw carries a `# VULN-Vn` comment at the point it is introduced, so a reader can search for `VULN-V`
to list them all. The PoCs and tests name the flaw they exercise.

## Data

`seed_demo` loads synthetic users, wallets, transactions, one open dispute, one alert and one document. It is
idempotent: an existing record is not overwritten, so `./run.sh` can be re-run safely. Use `./run.sh --reset` to start
from an empty database.
