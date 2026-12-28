"""
Security and input validation tests for the Electrical Forensics FastAPI app.
"""
import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(__file__))

from api import MAX_CFG_BYTES, MAX_DAT_BYTES, app

client = TestClient(app)


def test_root_health():
    res = client.get("/")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert "IEEE C37.111" in body["standards"]


def test_cors_allows_configured_origin_and_blocks_unknown():
    allowed = client.options(
        "/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = client.options(
        "/analyze",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None


def test_analyze_valid_comtrade():
    cfg_text = (
        "Alpha Substation, IED_SEL_700\n"
        "2013,1999\n"
        "3A,0D\n"
        "1,VA,A,V,1.0,0.0,0,-1000,1000,13800,115,P\n"
        "2,VB,B,V,1.0,0.0,0,-1000,1000,13800,115,P\n"
        "3,VC,C,V,1.0,0.0,0,-1000,1000,13800,115,P\n"
        "60\n1\n10000,3\n1.0,0.0\n1\n"
    ).encode("utf-8")
    dat_text = b"1,0,100,0,-100\n2,100,86.6,-86.6,0\n3,200,0,-100,100\n"

    res = client.post(
        "/analyze",
        files={
            "comtrade_cfg": ("sample.cfg", cfg_text, "text/plain"),
            "comtrade_dat": ("sample.dat", dat_text, "application/octet-stream"),
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert "results" in data


def test_analyze_rejects_empty_and_invalid_cfg():
    empty_res = client.post(
        "/analyze",
        files={
            "comtrade_cfg": ("empty.cfg", b"   \n  ", "text/plain"),
            "comtrade_dat": ("sample.dat", b"1,0,0,0,0\n", "application/octet-stream"),
        },
    )
    assert empty_res.status_code == 400

    invalid_res = client.post(
        "/analyze",
        files={
            "comtrade_cfg": ("bad.cfg", b"not_a_comtrade_header\n", "text/plain"),
            "comtrade_dat": ("sample.dat", b"1,0,0,0,0\n", "application/octet-stream"),
        },
    )
    assert invalid_res.status_code == 400


def test_analyze_rejects_oversized_cfg_with_413():
    oversized_cfg = b"A" * (MAX_CFG_BYTES + 1)
    res = client.post(
        "/analyze",
        files={
            "comtrade_cfg": ("huge.cfg", oversized_cfg, "text/plain"),
            "comtrade_dat": ("sample.dat", b"1,0,0,0,0\n", "application/octet-stream"),
        },
    )
    assert res.status_code == 413


def test_analyze_rejects_oversized_dat_with_413():
    valid_cfg = (
        b"Alpha,IED\n2013,1999\n3A,0D\n"
        b"1,VA,A,V,1.0,0.0,0,-1000,1000,13800,115,P\n"
        b"2,VB,B,V,1.0,0.0,0,-1000,1000,13800,115,P\n"
        b"3,VC,C,V,1.0,0.0,0,-1000,1000,13800,115,P\n"
        b"60\n1\n10000,1\n"
    )
    oversized_dat = b"0" * (MAX_DAT_BYTES + 1)
    res = client.post(
        "/analyze",
        files={
            "comtrade_cfg": ("valid.cfg", valid_cfg, "text/plain"),
            "comtrade_dat": ("huge.dat", oversized_dat, "application/octet-stream"),
        },
    )
    assert res.status_code == 413
