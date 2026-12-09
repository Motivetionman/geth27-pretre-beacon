"""Synthetic VCF and sample manifest generator for GeTH27 Pre-TRE & Beacon.

Generates 100% synthetic genomic variant data (VCF v4.2) across simulated
population clusters. No real patient or clinical data is ever used.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

POPULATIONS: tuple[str, ...] = ("SYN_TH_N", "SYN_TH_C", "SYN_TH_S", "SYN_EAS")

SYNTHETIC_GENES: tuple[tuple[str, str, int, str], ...] = (
    ("chr1", "SYN_MTHFR", 11796321, "Benign"),
    ("chr7", "SYN_CYP3A5", 99672916, "Drug_response"),
    ("chr10", "SYN_CYP2C19", 94781859, "Drug_response"),
    ("chr17", "SYN_BRCA1", 43094464, "Uncertain_significance"),
    ("chr22", "SYN_CYP2D6", 42128945, "Drug_response"),
)

BASES: tuple[str, ...] = ("A", "C", "G", "T")
TRANSITIONS: dict[str, str] = {"A": "G", "G": "A", "C": "T", "T": "C"}


@dataclass(frozen=True)
class VariantSpec:
    chrom: str
    pos: int
    vid: str
    ref: str
    alt: str
    gene: str
    clnsig: str
    pop_afs: dict[str, float]


def _pick_alt(ref: str, rng: random.Random) -> str:
    """Pick an alternate allele with ~2:1 transition-to-transversion bias."""
    if rng.random() < 0.67:
        return TRANSITIONS[ref]
    transversions = [b for b in BASES if b != ref and b != TRANSITIONS[ref]]
    return rng.choice(transversions)


def _generate_variant_specs(num_variants: int, rng: random.Random) -> list[VariantSpec]:
    specs: list[VariantSpec] = []
    # Base population offsets so PCA separates synthetic clusters cleanly.
    pop_offsets = {
        "SYN_TH_N": -0.10,
        "SYN_TH_C": 0.00,
        "SYN_TH_S": 0.12,
        "SYN_EAS": 0.25,
    }

    for idx in range(num_variants):
        if idx < len(SYNTHETIC_GENES):
            chrom, gene, pos, clnsig = SYNTHETIC_GENES[idx]
        else:
            chrom = rng.choice(["chr1", "chr2", "chr7", "chr10", "chr17", "chr22"])
            pos = 100_000 + idx * 1_373 + rng.randint(1, 400)
            gene = f"SYN_GENE_{(idx % 12) + 1}"
            clnsig = rng.choice(["Benign", "Likely_benign", "Uncertain_significance"])

        ref = rng.choice(BASES)
        alt = _pick_alt(ref, rng)
        vid = f"rs_syn_{idx + 1:04d}"

        base_af = rng.uniform(0.05, 0.45)
        pop_afs = {}
        for pop, offset in pop_afs_items(pop_offsets, idx):
            shifted = min(0.92, max(0.03, base_af + offset + rng.uniform(-0.04, 0.04)))
            pop_afs[pop] = shifted

        specs.append(
            VariantSpec(
                chrom=chrom,
                pos=pos,
                vid=vid,
                ref=ref,
                alt=alt,
                gene=gene,
                clnsig=clnsig,
                pop_afs=pop_afs,
            )
        )
    return specs


def pop_afs_items(pop_offsets: dict[str, float], idx: int) -> list[tuple[str, float]]:
    sign = 1.0 if idx % 2 == 0 else -1.0
    return [(pop, offset * sign) for pop, offset in pop_offsets.items()]


def _sample_genotype(af: float, missing_rate: float, rng: random.Random) -> str:
    if rng.random() < missing_rate:
        return "./."
    # Hardy-Weinberg genotype probabilities
    q = af
    p = 1.0 - q
    r = rng.random()
    if r < p * p:
        return "0/0"
    if r < p * p + 2 * p * q:
        return "0/1"
    return "1/1"


def generate_synthetic_dataset(
    output_dir: Path,
    num_samples: int = 80,
    num_variants: int = 120,
    missing_rate: float = 0.02,
    seed: int = 42,
) -> tuple[Path, Path]:
    """Write synthetic VCF v4.2 and sample manifest TSV into output_dir."""
    if num_samples < len(POPULATIONS):
        raise ValueError(f"num_samples must be >= {len(POPULATIONS)}")
    if num_variants < 1:
        raise ValueError("num_variants must be >= 1")

    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    samples: list[tuple[str, str]] = []
    for i in range(num_samples):
        pop = POPULATIONS[i % len(POPULATIONS)]
        samples.append((f"SYN_SAMPLE_{i + 1:03d}", pop))

    manifest_path = output_dir / "samples_manifest.tsv"
    with manifest_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter="\t")
        writer.writerow(["sample_id", "pop_group", "synthetic"])
        for sample_id, pop in samples:
            writer.writerow([sample_id, pop, "true"])

    specs = _generate_variant_specs(num_variants, rng)
    vcf_path = output_dir / "synthetic_cohort.vcf"
    sample_names = "\t".join(s[0] for s in samples)

    with vcf_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("##fileformat=VCFv4.2\n")
        fh.write("##source=GeTH27-PreTRE-SyntheticGenerator\n")
        fh.write("##synthetic_only=true\n")
        fh.write('##INFO=<ID=GENE,Number=1,Type=String,Description="Synthetic gene symbol">\n')
        fh.write('##INFO=<ID=CLNSIG,Number=1,Type=String,Description="Synthetic clinical significance">\n')
        fh.write('##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">\n')
        fh.write(f"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t{sample_names}\n")

        for spec in specs:
            gts = [
                _sample_genotype(spec.pop_afs[pop], missing_rate, rng)
                for _, pop in samples
            ]
            info = f"GENE={spec.gene};CLNSIG={spec.clnsig}"
            row = (
                f"{spec.chrom}\t{spec.pos}\t{spec.vid}\t{spec.ref}\t{spec.alt}\t"
                f"99\tPASS\t{info}\tGT\t" + "\t".join(gts) + "\n"
            )
            fh.write(row)

    return vcf_path, manifest_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic VCF v4.2 cohort.")
    parser.add_argument("--output-dir", type=Path, default=Path("pipeline/data/raw"))
    parser.add_argument("--samples", type=int, default=80)
    parser.add_argument("--variants", type=int, default=120)
    parser.add_argument("--missing-rate", type=float, default=0.02)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    vcf_path, manifest_path = generate_synthetic_dataset(
        output_dir=args.output_dir,
        num_samples=args.samples,
        num_variants=args.variants,
        missing_rate=args.missing_rate,
        seed=args.seed,
    )
    print(f"Generated synthetic VCF: {vcf_path}")
    print(f"Generated sample manifest: {manifest_path}")


if __name__ == "__main__":
    main()
