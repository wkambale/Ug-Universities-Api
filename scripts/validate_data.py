"""Validate all country reference files, regulatory source registers, and data packs offline.

Usage:
    python scripts/validate_data.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.ingestion.validator import validate_all_data_packs  # noqa: E402


def main() -> int:
    report = validate_all_data_packs(PROJECT_ROOT / "data")
    print(
        f"Validated {report.countries_count} countries, "
        f"{report.registers_validated} source registers, "
        f"{report.packs_validated} country packs, "
        f"{report.institutions_validated} institutions."
    )
    if report.duplicate_candidates:
        print(f"Duplicate review candidates flagged: {len(report.duplicate_candidates)}")
        for item in report.duplicate_candidates:
            print(f"  - [{item.reason}] {item.left_aua_id} <-> {item.right_aua_id}: {item.detail}")
    if not report.ok:
        print("Validation errors:", file=sys.stderr)
        for err in report.errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
