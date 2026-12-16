# FINTRIX API reference (Phase 2 vulnerable build)

Base URL: `http://127.0.0.1:8000`. The machine-readable schema is served at `/api/schema/` and the browsable docs at
`/api/docs/`. Authentication is the session cookie from `/login/` (or `POST /api/auth/login`). Unsafe methods send
`X-CSRFToken` from the `csrftoken` cookie, except where noted.

  Method   Path   Auth   Purpose   Planted flaws  
 --- --- --- --- --- 
  POST   `/api/auth/register`   none   Create a customer   Accepts any valid password, no rate limit  
  POST   `/api/auth/login`   none   Sign in (JSON)   V1: session not rotated  
  POST   `/api/auth/logout`   session   Sign out   V1: server-side session survives  
  GET   `/api/auth/me`   session   Current user    
  PATCH   `/api/profile`   session   Update profile   V5: mass assignment (role, is_superuser); V8: CSRF exempt  
  GET   `/api/wallets/me`   customer   Own wallets   V9: reflected CORS with credentials  
  GET   `/api/wallets/{uuid}`   customer   Any wallet by UUID   V2: no ownership check  
  POST   `/api/admin/wallets/{uuid}/freeze`   session   Freeze, unfreeze or close   V3: any signed-in user  
  GET   `/api/transactions`   session   Visible transactions   V5: risk_score exposed  
  GET   `/api/transactions/{uuid}`   session   Any transaction by UUID   V2: no participation check  
  GET   `/api/transactions/search?q=`   session   Search   V6: SQL injection  
  POST   `/api/transfers`   customer   Send money (needs `pin`; `amount_pkr` or `amount_paisa`)   V9; V11 race  
  POST   `/api/disputes`   customer   Dispute a transfer you sent    
  POST   `/api/disputes/{id}/recommend`   investigator or admin   Recommend REFUND or REJECT    
  POST   `/api/disputes/{id}/approve`   session   Approve a refund   V3, V4 (no recommendation, self-approval), V12 (uncapped, repeatable)  
  GET   `/api/disputes/{id}`   session   One dispute    
  GET   `/api/alerts`   investigator   Risk alerts    
  POST   `/api/alerts/{id}/resolve`   session   Resolve an alert   V3: any signed-in user  
  POST   `/api/documents`   customer   Upload a KYC document (multipart)   V10: any type, original name kept  
  GET   `/api/documents/{id}`   session   Document metadata and file link   V10: no ownership check  
  POST   `/api/documents/{id}/review`   investigator or admin   Approve or reject a document    
  GET   `/media/<path>`   none   Uploaded files   V10: served without authentication  
  GET   `/api/audit`   investigator   Audit trail    
  PATCH   `/api/admin/users/{id}`   admin   Change role or active flag    
  GET   `/api/admin/users`   admin   User list    
  GET   `/api/beneficiaries`   customer   Own saved payees    
  POST   `/api/beneficiaries`   customer   Add a saved payee    
  DELETE   `/api/beneficiaries/{id}`   customer   Remove a saved payee   V15: no ownership check  
  GET   `/statements/export.csv`   customer   Statement as CSV   V14: formula cells not escaped  
  GET   `/api/admin/limits`   admin   Risk thresholds    
  PATCH   `/api/admin/limits`   admin   Change risk thresholds   V16: no range check, no second approver  

## Pages

  Path   Role   Notes  
 --- --- --- 
  `/`   public   Landing page with the vulnerable-build notice  
  `/login/`, `/register/`, `/logout/`   public   HTML forms  
  `/dashboard/`   any   Routes to the role overview  
  `/transfers/`   customer   Send money (V18: may be framed)  
  `/disputes/`   customer   Open disputes  
  `/documents/`   customer   Upload and view statements  
  `/profile/`   any   Profile form (drives V5)  
  `/investigator/`   investigator   Overview; transaction notes rendered unescaped (V7)  
  `/investigator/alerts/`   investigator   Risk alerts  
  `/investigator/disputes/`   investigator   Dispute queue  
  `/investigator/documents/`   investigator   Document review  
  `/investigator/reports/`   investigator   Build a report and send it to administrators  
  `/admin-dashboard/`   admin   Overview  
  `/admin/users/`, `/admin/wallets/`   admin   User and wallet management  
  `/admin/disputes/`   admin   Refund queue  
  `/admin/disputes/{id}/approve-page/`   admin   Refund approval, no framing protection (V13)  
  `/admin/alerts/`, `/admin/reports/`, `/admin/audit/`   admin   Risk alerts, investigator reports, audit log  
  `/admin/limits/`   admin   Risk limits (V16)
  `/investigator/customers/`   investigator   Customer lookup; search is not audit-logged (V17)  
  `/statements/`, `/beneficiaries/`   customer   Statements (V14) and saved payees (V15)  
  `/django-admin/`   staff   Django admin site  

## Response conventions

Money is an integer in paisa (100 paisa = PKR 1). Transfer responses include `status` (`COMPLETED`, `FLAGGED` or
`FAILED`) and `reference` (`FTX-` plus 10 hex characters). Refund responses include `refunded_amount_paisa`.
