"""FastAPI Beacon-style aggregate REST API for GeTH27 Pre-TRE & Beacon Explorer."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from api.loader import (
    AirlockViolationError,
    enrich_with_reference,
    get_summary_path,
    load_verified_summary,
)

app = FastAPI(
    title="GeTH27 Pre-TRE & Beacon API",
    version="0.1.0",
    description=(
        "Aggregate-only Beacon-style API serving synthetic genomics QC, PCA, "
        "and variant frequency summaries protected by an Airlock validator."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


def _get_verified_data() -> dict[str, Any]:
    try:
        return load_verified_summary(str(get_summary_path()))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AirlockViolationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict[str, Any]:
    data = _get_verified_data()
    meta = data["metadata"]
    return {
        "status": "ok",
        "synthetic_only": meta["synthetic_only"],
        "airlock_verified": True,
        "pipeline_version": meta["pipeline_version"],
    }


@app.get("/airlock/status")
def airlock_status() -> dict[str, Any]:
    data = _get_verified_data()
    return {
        "airlock_verified": True,
        **data["metadata"],
    }


@app.get("/summary/qc")
def summary_qc() -> dict[str, Any]:
    data = _get_verified_data()
    return {
        "synthetic_only": data["metadata"]["synthetic_only"],
        "qc": data["qc"],
    }


@app.get("/summary/pca")
def summary_pca(
    pop_group: str | None = Query(default=None, description="Optional population filter"),
) -> dict[str, Any]:
    data = _get_verified_data()
    pca = data["pca"]
    clusters = pca["clusters"]
    points = pca["points"]

    if pop_group:
        clusters = [c for c in clusters if c["pop_group"] == pop_group]
        points = [p for p in points if p["pop_group"] == pop_group]

    return {
        "synthetic_only": data["metadata"]["synthetic_only"],
        "variance_explained": pca["variance_explained"],
        "clusters": clusters,
        "points": points,
    }


@app.get("/beacon/query")
def beacon_query(
    chrom: str | None = Query(default=None, description="Chromosome e.g. chr7"),
    pos: int | None = Query(default=None, ge=1, description="1-based genomic position"),
    ref: str | None = Query(default=None, description="Reference allele"),
    alt: str | None = Query(default=None, description="Alternate allele"),
    gene: str | None = Query(default=None, description="Synthetic gene symbol"),
    rsid: str | None = Query(default=None, description="Synthetic variant ID"),
    limit: int = Query(default=50, ge=1, le=500),
) -> dict[str, Any]:
    data = _get_verified_data()
    variants = data["variants"]

    matches: list[dict[str, Any]] = []
    for var in variants:
        if chrom and var["chrom"].lower() != chrom.lower():
            continue
        if pos is not None and var["pos"] != pos:
            continue
        if ref and var["ref"].upper() != ref.upper():
            continue
        if alt and var["alt"].upper() != alt.upper():
            continue
        if gene and gene.lower() not in var["gene"].lower():
            continue
        if rsid and var["id"].lower() != rsid.lower():
            continue
        matches.append(enrich_with_reference(var))

    return {
        "synthetic_only": data["metadata"]["synthetic_only"],
        "query": {
            "chrom": chrom,
            "pos": pos,
            "ref": ref,
            "alt": alt,
            "gene": gene,
            "rsid": rsid,
        },
        "total_matches": len(matches),
        "results": matches[:limit],
    }


@app.get("/summary/report")
def summary_report(
    lang: str = Query(default="th", pattern="^(th|en)$"),
) -> dict[str, Any]:
    """Generate a plain-language summary strictly from aggregate QC/PCA metrics."""
    data = _get_verified_data()
    qc = data["qc"]
    pca = data["pca"]
    variants = data["variants"]

    n_samples = qc["total_samples"]
    n_variants = qc["total_variants"]
    call_rate_pct = round(qc["mean_call_rate"] * 100, 2)
    ti_tv = qc["ti_tv_ratio"]
    pc1_pct = round(pca["variance_explained"][0] * 100, 1)
    pc2_pct = round(pca["variance_explained"][1] * 100, 1)
    n_pops = len(qc["per_pop_summary"])
    suppressed_count = sum(1 for v in variants if v.get("suppressed"))

    notable = [
        v for v in variants if v.get("clnsig") == "Drug_response" and v.get("exists")
    ][:3]
    notable_text = ", ".join(
        f"{v['gene']} ({v['id']}, AF={v['af']:.3f})" for v in notable
    )

    if lang == "th":
        summary_text = (
            f"สรุปชุดข้อมูลจำลอง (Synthetic Cohort) จำนวน {n_samples} ตัวอย่าง และ {n_variants} ตำแหน่งความแปรผัน "
            f"ผ่านการตรวจสอบ Airlock เรียบร้อย (ไม่มีข้อมูลระดับรายบุคคล): "
            f"ค่า Call Rate เฉลี่ยอยู่ที่ {call_rate_pct}% และอัตราส่วน Ti/Tv เท่ากับ {ti_tv} "
            f"การวิเคราะห์ PCA บน {n_pops} กลุ่มประชากรจำลองอธิบายความแปรปรวนรวม {round(pc1_pct + pc2_pct, 1)}% "
            f"(PC1={pc1_pct}%, PC2={pc2_pct}%) "
            f"ระบบได้ระงับการแสดงผลความถี่อัลลีลขนาดเล็ก (suppressed) จำนวน {suppressed_count} ตำแหน่งเพื่อป้องกันการระบุตัวตน"
            + (f" | ตัวอย่างยีนตอบสนองยาที่พบใน Beacon: {notable_text}" if notable_text else "")
        )
    else:
        summary_text = (
            f"Airlock-verified synthetic cohort summary ({n_samples} samples, {n_variants} variants; "
            f"no individual-level data exposed): mean call rate is {call_rate_pct}% with Ti/Tv ratio {ti_tv}. "
            f"PCA across {n_pops} synthetic populations captures {round(pc1_pct + pc2_pct, 1)}% variance "
            f"(PC1={pc1_pct}%, PC2={pc2_pct}%). "
            f"{suppressed_count} low-count variants were suppressed to preserve k-anonymity."
            + (f" Notable synthetic pharmacogenomic hits: {notable_text}." if notable_text else "")
        )

    return {
        "synthetic_only": True,
        "airlock_verified": True,
        "mode": "aggregate_template",
        "lang": lang,
        "summary": summary_text,
        "highlights": {
            "total_samples": n_samples,
            "total_variants": n_variants,
            "mean_call_rate_pct": call_rate_pct,
            "ti_tv_ratio": ti_tv,
            "pca_top2_variance_pct": round(pc1_pct + pc2_pct, 1),
            "suppressed_variants": suppressed_count,
        },
    }
