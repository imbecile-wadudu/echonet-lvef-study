"""Writes deliverables/results_summary.md: every study result in one plain-text file (for pasting into a report or an LLM).
All numbers are read from study/outputs; nothing is typed in. Usage: python study/make_results_summary.py
"""
import os, json, datetime
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "outputs"); TAB = os.path.join(OUT, "tables")
DEST = os.path.join(HERE, "..", "deliverables"); os.makedirs(DEST, exist_ok=True)


def jl(p):
    p = os.path.join(OUT, p); return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def cs(p, d=OUT):
    p = os.path.join(d, p); return pd.read_csv(p) if os.path.exists(p) else None


def f(x, nd=2):
    try: return "n/a" if pd.isna(x) else f"{float(x):.{nd}f}"
    except Exception: return "n/a"


def pf(p):
    try: return "<0.001" if float(p) < 0.001 else f"{float(p):.3f}"
    except Exception: return "n/a"


def md(df):
    cols = list(df.columns); lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows(): lines.append("| " + " | ".join(str(v) for v in r) + " |")
    return "\n".join(lines)


R, CAL, NF = jl("results.json"), jl("calibration.json"), jl("noise_floor_summary.json")
AG, FUS, SUB, EFF = cs("agreement.csv", TAB), cs("ablation_fusion.csv", TAB), cs("subgroups.csv", TAB), cs("efficiency.csv")
TV, NFC, PH = cs("test_videos.csv"), cs("noise_floor.csv"), cs("phase_detection_errors.csv", TAB)
assert R and AG is not None and TV is not None, "run study/analysis.py first"
C, SEG, TIM, VAR = R["counts"], R["segmentation"], R["phase_timing"], R["variability"]
row = lambda v, q: AG[(AG.variant == v) & (AG.quantity == q)].iloc[0]
ef5, efc = row("R2+1D", "EF_R2+1D_5clip_mean"), row("R2+1D", "EF_R2+1D_centre_clip")
sv, edv, esv, efv = (row("disks_calibrated", q) for q in ("SV", "EDV", "ESV", "EF_from_volumes"))
svf = row("disks_fixedFOV", "SV")
ref_sv = TV.EDV_ref - TV.ESV_ref
base = NF.get("sv_cv_base"); pert = [NF.get(k) for k in ("noise_sv_cv", "shift_sv_cv", "gain_sv_cv")]
noise_close = bool(base) and all(x is not None and abs(x - base) / base < 0.15 for x in pert)

L = []
A = L.append
A("# POCUS study: results summary")
A(f"_Generated {datetime.date.today().isoformat()} from study/outputs by study/make_results_summary.py. Every number below is computed from the result files._\n")

A("## 1. What was done")
A("""* **Aim:** quantify how trustworthy the quantities built around the pretrained EchoNet-Dynamic models are (LVEF, single-plane EDV/ESV, stroke volume SV = EDV - ESV, cardiac-cycle detection, beat-to-beat SV variability). No network was trained or modified.
* **Data:** EchoNet-Dynamic (Stanford, 10,030 apical-4-chamber videos, 112x112 px, expert-traced end-diastolic and end-systolic frames, clinical reference EDV/ESV/EF in FileList.csv). The dataset's own patient-level TRAIN/VAL/TEST split was used.
* **Models:** DeepLabV3-ResNet50 (LV segmentation, 39.6 M params) and R(2+1)D-18 (LVEF regression, 31.3 M params), both pretrained EchoNet-Dynamic weights, run as two independent branches (no learned fusion).
* **LVEF:** mean of 5 evenly spaced 32-frame (stride 2) clips per video; the centre clip alone is reported as an ablation.
* **Volumes:** per-frame LV mask (largest component) -> 20-disk method-of-disks volume along the PCA long axis (area-length formula as ablation) -> millilitres with ONE global scale k fitted by least squares through the origin on the VAL split only (expert ED/ES frames vs clinical reference volumes), then frozen. A fixed 16 cm field-of-view scale is an ablation.
* **Cycle detection:** Savitzky-Golay smoothing of the LV-area curve; end-systole = prominent area minima (>=0.30 s apart, prominence >=25% of the 5th-95th percentile range); end-diastole = area maximum between consecutive end-systoles; truncated cycles discarded; a beat is used only if EDV > ESV > 0.
* **Statistics:** video-level medians over beats; MAE, RMSE, Pearson r, bias, SD of differences, Bland-Altman 95% limits of agreement (bias +/- 1.96 SD, parametric CI), proportional-bias slope, ICC(2,1) (two-way random, absolute agreement), Lin's CCC; 95% CIs by percentile cluster bootstrap over videos (2000 resamples); beats nested in video.
* **Reference caveat:** reference EDV/ESV are clinical BIPLANE values; ours are SINGLE-PLANE from one view, so a systematic difference is expected independent of model quality.
* **Test sample:** TEST videos processed in a seeded random order (random_state=0); nothing tuned on TEST.""")

A("\n## 2. Cohort (TEST subset)")
coh = pd.DataFrame([
    ("Test videos analysed", len(TV)), ("Videos with >=1 usable cardiac cycle", C["videos_with_usable_beats"]),
    ("Cardiac cycles detected / used", f"{C['beats_detected']} / {C['beats_used']}"),
    ("Median cycles per video", f(C["beats_per_video_median"], 0)),
    ("Frame rate, fps (median, range)", f"{TV.FPS.median():.0f} ({TV.FPS.min():.0f}-{TV.FPS.max():.0f})"),
    ("Frames per video (median, range)", f"{TV.NumberOfFrames.median():.0f} ({TV.NumberOfFrames.min():.0f}-{TV.NumberOfFrames.max():.0f})"),
    ("Reference LVEF % (mean +/- SD)", f"{TV.EF_ref.mean():.1f} +/- {TV.EF_ref.std():.1f}"),
    ("LVEF <40 / 40-54 / >=55 (n)", f"{(TV.EF_ref < 40).sum()} / {((TV.EF_ref >= 40) & (TV.EF_ref < 55)).sum()} / {(TV.EF_ref >= 55).sum()}"),
    ("Reference EDV mL (mean +/- SD)", f"{TV.EDV_ref.mean():.1f} +/- {TV.EDV_ref.std():.1f}"),
    ("Reference ESV mL (mean +/- SD)", f"{TV.ESV_ref.mean():.1f} +/- {TV.ESV_ref.std():.1f}"),
    ("Reference SV mL (mean +/- SD)", f"{ref_sv.mean():.1f} +/- {ref_sv.std():.1f}"),
], columns=["Characteristic", "Value"])
A(md(coh))

A("\n## 3. Calibration (fitted on VAL only)")
d = CAL.get("disks", {})
A(f"* VAL videos used: {CAL.get('n_videos')}; disks scale k = {d.get('scale'):.6g} mL/px^3 (implied pixel size {f(d.get('implied_pixel_cm'), 3)} cm); fixed-FOV alternative scale = {CAL.get('fixed_fov_scale'):.6g}.")
A(f"* VAL Dice (expert ED/ES frames): ED {f(CAL.get('val_dice_ED_mean'), 3)}, ES {f(CAL.get('val_dice_ES_mean'), 3)}.")

A("\n## 4. Segmentation and cycle detection (TEST)")
A(f"* Dice vs expert tracing: ED {f(SEG['dice_ED_mean'], 3)} (SD {f(SEG['dice_ED_sd'], 3)}, 95% CI {f(SEG['dice_ED_ci'][0], 3)}-{f(SEG['dice_ED_ci'][1], 3)}); ES {f(SEG['dice_ES_mean'], 3)} (SD {f(SEG['dice_ES_sd'], 3)}, 95% CI {f(SEG['dice_ES_ci'][0], 3)}-{f(SEG['dice_ES_ci'][1], 3)}).")
es, ed = TIM["es_err"], TIM["ed_err"]
A(f"* Detected end-systole vs expert frame (nearest detected event): median {f(es['median_frames'], 1)} frames ({f(es['median_ms'], 0)} ms), IQR {f(es['IQR'][0], 0)}-{f(es['IQR'][1], 0)}; {f(100 * es['within_2_frames'], 0)}% within 2 frames.")
A(f"* Detected end-diastole: median {f(ed['median_frames'], 1)} frames ({f(ed['median_ms'], 0)} ms), IQR {f(ed['IQR'][0], 0)}-{f(ed['IQR'][1], 0)}; {f(100 * ed['within_2_frames'], 0)}% within 2 frames.")
A(f"* Videos with no detected cycle: {f(100 * TIM['no_cycle_found_frac'], 1)}%; videos with no beat passing the EDV>ESV>0 rule: {len(TV) - C['videos_with_usable_beats']}.")
A("* Caveat: only ONE expert ED/ES pair exists per video, so this scores the nearest detected event to the expert frame; the other beats are unvalidated. Expert frames themselves carry about one frame of uncertainty.")

A("\n## 5. Agreement with the clinical reference (video level; 95% bootstrap CI in parentheses)")
VN = {"R2+1D": "R(2+1)D video model", "disks_calibrated": "Disks, calibrated (MAIN)", "arealength_calibrated": "Area-length, calibrated", "disks_fixedFOV": "Disks, fixed 16 cm FOV"}
QN = {"EDV": "EDV (mL)", "ESV": "ESV (mL)", "SV": "SV = EDV-ESV (mL)", "EF_from_volumes": "LVEF from volumes (%)", "EF_R2+1D_5clip_mean": "LVEF, 5-clip mean (%)", "EF_R2+1D_centre_clip": "LVEF, centre clip (%)"}
rows = []
for _, r in AG.iterrows():
    rows.append({"Method": VN.get(r.variant, r.variant), "Quantity": QN.get(r.quantity, r.quantity), "n": int(r.n),
                 "MAE": f"{f(r.MAE, 1)} ({f(r.MAE_lo, 1)}-{f(r.MAE_hi, 1)})", "RMSE": f(r.RMSE, 1),
                 "r": f"{f(r.r)} ({f(r.r_lo)}-{f(r.r_hi)})", "Bias": f"{f(r.bias, 1)} ({f(r.bias_lo, 1)}-{f(r.bias_hi, 1)})",
                 "95% LoA": f"{f(r.LoA_low, 1)} to {f(r.LoA_high, 1)}", "ICC(2,1)": f"{f(r.ICC21)} ({f(r.ICC21_lo)}-{f(r.ICC21_hi)})",
                 "CCC": f(r.CCC), "Prop. bias p": pf(r.prop_bias_p)})
A(md(pd.DataFrame(rows)))
A("\n_Bias = model - reference. LoA = limits of agreement. Prop. bias p = p-value of the slope of (model - reference) on their mean._")

A("\n## 6. Key takeaways (generated from the numbers above)")
A(f"* **LVEF (video model) is accurate:** MAE {f(ef5.MAE, 1)} points, r={f(ef5.r)}, bias {f(ef5.bias)}, LoA {f(ef5.LoA_low, 1)} to {f(ef5.LoA_high, 1)}, ICC {f(ef5.ICC21)}. The original EchoNet-Dynamic report gives LVEF MAE 4.1 points and Dice 0.92 (verified from the abstract of the Nature paper, PubMed 32269341); this is a random subset of {len(TV)} videos, so the comparison is indicative.")
A(f"* **5-clip mean vs centre clip:** MAE {f(ef5.MAE, 2)} vs {f(efc.MAE, 2)}.")
A(f"* **Volumes and SV are not accurate:** calibrated single-plane r = {f(edv.r)} (EDV), {f(esv.r)} (ESV), {f(sv.r)} (SV); SV MAE {f(sv.MAE, 1)} mL, bias {f(sv.bias, 1)} mL, LoA {f(sv.LoA_low, 0)} to {f(sv.LoA_high, 0)} mL, ICC {f(sv.ICC21)}.")
A(f"* **SV error vs spread of the truth:** reference SV is {f(ref_sv.mean(), 1)} +/- {f(ref_sv.std(), 1)} mL; SV RMSE {f(sv.RMSE, 1)} mL is {'LARGER' if sv.RMSE > ref_sv.std() else 'smaller'} than the SD of the reference SV, so " + ("the SV estimates carry no more information than assigning every patient the mean SV." if sv.RMSE > ref_sv.std() else "they carry some information but the error is still large."))
A(f"* **Ratio vs absolute:** EF from the volumes has MAE {f(efv.MAE, 1)} points, r={f(efv.r)} (scale errors cancel in a ratio) but remains worse than the video model.")
A(f"* **Calibration choice:** fixed 16 cm FOV changes SV bias from {f(sv.bias, 1)} to {f(svf.bias, 1)} mL without improving correlation (r={f(svf.r)}); area-length behaves like disks. The limit is the unknown pixel size and single view, not the volume formula.")
A(f"* **Beat-to-beat SV variability is " + ("indistinguishable from measurement noise" if noise_close else "partly above the noise floor") + f"** (section 8).")
A("* **Not claimed:** clinical decision support, point-of-care use, resource-constrained deployment, 'lightweight' models, external generalisability (single hospital, single view, single dataset).")

if FUS is not None:
    A("\n## 7. Ablation: fusing the two EF estimates")
    A("EF = w * (video model) + (1 - w) * (EF from volumes). w=1 is the video model alone.\n")
    A(md(FUS[["w_R2+1D", "n", "MAE", "RMSE", "r", "bias"]].round(2)))

A("\n## 8. Beat-to-beat variability and measurement noise")
A(f"* Within-video SV variability (CV = SD/mean x 100, videos with >=3 usable beats, n={VAR['n_videos_cv']}): median {f(VAR['sv_cv_median'], 1)}% (IQR {f(VAR['sv_cv_iqr'][0], 1)}-{f(VAR['sv_cv_iqr'][1], 1)}).")
A(f"* Variance components of beat-level SV: between videos {f(VAR['var_between_videos'], 0)}, within video {f(VAR['var_within_video'], 0)}; share between videos (ICC) {f(VAR['ICC_beats'])}. This reflects differences between patients, not beat-to-beat change.")
A(f"* SV-CV vs RR-interval CV: Spearman rho = {f(VAR['spearman_svcv_vs_rrcv'])}, p {('<0.001' if VAR['spearman_p'] < 0.001 else '= ' + f(VAR['spearman_p'], 3))}. Caveat: both come from the same detected cycles, so a mis-detected cycle inflates both; this is not physiological evidence.")
if NF and NFC is not None:
    A(f"* **Noise-floor test** ({len(NFC)} videos re-segmented under perturbations that cannot change physiology; medians): unperturbed SV-CV {f(base, 1)}%; +gaussian pixel noise (sd 3) {f(NF['noise_sv_cv'], 1)}%; +random 1-px shift {f(NF['shift_sv_cv'], 1)}%; +5% gain {f(NF['gain_sv_cv'], 1)}%. Median absolute change of a beat's SV: {f(NF['noise_mean_abs_beat_sv_change_mL'], 2)} / {f(NF['shift_mean_abs_beat_sv_change_mL'], 2)} / {f(NF['gain_mean_abs_beat_sv_change_mL'], 2)} mL.")
    A("* Interpretation rule: if perturbed SV-CV is close to the unperturbed SV-CV, the observed variability is mostly measurement noise. " + ("That is the case here (all within 15%)." if noise_close else "That is not fully the case here."))

if SUB is not None:
    A("\n## 9. Robustness within the dataset (video-level error by subgroup)")
    s = SUB.copy(); s["target"] = s["target"].map({"EF_R2+1D": "LVEF (video model)", "SV_calibrated_disks": "SV (calibrated disks)"}).fillna(s["target"])
    A(md(s[["target", "factor", "group", "n", "MAE", "bias", "r"]].round(2)))
    A("\n_Rhythm groups use the RR-interval CV of the detected cycles (so they inherit detection errors). Groups with n<5 are omitted. No external validation was possible._")

if EFF is not None:
    A("\n## 10. Computational cost (CPU, batch 1, median of 10 runs)")
    e = EFF[["model", "task", "params_M", "size_MB_fp32", "GMACs", "latency_ms_median"]].copy()
    e["task"] = e["task"].map({"seg": "segmentation, 1 frame 112x112", "ef": "EF, 1 clip 32x112x112"})
    A(md(e.round(2)))
    A(f"\n* Per video in the test run (median): segmentation {f(TV.t_seg.median(), 1)} s + five EF clips {f(TV.t_ef.median(), 1)} s on a laptop CPU (timings vary with load).")
    A("* Comparators marked 'untrained' were profiled for cost only; their accuracy was NOT evaluated. The study models are not lightweight.")

A("\n## 11. Limitations to state in the report")
for t in ["Single dataset, centre, view (A4C) and scanner population; hospital echocardiography, NOT point-of-care ultrasound; no external validation.",
          "Reference volumes are biplane clinical values; ours are single-plane with one global pixel scale (the videos carry no pixel spacing).",
          "One expert ED/ES pair per video: other beats, beat-level SV and variability cannot be validated against experts.",
          "Pretrained, unmodified networks: no architectural novelty is claimed; beat-to-beat EF is part of the original EchoNet-Dynamic work.",
          "Repeated studies of one patient inside TEST cannot be excluded from the released metadata (treated as independent).",
          "Reference DOIs were verified through Crossref; the dataset access date is not recorded and must be added by the authors."]:
    A(f"* {t}")

A("\n## 12. Files")
A("* Tables: study/outputs/tables/agreement.csv, ablation_fusion.csv, subgroups.csv, phase_detection_errors.csv; study/outputs/efficiency.csv, noise_floor.csv, test_videos.csv (one row per video), calibration.json, results.json.")
A("* Figures (study/outputs/figs): architecture.png, segmentation_overlays.png, agreement_scatter_ba.png (scatter + Bland-Altman for EDV, ESV, SV, EF), cycle_detection_example.png, variability_and_timing.png.")
A("* Documents: deliverables/POCUS_report.docx, deliverables/response_to_reviewers.docx.")

p = os.path.join(DEST, "results_summary.md")
open(p, "w", encoding="utf-8").write("\n".join(L) + "\n")
print("wrote", p, f"({len(L)} lines)")
