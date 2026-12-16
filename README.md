# FINTRIX

Cybersecurity-Focused Digital Wallet and Financial Transaction Security Platform

**Course:** CY-351 Web Application Security, Fall 2026
**University:** Air University Islamabad, NCSA

## Team
- Umamah Syed (231346), Team Lead
- Shazil Asghar (231324)

## Overview
FINTRIX is a simulated digital-wallet platform (Easypaisa/JazzCash style) built to study web application security through a build, exploit, harden and defend cycle. It comes in two versions:

- **Vulnerable Version:** customer, investigator and admin features with documented, deliberately planted flaws and two attack chains
- **Hardened Version:** the same platform with 19 flaws (V1 to V19) and both chains fixed, plus proof-of-concept scripts that re-run the attacks

All data is synthetic. No real money, banks or personal data are used.

## Branches
- `main`: Phase 1 application code, README and project reports
- `vulnerable`: the Vulnerable Version (Phase 2 build)
- `hardened`: the Hardened Version (Phase 3)

## Reports
- [Phase 1](docs/reports/FINTRIX_Phase1_Report.pdf) ([skeleton source code](archive/FINTRIX_Phase1_Skeleton.zip))
- [Phase 2](docs/reports/FINTRIX_Phase2_Report.pdf)
- [Phase 3](docs/reports/FINTRIX_Phase3_Report.pdf)

## Stack
Python, Django 5.x, Django REST Framework; SQLite by default, PostgreSQL supported

## Ethics
Everything runs only on our own local machines with synthetic data. Vulnerable code must never be deployed on a public network.
