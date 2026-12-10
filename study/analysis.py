"""Statistical analysis of the TEST run -> outputs/tables/*.csv, outputs/results.json, outputs/figs/*.png.

Usage: python study/analysis.py            (reads outputs/test_videos.csv, curves/, calibration.json)
Uncertainty = percentile cluster bootstrap over VIDEOS (B=2000; beats are nested inside video).
Each EchoNet-Dynamic video is one echo study; patient overlap inside TEST is assumed absent (split is by patient upstream).
"""
import os, sys, json, warnings
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from scipy import stats
sys.path.insert(0, os.path.dirname(__file__))
import core
warnings.filterwarnings("ignore")
OUT = os.path.join(os.path.dirname(__file__), "outputs"); TAB = os.path.join(OUT, "tables"); FIG = os.path.join(OUT, "figs")
for d in (TAB, FIG): os.makedirs(d, exist_ok=True)
B, RNG = 2000, np.random.default_rng(0)

df = pd.read_csv(os.path.join(OUT, "test_videos.csv"))
cal = json.load(open(os.path.join(OUT, "calibration.json")))
N = len(df)


# ------------------------------------------------------------------ agreement statistics
def icc21(x, y):
    """ICC(2,1): two-way random effects, absolute agreement, single measurement (Shrout & Fleiss)."""
    d = np.column_stack([x, y]); n, k = d.shape
    gm = d.mean(); msr = k * ((d.mean(1) - gm) ** 2).sum() / (n - 1); msc = n * ((d.mean(0) - gm) ** 2).sum() / (k - 1)
    sse = ((d - d.mean(1, keepdims=True) - d.mean(0) + gm) ** 2).sum(); mse = sse / ((n - 1) * (k - 1))
    return (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)


def ccc(x, y):
    return 2 * np.cov(x, y, ddof=0)[0, 1] / (x.var() + y.var() + (x.mean() - y.mean()) ** 2)


def metrics(ref, pred):
    ref, pred = np.asarray(ref, float), np.asarray(pred, float); d = pred - ref
    return dict(n=len(d), MAE=np.abs(d).mean(), RMSE=np.sqrt((d ** 2).mean()), r=np.corrcoef(ref, pred)[0, 1],
                R2=1 - (d ** 2).sum() / ((ref - ref.mean()) ** 2).sum(), bias=d.mean(), sd_diff=d.std(ddof=1),
                LoA_low=d.mean() - 1.96 * d.std(ddof=1), LoA_high=d.mean() + 1.96 * d.std(ddof=1),
                ICC21=icc21(ref, pred), CCC=ccc(ref, pred))


def boot(ref, pred):
    ref, pred = np.asarray(ref, float), np.asarray(pred, float); n = len(ref)
    est = metrics(ref, pred); acc = {k: [] for k in est}
    for _ in range(B):
        i = RNG.integers(0, n, n); m = metrics(ref[i], pred[i])
        for k in acc: acc[k].append(m[k])
    out = {}
    for k, v in est.items():
        lo, hi = (np.nanpercentile(acc[k], [2.5, 97.5]) if k != "n" else (np.nan, np.nan))
        out[k] = v; out[k + "_lo"] = lo; out[k + "_hi"] = hi
    # parametric CI for the limits of agreement (Bland & Altman 1999); proportional bias = slope of diff on mean
    d = pred - ref; s = d.std(ddof=1); se = s * np.sqrt(1 / n + 1.96 ** 2 / (2 * (n - 1))); t = stats.t.ppf(.975, n - 1)
    out["LoA_low_ci"] = f"{out['LoA_low'] - t * se:.2f} to {out['LoA_low'] + t * se:.2f}"
    out["LoA_high_ci"] = f"{out['LoA_high'] - t * se:.2f} to {out['LoA_high'] + t * se:.2f}"
    sl = stats.linregress((ref + pred) / 2, d); out["prop_bias_slope"] = sl.slope; out["prop_bias_p"] = sl.pvalue
    return out


def ba_plot(ref, pred, name, unit, ax):
    ref, pred = np.asarray(ref), np.asarray(pred); m, d = (ref + pred) / 2, pred - ref; bias, sd = d.mean(), d.std(ddof=1)
    ax.scatter(m, d, s=12, alpha=.6)
    for v, ls in ((bias, "-"), (bias + 1.96 * sd, "--"), (bias - 1.96 * sd, "--")): ax.axhline(v, c="k" if ls == "-" else "r", ls=ls, lw=1)
    ax.set_xlabel(f"Mean of reference and model ({unit})"); ax.set_ylabel(f"Model - reference ({unit})"); ax.set_title(f"Bland-Altman: {name}")
    ax.text(.02, .97, f"bias {bias:.1f}\nLoA {bias - 1.96 * sd:.1f} to {bias + 1.96 * sd:.1f}", transform=ax.transAxes, va="top", fontsize=8)


def scatter_plot(ref, pred, name, unit, ax):
    ax.scatter(ref, pred, s=12, alpha=.6); lo, hi = min(np.min(ref), np.min(pred)), max(np.max(ref), np.max(pred))
    ax.plot([lo, hi], [lo, hi], "k--", lw=1); ax.set_xlabel(f"Reference {name} ({unit})"); ax.set_ylabel(f"Model {name} ({unit})")
    ax.set_title(f"{name}  r={np.corrcoef(ref, pred)[0, 1]:.2f}")


# ---------------------------------------------------------------- per-video / per-beat extraction
def beats_for(row, which, scale):
    c = np.load(os.path.join(OUT, "curves", row.FileName + ".npz")); area = c["area"].astype(float); vol = c[which].astype(float) * scale
    cy = core.detect_cycles(area, row.FPS); res = []
    for ed, es0, es1 in cy["beats"]:
        edv, esv = vol[ed], vol[es1]
        if edv <= 0 or esv <= 0 or esv >= edv: continue
        res.append(dict(FileName=row.FileName, ed=ed, es=es1, edv=edv, esv=esv, sv=edv - esv, ef=100 * (edv - esv) / edv,
                        rr_s=(es1 - es0) / row.FPS))
    return res, cy


def build(which, scale):
    allb, vid = [], []
    for r in df.itertuples():
        b, cy = beats_for(r, which, scale); allb += b
        if b:
            bb = pd.DataFrame(b); rr = bb.rr_s.values
            vid.append(dict(FileName=r.FileName, n_beats_detected=len(cy["beats"]), n_beats_used=len(b), edv=bb.edv.median(), esv=bb.esv.median(),
                            sv=bb.sv.median(), ef_vol=bb.ef.median(), hr=60 / rr.mean(),
                            rr_cv=rr.std(ddof=1) / rr.mean() if len(rr) > 1 else np.nan,
                            sv_cv=100 * bb.sv.std(ddof=1) / bb.sv.mean() if len(bb) > 2 else np.nan))
        else:
            vid.append(dict(FileName=r.FileName, n_beats_detected=len(cy["beats"]), n_beats_used=0))
    return pd.DataFrame(allb), pd.DataFrame(vid)


variants = {"disks_calibrated": ("vdisk", cal["disks"]["scale"]), "arealength_calibrated": ("val", cal["arealength"]["scale"]),
            "disks_fixedFOV": ("vdisk", cal["fixed_fov_scale"])}
rows_tab, video_tabs = [], {}
for vn, (wh, sc) in variants.items():
    beats, vid = build(wh, sc); video_tabs[vn] = (beats, vid)
    m = df.merge(vid, on="FileName"); m["SV_ref"] = m.EDV_ref - m.ESV_ref; m = m[m.n_beats_used > 0].copy()
    for q, refc, prc in (("EDV", "EDV_ref", "edv"), ("ESV", "ESV_ref", "esv"), ("SV", "SV_ref", "sv"), ("EF_from_volumes", "EF_ref", "ef_vol")):
        b = boot(m[refc], m[prc]); b.update(variant=vn, quantity=q); rows_tab.append(b)
for q, c in (("EF_R2+1D_5clip_mean", "ef_mean"), ("EF_R2+1D_centre_clip", "ef_center")):
    b = boot(df.EF_ref, df[c]); b.update(variant="R2+1D", quantity=q); rows_tab.append(b)
agree = pd.DataFrame(rows_tab); agree.to_csv(os.path.join(TAB, "agreement.csv"), index=False)

# ---------------------------------------------------------------- fusion ablation (EF): w*R2+1D + (1-w)*volume-derived
best = "disks_calibrated"; beats, vb = video_tabs[best]; mf = df.merge(vb, on="FileName").dropna(subset=["ef_vol"])
fus = []
for w in (0, .25, .5, .75, 1):
    m = metrics(mf.EF_ref, w * mf.ef_mean + (1 - w) * mf.ef_vol); m["w_R2+1D"] = w; fus.append(m)
pd.DataFrame(fus).to_csv(os.path.join(TAB, "ablation_fusion.csv"), index=False)

# ---------------------------------------------------------------- segmentation + ED/ES timing
def mean_ci(x):
    x = np.asarray(x); bs = [x[RNG.integers(0, len(x), len(x))].mean() for _ in range(1000)]
    return np.percentile(bs, [2.5, 97.5]).tolist()


seg = dict(dice_ED_mean=df.dice_ED.mean(), dice_ED_sd=df.dice_ED.std(), dice_ED_ci=mean_ci(df.dice_ED),
           dice_ES_mean=df.dice_ES.mean(), dice_ES_sd=df.dice_ES.std(), dice_ES_ci=mean_ci(df.dice_ES))
terr = []
for r in df.itertuples():
    c = np.load(os.path.join(OUT, "curves", r.FileName + ".npz")); cy = core.detect_cycles(c["area"].astype(float), r.FPS)
    ed_all = np.array([b[0] for b in cy["beats"]])
    terr.append(dict(FileName=r.FileName, FPS=r.FPS,
                     es_err=np.min(np.abs(cy["es"] - r.es_frame)) if len(cy["es"]) else np.nan,
                     ed_err=np.min(np.abs(ed_all - r.ed_frame)) if len(ed_all) else np.nan))
te = pd.DataFrame(terr)
te["es_err_ms"], te["ed_err_ms"] = te.es_err / te.FPS * 1000, te.ed_err / te.FPS * 1000
te.to_csv(os.path.join(TAB, "phase_detection_errors.csv"), index=False)
timing = {k: dict(median_frames=float(np.nanmedian(te[k])), IQR=np.nanpercentile(te[k], [25, 75]).tolist(),
                  within_2_frames=float(np.nanmean(te[k].dropna() <= 2)), median_ms=float(np.nanmedian(te[k + "_ms"]))) for k in ("es_err", "ed_err")}
timing["no_cycle_found_frac"] = float(te.es_err.isna().mean())
# the expert labels one ED/ES pair per video, so this scores the NEAREST detected event to the expert frame.

# ---------------------------------------------------------------- beat counts + variability (SV CV)
vid = df.merge(vb, on="FileName")
counts = dict(videos=N, videos_with_usable_beats=int((vid.n_beats_used > 0).sum()), beats_detected=int(vid.n_beats_detected.sum()),
              beats_used=int(vid.n_beats_used.sum()), beats_per_video_median=float(vid.n_beats_used.median()))
vc = {}
bb = beats[beats.groupby("FileName").sv.transform("size") >= 3]
if bb.FileName.nunique() > 3:   # one-way random-effects ANOVA of beat-level SV (between-video vs within-video variance)
    g = bb.groupby("FileName").sv; k = g.size(); n_tot = k.sum(); gm = bb.sv.mean()
    msb = (k * (g.mean() - gm) ** 2).sum() / (len(k) - 1); msw = ((bb.sv - g.transform("mean")) ** 2).sum() / (n_tot - len(k))
    n0 = (n_tot - (k ** 2).sum() / n_tot) / (len(k) - 1); s2b = max((msb - msw) / n0, 0)
    vc = dict(var_between_videos=s2b, var_within_video=msw, ICC_beats=s2b / (s2b + msw))
cvv = vid.sv_cv.dropna()
vc.update(sv_cv_median=float(cvv.median()), sv_cv_iqr=np.percentile(cvv, [25, 75]).tolist(), n_videos_cv=int(len(cvv)))
ok = vid.dropna(subset=["sv_cv", "rr_cv"])
if len(ok) > 5:   # if CV were purely physiological it should track RR irregularity; if it does not, it is mostly measurement noise
    rho = stats.spearmanr(ok.sv_cv, ok.rr_cv); vc["spearman_svcv_vs_rrcv"] = float(rho[0]); vc["spearman_p"] = float(rho[1])

# ---------------------------------------------------------------- subgroups / robustness
v2 = vid.copy(); v2["SV_ref"] = v2.EDV_ref - v2.ESV_ref; v2 = v2[v2.n_beats_used > 0].copy()
tert = lambda s: pd.qcut(s, 3, labels=["low", "mid", "high"]).astype(str)
v2["sharpness_tertile"], v2["contrast_tertile"], v2["brightness_tertile"] = tert(v2.sharpness), tert(v2.contrast), tert(v2.brightness)
v2["hr_bin"] = pd.cut(v2.hr, [0, 60, 80, 100, 400], labels=["<60", "60-80", "80-100", ">100"]).astype(str)
v2["ef_bin"] = pd.cut(v2.EF_ref, [0, 40, 55, 100], labels=["<40", "40-55", ">=55"]).astype(str)
v2["rhythm"] = pd.cut(v2.rr_cv, [-1, .05, .10, 10], labels=["regular (<5%)", "mild (5-10%)", "irregular (>10%)"]).astype(str)
sg = []
for yr, yp, tag in (("EF_ref", "ef_mean", "EF_R2+1D"), ("SV_ref", "sv", "SV_calibrated_disks")):
    for col in ("hr_bin", "ef_bin", "rhythm", "sharpness_tertile", "contrast_tertile", "brightness_tertile"):
        for gname, gg in v2.groupby(col):
            if len(gg) >= 5:
                sg.append(dict(target=tag, factor=col, group=gname, n=len(gg), MAE=np.abs(gg[yp] - gg[yr]).mean(),
                               bias=(gg[yp] - gg[yr]).mean(), r=np.corrcoef(gg[yr], gg[yp])[0, 1]))
pd.DataFrame(sg).to_csv(os.path.join(TAB, "subgroups.csv"), index=False)

# ---------------------------------------------------------------- figures
mm = df.merge(vb, on="FileName"); mm["SV_ref"] = mm.EDV_ref - mm.ESV_ref; mm = mm[mm.n_beats_used > 0]
fig, ax = plt.subplots(2, 4, figsize=(18, 8))
for j, (q, rc, pc, u) in enumerate((("EDV", "EDV_ref", "edv", "mL"), ("ESV", "ESV_ref", "esv", "mL"), ("SV", "SV_ref", "sv", "mL"), ("EF (R2+1D)", "EF_ref", "ef_mean", "%"))):
    scatter_plot(mm[rc], mm[pc], q, u, ax[0, j]); ba_plot(mm[rc], mm[pc], q, u, ax[1, j])
plt.tight_layout(); plt.savefig(os.path.join(FIG, "agreement_scatter_ba.png"), dpi=200); plt.close()
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
ax[0].hist(cvv, bins=20); ax[0].set_xlabel("Within-video SV CV (%)"); ax[0].set_ylabel("Videos")
ax[1].scatter(ok.rr_cv * 100, ok.sv_cv, s=12); ax[1].set_xlabel("RR-interval CV (%)"); ax[1].set_ylabel("SV CV (%)")
ax[2].hist(te.es_err.dropna(), bins=range(0, 20)); ax[2].set_xlabel("|nearest detected ES - expert ES| (frames)")
plt.tight_layout(); plt.savefig(os.path.join(FIG, "variability_and_timing.png"), dpi=200); plt.close()
ex = df.iloc[0]; c = np.load(os.path.join(OUT, "curves", ex.FileName + ".npz")); cy = core.detect_cycles(c["area"].astype(float), ex.FPS)
plt.figure(figsize=(9, 3.5)); plt.plot(c["area"], c=".7", label="raw LV area"); plt.plot(cy["smoothed"], label="smoothed")
plt.scatter(cy["es"], cy["smoothed"][cy["es"]], c="r", label="detected ES"); eds = [b[0] for b in cy["beats"]]
plt.scatter(eds, cy["smoothed"][eds], c="g", label="detected ED"); plt.axvline(ex.ed_frame, c="g", ls=":"); plt.axvline(ex.es_frame, c="r", ls=":")
plt.xlabel("frame"); plt.ylabel("LV area (px)"); plt.legend(fontsize=7); plt.title(f"{ex.FileName} (dotted = expert ED/ES)"); plt.tight_layout()
plt.savefig(os.path.join(FIG, "cycle_detection_example.png"), dpi=200); plt.close()


# ---------------------------------------------------------------- dump
def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (np.floating, np.integer)): return float(o)
    return o


json.dump(clean(dict(counts=counts, segmentation=seg, phase_timing=timing, variability=vc, n_test_videos=N)),
          open(os.path.join(OUT, "results.json"), "w"), indent=2)
print(agree[["variant", "quantity", "n", "MAE", "RMSE", "r", "bias", "LoA_low", "LoA_high", "ICC21", "CCC"]].round(2).to_string())
print(json.dumps(clean(dict(counts=counts, seg=seg, timing=timing, vc=vc)), indent=1))
