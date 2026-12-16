# CHAIN-A: Stored XSS to an inflated refund approval

- Findings used: V7, V3, V4, V12
- Severity (analyst rating): Critical
- Status: **REPRODUCED**
- PoC: `python pocs/chain_a_xss_to_refund.py`

## Steps

1. A customer (rayyan) sends a 100 paisa transfer and opens a dispute on it. Disputes are open to any customer who sent money.
2. The same customer sends a second transfer whose note is an HTML payload that calls POST /api/disputes/{id}/approve with amount_paisa 500000.
3. An investigator (areeba) opens /investigator/. The note is rendered unescaped, so the payload is present in the page (V7).
4. The payload runs with the investigator's cookies and CSRF token. The approve endpoint accepts the investigator, needs no recommendation, and does not cap the amount (V3, V4, V12).
5. The attacker's wallet is credited with 500,000 paisa for a 100 paisa transfer.

## Emulation note

The browser step is emulated. The PoC confirms the payload is in the rendered page and then sends the same request the payload sends, with the investigator's own session cookie and CSRF token. A real browser run would show the same request.

## Impact

Full loss of refund control: a customer converts a small transfer into a large credit by planting a note.

## Evidence

- [x] step 1: attacker opens a dispute on a 100 paisa transfer (dispute 21)
- [x] step 2: transfer with the script in its note is accepted (status 201, note length 225)
- [x] step 3: the script is rendered into the investigator page unescaped (status 200)
- [x] step 4: approval from the injected request succeeds with the inflated amount (status 200, refunded 500000)
- [x] step 5: the attacker's wallet is credited 500000 paisa for a 100 paisa transfer (change 500000 paisa)

