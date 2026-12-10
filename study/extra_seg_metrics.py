"""Extra segmentation metrics at the expert ED/ES frames of the TEST videos already in outputs/test_videos.csv:
IoU, precision, recall, 95th-percentile Hausdorff distance (pixels; the 112x112 videos carry no physical pixel size).
Output: outputs/tables/seg_metrics.csv + outputs/seg_extra.json. Usage: python study/extra_seg_metrics.py
"""
import os, sys, json
import numpy as np, pandas as pd
from scipy import ndimage
sys.path.insert(0, os.path.dirname(__file__))
import core

OUT = os.path.join(os.path.dirname(__file__), "outputs"); os.makedirs(os.path.join(OUT, "tables"), exist_ok=True)
tv = pd.read_csv(os.path.join(OUT, "test_videos.csv"))
vt = pd.read_csv(os.path.join(core.DATA, "VolumeTracings.csv")); vt_g = {k: v for k, v in vt.groupby("FileName")}
seg = core.load_seg_model(); rows = []


def hd95(a, b):
    def surf(m): return m & ~ndimage.binary_erosion(m)
    sa, sb = surf(a), surf(b)
    if not sa.any() or not sb.any(): return np.nan
    da, db = ndimage.distance_transform_edt(~sb)[sa], ndimage.distance_transform_edt(~sa)[sb]
    return float(max(np.percentile(da, 95), np.percentile(db, 95)))


for r in tv.itertuples():
    g = vt_g[r.FileName + ".avi"]; fr = core.read_video(os.path.join(core.VIDEOS, r.FileName + ".avi"))
    for tag, f in (("ED", int(r.ed_frame)), ("ES", int(r.es_frame))):
        ref = core.trace_mask(g[g.Frame == f][["X1", "Y1", "X2", "Y2"]].values)
        pr = core.largest_component(core.segment(seg, fr[[f]])[0])
        tp = float((pr & ref).sum()); fp = float((pr & ~ref).sum()); fn = float((~pr & ref).sum())
        rows.append(dict(FileName=r.FileName, phase=tag, dice=2 * tp / (2 * tp + fp + fn), iou=tp / (tp + fp + fn),
                         precision=tp / (tp + fp) if tp + fp else np.nan, recall=tp / (tp + fn) if tp + fn else np.nan, hd95_px=hd95(pr, ref)))
df = pd.DataFrame(rows); df.to_csv(os.path.join(OUT, "tables", "seg_metrics.csv"), index=False)
rng = np.random.default_rng(0); res = {}
for tag in ("ED", "ES"):
    d = df[df.phase == tag]; res[tag] = {}
    for m in ("dice", "iou", "precision", "recall", "hd95_px"):
        x = d[m].dropna().to_numpy(); bs = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(2000)]
        res[tag][m] = dict(mean=float(x.mean()), sd=float(x.std(ddof=1)), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)), n=int(len(x)))
json.dump(res, open(os.path.join(OUT, "seg_extra.json"), "w"), indent=2); print(json.dumps({t: {m: round(v["mean"], 3) for m, v in res[t].items()} for t in res}))
