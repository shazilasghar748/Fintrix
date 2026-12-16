# CHAIN-B: Permissive CORS read plus CSRF forged profile change

- Findings used: V9, V8
- Severity (analyst rating): High
- Status: **REPRODUCED**
- PoC: `python pocs/chain_b_cors_csrf.py`

## Steps

1. A logged-in customer (shazil) visits a page on a same-site origin (localhost:8001).
2. The page reads the customer's wallet with credentials. The CORS policy reflects the origin and allows credentials (V9).
3. Using that session, the page sends PATCH /api/profile with the customer's session cookie and no CSRF token (V8).
4. The change is accepted and the customer's contact email is replaced with an address the attacker controls.

## Emulation note

The attacker page is modelled as requests that send the Origin header a browser would send. localhost:8001 is same-site with localhost:8000, so SameSite=Lax cookies are still sent. A cross-site attacker would need the CORS read to work, which V9 allows only with credentials.

## Impact

A victim's data is read by a page they only visited, and their contact email is changed, which opens the way to account takeover. Money transfers are not reachable this way because they need the transfer PIN.

## Evidence

- [x] step 1: the foreign page reads the victim's wallet with credentials (ACAO http://localhost:8001, ACAC true, balance -2551050)
- [x] step 2: forged profile change is accepted (status 200)
- [x] step 3: the victim's contact email now points to the attacker (before 'shazil@fintrix.local', after 'recovery@attacker.example')

