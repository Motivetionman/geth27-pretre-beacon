"""Aggregate QC and PCA computation from synthetic VCF data.

Reads raw VCF + sample manifest inside the Pre-TRE zone and outputs
aggregate-only JSON (no sample IDs or individual-level genotypes).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

TRANSITION_PAIRS = {("A", "G"), ("G", "A"), ("C", "T"), ("T", "C")}


def _parse_gt(gt_str: str) -> int | None:
    """Convert VCF GT string (e.g., 0/0, 0|1, 1/1) to alt allele dosage (0, 1, 2)."""
    gt = gt_str.split(":", 1)[0]
    if "." in gt:
        return None
    sep = "/" if "/" in gt else "|" if "|" in gt else None
    if sep is None:
        return None
    a, b = gt.split(sep, 1)
    return int(a) + int(b)


def _parse_info(info_str: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for item in info_str.split(";"):
        if "=" in item:
            k, v = item.split("=", 1)
            parsed[k] = v
    return parsed


def _hwe_p_approx(n_rr: int, n_ra: int, n_aa: int) -> float:
    """Chi-square 1-df Hardy-Weinberg equilibrium p-value approximation."""
    n = n_rr + n_ra + n_aa
    if n == 0:
        return 1.0
    p = (2 * n_rr + n_ra) / (2 * n)
    q = 1.0 - p
    exp_rr = n * p * p
    exp_ra = 2 * n * p * q
    exp_aa = n * q * q
    chi2 = 0.0
    for obs, exp in ((n_rr, exp_rr), (n_ra, exp_ra), (n_aa, exp_aa)):
        if exp > 0:
            chi2 += ((obs - exp) ** 2) / exp
    return round(math.erfc(math.sqrt(chi2 / 2.0)), 6)


def _load_manifest(manifest_path: Path) -> dict[str, str]:
    pop_map: dict[str, str] = {}
    with manifest_path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            pop_map[row["sample_id"]] = row["pop_group"]
    return pop_map


def compute_aggregate_summary(
    vcf_path: Path,
    manifest_path: Path,
    min_cell_count: int = 5,
    min_allele_count: int = 2,
) -> dict[str, Any]:
    """Compute aggregate QC, PCA coordinates, and Beacon-style variant summaries."""
    pop_map = _load_manifest(manifest_path)

    sample_ids: list[str] = []
    dosages: list[list[float]] = []
    variant_records: list[dict[str, Any]] = []
    transitions = 0
    transversions = 0
    maf_bins = {"<0.01": 0, "0.01-0.05": 0, "0.05-0.20": 0, "0.20-0.50": 0}
    pass_variants = 0
    call_rates: list[float] = []

    with vcf_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("##"):
                continue
            if line.startswith("#CHROM"):
                cols = line.rstrip("\n").split("\t")
                sample_ids = cols[9:]
                continue

            parts = line.rstrip("\n").split("\t")
            chrom, pos_s, vid, ref, alt, _qual, filt, info_str, _fmt = parts[:9]
            gt_cells = parts[9:]

            if filt == "PASS":
                pass_variants += 1
            if (ref, alt) in TRANSITION_PAIRS:
                transitions += 1
            else:
                transversions += 1

            parsed_gts = [_parse_gt(cell) for cell in gt_cells]
            called = [g for g in parsed_gts if g is not None]
            n_called = len(called)
            call_rate = n_called / len(sample_ids) if sample_ids else 0.0
            call_rates.append(call_rate)

            an = 2 * n_called
            ac = sum(called)
            af = (ac / an) if an > 0 else 0.0
            maf = min(af, 1.0 - af)

            if maf < 0.01:
                maf_bins["<0.01"] += 1
            elif maf < 0.05:
                maf_bins["0.01-0.05"] += 1
            elif maf < 0.20:
                maf_bins["0.05-0.20"] += 1
            else:
                maf_bins["0.20-0.50"] += 1

            n_rr = sum(1 for g in called if g == 0)
            n_ra = sum(1 for g in called if g == 1)
            n_aa = sum(1 for g in called if g == 2)
            hwe_p = _hwe_p_approx(n_rr, n_ra, n_aa)

            info = _parse_info(info_str)
            mean_dosage = (ac / n_called) if n_called > 0 else 0.0
            dosages.append([mean_dosage if g is None else float(g) for g in parsed_gts])

            # Suppress singleton/small-cell allele counts for privacy.
            suppressed = 0 < ac < min_allele_count
            variant_records.append(
                {
                    "chrom": chrom,
                    "pos": int(pos_s),
                    "id": vid,
                    "ref": ref,
                    "alt": alt,
                    "gene": info.get("GENE", "UNKNOWN"),
                    "clnsig": info.get("CLNSIG", "Uncertain_significance"),
                    "exists": False if suppressed else ac > 0,
                    "ac": 0 if suppressed else ac,
                    "an": an,
                    "af": 0.0 if suppressed else round(af, 5),
                    "call_rate": round(call_rate, 4),
                    "hwe_p": hwe_p,
                    "suppressed": suppressed,
                }
            )

    if not sample_ids or not dosages:
        raise ValueError("VCF contains no samples or no variants")

    # Matrix shape: (n_samples, n_variants)
    mat = np.asarray(dosages, dtype=np.float64).T
    sample_call_rates = []
    # Recompute per-sample heterozygosity (aggregate per pop only)
    het_per_sample = np.mean(mat == 1.0, axis=1)

    pop_counts = Counter(pop_map.get(sid, "UNKNOWN") for sid in sample_ids)
    per_pop_summary: list[dict[str, Any]] = []
    for pop, count in sorted(pop_counts.items()):
        if count < min_cell_count:
            continue
        idx = [i for i, sid in enumerate(sample_ids) if pop_map.get(sid, "UNKNOWN") == pop]
        per_pop_summary.append(
            {
                "pop_group": pop,
                "n": count,
                "mean_heterozygosity": round(float(np.mean(het_per_sample[idx])), 4),
            }
        )

    # Standardize columns and compute 2D PCA via SVD
    col_means = np.mean(mat, axis=0)
    col_stds = np.std(mat, axis=0)
    col_stds[col_stds == 0] = 1.0
    norm_mat = (mat - col_means) / col_stds

    u, s, _vt = np.linalg.svd(norm_mat, full_matrices=False)
    total_var = float(np.sum(s ** 2)) or 1.0
    pc_coords = u[:, :2] * s[:2]
    var_explained = [
        round(float((s[0] ** 2) / total_var), 4) if len(s) > 0 else 0.0,
        round(float((s[1] ** 2) / total_var), 4) if len(s) > 1 else 0.0,
    ]

    # Anonymized PCA points (no sample IDs) and per-population centroids
    pca_points: list[dict[str, Any]] = []
    for i, sid in enumerate(sample_ids):
        pop = pop_map.get(sid, "UNKNOWN")
        if pop_counts[pop] < min_cell_count:
            continue
        pca_points.append(
            {
                "pop_group": pop,
                "pc1": round(float(pc_coords[i, 0]), 4),
                "pc2": round(float(pc_coords[i, 1]), 4),
            }
        )

    pca_clusters: list[dict[str, Any]] = []
    for pop, count in sorted(pop_counts.items()):
        if count < min_cell_count:
            continue
        pts = [p for p in pca_points if p["pop_group"] == pop]
        pc1_vals = [p["pc1"] for p in pts]
        pc2_vals = [p["pc2"] for p in pts]
        pca_clusters.append(
            {
                "pop_group": pop,
                "n": count,
                "pc1_mean": round(float(np.mean(pc1_vals)), 4),
                "pc2_mean": round(float(np.mean(pc2_vals)), 4),
                "pc1_std": round(float(np.std(pc1_vals)), 4),
                "pc2_std": round(float(np.std(pc2_vals)), 4),
            }
        )

    ti_tv = round(transitions / max(1, transversions), 3)

    return {
        "metadata": {
            "synthetic_only": True,
            "pipeline_version": "0.1.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "min_cell_count": min_cell_count,
            "min_allele_count": min_allele_count,
        },
        "qc": {
            "total_samples": len(sample_ids),
            "total_variants": len(variant_records),
            "pass_variants": pass_variants,
            "mean_call_rate": round(sum(call_rates) / len(call_rates), 4),
            "min_call_rate": round(min(call_rates), 4),
            "ti_tv_ratio": ti_tv,
            "maf_bins": maf_bins,
            "per_pop_summary": per_pop_summary,
        },
        "pca": {
            "variance_explained": var_explained,
            "clusters": pca_clusters,
            "points": pca_points,
        },
        "variants": variant_records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute aggregate QC and PCA JSON.")
    parser.add_argument(
        "--vcf", type=Path, default=Path("pipeline/data/raw/synthetic_cohort.vcf")
    )
    parser.add_argument(
        "--manifest", type=Path, default=Path("pipeline/data/raw/samples_manifest.tsv")
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("pipeline/data/staging/aggregate_summary.json"),
    )
    parser.add_argument("--min-cell-count", type=int, default=5)
    parser.add_argument("--min-allele-count", type=int, default=2)
    args = parser.parse_args()

    summary = compute_aggregate_summary(
        vcf_path=args.vcf,
        manifest_path=args.manifest,
        min_cell_count=args.min_cell_count,
        min_allele_count=args.min_allele_count,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote aggregate summary: {args.output}")


if __name__ == "__main__":
    main()
