# NexPay

Cybersecurity-Focused Digital Wallet and Financial Transaction Security Platform

**Course:** CY-351 Web Application Security, Fall 2026
**University:** Air University Islamabad, NCSA

## Team
- Umamah Syed (231346), Team Lead
- Shazil Asghar (231324)

## Overview
NexPay is a simulated digital-wallet platform (Easypaisa/JazzCash style) built twice: a Vulnerable Version with documented, deliberately planted flaws, and a Hardened Version that defeats the same attacks. All data is synthetic. No real money, banks or personal data are used.

## Branches
- `main`: README, documentation, report drafts, shared tooling
- `vulnerable`: the Vulnerable Version (flaws marked `# VULN-Vn`)
- `hardened`: the Hardened Version (fixes marked `# FIX-Vn`)

## Stack
Python, Django 5.x, Django REST Framework, PostgreSQL, Docker Compose

## Ethics
Everything runs only on our own local containers with synthetic data. Vulnerable code must never be deployed on a public network.
