"""Findings catalog for the FINTRIX Phase 2 vulnerable build.

Each entry is the human-written part of a finding. The result of each run (reproduced or not, the checks and the
captured exchanges) comes from evidence/results/<ID>.json, written by the PoC in pocs/. build_findings.py joins the two.
Severity is an analyst rating in this build's threat context (Low / Medium / High / Critical), not a CVSS score.
"""

FINDINGS = [
    {
        "id": "V1",
        "title": "Session fixation and improper session invalidation",
        "category": "Authentication and session management",
        "severity": "High",
        "owasp": "A07:2021 Identification and Authentication Failures",
        "cwe": "CWE-384 Session Fixation; CWE-613 Insufficient Session Expiration",
        "api": False,
        "location": [
            "accounts/session.py: sign_in() (no session cycle at login)",
            "accounts/session.py: sign_out() (cookie deleted, server session not flushed)",
            "core/views.py: login_page(), logout_page(); accounts/api_views.py: LoginAPIView, LogoutAPIView",
        ],
        "endpoints": "POST /login/, POST /api/auth/login, POST /api/auth/logout, GET /api/auth/me",
        "description": ("Sign-in writes the authenticated user into the session that already exists, so a session "
                        "identifier set before login stays valid after login. Sign-out deletes the browser cookie "
                        "but never flushes the server-side session row, so a copied cookie still authenticates."),
        "impact": ("An attacker who places a known session identifier in the victim's browser (for example through a "
                   "crafted link) holds an authenticated session once the victim signs in. A copied session "
                   "cookie remains usable after the victim logs out."),
        "rationale": ("sign_in() and sign_out() replace django.contrib.auth.login() and logout(). The framework "
                      "versions call cycle_key() and flush(). The difference is small on purpose, so a student "
                      "can see that one missing call creates the flaw."),
        "poc": "pocs/v01_session_fixation.py",
    },
    {
        "id": "V2",
        "title": "Broken object-level authorization on wallets and transactions",
        "category": "Access control (IDOR)",
        "severity": "High",
        "owasp": "A01:2021 Broken Access Control; API1:2023 Broken Object Level Authorization",
        "cwe": "CWE-639 Authorization Bypass Through User-Controlled Key",
        "api": True,
        "location": [
            "wallets/views.py: WalletDetailAPIView.get_queryset() returns Wallet.objects.all()",
            "transactions/views.py: TransactionDetailAPIView.get_queryset() without the visibility filter",
        ],
        "endpoints": "GET /api/wallets/{uuid}, GET /api/transactions/{uuid}",
        "description": ("The list endpoints filter by the signed-in customer, but the detail endpoints fetch by UUID "
                        "with no ownership or participation check. Any signed-in customer can read any wallet or "
                        "transaction if they know its identifier."),
        "impact": ("Account balances, counterparties and transaction history for other customers are disclosed. UUIDs "
                   "are sometimes visible in shared receipts, so this is a practical disclosure path."),
        "rationale": ("The list view and the detail view apply different rules, which is the usual shape of IDOR "
                      "bugs in real API code. The secure pattern is to scope the queryset to the requester."),
        "poc": "pocs/v02_bola.py",
    },
    {
        "id": "V3",
        "title": "Broken function-level authorization on admin and investigator actions",
        "category": "Access control (BFLA)",
        "severity": "Critical",
        "owasp": "A01:2021 Broken Access Control; API5:2023 Broken Function Level Authorization",
        "cwe": "CWE-285 Improper Authorization; CWE-862 Missing Authorization",
        "api": True,
        "location": [
            "wallets/views.py: WalletFreezeAPIView (permission_classes = [IsAuthenticated])",
            "investigations/views.py: AlertResolveAPIView (permission_classes = [IsAuthenticated])",
            "disputes/views.py: DisputeApproveAPIView (permission_classes = [IsAuthenticated])",
        ],
        "endpoints": "POST /api/admin/wallets/{id}/freeze, POST /api/alerts/{id}/resolve, POST /api/disputes/{id}/approve",
        "description": ("Administrator and investigator actions check only that the caller is signed in. Role checks "
                        "that exist on the list endpoints are missing from these write endpoints."),
        "impact": ("Any customer can freeze another customer's wallet, close an investigation alert and (with V4) "
                   "approve a refund. This breaks the separation between customer, investigator and administrator."),
        "rationale": ("The role checks are written in one place for the reads and omitted on the writes. Students "
                      "compare the reads with the writes to find the gap."),
        "poc": "pocs/v03_bfla.py",
    },
    {
        "id": "V4",
        "title": "Dispute workflow bypass: approval without recommendation and self-approval",
        "category": "Business logic and workflow",
        "severity": "High",
        "owasp": "A04:2021 Insecure Design",
        "cwe": "CWE-841 Improper Enforcement of Behavioral Workflow; CWE-285",
        "api": False,
        "location": [
            "disputes/views.py: DisputeApproveAPIView.post() (no status check, no requester check)",
            "disputes/views.py: DisputeRecommendAPIView.post() (the recommendation step is optional in practice)",
        ],
        "endpoints": "POST /api/disputes, POST /api/disputes/{id}/recommend, POST /api/disputes/{id}/approve",
        "description": ("The designed workflow is OPEN, then RECOMMENDED by an investigator, then APPROVED by an "
                        "administrator, and the requester may not approve. The approve endpoint accepts an OPEN "
                        "dispute and accepts approval from the requester."),
        "impact": ("A refund can be approved without review, and a customer can approve their own claim. The "
                   "separation of duties that makes a refund trustworthy is gone."),
        "rationale": ("The state machine is in the model but not enforced in the view. Students follow the status "
                      "field through the workflow and find the transitions the view never checks."),
        "poc": "pocs/v04_workflow_bypass.py",
    },
    {
        "id": "V5",
        "title": "Mass assignment on profile update and excessive data exposure",
        "category": "Mass assignment and data exposure",
        "severity": "Critical",
        "owasp": "A01:2021 Broken Access Control; API3:2023 Broken Object Property Level Authorization",
        "cwe": "CWE-915 Improperly Controlled Modification of Dynamically-Determined Object Attributes; CWE-213",
        "api": True,
        "location": [
            "accounts/api_views.py: ProfileAPIView.patch() (setattr for every key in request.data)",
            "transactions/serializers.py: TransactionSerializer includes risk_score",
        ],
        "endpoints": "PATCH /api/profile, GET /api/transactions",
        "description": ("The profile update copies every submitted key onto the user object, including role and "
                        "is_superuser. The transaction payload also returns the internal fraud risk score to the "
                        "customer."),
        "impact": ("A customer makes themselves an administrator, or a superuser, in a single request. The fraud "
                   "score reveals which transfers the rules flagged, which helps an attacker stay under the rules."),
        "rationale": ("The profile form was meant to change display_name and email. Writing the whole request body "
                      "onto the model is a common shortcut, and the risk score shows how an internal field leaks "
                      "through a serializer."),
        "poc": "pocs/v05_mass_assignment.py",
    },
    {
        "id": "V6",
        "title": "SQL injection in transaction search",
        "category": "Injection",
        "severity": "Critical",
        "owasp": "A03:2021 Injection",
        "cwe": "CWE-89 SQL Injection",
        "api": True,
        "location": ["transactions/views.py: TransactionSearchAPIView.get() (f-string into a raw SQL statement)"],
        "endpoints": "GET /api/transactions/search?q=",
        "description": ("The q parameter is concatenated into a raw SQL LIKE statement. The search also returns "
                        "every row, so no visibility filter applies. Database error text is returned to the client "
                        "because DEBUG is on."),
        "impact": ("Other customers' transactions are read with a tautology. The database schema and error text leak "
                   "through malformed input, which helps further injection work."),
        "rationale": ("The endpoint is a realistic 'quick search' written with string formatting. Students compare it "
                      "with the ORM query used in the list endpoint."),
        "poc": "pocs/v06_sql_injection.py",
    },
    {
        "id": "V7",
        "title": "Stored cross-site scripting in the investigator dashboard",
        "category": "Injection (XSS)",
        "severity": "High",
        "owasp": "A03:2021 Injection",
        "cwe": "CWE-79 Improper Neutralization of Input During Web Page Generation",
        "api": False,
        "location": [
            "templates/core/investigator_dashboard.html: transaction note rendered with |safe",
            "core/views.py: investigator_dashboard() passes raw transaction notes to the template",
        ],
        "endpoints": "POST /api/transfers (note field), GET /investigator/",
        "description": ("A transfer note is stored unchanged and rendered as HTML on the investigator page with the "
                        "|safe filter, so markup and script in a note run in the investigator's browser."),
        "impact": ("A customer can run script in the browser of any investigator who opens the transaction, using "
                   "the investigator's session. This is the first step of Chain A."),
        "rationale": ("The |safe filter is the single planted change. The page is otherwise escaped, so students can "
                      "see the difference between escaped and raw output in the same template."),
        "poc": "pocs/v07_stored_xss.py",
    },
    {
        "id": "V8",
        "title": "CSRF on the profile update endpoint",
        "category": "Cross-site request forgery",
        "severity": "High",
        "owasp": "A01:2021 Broken Access Control",
        "cwe": "CWE-352 Cross-Site Request Forgery",
        "api": True,
        "location": [
            "accounts/authentication.py: CsrfExemptSessionAuthentication.enforce_csrf() returns None",
            "accounts/api_views.py: ProfileAPIView.authentication_classes",
        ],
        "endpoints": "PATCH /api/profile and POST /api/profile (form post)",
        "description": ("The profile endpoint uses an authentication class whose CSRF check is disabled. Money transfers "
                        "keep the CSRF check and also require the sender's transfer PIN, so the PoC's control request "
                        "to the transfer endpoint is refused."),
        "impact": ("A page on a same-site origin can change a logged-in customer's contact email without the customer "
                   "knowing. A changed email is the first step of account takeover. Chain B combines this with V9."),
        "rationale": ("A single subclass overrides the framework check on one endpoint. The control in the PoC shows "
                      "the same forged request is refused on the transfer endpoint, so the cause is isolated to the "
                      "profile endpoint."),
        "poc": "pocs/v08_csrf.py",
    },
    {
        "id": "V9",
        "title": "Permissive CORS: any origin reflected with credentials",
        "category": "Security misconfiguration (CORS)",
        "severity": "Medium",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-942 Permissive Cross-domain Policy with Untrusted Domains",
        "api": True,
        "location": ["core/middleware.py: CorsMiddleware (echoes Origin, sets Allow-Credentials, answers preflight)"],
        "endpoints": "All /api/ endpoints (OPTIONS and any method)",
        "description": ("The CORS middleware reflects whatever Origin header it receives and sets "
                        "Access-Control-Allow-Credentials: true. Foreign pages can therefore read authenticated "
                        "API responses from a victim's browser."),
        "impact": ("Any website can read a signed-in customer's balances and transactions. This is the read half of "
                   "Chain B."),
        "rationale": ("An origin allow-list is the correct control. Reflecting the header is a common copy-paste "
                      "pattern, and students see its effect on the response headers."),
        "poc": "pocs/v09_cors.py",
    },
    {
        "id": "V10",
        "title": "Insecure file upload and unauthenticated media serving",
        "category": "Unrestricted upload and exposure",
        "severity": "High",
        "owasp": "A04:2021 Insecure Design; A01:2021 Broken Access Control",
        "cwe": "CWE-434 Unrestricted Upload of File with Dangerous Type; CWE-862 Missing Authorization",
        "api": False,
        "location": [
            "documents/views.py: DocumentUploadAPIView (no type or size check; original name in the stored path)",
            "documents/views.py: DocumentDetailAPIView (no ownership check)",
            "config/urls.py: re_path media route served without authentication; config/settings.py: MEDIA_ROOT",
        ],
        "endpoints": "POST /api/documents, GET /api/documents/{id}, GET /media/<path>",
        "description": ("Any file type and size is accepted as an identity document. Files are stored under /media/ "
                        "with the attacker's file name and are served to anonymous clients. Document metadata and "
                        "the file link are readable by any signed-in customer."),
        "impact": ("Uploaded HTML runs on the application's origin when opened. Other customers' identity documents "
                   "can be found and downloaded if their paths are known or guessed."),
        "rationale": ("KYC uploads are a realistic target. The insecure pattern is a plain FileField with the "
                      "original name and a media route that skips authentication."),
        "poc": "pocs/v10_insecure_upload.py",
    },
    {
        "id": "V11",
        "title": "Race condition in the transfer engine (lost update)",
        "category": "Concurrency and transaction integrity",
        "severity": "High",
        "owasp": "A04:2021 Insecure Design",
        "cwe": "CWE-362 Concurrent Execution Using Shared Resource with Improper Synchronization",
        "api": True,
        "location": [
            "transactions/services.py: post_transfer() reads balance snapshots, then time.sleep(FRAUD_CHECK_SECONDS), "
            "then writes absolute balances",
            "config/settings.py: FRAUD_CHECK_SECONDS = 0.2 (the widened window)",
        ],
        "endpoints": "POST /api/transfers (concurrent)",
        "description": ("Balances are read before a simulated fraud check and written back as absolute values with no "
                        "row lock, no atomic update and no idempotency key. Concurrent transfers from one wallet "
                        "overwrite each other, so debits are lost while the transfers still report success."),
        "impact": ("Money is created or lost, and the ledger stops agreeing with the wallet balance. The check_ledger "
                   "command reports the mismatch."),
        "rationale": ("The fraud-check delay stands in for a real external call. It widens the window so the race is "
                      "reliable enough to demonstrate. A secure version would use F() expressions or select_for_update "
                      "inside a transaction."),
        "poc": "pocs/v11_race_condition.py",
    },
    {
        "id": "V12",
        "title": "Refund abuse: uncapped and repeatable refunds",
        "category": "Business logic",
        "severity": "High",
        "owasp": "A04:2021 Insecure Design",
        "cwe": "CWE-840 Business Logic Errors; CWE-799 Improper Control of Interaction Frequency",
        "api": True,
        "location": [
            "disputes/views.py: DisputeApproveAPIView takes amount_paisa from the request",
            "disputes/services.py: post_refund() posts the refund with no cap and no once-only check",
        ],
        "endpoints": "POST /api/disputes/{id}/approve",
        "description": ("The refund amount is read from the request body and is not capped at the original transfer. "
                        "The same dispute can be approved repeatedly, and each approval posts another refund."),
        "impact": ("A 100 paisa transfer can produce a 500,000 paisa refund, and repeated approvals multiply the loss. "
                   "This is the money-moving half of Chain A."),
        "rationale": ("The cap and the once-only rule are the two controls a payments team expects. Both are absent, "
                      "so students see how a single missing guard becomes a financial loss."),
        "poc": "pocs/v12_refund_abuse.py",
    },
    {
        "id": "V13",
        "title": "Clickjacking on the refund approval page",
        "category": "Security misconfiguration (framing)",
        "severity": "Medium",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-1021 Improper Restriction of Rendered UI Layers or Frames",
        "api": False,
        "location": ["core/views.py: approve_page() decorated with @xframe_options_exempt"],
        "endpoints": "GET /admin/disputes/{id}/approve-page/",
        "description": ("The approval page is exempted from the X-Frame-Options header that the rest of the site sends, "
                        "so any site can frame it and overlay a decoy button over the approve control."),
        "impact": ("An administrator can be tricked into clicking Approve on a disguised page. Combined with V12 or "
                   "V4, one click moves money."),
        "rationale": ("A single decorator removes the protection on one page. The control page in the PoC shows the "
                      "header is set elsewhere, so the exemption is the only cause."),
        "poc": "pocs/v13_clickjacking.py",
    },
    {
        "id": "V14",
        "title": "CSV formula injection in the statement export",
        "category": "Injection (spreadsheet formula)",
        "severity": "Medium",
        "owasp": "A03:2021 Injection",
        "cwe": "CWE-1236 Improper Neutralization of Formula Elements in a CSV File",
        "api": False,
        "location": [
            "core/views.py: statements_export() writes transaction descriptions to the CSV unchanged",
        ],
        "endpoints": "GET /statements/export.csv",
        "description": ("A transfer description is free text from the sender. The statement export writes it into the "
                        "CSV exactly as typed, so a description that starts with =, +, - or @ is stored as a formula."),
        "impact": ("When the statement is opened in a spreadsheet, the formula is evaluated. Formulas can read other "
                   "cells, and in older spreadsheet programs they can start external actions. The exporter is the "
                   "customer's own download, so the reader is whoever opens the file (for example a bank officer)."),
        "rationale": ("CSV export is a common bank feature and a common source of formula injection. The fix is one "
                      "line (prefix a single apostrophe to cells that start with a formula character). Leaving it out "
                      "lets students see how plain text becomes an active cell."),
        "poc": "pocs/v14_csv_injection.py",
    },
    {
        "id": "V15",
        "title": "Broken object-level authorization on beneficiary deletion",
        "category": "Access control (IDOR)",
        "severity": "High",
        "owasp": "A01:2021 Broken Access Control; API1:2023 Broken Object Level Authorization",
        "cwe": "CWE-639 Authorization Bypass Through User-Controlled Key",
        "api": True,
        "location": ["beneficiaries/api.py: BeneficiaryDetailAPIView.delete() looks up the payee by id only"],
        "endpoints": "DELETE /api/beneficiaries/{id}",
        "description": ("Saved payees belong to one customer, and the list endpoint filters by owner. The delete "
                        "endpoint fetches the record by id and does not check the owner, so any signed-in customer "
                        "can delete another customer's payee."),
        "impact": ("A customer can remove another customer's saved payees, so their next transfer has to be re-entered "
                   "by hand. Used together with a phishing message, a victim can be pushed to re-enter a new payee."),
        "rationale": ("The list and the delete apply different rules, the same pattern as V2. The secure version filters "
                      "the queryset by the requester before fetching the record."),
        "poc": "pocs/v15_beneficiary_bola.py",
    },
    {
        "id": "V16",
        "title": "Unvalidated risk configuration: fraud rules can be switched off",
        "category": "Business logic and configuration",
        "severity": "High",
        "owasp": "A04:2021 Insecure Design; A05:2021 Security Misconfiguration",
        "cwe": "CWE-20 Improper Input Validation; CWE-1188 Insecure Default Initialization of Resource",
        "api": True,
        "location": [
            "transactions/limits_api.py: RiskLimitAPIView.patch() stores each value without a range check",
            "transactions/services.py: risk_findings() reads the stored thresholds on every transfer",
        ],
        "endpoints": "GET /api/admin/limits, PATCH /api/admin/limits",
        "description": ("The three risk thresholds are stored as entered. Zero, negative and very large values are "
                        "accepted, and one change takes effect for the next transfer with no second approver. A high "
                        "enough limit turns the high-value rule off."),
        "impact": ("A single edit, by an administrator or by anyone who gets an administrator session, switches off "
                   "the high-value rule and makes large transfers complete without an alert. The change is audited, but "
                   "nothing stops it or flags it."),
        "rationale": ("Fraud thresholds are a control that should be bounded and approved by a second person. The "
                      "secure version checks each value against an allowed range and records a pending change that a "
                      "second administrator must approve."),
        "poc": "pocs/v16_risk_limits.py",
    },
    {
        "id": "V17",
        "title": "Insufficient logging of investigator customer lookups",
        "category": "Logging and monitoring",
        "severity": "Medium",
        "owasp": "A09:2021 Security Logging and Monitoring Failures",
        "cwe": "CWE-778 Insufficient Logging",
        "api": False,
        "location": ["core/views.py: investigator_customers() returns customer data and writes no audit event"],
        "endpoints": "GET /investigator/customers/?q=",
        "description": ("The investigator customer lookup shows names, email addresses and wallet balances. Sign-in, "
                        "transfers and refund approvals are audited, but a search for a customer is not."),
        "impact": ("An investigator, or an account that has taken over an investigator's session, can read customer "
                   "data in bulk with no record. Reviewers cannot see who looked at which customer, which breaks an "
                   "audit trail a bank must keep."),
        "rationale": ("Logging is written per action, so a read-only page is easy to leave out. The control that is "
                      "missing is one audit call. The PoC compares the audit log before and after a lookup and also "
                      "checks that the audit log works for a sign-in."),
        "poc": "pocs/v17_insufficient_logging.py",
    },
    {
        "id": "V18",
        "title": "Clickjacking on the Send money page",
        "category": "Security misconfiguration (framing)",
        "severity": "Medium",
        "owasp": "A05:2021 Security Misconfiguration",
        "cwe": "CWE-1021 Improper Restriction of Rendered UI Layers or Frames",
        "api": False,
        "location": ["core/views.py: transfers_page() decorated with @xframe_options_exempt"],
        "endpoints": "GET /transfers/",
        "description": ("The Send money page, with its recipient, amount, PIN and Send button, is exempted from the "
                        "X-Frame-Options header that the rest of the site sends. Any site can frame it and place a "
                        "decoy over the form."),
        "impact": ("A customer can be tricked into clicking Send money on a disguised page. The transfer still needs the "
                   "PIN, so the attacker must also learn it, for example by a second overlay. The payment goes to the "
                   "recipient the attacker chose."),
        "rationale": ("A single decorator removes the protection on one page. The control in the PoC shows the dashboard "
                      "still sends X-Frame-Options: DENY, so the exemption is the only cause."),
        "poc": "pocs/v18_transfer_clickjacking.py",
    },
    {
        "id": "V19",
        "title": "No rate limiting or lockout on the transfer PIN",
        "category": "API security (rate limiting, CWE-307 family)",
        "severity": "High",
        "owasp": "API4:2023 Unrestricted Resource Consumption / A07:2021 Identification and Authentication Failures",
        "cwe": "CWE-307 Improper Restriction of Excessive Authentication Attempts",
        "api": True,
        "location": ["transactions/views.py: TransferAPIView.post() checks the PIN with no attempt counter or delay"],
        "endpoints": "POST /api/transfers (pin field)",
        "description": ("The transfer PIN is four digits. The endpoint answers every wrong guess with the same 400 "
                        "response, with no counter, lockout, delay or 429 status, so the PIN can be guessed by "
                        "trying values in sequence."),
        "impact": ("A session holder, or an attacker who has stolen a session, can find the PIN from a short list of "
                   "common values and then send money from the account. The probes leave no trace in the audit log."),
        "rationale": ("The PIN check is one line in the view and no throttle class is configured in the REST "
                      "framework settings. The PoC confirms that 19 wrong guesses in a row are all answered normally, "
                      "and that the correct PIN is accepted on the 20th guess."),
        "poc": "pocs/v19_pin_bruteforce.py",
    },
]

CHAINS = [
    {
        "id": "CHAIN-A",
        "title": "Stored XSS to an inflated refund approval",
        "findings": ["V7", "V3", "V4", "V12"],
        "severity": "Critical",
        "steps": [
            "A customer (rayyan) sends a 100 paisa transfer and opens a dispute on it. Disputes are open to any customer who sent money.",
            "The same customer sends a second transfer whose note is an HTML payload that calls POST /api/disputes/{id}/approve with amount_paisa 500000.",
            "An investigator (areeba) opens /investigator/. The note is rendered unescaped, so the payload is present in the page (V7).",
            "The payload runs with the investigator's cookies and CSRF token. The approve endpoint accepts the investigator, needs no recommendation, and does not cap the amount (V3, V4, V12).",
            "The attacker's wallet is credited with 500,000 paisa for a 100 paisa transfer.",
        ],
        "emulation": ("The browser step is emulated. The PoC confirms the payload is in the rendered page and then sends "
                      "the same request the payload sends, with the investigator's own session cookie and CSRF token. A "
                      "real browser run would show the same request."),
        "impact": "Full loss of refund control: a customer converts a small transfer into a large credit by planting a note.",
        "poc": "pocs/chain_a_xss_to_refund.py",
    },
    {
        "id": "CHAIN-B",
        "title": "Permissive CORS read plus CSRF forged profile change",
        "findings": ["V9", "V8"],
        "severity": "High",
        "steps": [
            "A logged-in customer (shazil) visits a page on a same-site origin (localhost:8001).",
            "The page reads the customer's wallet with credentials. The CORS policy reflects the origin and allows credentials (V9).",
            "Using that session, the page sends PATCH /api/profile with the customer's session cookie and no CSRF token (V8).",
            "The change is accepted and the customer's contact email is replaced with an address the attacker controls.",
        ],
        "emulation": ("The attacker page is modelled as requests that send the Origin header a browser would send. "
                      "localhost:8001 is same-site with localhost:8000, so SameSite=Lax cookies are still sent. A "
                      "cross-site attacker would need the CORS read to work, which V9 allows only with credentials."),
        "impact": ("A victim's data is read by a page they only visited, and their contact email is changed, which "
                   "opens the way to account takeover. Money transfers are not reachable this way because they need "
                   "the transfer PIN."),
        "poc": "pocs/chain_b_cors_csrf.py",
    },
]
