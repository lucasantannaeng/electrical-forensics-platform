"""
Unit tests for the Electrical Forensics Python Backend Engine
"""
import pytest
import numpy as np
import os
import sys

# Ensure backend directory is in sys.path
sys.path.insert(0, os.path.dirname(__file__))

from main import (
    parse_comtrade_cfg,
    parse_comtrade_dat,
    calculate_symmetrical_components,
    calculate_thd_from_magnitude,
    calculate_fft,
    diagnose_fault,
    analyze_comtrade
)

def test_parse_comtrade_cfg_valid():
    cfg_text = """Alpha Substation, IED_SEL_700
2013,1999
3A,0D
1,VA,A,V,1.0,0.0,0,-1000,1000,13800,115,P
2,VB,B,V,1.0,0.0,0,-1000,1000,13800,115,P
3,VC,C,V,1.0,0.0,0,-1000,1000,13800,115,P
60
1
10000,1000
1.0,0.0
1
"""
    meta = parse_comtrade_cfg(cfg_text)
    assert meta["station_name"] == "Alpha Substation"
    assert meta["recorder_id"] == "IED_SEL_700"
    assert meta["num_analog"] == 3
    assert meta["frequency"] == 60.0
    assert len(meta["analog_channels"]) == 3
    assert meta["analog_channels"][0]["id"] == "VA"

def test_calculate_symmetrical_components_balanced():
    t = np.linspace(0, 1/60, 600)
    va = (100 * np.sin(2 * np.pi * 60 * t)).tolist()
    vb = (100 * np.sin(2 * np.pi * 60 * t - 2*np.pi/3)).tolist()
    vc = (100 * np.sin(2 * np.pi * 60 * t + 2*np.pi/3)).tolist()
    
    sym = calculate_symmetrical_components(va, vb, vc)
    assert sym["posMagAvg"] > 30
    assert sym["zeroMagAvg"] < 1.0
    assert sym["negMagAvg"] < 1.0
    assert sym["voltageUnbalanceRate"] < 2.0

def test_diagnose_fault_ground_fault():
    sym_comp = {
        "zeroMagAvg": 45.0,
        "posMagAvg": 80.0,
        "negMagAvg": 15.0,
        "voltageUnbalanceRate": 18.75
    }
    diag = diagnose_fault(rms_a=12.0, rms_b=95.0, rms_c=98.0, sym_comp=sym_comp, thd_a=2.0, thd_b=2.1, thd_c=1.9)
    assert diag["severity"] == "CRITICAL"
    assert "Phase-to-Ground" in diag["faultTypeName"]
    assert "A-G" in diag["faultTypeName"]


def test_parse_comtrade_cfg_13_field_ccbm():
    cfg_text = """Beta Substation, IED_ABB_REL670
2013,1999
3A,0D
1,VA,A,Busbar_1,kV,2.5,0.5,0,-1000,1000,13800,115,P
2,VB,B,Busbar_1,kV,2.5,0.5,0,-1000,1000,13800,115,P
3,VC,C,Busbar_1,kV,2.5,0.5,0,-1000,1000,13800,115,P
60
1
10000,1000
"""
    meta = parse_comtrade_cfg(cfg_text)
    assert meta["analog_channels"][0]["id"] == "VA"
    assert meta["analog_channels"][0]["phase"] == "A"
    assert meta["analog_channels"][0]["type"] == "Busbar_1"
    assert meta["analog_channels"][0]["unit"] == "kV"
    assert meta["analog_channels"][0]["multiplier"] == 2.5
    assert meta["analog_channels"][0]["offset"] == 0.5


def test_calculate_symmetrical_components_unbalanced():
    t = np.linspace(0, 1 / 60, 600, endpoint=False)
    # Phase A collapsed to 10% (single-phase sag/fault) -> large V0 and V2
    va = (10 * np.sin(2 * np.pi * 60 * t)).tolist()
    vb = (100 * np.sin(2 * np.pi * 60 * t - 2 * np.pi / 3)).tolist()
    vc = (100 * np.sin(2 * np.pi * 60 * t + 2 * np.pi / 3)).tolist()

    sym = calculate_symmetrical_components(va, vb, vc)
    assert sym["negMagAvg"] > 10.0
    assert sym["zeroMagAvg"] > 10.0
    assert sym["voltageUnbalanceRate"] > 15.0
    assert len(sym["positive"]) == 600
    assert isinstance(sym["positive"][0], complex)


def test_analyze_comtrade_preserves_cfg_channel_order():
    # Intentionally non-alphabetical order: Z_CH, A_CH, M_CH
    cfg_text = """Order Substation, IED_01
2013,1999
3A,0D
1,Z_CH,A,V,1.0,0.0,0,-1000,1000,13800,115,P
2,A_CH,B,V,1.0,0.0,0,-1000,1000,13800,115,P
3,M_CH,C,V,1.0,0.0,0,-1000,1000,13800,115,P
60
1
6000,100
"""
    t = np.arange(100) / 6000.0
    va = 20.0 * np.sin(2 * np.pi * 60 * t)   # Z_CH (collapsed phase A)
    vb = 100.0 * np.sin(2 * np.pi * 60 * t - 2 * np.pi / 3)  # A_CH
    vc = 100.0 * np.sin(2 * np.pi * 60 * t + 2 * np.pi / 3)  # M_CH
    dat_lines = [
        f"{i+1},{int(t[i]*1e6)},{va[i]:.4f},{vb[i]:.4f},{vc[i]:.4f}"
        for i in range(100)
    ]
    res = analyze_comtrade(cfg_text, "\n".join(dat_lines).encode("utf-8"))
    assert res["status"] == "success"
    results = res["results"]
    assert list(results["time_series"]["analog"].keys()) == ["Z_CH", "A_CH", "M_CH"]
    # Z_CH is phase_a (collapsed), so rms.phase_a must be the smallest (~14V), not A_CH (~70V)
    assert results["rms"]["phase_a"] < 25.0
    assert results["rms"]["phase_b"] > 60.0
    assert results["rms"]["phase_c"] > 60.0


if __name__ == "__main__":
    test_parse_comtrade_cfg_valid()
    test_calculate_symmetrical_components_balanced()
    test_diagnose_fault_ground_fault()
    print("All Python backend unit tests PASSED successfully!")
