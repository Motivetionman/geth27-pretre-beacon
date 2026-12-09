"""Unit and integration tests for the GeTH27 Pre-TRE synthetic pipeline."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from pipeline.airlock_validator import validate_airlock
from pipeline.qc_pca import compute_aggregate_summary
from pipeline.run_pipeline import run_end_to_end
from pipeline.synthetic_vcf import generate_synthetic_dataset


def test_synthetic_vcf_generation_and_qc(tmp_path: Path) -> None:
    vcf_path, manifest_path = generate_synthetic_dataset(
        output_dir=tmp_path,
        num_samples=40,
        num_variants=50,
        seed=7,
    )
    assert vcf_path.exists()
    assert manifest_path.exists()

    summary = compute_aggregate_summary(vcf_path=vcf_path, manifest_path=manifest_path)
    assert summary["metadata"]["synthetic_only"] is True
    assert summary["qc"]["total_samples"] == 40
    assert summary["qc"]["total_variants"] == 50
    assert 0.8 <= summary["qc"]["mean_call_rate"] <= 1.0
    assert summary["qc"]["ti_tv_ratio"] > 0.5
    assert len(summary["pca"]["variance_explained"]) == 2
    assert len(summary["pca"]["clusters"]) == 4
    assert len(summary["pca"]["points"]) == 40

    passed, violations = validate_airlock(summary)
    assert passed is True, f"Expected airlock pass, got: {violations}"


def test_airlock_blocks_leaked_sample_id_key(tmp_path: Path) -> None:
    export_path = run_end_to_end(base_dir=tmp_path, samples=40, variants=30, seed=12)
    payload = json.loads(export_path.read_text(encoding="utf-8"))

    bad = copy.deepcopy(payload)
    bad["pca"]["points"][0]["sample_id"] = "SYN_SAMPLE_001"
    passed, violations = validate_airlock(bad)
    assert passed is False
    assert any("Forbidden key 'sample_id'" in v for v in violations)


def test_airlock_blocks_leaked_sample_id_string(tmp_path: Path) -> None:
    export_path = run_end_to_end(base_dir=tmp_path, samples=40, variants=30, seed=12)
    payload = json.loads(export_path.read_text(encoding="utf-8"))

    bad = copy.deepcopy(payload)
    bad["variants"][0]["gene"] = "SYN_SAMPLE_007"
    passed, violations = validate_airlock(bad)
    assert passed is False
    assert any("SYN_SAMPLE_007" in v for v in violations)


def test_airlock_blocks_unsuppressed_singleton_and_small_cell(tmp_path: Path) -> None:
    export_path = run_end_to_end(base_dir=tmp_path, samples=40, variants=30, seed=12)
    payload = json.loads(export_path.read_text(encoding="utf-8"))

    bad = copy.deepcopy(payload)
    bad["variants"][0]["ac"] = 1
    bad["variants"][0]["suppressed"] = False
    bad["qc"]["per_pop_summary"][0]["n"] = 3
    passed, violations = validate_airlock(bad)
    assert passed is False
    assert len(violations) >= 2


def test_airlock_blocks_missing_synthetic_flag(tmp_path: Path) -> None:
    export_path = run_end_to_end(base_dir=tmp_path, samples=40, variants=30, seed=12)
    payload = json.loads(export_path.read_text(encoding="utf-8"))

    bad = copy.deepcopy(payload)
    bad["metadata"]["synthetic_only"] = False
    passed, violations = validate_airlock(bad)
    assert passed is False
    assert any("synthetic_only" in v for v in violations)
