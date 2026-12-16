"""Run every proof of concept in order and print a summary.

Usage (from the project folder, with the server running on 127.0.0.1:8000):
    python pocs/run_all.py

Exit code 0 means every finding reproduced. Run ./run.sh --reset first to start from clean demo data, because
V11 and V12 deliberately break the ledger and the later runs depend on the seeded state.
"""
import sys

from common import RESULT_DIR, require_server
import v01_session_fixation
import v02_bola
import v03_bfla
import v04_workflow_bypass
import v05_mass_assignment
import v06_sql_injection
import v07_stored_xss
import v08_csrf
import v09_cors
import v10_insecure_upload
import v11_race_condition
import v12_refund_abuse
import v13_clickjacking
import v14_csv_injection
import v15_beneficiary_bola
import v16_risk_limits
import v17_insufficient_logging
import v18_transfer_clickjacking
import v19_pin_bruteforce
import chain_a_xss_to_refund
import chain_b_cors_csrf

MODULES = [
    v01_session_fixation, v02_bola, v03_bfla, v04_workflow_bypass, v05_mass_assignment, v06_sql_injection,
    v07_stored_xss, v08_csrf, v09_cors, v10_insecure_upload, v11_race_condition, v12_refund_abuse,
    v13_clickjacking, v14_csv_injection, v15_beneficiary_bola, v16_risk_limits, v17_insufficient_logging,
    v18_transfer_clickjacking, v19_pin_bruteforce,
    chain_a_xss_to_refund, chain_b_cors_csrf,
]


def main() -> int:
    require_server()
    outcomes = {}
    for module in MODULES:
        try:
            code = module.run()
        except Exception as exc:  # a crashed PoC is reported, not hidden
            print(f"   !! {module.__name__} raised {exc!r}")
            code = 2
        outcomes[module.__name__] = code
    print("\n== Summary")
    for name, code in outcomes.items():
        print(f"   {name:<28} {'REPRODUCED' if code == 0 else 'NOT REPRODUCED'}")
    print(f"\nResult records: {RESULT_DIR}")
    return 0 if all(code == 0 for code in outcomes.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
