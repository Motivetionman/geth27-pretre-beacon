"""Airlock privacy validator for GeTH27 Pre-TRE & Beacon.

Enforces strict outbound checks so individual-level genotypes, sample IDs,
PII fields, and small-cell counts (< k-anonymity threshold) cannot cross
the airlock boundary from the raw/staging zone to the public Beacon API.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        "sample_id",
        "sample_ids",
        "samples",
        "patient_id",
        "individual_id",
        "genotypes",
        "gt",
        "hn",
        "cid",
        "dob",
        "email",
        "phone",
        "vcf_raw",
    }
)

SAMPLE_ID_PATTERN = re.compile(r"\b(?:SYN_SAMPLE|SAMPLE|PATIENT|HN)[_-]?\d+\b", re.IGNORECASE)
GENOTYPE_STRING_PATTERN = re.compile(r"^\s*[0-2.][/|][0-2.]\s*$")


def _scan_nested(
    obj: Any,
    path: str,
    violations: list[str],
    known_sample_ids: set[str],
) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            key_lower = str(key).lower()
            child_path = f"{path}.{key}" if path else str(key)
            if key_lower in FORBIDDEN_KEYS:
                violations.append(f"Forbidden key '{key}' found at {child_path}")
            _scan_nested(value, child_path, violations, known_sample_ids)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_nested(item, f"{path}[{idx}]", violations, known_sample_ids)
    elif isinstance(obj, str):
        if SAMPLE_ID_PATTERN.search(obj):
            violations.append(f"Sample/patient ID pattern leaked in string at {path}: '{obj}'")
        if obj in known_sample_ids:
            violations.append(f"Known sample ID '{obj}' leaked at {path}")
        if GENOTYPE_STRING_PATTERN.match(obj):
            violations.append(f"Individual genotype string '{obj}' leaked at {path}")


def validate_airlock(
    payload: dict[str, Any],
    min_cohort_size: int = 20,
    min_cell_count: int = 5,
    min_allele_count: int = 2,
    known_sample_ids: set[str] | None = None,
) -> tuple[bool, list[str]]:
    """Validate an aggregate payload before crossing the airlock boundary."""
    violations: list[str] = []
    known_ids = known_sample_ids or set()

    for section in ("metadata", "qc", "pca", "variants"):
        if section not in payload:
            violations.append(f"Missing required top-level section: '{section}'")

    metadata = payload.get("metadata", {})
    if not isinstance(metadata, dict) or metadata.get("synthetic_only") is not True:
        violations.append("metadata.synthetic_only must be explicitly true")

    _scan_nested(payload, "", violations, known_ids)

    qc = payload.get("qc", {})
    if isinstance(qc, dict):
        total_samples = qc.get("total_samples", 0)
        if not isinstance(total_samples, int) or total_samples < min_cohort_size:
            violations.append(
                f"Cohort size {total_samples} is below min_cohort_size={min_cohort_size}"
            )
        for pop in qc.get("per_pop_summary", []):
            n = pop.get("n", 0)
            if n < min_cell_count:
                violations.append(
                    f"Population '{pop.get('pop_group')}' count n={n} < min_cell_count={min_cell_count}"
                )

    pca = payload.get("pca", {})
    if isinstance(pca, dict):
        for cluster in pca.get("clusters", []):
            n = cluster.get("n", 0)
            if n < min_cell_count:
                violations.append(
                    f"PCA cluster '{cluster.get('pop_group')}' count n={n} < min_cell_count={min_cell_count}"
                )

    for idx, var in enumerate(payload.get("variants", [])):
        ac = var.get("ac", 0)
        suppressed = var.get("suppressed", False)
        if not suppressed and 0 < ac < min_allele_count:
            violations.append(
                f"Variant[{idx}] ({var.get('id')}) has unsuppressed small allele count ac={ac} < {min_allele_count}"
            )

    return len(violations) == 0, violations


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate aggregate JSON across airlock.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("pipeline/data/staging/aggregate_summary.json"),
    )
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--min-cohort-size", type=int, default=20)
    parser.add_argument("--min-cell-count", type=int, default=5)
    parser.add_argument("--min-allele-count", type=int, default=2)
    args = parser.parse_args()

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    passed, violations = validate_airlock(
        payload,
        min_cohort_size=args.min_cohort_size,
        min_cell_count=args.min_cell_count,
        min_allele_count=args.min_allele_count,
    )
    if not passed:
        print("AIRLOCK BLOCKED EXPORT:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        sys.exit(1)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"AIRLOCK PASSED -> exported to {args.output}")
    else:
        print("AIRLOCK PASSED")


if __name__ == "__main__":
    main()
