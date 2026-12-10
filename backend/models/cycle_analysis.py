"""
cycle_analysis.py
-----------------
Real cardiac-cycle analysis for the app, using exactly the same code as the study (study/core.py):
DeepLabV3-ResNet50 LV segmentation -> per-frame LV area / single-plane disk volume -> Savitzky-Golay + peak
detection of end-systole (ES) and end-diastole (ED) -> per-beat EDV / ESV / SV / EF.

Nothing here is a placeholder: every number is computed from the uploaded video, or read from the study's own
output files (calibration scale, benchmark spread, reference error). If a file is missing the field is omitted.
"""
import os
import sys
import json

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
STUDY_OUT = os.path.join(ROOT, "study", "outputs")
sys.path.insert(0, os.path.join(ROOT, "study"))
import core  # noqa: E402  (study/core.py)

NATIVE_SIZE = (112, 112)         # frame size the pixel-to-mL scale was fitted on (dataset format); mL only valid for it
PREVIEW_FRAMES = 8


def sample_indices(n_frames: int, fps: float, n: int = PREVIEW_FRAMES) -> list:
    """Frame indices of the n preview frames. Same time grid as the browser-side extractor in App.jsx
    (0.01 s .. 0.96*duration), so preview thumbnails and LV contours line up."""
    dur = n_frames / fps
    ts = [0.01 + i / (n - 1) * (dur * 0.96 - 0.01) for i in range(n)]
    return [int(min(n_frames - 1, max(0, round(t * fps)))) for t in ts]


def _json(path):
    try:
        with open(os.path.join(STUDY_OUT, path), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def calibration_scale():
    cal = _json("calibration.json")
    return float(cal["disks"]["scale"]) if cal else None


def clip_benchmark():
    """Distribution of clip-to-clip EF spread (SD of the 5 clip predictions) in the study's TEST sample."""
    p = os.path.join(STUDY_OUT, "test_videos.csv")
    if not os.path.exists(p):
        return None
    import pandas as pd
    sd = pd.read_csv(p).ef_clips.apply(lambda s: float(np.std(json.loads(s)))).to_numpy()
    if len(sd) < 10:
        return None
    return {"n": int(len(sd)), "median": float(np.median(sd)), "p67": float(np.percentile(sd, 67)),
            "p90": float(np.percentile(sd, 90)), "max": float(sd.max())}


def volume_reference_error():
    """Absolute error of the calibrated single-plane volumes against the clinical reference, from the study."""
    p = os.path.join(STUDY_OUT, "tables", "agreement.csv")
    if not os.path.exists(p):
        return None
    import pandas as pd
    a = pd.read_csv(p)
    a = a[a.variant == "disks_calibrated"]
    out = {r.quantity: {"mae": float(r.MAE), "n": int(r.n)} for r in a.itertuples() if r.quantity in ("EDV", "ESV", "SV", "EF_from_volumes")}
    return out or None


def _contour(mask):
    """Largest LV outline as [[x%, y%], ...] (0-100) so it can be drawn over a frame of any size."""
    m = core.largest_component(mask).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return []
    c = cv2.approxPolyDP(max(cs, key=cv2.contourArea), 0.8, True)[:, 0, :]
    h, w = m.shape
    return [[round(100.0 * x / w, 1), round(100.0 * y / h, 1)] for x, y in c]


def analyze_cycles(video_path: str, seg_model) -> dict:
    cap = cv2.VideoCapture(video_path)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
    nat_w, nat_h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2RGB), NATIVE_SIZE, interpolation=cv2.INTER_AREA))
    cap.release()
    if len(frames) < 10:
        return {"error": "video too short for cycle analysis"}
    fps_assumed = not (5 <= fps <= 200)
    if fps_assumed:
        fps = 50.0          # EchoNet-Dynamic default; flagged to the UI
    masks = core.segment(seg_model, np.stack(frames))
    area, _, vdisk, _ = core.curves_from_masks(masks)
    if area.max() < 50:
        return {"error": "no left ventricle segmented"}

    cy = core.detect_cycles(area, fps)
    sm = cy["smoothed"]
    scale = calibration_scale()
    mL_valid = scale is not None and (nat_w, nat_h) == NATIVE_SIZE

    beats = []
    for ed, es0, es1 in cy["beats"]:
        edv_px, esv_px = float(vdisk[ed]), float(vdisk[es1])
        if edv_px <= 0 or esv_px <= 0 or esv_px >= edv_px:
            continue                                   # same exclusion rule as the study analysis
        b = {"ed_frame": int(ed), "es_frame": int(es1), "ed_t": round(ed / fps, 3), "es_t": round(es1 / fps, 3),
             "rr_s": round((es1 - es0) / fps, 3), "ef": round(100.0 * (edv_px - esv_px) / edv_px, 1)}
        if mL_valid:
            b.update(edv=round(edv_px * scale, 1), esv=round(esv_px * scale, 1), sv=round((edv_px - esv_px) * scale, 1))
        beats.append(b)

    out = {
        "fps": round(fps, 1), "fps_assumed": fps_assumed, "n_frames": len(frames),
        "native_size": [nat_w, nat_h], "volumes_in_mL": bool(mL_valid),
        "n_beats_detected": len(cy["beats"]), "n_beats_used": len(beats), "beats": beats,
        "curve": [round(float(v), 3) for v in (sm / sm.max())],        # relative LV area (unit-free)
        "es_frames": [int(i) for i in cy["es"]],
        "ed_frames": [b["ed_frame"] for b in beats],
        "contours": [_contour(masks[i]) for i in sample_indices(len(frames), fps)],
    }
    if beats:
        rr = np.array([b["rr_s"] for b in beats])
        out["hr_bpm"] = round(60.0 / rr.mean(), 0)
        out["rr_cv_pct"] = round(100.0 * rr.std(ddof=1) / rr.mean(), 1) if len(rr) > 1 else None
        out["ef_vol"] = round(float(np.median([b["ef"] for b in beats])), 1)
        if mL_valid:
            for k in ("edv", "esv", "sv"):
                out[k] = round(float(np.median([b[k] for b in beats])), 1)
            sv = np.array([b["sv"] for b in beats])
            out["sv_cv_pct"] = round(100.0 * sv.std(ddof=1) / sv.mean(), 1) if len(sv) > 2 else None
    return out
