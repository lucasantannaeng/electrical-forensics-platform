"""
FastAPI Application for Electrical Forensics Platform (IEEE C37.111 COMTRADE API)
"""
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import os
from typing import List, Dict, Any, Optional

from main import analyze_comtrade

app = FastAPI(
    title="Electrical Forensics Platform API",
    description="Forensic Diagnostic Engine for IEEE COMTRADE Electrical Oscillograms",
    version="1.0.0"
)

MAX_CFG_BYTES = 5 * 1024 * 1024
MAX_DAT_BYTES = 25 * 1024 * 1024
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

# CORS configuration to allow configured frontend origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {
        "service": "Electrical Forensics Platform API",
        "version": "1.0.0",
        "standards": ["IEEE C37.111", "IEC 61000-4-30", "IEEE 519"],
        "status": "healthy"
    }

@app.post("/analyze")
async def analyze_files(
    comtrade_cfg: UploadFile = File(..., description="Configuration file (.cfg)"),
    comtrade_dat: UploadFile = File(..., description="Oscillogram data file (.dat)"),
    scada_logs: UploadFile | None = File(None),
    dga_results: UploadFile | None = File(None)
):
    """
    Analyze COMTRADE oscillogram files and return symmetrical components, THD, RMS, and automated forensic diagnosis.
    """
    try:
        cfg_bytes = await comtrade_cfg.read()
        if len(cfg_bytes) > MAX_CFG_BYTES:
            raise HTTPException(status_code=413, detail="COMTRADE .cfg file exceeds 5 MB limit.")
        if not cfg_bytes.strip():
            raise HTTPException(status_code=400, detail="Empty COMTRADE .cfg file.")

        dat_bytes = await comtrade_dat.read()
        if len(dat_bytes) > MAX_DAT_BYTES:
            raise HTTPException(status_code=413, detail="COMTRADE .dat file exceeds 25 MB limit.")

        cfg_content = cfg_bytes.decode('utf-8', errors='replace')
        result = analyze_comtrade(cfg_content, dat_bytes)
        if result.get("status") == "error":
            raise HTTPException(status_code=400, detail="Invalid COMTRADE .cfg or .dat content.")

        if scada_logs:
            result["scada_logs_provided"] = scada_logs.filename
        if dga_results:
            result["dga_results_provided"] = dga_results.filename

        return JSONResponse(content=result)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Internal error during COMTRADE analysis.")

@app.get("/sample-data")
async def get_sample_data():
    """
    Returns analysis of server sample COMTRADE files for quick validation.
    """
    sample_cfg_path = os.path.join(os.path.dirname(__file__), "sample.cfg")
    sample_dat_path = os.path.join(os.path.dirname(__file__), "sample.dat")
    
    if os.path.exists(sample_cfg_path) and os.path.exists(sample_dat_path):
        with open(sample_cfg_path, encoding="utf-8") as f:
            cfg = f.read()
        with open(sample_dat_path, "rb") as f:
            dat = f.read()
        return analyze_comtrade(cfg, dat)
    
    return {"status": "error", "message": "Sample files not found on server."}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)