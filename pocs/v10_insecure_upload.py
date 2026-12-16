"""V10: insecure file upload (any type accepted, served publicly) and missing ownership check on documents."""
import sys

import requests
from common import BASE, Lab, json_of, login

FID = "V10"
TITLE = "Insecure file upload and unauthenticated media serving"
MARKER = b"FINTRIX-V10-SYNTHETIC-HTML-PAYLOAD"


def run() -> int:
    lab = Lab(FID, TITLE)
    owner, _ = login(lab, "shazil", label="owner-login")
    body = b"<html><body>" + MARKER + b"</body></html>"
    up = lab.api(owner, "POST", "/api/documents", "owner-uploads-html-as-bank-statement",
                 data={"doc_type": "BANK_STATEMENT"},
                 files={"file": ("statement.html", body, "text/html")})
    doc = json_of(up) or {}
    lab.check("an HTML file is accepted as a bank statement", up.status_code == 201, f"status {up.status_code}")

    url = doc.get("file_url") or ""
    lab.check("stored file name keeps the attacker's extension", url.endswith(".html"), url)

    served = lab.send(requests.Session(), "GET", url, "anonymous-fetches-uploaded-file")
    lab.check("uploaded file is served to an anonymous client",
              served.status_code == 200 and MARKER.decode() in served.text, f"status {served.status_code} at {BASE}{url}")
    served.close()

    other, _ = login(lab, "umamah", label="other-customer-login")
    meta = lab.send(other, "GET", f"/api/documents/{doc.get('id')}", "other-customer-reads-document-metadata")
    lab.check("another customer reads the document metadata and file link",
              meta.status_code == 200 and (json_of(meta) or {}).get("owner_username") == "shazil",
              f"status {meta.status_code}")

    anon = lab.send(requests.Session(), "GET", f"/api/documents/{doc.get('id')}", "control-anonymous-document-read")
    lab.check("control: anonymous document read is refused", anon.status_code in (401, 403),
              f"status {anon.status_code}")

    return lab.finish("Uploads are not checked for type or size and keep the original name. Files are served from "
                      "/media/ without authentication, and document metadata has no ownership check.")


if __name__ == "__main__":
    sys.exit(run())
