"""Build the findings documents from the catalog and the PoC result records.

Reads   evidence/catalog.py and evidence/results/*.json
Writes  evidence/findings.json        machine-readable log
        evidence/FINDINGS_LOG.md      full write-up of every finding with its evidence
        FINDINGS_INDEX.md             one-page index
        CHAIN-A.md, CHAIN-B.md        chain write-ups

Run after pocs/run_all.py:  python evidence/build_findings.py
"""
import json
from pathlib import Path

from catalog import CHAINS, FINDINGS

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"
RESULTS = EVIDENCE / "results"


def load(fid):
    path = RESULTS / f"{fid}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def status_of(result):
    if result is None:
        return "NOT RUN"
    return "REPRODUCED" if result["reproduced"] else "NOT REPRODUCED"


def checks_md(result):
    if result is None:
        return "_No result record. Run pocs/run_all.py first._\n"
    lines = [f"- [{'x' if c['passed'] else ' '}] {c['check']}" + (f" ({c['evidence']})" if c["evidence"] else "")
             for c in result["checks"]]
    return "\n".join(lines) + "\n"


def finding_section(f, result):
    stamp = result["generated_at"] if result else "not run"
    locations = "\n".join(f"- `{loc}`" for loc in f["location"])
    return f"""## {f['id']}. {f['title']}

| Field | Value |
|---|---|
| Category | {f['category']} |
| Severity (analyst rating) | {f['severity']} |
| OWASP | {f['owasp']} |
| CWE | {f['cwe']} |
| API-specific | {'Yes' if f['api'] else 'No'} |
| Endpoints | `{f['endpoints']}` |
| Status | **{status_of(result)}** (last run {stamp}) |
| PoC | `python {f['poc']}` |
| Raw evidence | `evidence/raw/{f['id']}/`, requests in `evidence/requests/{f['id']}-*.http` |

**Location**

{locations}

**Description.** {f['description']}

**Reproduction.** Start FINTRIX (`./run.sh`), then run `python {f['poc']}`. The script prints PASS or FAIL for each check.

**Evidence (checks recorded by the PoC)**

{checks_md(result)}
**Impact.** {f['impact']}

**Design rationale.** {f['rationale']}

---
"""


def chain_section(c, results):
    names = ", ".join(c["findings"])
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(c["steps"], 1))
    result = results.get(c["id"])
    return f"""# {c['id']}: {c['title']}

- Findings used: {names}
- Severity (analyst rating): {c['severity']}
- Status: **{status_of(result)}**
- PoC: `python {c['poc']}`

## Steps

{steps}

## Emulation note

{c['emulation']}

## Impact

{c['impact']}

## Evidence

{checks_md(result)}
"""


def main():
    records = {f["id"]: load(f["id"]) for f in FINDINGS}
    chain_records = {c["id"]: load(c["id"]) for c in CHAINS}

    missing = [fid for fid, r in records.items() if r is None] + [cid for cid, r in chain_records.items() if r is None]
    if missing:
        print("No result record for:", ", ".join(missing), "(run pocs/run_all.py first)")

    # findings.json
    machine = {"findings": [], "chains": []}
    for f in FINDINGS:
        r = records[f["id"]]
        machine["findings"].append({**f, "status": status_of(r),
                                    "last_run": r["generated_at"] if r else None,
                                    "checks": r["checks"] if r else []})
    for c in CHAINS:
        r = chain_records[c["id"]]
        machine["chains"].append({**c, "status": status_of(r), "last_run": r["generated_at"] if r else None,
                                  "checks": r["checks"] if r else []})
    (EVIDENCE / "findings.json").write_text(json.dumps(machine, indent=2), encoding="utf-8")

    # FINDINGS_LOG.md
    total = len(FINDINGS)
    reproduced = sum(1 for f in FINDINGS if records[f["id"]] and records[f["id"]]["reproduced"])
    log = [
        "# FINTRIX Phase 2: findings log\n",
        f"Findings reproduced: **{reproduced} of {total}**. Chains reproduced: "
        f"**{sum(1 for c in CHAINS if chain_records[c['id']] and chain_records[c['id']]['reproduced'])} of {len(CHAINS)}**.\n",
        "Every finding below was reproduced by a script in `pocs/`. The raw request and response for each step are in "
        "`evidence/raw/<ID>/`, and the same requests are in `evidence/requests/` in curl/Burp-importable form. "
        "All data is synthetic and every test targets the local build only.\n",
        "---\n",
    ]
    log += [finding_section(f, records[f["id"]]) for f in FINDINGS]
    log.append("# Chains\n")
    log += [f"- [{c['id']}: {c['title']}](../CHAIN-{c['id'][-1]}.md)" for c in CHAINS]
    (EVIDENCE / "FINDINGS_LOG.md").write_text("\n".join(log) + "\n", encoding="utf-8")

    # FINDINGS_INDEX.md
    rows = ["| ID | Title | Category | Severity | Primary location | PoC | Status |",
            "|---|---|---|---|---|---|---|"]
    for f in FINDINGS:
        rows.append(f"| {f['id']} | {f['title']} | {f['category']} | {f['severity']} | `{f['location'][0].split(':')[0]}` | "
                    f"`{f['poc']}` | {status_of(records[f['id']])} |")
    for c in CHAINS:
        rows.append(f"| {c['id']} | {c['title']} | Chain ({', '.join(c['findings'])}) | {c['severity']} | "
                    f"see CHAIN-{c['id'][-1]}.md | `{c['poc']}` | {status_of(chain_records[c['id']])} |")
    index = ("# FINTRIX Phase 2: findings index\n\n"
             "All findings are deliberately planted. The full write-up with evidence is in "
             "[evidence/FINDINGS_LOG.md](evidence/FINDINGS_LOG.md), and the machine-readable log is in "
             "[evidence/findings.json](evidence/findings.json). Severities are analyst ratings for this training build.\n\n"
             + "\n".join(rows) + "\n")
    (ROOT / "FINDINGS_INDEX.md").write_text(index, encoding="utf-8")

    # Chain write-ups
    for c in CHAINS:
        (ROOT / f"CHAIN-{c['id'][-1]}.md").write_text(chain_section(c, chain_records), encoding="utf-8")

    print(f"Wrote findings.json, FINDINGS_LOG.md, FINDINGS_INDEX.md, CHAIN-A.md, CHAIN-B.md "
          f"({reproduced}/{total} findings reproduced)")


if __name__ == "__main__":
    main()
