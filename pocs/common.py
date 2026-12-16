"""Shared harness for the FINTRIX Phase 2 proof-of-concept scripts.

Scope: every PoC talks only to the LOCAL FINTRIX build (127.0.0.1 or localhost). Non-local hosts are refused.
Each HTTP exchange is written to:
  evidence/raw/<FINDING>/<nn-label>.txt         full request and response text
  evidence/requests/<FINDING>-<nn-label>.http   request only, in curl / Burp-importable form
Each PoC writes one result record to evidence/results/<FINDING>.json.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import requests

ROOT = Path(__file__).resolve().parent.parent
BASE = os.environ.get("FINTRIX_BASE", "http://127.0.0.1:8000").rstrip("/")
EVIDENCE = ROOT / "evidence"
RAW_DIR = EVIDENCE / "raw"
REQUEST_DIR = EVIDENCE / "requests"
RESULT_DIR = EVIDENCE / "results"
LOCAL_HOSTS = {"127.0.0.1", "localhost"}

DEMO_PASSWORD = "FintrixDemo!2026"   # set by core/management/commands/seed_demo.py
POC_PASSWORD = "PocPassphrase!2026"  # used only for accounts that the PoCs register themselves
PASSWORDS = {name: DEMO_PASSWORD for name in ("shazil", "umamah", "rayyan", "areeba", "hamza")}

# Origins used to model a page served by another site.
#  - localhost:8001 is SAME-SITE with localhost:8000 (ports do not change the site), so SameSite=Lax session
#    cookies are still sent with its requests. Chain B relies on this.
#  - attacker.example is CROSS-SITE and is used only to show the CORS reflection.
ATTACKER_SAME_SITE = "http://localhost:8001"
ATTACKER_CROSS_SITE = "https://attacker.example"


def guard(url: str) -> None:
    host = urlsplit(url).hostname
    if host not in LOCAL_HOSTS:
        raise SystemExit(f"Refusing to target a non-local host: {host}")


def require_server() -> None:
    try:
        requests.get(BASE + "/", timeout=5)
    except requests.RequestException:
        raise SystemExit(f"FINTRIX is not reachable at {BASE}. Start it first with ./run.sh")


def manage(*args: str) -> subprocess.CompletedProcess:
    """Run a manage.py command against the same database the server uses (local lab only)."""
    return subprocess.run([sys.executable, "manage.py", *args], cwd=ROOT, capture_output=True, text=True)


def plant_session() -> str:
    """Create an anonymous server-side session and return its key (the identifier an attacker plants in V1)."""
    code = ("import os, django; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; django.setup();"
            "from django.contrib.sessions.backends.db import SessionStore;"
            "s=SessionStore(); s.create(); print(s.session_key)")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    return out.stdout.strip().splitlines()[-1]


def get_cookie(session: requests.Session, name: str) -> str:
    value = ""
    for cookie in session.cookies:
        if cookie.name == name:
            value = cookie.value
    return value


def cookie_session(name: str, value: str) -> requests.Session:
    s = requests.Session()
    s.cookies.set(name, value, domain=urlsplit(BASE).hostname, path="/")
    return s


def json_of(resp):
    try:
        return resp.json()
    except ValueError:
        return None


class Lab:
    """Records every exchange and every check for one finding."""

    def __init__(self, finding_id: str, title: str):
        self.fid = finding_id
        self.title = title
        self.exchanges: list[dict] = []
        self.checks: list[dict] = []
        self.counter = 0
        (RAW_DIR / finding_id).mkdir(parents=True, exist_ok=True)
        REQUEST_DIR.mkdir(parents=True, exist_ok=True)
        RESULT_DIR.mkdir(parents=True, exist_ok=True)
        print(f"== {finding_id}: {title}")

    def send(self, session, method, path, label, headers=None, json_body=None, data=None, files=None):
        url = BASE + path
        guard(url)
        hdrs = dict(headers or {})
        resp = session.request(method, url, headers=hdrs, json=json_body, data=data, files=files,
                               allow_redirects=False, timeout=60)
        self.counter += 1
        self._write(f"{self.counter:02d}-{label}", method, path, resp, hdrs, session, json_body, data, files)
        return resp

    def api(self, session, method, path, label, json_body=None, data=None, files=None, headers=None):
        """Same as send(), but adds the CSRF token and Referer that the browser front end would send."""
        hdrs = {"X-CSRFToken": get_cookie(session, "csrftoken"), "Referer": BASE + "/"}
        hdrs.update(headers or {})
        return self.send(session, method, path, label, headers=hdrs, json_body=json_body, data=data, files=files)

    def _write(self, name, method, path, resp, hdrs, session, json_body, data, files):
        host = urlsplit(BASE).netloc
        cookies = "; ".join(f"{c.name}={c.value}" for c in session.cookies)
        lines = [f"{method} {path} HTTP/1.1", f"Host: {host}"]
        lines += [f"{k}: {v}" for k, v in hdrs.items()]
        if cookies:
            lines.append(f"Cookie: {cookies}")
        body = ""
        if json_body is not None:
            body = json.dumps(json_body)
            lines.append("Content-Type: application/json")
        elif data:
            body = urlencode(data)
            lines.append("Content-Type: application/x-www-form-urlencoded")
        elif files:
            body = "[multipart/form-data] " + ", ".join(f"{k}={v[0]}" for k, v in files.items())
        request_text = "\n".join(lines) + "\n"
        if body:
            request_text += "\n" + body + "\n"
        response_lines = [f"HTTP/1.1 {resp.status_code} {resp.reason}"]
        response_lines += [f"{k}: {v}" for k, v in resp.headers.items()]
        response_text = "\n".join(response_lines) + "\n\n" + resp.text[:4000]
        (RAW_DIR / self.fid / f"{name}.txt").write_text(
            request_text + "\n----- RESPONSE -----\n" + response_text + "\n", encoding="utf-8")
        (REQUEST_DIR / f"{self.fid}-{name}.http").write_text(request_text, encoding="utf-8")
        self.exchanges.append({"step": name, "request": f"{method} {path}", "status": resp.status_code,
                               "location": resp.headers.get("Location", ""),
                               "set_cookie": resp.headers.get("Set-Cookie", "")})

    def check(self, description: str, passed: bool, evidence: str = "") -> bool:
        self.checks.append({"check": description, "passed": bool(passed), "evidence": evidence})
        print(f"   [{'PASS' if passed else 'FAIL'}] {description}" + (f"  ({evidence})" if evidence else ""))
        return bool(passed)

    def finish(self, summary: str) -> int:
        reproduced = bool(self.checks) and all(c["passed"] for c in self.checks)
        record = {
            "id": self.fid, "title": self.title, "reproduced": reproduced, "summary": summary,
            "checks": self.checks, "exchanges": self.exchanges,
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        }
        (RESULT_DIR / f"{self.fid}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        print(f"   => {self.fid}: {'REPRODUCED' if reproduced else 'NOT REPRODUCED'}")
        return 0 if reproduced else 1


def login(lab: Lab, username: str, session=None, label=None):
    """Sign in through the HTML login form (the same path a browser uses). Returns (session, response)."""
    s = session or requests.Session()
    lab.send(s, "GET", "/login/", f"get-login-page-{username}")
    resp = lab.send(s, "POST", "/login/", label or f"login-{username}",
                    headers={"Referer": BASE + "/login/"},
                    data={"username": username, "password": PASSWORDS[username],
                          "csrfmiddlewaretoken": get_cookie(s, "csrftoken")})
    return s, resp


def register_customer(lab: Lab, prefix: str) -> str:
    """Create a fresh CUSTOMER through the public register API. Returns the username."""
    username = f"{prefix}{secrets.token_hex(3)}"
    PASSWORDS[username] = POC_PASSWORD
    lab.send(requests.Session(), "POST", "/api/auth/register", f"register-{username}",
             json_body={"username": username, "email": f"{username}@fintrix.example",
                        "display_name": username, "password": POC_PASSWORD})
    return username


def balance(lab: Lab, session, label="wallet-balance") -> int:
    data = json_of(lab.send(session, "GET", "/api/wallets/me", label)) or []
    if isinstance(data, dict):
        data = data.get("results", [data])
    return int(data[0]["balance_paisa"]) if data else 0


TRANSFER_PIN = "1234"  # demo customers' transfer PIN (seed_demo)


def transfer(lab: Lab, session, receiver: str, amount: int, note: str = "", label="transfer", headers=None):
    body = {"receiver_username": receiver, "amount_paisa": amount, "description": note, "pin": TRANSFER_PIN}
    return lab.api(session, "POST", "/api/transfers", label, json_body=body, headers=headers)


def open_dispute(lab: Lab, session, transaction_id: str, label="open-dispute"):
    return lab.api(session, "POST", "/api/disputes", label,
                   json_body={"transaction_id": str(transaction_id), "reason": "PoC dispute"})
