"""Tests for the GeTH27 Beacon-style aggregate REST API."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from api.loader import load_verified_summary
from api.main import app
from pipeline.run_pipeline import run_end_to_end

client = TestClient(app)


def _use_fresh_summary(tmp_path: Path, monkeypatch) -> Path:
    export_path = run_end_to_end(base_dir=tmp_path, samples=40, variants=30, seed=99)
    monkeypatch.setenv("GETH27_SUMMARY_PATH", str(export_path))
    load_verified_summary.cache_clear()
    return export_path


def test_health_and_airlock_status(tmp_path: Path, monkeypatch) -> None:
    _use_fresh_summary(tmp_path, monkeypatch)

    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["synthetic_only"] is True
    assert body["airlock_verified"] is True

    status_resp = client.get("/airlock/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["min_cell_count"] == 5


def test_qc_and_pca_endpoints(tmp_path: Path, monkeypatch) -> None:
    _use_fresh_summary(tmp_path, monkeypatch)

    qc_resp = client.get("/summary/qc")
    assert qc_resp.status_code == 200
    qc_data = qc_resp.json()["qc"]
    assert qc_data["total_samples"] == 40
    assert qc_data["total_variants"] == 30

    pca_resp = client.get("/summary/pca", params={"pop_group": "SYN_TH_N"})
    assert pca_resp.status_code == 200
    pca_data = pca_resp.json()
    assert len(pca_data["clusters"]) == 1
    assert pca_data["clusters"][0]["pop_group"] == "SYN_TH_N"
    assert all("sample_id" not in pt for pt in pca_data["points"])


def test_beacon_query_and_report(tmp_path: Path, monkeypatch) -> None:
    _use_fresh_summary(tmp_path, monkeypatch)

    beacon_resp = client.get("/beacon/query", params={"gene": "SYN_CYP2C19"})
    assert beacon_resp.status_code == 200
    beacon_data = beacon_resp.json()
    assert beacon_data["total_matches"] >= 1
    first = beacon_data["results"][0]
    assert "reference_af_mock" in first
    assert "af_delta" in first

    report_th = client.get("/summary/report", params={"lang": "th"})
    assert report_th.status_code == 200
    assert "Airlock" in report_th.json()["summary"]

    report_en = client.get("/summary/report", params={"lang": "en"})
    assert report_en.status_code == 200
    assert "Airlock-verified" in report_en.json()["summary"]


def test_runtime_airlock_blocks_tampered_payload(tmp_path: Path, monkeypatch) -> None:
    export_path = _use_fresh_summary(tmp_path, monkeypatch)
    tampered = json.loads(export_path.read_text(encoding="utf-8"))
    tampered["pca"]["points"][0]["sample_id"] = "SYN_SAMPLE_001"
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")

    monkeypatch.setenv("GETH27_SUMMARY_PATH", str(tampered_path))
    load_verified_summary.cache_clear()

    resp = client.get("/summary/qc")
    assert resp.status_code == 403
    assert "airlock" in resp.json()["detail"].lower()
