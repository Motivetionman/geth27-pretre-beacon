"""Airlock-enforced aggregate data loader and synthetic reference lookup."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from pipeline.airlock_validator import validate_airlock

DEFAULT_SUMMARY_PATH = Path("pipeline/data/airlock_export/aggregate_summary.json")

# Synthetic reference AFs for ClinVar/gnomAD-style comparison (no real data).
SYNTHETIC_REF_AF: dict[str, dict[str, Any]] = {
    "SYN_MTHFR": {"ref_af": 0.31, "source": "synthetic_gnomad_eas_mock"},
    "SYN_CYP3A5": {"ref_af": 0.27, "source": "synthetic_gnomad_eas_mock"},
    "SYN_CYP2C19": {"ref_af": 0.29, "source": "synthetic_gnomad_eas_mock"},
    "SYN_BRCA1": {"ref_af": 0.14, "source": "synthetic_clinvar_mock"},
    "SYN_CYP2D6": {"ref_af": 0.24, "source": "synthetic_gnomad_eas_mock"},
}


class AirlockViolationError(RuntimeError):
    """Raised when an aggregate payload fails runtime airlock validation."""


def get_summary_path() -> Path:
    env_path = os.getenv("GETH27_SUMMARY_PATH")
    return Path(env_path) if env_path else DEFAULT_SUMMARY_PATH


@lru_cache(maxsize=4)
def load_verified_summary(path_str: str | None = None) -> dict[str, Any]:
    """Load aggregate JSON and enforce Airlock validation before serving."""
    path = Path(path_str) if path_str else get_summary_path()
    if not path.exists():
        raise FileNotFoundError(f"Aggregate summary not found at: {path}")

    payload = json.loads(path.read_text(encoding="utf-8"))
    passed, violations = validate_airlock(payload)
    if not passed:
        raise AirlockViolationError(
            "Runtime airlock blocked payload: " + "; ".join(violations)
        )
    return payload


def enrich_with_reference(variant: dict[str, Any]) -> dict[str, Any]:
    """Attach synthetic reference allele frequency delta for Beacon responses."""
    gene = variant.get("gene", "")
    ref_entry = SYNTHETIC_REF_AF.get(
        gene, {"ref_af": 0.25, "source": "synthetic_reference_mock"}
    )
    af = float(variant.get("af", 0.0))
    ref_af = float(ref_entry["ref_af"])
    return {
        **variant,
        "reference_af_mock": ref_af,
        "reference_source": ref_entry["source"],
        "af_delta": round(af - ref_af, 5),
    }
