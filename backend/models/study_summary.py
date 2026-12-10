"""
study_summary.py
----------------
Reads the study's own result files (study/outputs) and returns them as one JSON-able dict for the app's
"Study evidence" tab. Nothing is computed or typed in here: a missing file simply leaves its section out.
"""
import os
import json

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "study", "outputs")
FIGS = os.path.join(OUT, "figs")

FIGURES = [  # (file, title, caption)
    ("architecture.png", "Pipeline", "Two pretrained networks run as independent branches; no joint training."),
    ("segmentation_overlays.png", "Segmentation", "Expert trace (green) vs model mask (red) at the expert ED/ES frames."),
    ("agreement_scatter_ba.png", "Agreement with the clinical reference", "Scatter (top) and Bland-Altman (bottom) for EDV, ESV, SV and EF."),
    ("cycle_detection_example.png", "Cycle detection", "LV-area curve with detected ED/ES against the expert frames."),
    ("variability_and_timing.png", "Variability and timing", "Within-video SV variability, relation to rhythm irregularity, ES-detection error."),
]


def _json(name):
    try:
        with open(os.path.join(OUT, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _table(path):
    p = os.path.join(OUT, path)
    if not os.path.exists(p):
        return None
    return json.loads(pd.read_csv(p).to_json(orient="records"))   # NaN -> null


def study_summary() -> dict:
    res = _json("results.json") or {}
    agreement = _table(os.path.join("tables", "agreement.csv"))
    keep = ("variant", "quantity", "n", "MAE", "MAE_lo", "MAE_hi", "RMSE", "r", "r_lo", "r_hi", "bias", "bias_lo", "bias_hi",
            "LoA_low", "LoA_high", "ICC21", "ICC21_lo", "ICC21_hi", "CCC")
    if agreement:
        agreement = [{k: row.get(k) for k in keep} for row in agreement]
    return {
        "n_test_videos": res.get("n_test_videos"),
        "counts": res.get("counts"),
        "segmentation": res.get("segmentation"),
        "phase_timing": res.get("phase_timing"),
        "variability": res.get("variability"),
        "noise_floor": _json("noise_floor_summary.json"),
        "calibration": _json("calibration.json"),
        "agreement": agreement,
        "efficiency": _table("efficiency.csv"),
        "figures": [{"url": f"/study-figs/{f}", "title": t, "caption": c}
                    for f, t, c in FIGURES if os.path.exists(os.path.join(FIGS, f))],
    }

