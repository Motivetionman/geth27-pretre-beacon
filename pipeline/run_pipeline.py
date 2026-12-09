"""End-to-end Pre-TRE pipeline runner: Synthetic VCF -> QC/PCA -> Airlock."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pipeline.airlock_validator import validate_airlock
from pipeline.qc_pca import compute_aggregate_summary
from pipeline.synthetic_vcf import generate_synthetic_dataset


def run_end_to_end(
    base_dir: Path,
    samples: int = 80,
    variants: int = 120,
    seed: int = 42,
) -> Path:
    """Run synthetic generation, QC/PCA, and airlock validation."""
    raw_dir = base_dir / "raw"
    staging_dir = base_dir / "staging"
    export_dir = base_dir / "airlock_export"

    vcf_path, manifest_path = generate_synthetic_dataset(
        output_dir=raw_dir,
        num_samples=samples,
        num_variants=variants,
        seed=seed,
    )
    summary = compute_aggregate_summary(
        vcf_path=vcf_path,
        manifest_path=manifest_path,
    )

    staging_dir.mkdir(parents=True, exist_ok=True)
    staging_path = staging_dir / "aggregate_summary.json"
    staging_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    passed, violations = validate_airlock(summary)
    if not passed:
        raise RuntimeError(f"Airlock blocked export: {violations}")

    export_dir.mkdir(parents=True, exist_ok=True)
    export_path = export_dir / "aggregate_summary.json"
    export_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return export_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full Pre-TRE synthetic pipeline.")
    parser.add_argument("--data-dir", type=Path, default=Path("pipeline/data"))
    parser.add_argument("--samples", type=int, default=80)
    parser.add_argument("--variants", type=int, default=120)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        export_path = run_end_to_end(
            base_dir=args.data_dir,
            samples=args.samples,
            variants=args.variants,
            seed=args.seed,
        )
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

    print(f"Pipeline complete. Airlock-approved aggregate JSON: {export_path}")


if __name__ == "__main__":
    main()
