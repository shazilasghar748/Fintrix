# FINTRIX Phase 2: findings log

Findings reproduced: **19 of 19**. Chains reproduced: **2 of 2**.

Every finding below was reproduced by a script in `pocs/`. The raw request and response for each step are in `evidence/raw/<ID>/`, and the same requests are in `evidence/requests/` in curl/Burp-importable form. All data is synthetic and every test targets the local build only.

---

## V1. Session fixation and improper session invalidation

| Field | Value |
|---|---|
| Category | Authentication and session management |
| Severity (analyst rating) | High |
| OWASP | A07:2021 Identification and Authentication Failures |
| CWE | CWE-384 Session Fixation; CWE-613 Insufficient Session Expiration |
| API-specific | No |
| Endpoints | `POST /login/, POST /api/auth/login, POST /api/auth/logout, GET /api/auth/me` |
| Status | **REPRODUCED** (last run 2026-12-06T16:32:45+00:00) |
| PoC | `python pocs/v01_session_fixation.py` |
| Raw evidence | `evidence/raw/V1/`, requests in `evidence/requests/V1-*.http` |

**Location**

- `accounts/session.py: sign_in() (no session cycle at login)`
- `accounts/session.py: sign_out() (cookie deleted, server session not flushed)`
- `core/views.py: login_page(), logout_page(); accounts/api_views.py: LoginAPIView, LogoutAPIView`

**Description.** Sign-in writes the authenticated user into the session that already exists, so a session identifier set before login stays valid after login. Sign-out deletes the browser cookie but never flushes the server-side session row, so a copied cookie still authenticates.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v01_session_fixation.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] victim login is accepted (302 redirect) (status 302)
- [x] session identifier is NOT rotated at login (planted 1vag5v7n... after login 1vag5v7n...)
- [x] the planted identifier is authenticated as the victim (status 200, user shazil)
- [x] copied session cookie still authenticates after logout (status 200)

**Impact.** An attacker who places a known session identifier in the victim's browser (for example through a crafted link) holds an authenticated session once the victim signs in. A copied session cookie remains usable after the victim logs out.

**Design rationale.** sign_in() and sign_out() replace django.contrib.auth.login() and logout(). The framework versions call cycle_key() and flush(). The difference is small on purpose, so a student can see that one missing call creates the flaw.

---

## V2. Broken object-level authorization on wallets and transactions

| Field | Value |
|---|---|
| Category | Access control (IDOR) |
| Severity (analyst rating) | High |
| OWASP | A01:2021 Broken Access Control; API1:2023 Broken Object Level Authorization |
| CWE | CWE-639 Authorization Bypass Through User-Controlled Key |
| API-specific | Yes |
| Endpoints | `GET /api/wallets/{uuid}, GET /api/transactions/{uuid}` |
| Status | **REPRODUCED** (last run 2026-12-06T16:32:56+00:00) |
| PoC | `python pocs/v02_bola.py` |
| Raw evidence | `evidence/raw/V2/`, requests in `evidence/requests/V2-*.http` |

**Location**

- `wallets/views.py: WalletDetailAPIView.get_queryset() returns Wallet.objects.all()`
- `transactions/views.py: TransactionDetailAPIView.get_queryset() without the visibility filter`

**Description.** The list endpoints filter by the signed-in customer, but the detail endpoints fetch by UUID with no ownership or participation check. Any signed-in customer can read any wallet or transaction if they know its identifier.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v02_bola.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] non-owner reads another customer's wallet by UUID (status 200, owner_username shazil)
- [x] non-party reads a transaction they were not part of (status 200)
- [x] control: anonymous request is refused (status 403)

**Impact.** Account balances, counterparties and transaction history for other customers are disclosed. UUIDs are sometimes visible in shared receipts, so this is a practical disclosure path.

**Design rationale.** The list view and the detail view apply different rules, which is the usual shape of IDOR bugs in real API code. The secure pattern is to scope the queryset to the requester.

---

## V3. Broken function-level authorization on admin and investigator actions

| Field | Value |
|---|---|
| Category | Access control (BFLA) |
| Severity (analyst rating) | Critical |
| OWASP | A01:2021 Broken Access Control; API5:2023 Broken Function Level Authorization |
| CWE | CWE-285 Improper Authorization; CWE-862 Missing Authorization |
| API-specific | Yes |
| Endpoints | `POST /api/admin/wallets/{id}/freeze, POST /api/alerts/{id}/resolve, POST /api/disputes/{id}/approve` |
| Status | **REPRODUCED** (last run 2026-12-06T16:33:15+00:00) |
| PoC | `python pocs/v03_bfla.py` |
| Raw evidence | `evidence/raw/V3/`, requests in `evidence/requests/V3-*.http` |

**Location**

- `wallets/views.py: WalletFreezeAPIView (permission_classes = [IsAuthenticated])`
- `investigations/views.py: AlertResolveAPIView (permission_classes = [IsAuthenticated])`
- `disputes/views.py: DisputeApproveAPIView (permission_classes = [IsAuthenticated])`

**Description.** Administrator and investigator actions check only that the caller is signed in. Role checks that exist on the list endpoints are missing from these write endpoints.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v03_bfla.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] high-value transfer is flagged (status 201)
- [x] customer freezes a wallet through an admin-only endpoint (status 200)
- [x] administrator restores the wallet to ACTIVE (cleanup) (status 200)
- [x] customer resolves an investigation alert (status 200, is_resolved True)
- [x] control: the alert list is investigator-only (customer refused) (status 403)

**Impact.** Any customer can freeze another customer's wallet, close an investigation alert and (with V4) approve a refund. This breaks the separation between customer, investigator and administrator.

**Design rationale.** The role checks are written in one place for the reads and omitted on the writes. Students compare the reads with the writes to find the gap.

---

## V4. Dispute workflow bypass: approval without recommendation and self-approval

| Field | Value |
|---|---|
| Category | Business logic and workflow |
| Severity (analyst rating) | High |
| OWASP | A04:2021 Insecure Design |
| CWE | CWE-841 Improper Enforcement of Behavioral Workflow; CWE-285 |
| API-specific | No |
| Endpoints | `POST /api/disputes, POST /api/disputes/{id}/recommend, POST /api/disputes/{id}/approve` |
| Status | **REPRODUCED** (last run 2026-12-06T16:33:32+00:00) |
| PoC | `python pocs/v04_workflow_bypass.py` |
| Raw evidence | `evidence/raw/V4/`, requests in `evidence/requests/V4-*.http` |

**Location**

- `disputes/views.py: DisputeApproveAPIView.post() (no status check, no requester check)`
- `disputes/views.py: DisputeRecommendAPIView.post() (the recommendation step is optional in practice)`

**Description.** The designed workflow is OPEN, then RECOMMENDED by an investigator, then APPROVED by an administrator, and the requester may not approve. The approve endpoint accepts an OPEN dispute and accepts approval from the requester.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v04_workflow_bypass.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] dispute starts OPEN with no recommendation (status OPEN)
- [x] approval succeeds without a recommendation (step skipped) (status 200, status now APPROVED)
- [x] requester approves their own dispute (no separation of duties) (status 200)

**Impact.** A refund can be approved without review, and a customer can approve their own claim. The separation of duties that makes a refund trustworthy is gone.

**Design rationale.** The state machine is in the model but not enforced in the view. Students follow the status field through the workflow and find the transitions the view never checks.

---

## V5. Mass assignment on profile update and excessive data exposure

| Field | Value |
|---|---|
| Category | Mass assignment and data exposure |
| Severity (analyst rating) | Critical |
| OWASP | A01:2021 Broken Access Control; API3:2023 Broken Object Property Level Authorization |
| CWE | CWE-915 Improperly Controlled Modification of Dynamically-Determined Object Attributes; CWE-213 |
| API-specific | Yes |
| Endpoints | `PATCH /api/profile, GET /api/transactions` |
| Status | **REPRODUCED** (last run 2026-12-06T16:33:52+00:00) |
| PoC | `python pocs/v05_mass_assignment.py` |
| Raw evidence | `evidence/raw/V5/`, requests in `evidence/requests/V5-*.http` |

**Location**

- `accounts/api_views.py: ProfileAPIView.patch() (setattr for every key in request.data)`
- `transactions/serializers.py: TransactionSerializer includes risk_score`

**Description.** The profile update copies every submitted key onto the user object, including role and is_superuser. The transaction payload also returns the internal fraud risk score to the customer.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v05_mass_assignment.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] customer escalates their own role to ADMIN (role now ADMIN)
- [x] customer sets is_superuser and reaches the administrator user list (status 200)
- [x] transaction payload includes the internal risk_score field (8 rows returned)

**Impact.** A customer makes themselves an administrator, or a superuser, in a single request. The fraud score reveals which transfers the rules flagged, which helps an attacker stay under the rules.

**Design rationale.** The profile form was meant to change display_name and email. Writing the whole request body onto the model is a common shortcut, and the risk score shows how an internal field leaks through a serializer.

---

## V6. SQL injection in transaction search

| Field | Value |
|---|---|
| Category | Injection |
| Severity (analyst rating) | Critical |
| OWASP | A03:2021 Injection |
| CWE | CWE-89 SQL Injection |
| API-specific | Yes |
| Endpoints | `GET /api/transactions/search?q=` |
| Status | **REPRODUCED** (last run 2026-12-06T16:33:57+00:00) |
| PoC | `python pocs/v06_sql_injection.py` |
| Raw evidence | `evidence/raw/V6/`, requests in `evidence/requests/V6-*.http` |

**Location**

- `transactions/views.py: TransactionSearchAPIView.get() (f-string into a raw SQL statement)`

**Description.** The q parameter is concatenated into a raw SQL LIKE statement. The search also returns every row, so no visibility filter applies. Database error text is returned to the client because DEBUG is on.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v06_sql_injection.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] control: an ordinary search works (status 200)
- [x] injected search returns transactions shazil is not party to (10 rows, 2 outside shazil's own list)
- [x] malformed term causes a database error to be returned (status 500)

**Impact.** Other customers' transactions are read with a tautology. The database schema and error text leak through malformed input, which helps further injection work.

**Design rationale.** The endpoint is a realistic 'quick search' written with string formatting. Students compare it with the ORM query used in the list endpoint.

---

## V7. Stored cross-site scripting in the investigator dashboard

| Field | Value |
|---|---|
| Category | Injection (XSS) |
| Severity (analyst rating) | High |
| OWASP | A03:2021 Injection |
| CWE | CWE-79 Improper Neutralization of Input During Web Page Generation |
| API-specific | No |
| Endpoints | `POST /api/transfers (note field), GET /investigator/` |
| Status | **REPRODUCED** (last run 2026-12-06T16:34:08+00:00) |
| PoC | `python pocs/v07_stored_xss.py` |
| Raw evidence | `evidence/raw/V7/`, requests in `evidence/requests/V7-*.http` |

**Location**

- `templates/core/investigator_dashboard.html: transaction note rendered with |safe`
- `core/views.py: investigator_dashboard() passes raw transaction notes to the template`

**Description.** A transfer note is stored unchanged and rendered as HTML on the investigator page with the |safe filter, so markup and script in a note run in the investigator's browser.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v07_stored_xss.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] transfer with an HTML note is accepted (status 201)
- [x] note is rendered into the investigator page as raw, executable HTML (status 200)

**Impact.** A customer can run script in the browser of any investigator who opens the transaction, using the investigator's session. This is the first step of Chain A.

**Design rationale.** The |safe filter is the single planted change. The page is otherwise escaped, so students can see the difference between escaped and raw output in the same template.

---

## V8. CSRF on the profile update endpoint

| Field | Value |
|---|---|
| Category | Cross-site request forgery |
| Severity (analyst rating) | High |
| OWASP | A01:2021 Broken Access Control |
| CWE | CWE-352 Cross-Site Request Forgery |
| API-specific | Yes |
| Endpoints | `PATCH /api/profile and POST /api/profile (form post)` |
| Status | **REPRODUCED** (last run 2026-12-06T16:34:13+00:00) |
| PoC | `python pocs/v08_csrf.py` |
| Raw evidence | `evidence/raw/V8/`, requests in `evidence/requests/V8-*.http` |

**Location**

- `accounts/authentication.py: CsrfExemptSessionAuthentication.enforce_csrf() returns None`
- `accounts/api_views.py: ProfileAPIView.authentication_classes`

**Description.** The profile endpoint uses an authentication class whose CSRF check is disabled. Money transfers keep the CSRF check and also require the sender's transfer PIN, so the PoC's control request to the transfer endpoint is refused.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v08_csrf.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] forged profile update is accepted (200) (status 200)
- [x] victim's contact email is changed by the forged request (before 'shazil@fintrix.local', after 'recovery@attacker.example')
- [x] control: the transfer endpoint refuses the forged request (403) (status 403)

**Impact.** A page on a same-site origin can change a logged-in customer's contact email without the customer knowing. A changed email is the first step of account takeover. Chain B combines this with V9.

**Design rationale.** A single subclass overrides the framework check on one endpoint. The control in the PoC shows the same forged request is refused on the transfer endpoint, so the cause is isolated to the profile endpoint.

---

## V9. Permissive CORS: any origin reflected with credentials

| Field | Value |
|---|---|
| Category | Security misconfiguration (CORS) |
| Severity (analyst rating) | Medium |
| OWASP | A05:2021 Security Misconfiguration |
| CWE | CWE-942 Permissive Cross-domain Policy with Untrusted Domains |
| API-specific | Yes |
| Endpoints | `All /api/ endpoints (OPTIONS and any method)` |
| Status | **REPRODUCED** (last run 2026-12-06T16:34:17+00:00) |
| PoC | `python pocs/v09_cors.py` |
| Raw evidence | `evidence/raw/V9/`, requests in `evidence/requests/V9-*.http` |

**Location**

- `core/middleware.py: CorsMiddleware (echoes Origin, sets Allow-Credentials, answers preflight)`

**Description.** The CORS middleware reflects whatever Origin header it receives and sets Access-Control-Allow-Credentials: true. Foreign pages can therefore read authenticated API responses from a victim's browser.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v09_cors.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] response reflects the foreign origin (ACAO https://attacker.example)
- [x] response allows credentials (ACAC true)
- [x] the victim's wallet data is readable by the foreign origin (status 200)
- [x] preflight is answered for the foreign origin (204) (status 204)
- [x] control: a request without an Origin header gets no CORS headers (status 200)

**Impact.** Any website can read a signed-in customer's balances and transactions. This is the read half of Chain B.

**Design rationale.** An origin allow-list is the correct control. Reflecting the header is a common copy-paste pattern, and students see its effect on the response headers.

---

## V10. Insecure file upload and unauthenticated media serving

| Field | Value |
|---|---|
| Category | Unrestricted upload and exposure |
| Severity (analyst rating) | High |
| OWASP | A04:2021 Insecure Design; A01:2021 Broken Access Control |
| CWE | CWE-434 Unrestricted Upload of File with Dangerous Type; CWE-862 Missing Authorization |
| API-specific | No |
| Endpoints | `POST /api/documents, GET /api/documents/{id}, GET /media/<path>` |
| Status | **REPRODUCED** (last run 2026-12-06T16:34:25+00:00) |
| PoC | `python pocs/v10_insecure_upload.py` |
| Raw evidence | `evidence/raw/V10/`, requests in `evidence/requests/V10-*.http` |

**Location**

- `documents/views.py: DocumentUploadAPIView (no type or size check; original name in the stored path)`
- `documents/views.py: DocumentDetailAPIView (no ownership check)`
- `config/urls.py: re_path media route served without authentication; config/settings.py: MEDIA_ROOT`

**Description.** Any file type and size is accepted as an identity document. Files are stored under /media/ with the attacker's file name and are served to anonymous clients. Document metadata and the file link are readable by any signed-in customer.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v10_insecure_upload.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] an HTML file is accepted as a bank statement (status 201)
- [x] stored file name keeps the attacker's extension (/media/documents/doc-2-statement.html)
- [x] uploaded file is served to an anonymous client (status 200 at http://127.0.0.1:8000/media/documents/doc-2-statement.html)
- [x] another customer reads the document metadata and file link (status 200)
- [x] control: anonymous document read is refused (status 403)

**Impact.** Uploaded HTML runs on the application's origin when opened. Other customers' identity documents can be found and downloaded if their paths are known or guessed.

**Design rationale.** KYC uploads are a realistic target. The insecure pattern is a plain FileField with the original name and a media route that skips authentication.

---

## V11. Race condition in the transfer engine (lost update)

| Field | Value |
|---|---|
| Category | Concurrency and transaction integrity |
| Severity (analyst rating) | High |
| OWASP | A04:2021 Insecure Design |
| CWE | CWE-362 Concurrent Execution Using Shared Resource with Improper Synchronization |
| API-specific | Yes |
| Endpoints | `POST /api/transfers (concurrent)` |
| Status | **REPRODUCED** (last run 2026-12-06T16:34:36+00:00) |
| PoC | `python pocs/v11_race_condition.py` |
| Raw evidence | `evidence/raw/V11/`, requests in `evidence/requests/V11-*.http` |

**Location**

- `transactions/services.py: post_transfer() reads balance snapshots, then time.sleep(FRAUD_CHECK_SECONDS), then writes absolute balances`
- `config/settings.py: FRAUD_CHECK_SECONDS = 0.2 (the widened window)`

**Description.** Balances are read before a simulated fraud check and written back as absolute values with no row lock, no atomic update and no idempotency key. Concurrent transfers from one wallet overwrite each other, so debits are lost while the transfers still report success.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v11_race_condition.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] all 5 concurrent transfers are reported successful (statuses [201, 201, 201, 201, 201])
- [x] concurrent debits are lost (wallet is debited less than the total sent) (debited 10000 of 50000 sent)
- [x] ledger no longer agrees with the wallet balance (CommandError: 2 ledger issue(s) found.)

**Impact.** Money is created or lost, and the ledger stops agreeing with the wallet balance. The check_ledger command reports the mismatch.

**Design rationale.** The fraud-check delay stands in for a real external call. It widens the window so the race is reliable enough to demonstrate. A secure version would use F() expressions or select_for_update inside a transaction.

---

## V12. Refund abuse: uncapped and repeatable refunds

| Field | Value |
|---|---|
| Category | Business logic |
| Severity (analyst rating) | High |
| OWASP | A04:2021 Insecure Design |
| CWE | CWE-840 Business Logic Errors; CWE-799 Improper Control of Interaction Frequency |
| API-specific | Yes |
| Endpoints | `POST /api/disputes/{id}/approve` |
| Status | **REPRODUCED** (last run 2026-12-06T16:34:48+00:00) |
| PoC | `python pocs/v12_refund_abuse.py` |
| Raw evidence | `evidence/raw/V12/`, requests in `evidence/requests/V12-*.http` |

**Location**

- `disputes/views.py: DisputeApproveAPIView takes amount_paisa from the request`
- `disputes/services.py: post_refund() posts the refund with no cap and no once-only check`

**Description.** The refund amount is read from the request body and is not capped at the original transfer. The same dispute can be approved repeatedly, and each approval posts another refund.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v12_refund_abuse.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] refund of 500000 paisa is accepted against a 100 paisa transfer (refunded 500000)
- [x] the same dispute is refunded a second time (refunded total now 500100)

**Impact.** A 100 paisa transfer can produce a 500,000 paisa refund, and repeated approvals multiply the loss. This is the money-moving half of Chain A.

**Design rationale.** The cap and the once-only rule are the two controls a payments team expects. Both are absent, so students see how a single missing guard becomes a financial loss.

---

## V13. Clickjacking on the refund approval page

| Field | Value |
|---|---|
| Category | Security misconfiguration (framing) |
| Severity (analyst rating) | Medium |
| OWASP | A05:2021 Security Misconfiguration |
| CWE | CWE-1021 Improper Restriction of Rendered UI Layers or Frames |
| API-specific | No |
| Endpoints | `GET /admin/disputes/{id}/approve-page/` |
| Status | **REPRODUCED** (last run 2026-12-06T16:34:56+00:00) |
| PoC | `python pocs/v13_clickjacking.py` |
| Raw evidence | `evidence/raw/V13/`, requests in `evidence/requests/V13-*.http` |

**Location**

- `core/views.py: approve_page() decorated with @xframe_options_exempt`

**Description.** The approval page is exempted from the X-Frame-Options header that the rest of the site sends, so any site can frame it and overlay a decoy button over the approve control.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v13_clickjacking.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] approval page loads for the administrator (status 200)
- [x] approval page sends no X-Frame-Options header (may be framed by any site) (X-Frame-Options=None)
- [x] control: other pages send X-Frame-Options: DENY (X-Frame-Options=DENY)

**Impact.** An administrator can be tricked into clicking Approve on a disguised page. Combined with V12 or V4, one click moves money.

**Design rationale.** A single decorator removes the protection on one page. The control page in the PoC shows the header is set elsewhere, so the exemption is the only cause.

---

## V14. CSV formula injection in the statement export

| Field | Value |
|---|---|
| Category | Injection (spreadsheet formula) |
| Severity (analyst rating) | Medium |
| OWASP | A03:2021 Injection |
| CWE | CWE-1236 Improper Neutralization of Formula Elements in a CSV File |
| API-specific | No |
| Endpoints | `GET /statements/export.csv` |
| Status | **REPRODUCED** (last run 2026-12-06T16:35:01+00:00) |
| PoC | `python pocs/v14_csv_injection.py` |
| Raw evidence | `evidence/raw/V14/`, requests in `evidence/requests/V14-*.http` |

**Location**

- `core/views.py: statements_export() writes transaction descriptions to the CSV unchanged`

**Description.** A transfer description is free text from the sender. The statement export writes it into the CSV exactly as typed, so a description that starts with =, +, - or @ is stored as a formula.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v14_csv_injection.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] a transfer whose description starts with = is accepted (status 201)
- [x] the statement is served as a CSV attachment (status 200, type text/csv)
- [x] control: an ordinary description is written as plain text (seeded transaction FTX-DEMO-1001)
- [x] the formula is written to the file unchanged, so a spreadsheet evaluates it (1 formula cell(s) in the export)

**Impact.** When the statement is opened in a spreadsheet, the formula is evaluated. Formulas can read other cells, and in older spreadsheet programs they can start external actions. The exporter is the customer's own download, so the reader is whoever opens the file (for example a bank officer).

**Design rationale.** CSV export is a common bank feature and a common source of formula injection. The fix is one line (prefix a single apostrophe to cells that start with a formula character). Leaving it out lets students see how plain text becomes an active cell.

---

## V15. Broken object-level authorization on beneficiary deletion

| Field | Value |
|---|---|
| Category | Access control (IDOR) |
| Severity (analyst rating) | High |
| OWASP | A01:2021 Broken Access Control; API1:2023 Broken Object Level Authorization |
| CWE | CWE-639 Authorization Bypass Through User-Controlled Key |
| API-specific | Yes |
| Endpoints | `DELETE /api/beneficiaries/{id}` |
| Status | **REPRODUCED** (last run 2026-12-06T16:35:07+00:00) |
| PoC | `python pocs/v15_beneficiary_bola.py` |
| Raw evidence | `evidence/raw/V15/`, requests in `evidence/requests/V15-*.http` |

**Location**

- `beneficiaries/api.py: BeneficiaryDetailAPIView.delete() looks up the payee by id only`

**Description.** Saved payees belong to one customer, and the list endpoint filters by owner. The delete endpoint fetches the record by id and does not check the owner, so any signed-in customer can delete another customer's payee.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v15_beneficiary_bola.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] the owner saves a beneficiary (status 201, id 1)
- [x] control: the other customer cannot see the owner's payee in their list (0 payee(s) on their list)
- [x] another customer deletes the owner's beneficiary (status 204)
- [x] the owner's saved payee is gone (0 payee(s) left)
- [x] control: an anonymous delete is refused (status 403)

**Impact.** A customer can remove another customer's saved payees, so their next transfer has to be re-entered by hand. Used together with a phishing message, a victim can be pushed to re-enter a new payee.

**Design rationale.** The list and the delete apply different rules, the same pattern as V2. The secure version filters the queryset by the requester before fetching the record.

---

## V16. Unvalidated risk configuration: fraud rules can be switched off

| Field | Value |
|---|---|
| Category | Business logic and configuration |
| Severity (analyst rating) | High |
| OWASP | A04:2021 Insecure Design; A05:2021 Security Misconfiguration |
| CWE | CWE-20 Improper Input Validation; CWE-1188 Insecure Default Initialization of Resource |
| API-specific | Yes |
| Endpoints | `GET /api/admin/limits, PATCH /api/admin/limits` |
| Status | **REPRODUCED** (last run 2026-12-06T16:35:18+00:00) |
| PoC | `python pocs/v16_risk_limits.py` |
| Raw evidence | `evidence/raw/V16/`, requests in `evidence/requests/V16-*.http` |

**Location**

- `transactions/limits_api.py: RiskLimitAPIView.patch() stores each value without a range check`
- `transactions/services.py: risk_findings() reads the stored thresholds on every transfer`

**Description.** The three risk thresholds are stored as entered. Zero, negative and very large values are accepted, and one change takes effect for the next transfer with no second approver. A high enough limit turns the high-value rule off.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v16_risk_limits.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] the administrator reads the current thresholds (status 200)
- [x] control: a PKR 3,000 transfer is flagged under the default limits (status FLAGGED)
- [x] the change is accepted with no range check and no second approver (status 200)
- [x] a negative threshold is accepted (status 200)
- [x] the same PKR 3,000 transfer is no longer flagged (status COMPLETED)

**Impact.** A single edit, by an administrator or by anyone who gets an administrator session, switches off the high-value rule and makes large transfers complete without an alert. The change is audited, but nothing stops it or flags it.

**Design rationale.** Fraud thresholds are a control that should be bounded and approved by a second person. The secure version checks each value against an allowed range and records a pending change that a second administrator must approve.

---

## V17. Insufficient logging of investigator customer lookups

| Field | Value |
|---|---|
| Category | Logging and monitoring |
| Severity (analyst rating) | Medium |
| OWASP | A09:2021 Security Logging and Monitoring Failures |
| CWE | CWE-778 Insufficient Logging |
| API-specific | No |
| Endpoints | `GET /investigator/customers/?q=` |
| Status | **REPRODUCED** (last run 2026-12-06T16:35:19+00:00) |
| PoC | `python pocs/v17_insufficient_logging.py` |
| Raw evidence | `evidence/raw/V17/`, requests in `evidence/requests/V17-*.http` |

**Location**

- `core/views.py: investigator_customers() returns customer data and writes no audit event`

**Description.** The investigator customer lookup shows names, email addresses and wallet balances. Sign-in, transfers and refund approvals are audited, but a search for a customer is not.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v17_insufficient_logging.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] control: the investigator's sign-in is written to the audit log (4 sign-in event(s) for areeba)
- [x] the lookup returns the customer's personal details (status 200)
- [x] the lookup leaves no audit entry (0 new audit event(s))

**Impact.** An investigator, or an account that has taken over an investigator's session, can read customer data in bulk with no record. Reviewers cannot see who looked at which customer, which breaks an audit trail a bank must keep.

**Design rationale.** Logging is written per action, so a read-only page is easy to leave out. The control that is missing is one audit call. The PoC compares the audit log before and after a lookup and also checks that the audit log works for a sign-in.

---

## V18. Clickjacking on the Send money page

| Field | Value |
|---|---|
| Category | Security misconfiguration (framing) |
| Severity (analyst rating) | Medium |
| OWASP | A05:2021 Security Misconfiguration |
| CWE | CWE-1021 Improper Restriction of Rendered UI Layers or Frames |
| API-specific | No |
| Endpoints | `GET /transfers/` |
| Status | **REPRODUCED** (last run 2026-12-06T16:35:22+00:00) |
| PoC | `python pocs/v18_transfer_clickjacking.py` |
| Raw evidence | `evidence/raw/V18/`, requests in `evidence/requests/V18-*.http` |

**Location**

- `core/views.py: transfers_page() decorated with @xframe_options_exempt`

**Description.** The Send money page, with its recipient, amount, PIN and Send button, is exempted from the X-Frame-Options header that the rest of the site sends. Any site can frame it and place a decoy over the form.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v18_transfer_clickjacking.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] Send money page loads for the customer (status 200)
- [x] Send money page sends no X-Frame-Options header (may be framed by any site) (X-Frame-Options=None)
- [x] control: other pages send X-Frame-Options: DENY (X-Frame-Options=DENY)

**Impact.** A customer can be tricked into clicking Send money on a disguised page. The transfer still needs the PIN, so the attacker must also learn it, for example by a second overlay. The payment goes to the recipient the attacker chose.

**Design rationale.** A single decorator removes the protection on one page. The control in the PoC shows the dashboard still sends X-Frame-Options: DENY, so the exemption is the only cause.

---

## V19. No rate limiting or lockout on the transfer PIN

| Field | Value |
|---|---|
| Category | API security (rate limiting, CWE-307 family) |
| Severity (analyst rating) | High |
| OWASP | API4:2023 Unrestricted Resource Consumption / A07:2021 Identification and Authentication Failures |
| CWE | CWE-307 Improper Restriction of Excessive Authentication Attempts |
| API-specific | Yes |
| Endpoints | `POST /api/transfers (pin field)` |
| Status | **REPRODUCED** (last run 2026-12-06T16:37:04+00:00) |
| PoC | `python pocs/v19_pin_bruteforce.py` |
| Raw evidence | `evidence/raw/V19/`, requests in `evidence/requests/V19-*.http` |

**Location**

- `transactions/views.py: TransferAPIView.post() checks the PIN with no attempt counter or delay`

**Description.** The transfer PIN is four digits. The endpoint answers every wrong guess with the same 400 response, with no counter, lockout, delay or 429 status, so the PIN can be guessed by trying values in sequence.

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python pocs/v19_pin_bruteforce.py`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

- [x] control: a wrong PIN is refused with 400 'Incorrect transfer PIN' (status 400)
- [x] 19 wrong PIN guesses in a row are all answered normally (no lockout, no 429) (statuses [400])
- [x] the correct PIN is found on guess 20 from a short common-PIN list (correct PIN accepted, error was 'Sender or receiver wallet not found.')
- [x] no money moved during the guessing (probes target a missing recipient) (balance before 945050, after 945050 paisa)

**Impact.** A session holder, or an attacker who has stolen a session, can find the PIN from a short list of common values and then send money from the account. The probes leave no trace in the audit log.

**Design rationale.** The PIN check is one line in the view and no throttle class is configured in the REST framework settings. The PoC confirms that 19 wrong guesses in a row are all answered normally, and that the correct PIN is accepted on the 20th guess.

---

# Chains

- [CHAIN-A: Stored XSS to an inflated refund approval](../CHAIN-A.md)
- [CHAIN-B: Permissive CORS read plus CSRF forged profile change](../CHAIN-B.md)
