"""Measurement-noise floor for beat-to-beat SV variability (reviewer comment 13).  NEEDS THE DATASET.

Idea: re-run segmentation on the SAME video under tiny input perturbations that do not change the physiology
(gaussian pixel noise, +-1 px shift, +-5% gain). Any change in per-beat SV / SV-CV is measurement noise by construction.
Compare that noise-CV with the observed within-video SV-CV (analysis.py). Usage: python study/run_noise_floor.py [n_videos=60]
Output: outputs/noise_floor.csv + outputs/noise_floor_summary.json
"""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import core

N = int(sys.argv[1]) if len(sys.argv) > 1 else 60
OUT = os.path.join(os.path.dirname(__file__), "outputs")
df = pd.read_csv(os.path.join(OUT, "test_videos.csv")).head(N)
scale = json.load(open(os.path.join(OUT, "calibration.json")))["disks"]["scale"]
rng = np.random.default_rng(0)
seg = core.load_seg_model()


def perturb(fr, kind):
    x = fr.astype(np.float32)
    if kind == "noise": x = x + rng.normal(0, 3.0, x.shape)
    elif kind == "shift": x = np.roll(x, (int(rng.integers(-1, 2)), int(rng.integers(-1, 2))), axis=(1, 2))
    elif kind == "gain": x = x * rng.uniform(0.95, 1.05)
    return np.clip(x, 0, 255).astype(np.uint8)


def beat_sv(fr, fps):
    A, L, vd, va = core.curves_from_masks(core.segment(seg, fr))
    cy = core.detect_cycles(A, fps); v = vd * scale
    return np.array([v[ed] - v[es1] for ed, _, es1 in cy["beats"]]), len(cy["beats"])


rows = []
for r in df.itertuples():
    fr = core.read_video(os.path.join(core.VIDEOS, r.FileName + ".avi"))
    base, nb = beat_sv(fr, r.FPS)
    if len(base) < 3: continue
    row = dict(FileName=r.FileName, n_beats=nb, sv_cv_base=100 * base.std(ddof=1) / base.mean())
    for kind in ("noise", "shift", "gain"):
        p, _ = beat_sv(perturb(fr, kind), r.FPS)
        k = min(len(p), len(base))
        row[f"{kind}_sv_cv"] = 100 * p.std(ddof=1) / p.mean() if len(p) > 2 else np.nan
        row[f"{kind}_mean_abs_beat_sv_change_mL"] = float(np.abs(p[:k] - base[:k]).mean()) if k else np.nan
    rows.append(row); print(r.FileName, {k: round(v, 2) for k, v in row.items() if k != "FileName"}, flush=True)
d = pd.DataFrame(rows); d.to_csv(os.path.join(OUT, "noise_floor.csv"), index=False)
json.dump({c: float(d[c].median()) for c in d.columns if c != "FileName"}, open(os.path.join(OUT, "noise_floor_summary.json"), "w"), indent=2)
