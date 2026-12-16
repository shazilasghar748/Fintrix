# FINTRIX Phase 2: findings index

All findings are deliberately planted. The full write-up with evidence is in [evidence/FINDINGS_LOG.md](evidence/FINDINGS_LOG.md), and the machine-readable log is in [evidence/findings.json](evidence/findings.json). Severities are analyst ratings for this training build.

| ID | Title | Category | Severity | Primary location | PoC | Status |
|---|---|---|---|---|---|---|
| V1 | Session fixation and improper session invalidation | Authentication and session management | High | `accounts/session.py` | `pocs/v01_session_fixation.py` | REPRODUCED |
| V2 | Broken object-level authorization on wallets and transactions | Access control (IDOR) | High | `wallets/views.py` | `pocs/v02_bola.py` | REPRODUCED |
| V3 | Broken function-level authorization on admin and investigator actions | Access control (BFLA) | Critical | `wallets/views.py` | `pocs/v03_bfla.py` | REPRODUCED |
| V4 | Dispute workflow bypass: approval without recommendation and self-approval | Business logic and workflow | High | `disputes/views.py` | `pocs/v04_workflow_bypass.py` | REPRODUCED |
| V5 | Mass assignment on profile update and excessive data exposure | Mass assignment and data exposure | Critical | `accounts/api_views.py` | `pocs/v05_mass_assignment.py` | REPRODUCED |
| V6 | SQL injection in transaction search | Injection | Critical | `transactions/views.py` | `pocs/v06_sql_injection.py` | REPRODUCED |
| V7 | Stored cross-site scripting in the investigator dashboard | Injection (XSS) | High | `templates/core/investigator_dashboard.html` | `pocs/v07_stored_xss.py` | REPRODUCED |
| V8 | CSRF on the profile update endpoint | Cross-site request forgery | High | `accounts/authentication.py` | `pocs/v08_csrf.py` | REPRODUCED |
| V9 | Permissive CORS: any origin reflected with credentials | Security misconfiguration (CORS) | Medium | `core/middleware.py` | `pocs/v09_cors.py` | REPRODUCED |
| V10 | Insecure file upload and unauthenticated media serving | Unrestricted upload and exposure | High | `documents/views.py` | `pocs/v10_insecure_upload.py` | REPRODUCED |
| V11 | Race condition in the transfer engine (lost update) | Concurrency and transaction integrity | High | `transactions/services.py` | `pocs/v11_race_condition.py` | REPRODUCED |
| V12 | Refund abuse: uncapped and repeatable refunds | Business logic | High | `disputes/views.py` | `pocs/v12_refund_abuse.py` | REPRODUCED |
| V13 | Clickjacking on the refund approval page | Security misconfiguration (framing) | Medium | `core/views.py` | `pocs/v13_clickjacking.py` | REPRODUCED |
| V14 | CSV formula injection in the statement export | Injection (spreadsheet formula) | Medium | `core/views.py` | `pocs/v14_csv_injection.py` | REPRODUCED |
| V15 | Broken object-level authorization on beneficiary deletion | Access control (IDOR) | High | `beneficiaries/api.py` | `pocs/v15_beneficiary_bola.py` | REPRODUCED |
| V16 | Unvalidated risk configuration: fraud rules can be switched off | Business logic and configuration | High | `transactions/limits_api.py` | `pocs/v16_risk_limits.py` | REPRODUCED |
| V17 | Insufficient logging of investigator customer lookups | Logging and monitoring | Medium | `core/views.py` | `pocs/v17_insufficient_logging.py` | REPRODUCED |
| V18 | Clickjacking on the Send money page | Security misconfiguration (framing) | Medium | `core/views.py` | `pocs/v18_transfer_clickjacking.py` | REPRODUCED |
| CHAIN-A | Stored XSS to an inflated refund approval | Chain (V7, V3, V4, V12) | Critical | see CHAIN-A.md | `pocs/chain_a_xss_to_refund.py` | REPRODUCED |
| CHAIN-B | Permissive CORS read plus CSRF forged profile change | Chain (V9, V8) | High | see CHAIN-B.md | `pocs/chain_b_cors_csrf.py` | REPRODUCED |
