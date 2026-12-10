"""Builds deliverables/response_to_reviewers.docx: point-by-point replies, with section/table/figure numbers of POCUS_report.docx
and numbers read from study/outputs. Usage: python study/build_response_letter.py   (run build_report.py first)
"""
import os, json
import pandas as pd
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "outputs"); TAB = os.path.join(OUT, "tables")
DEST = os.path.join(HERE, "..", "deliverables"); os.makedirs(DEST, exist_ok=True)
jl = lambda p: json.load(open(os.path.join(OUT, p), encoding="utf-8")) if os.path.exists(os.path.join(OUT, p)) else {}
R, NF = jl("results.json"), jl("noise_floor_summary.json")
AG, EFF = pd.read_csv(os.path.join(TAB, "agreement.csv")), pd.read_csv(os.path.join(OUT, "efficiency.csv"))
TV = pd.read_csv(os.path.join(OUT, "test_videos.csv")); N = len(TV)
row = lambda v, q: AG[(AG.variant == v) & (AG.quantity == q)].iloc[0]
ef5, sv = row("R2+1D", "EF_R2+1D_5clip_mean"), row("disks_calibrated", "SV")
f = lambda x, d=1: f"{float(x):.{d}f}"
ref_sd = (TV.EDV_ref - TV.ESV_ref).std(); SEG = R["segmentation"]
pert = [NF.get(k) for k in ("noise_sv_cv", "shift_sv_cv", "gain_sv_cv")]; base = NF.get("sv_cv_base")
gm = lambda p: EFF[EFF.model.str.startswith(p)].GMACs.iloc[0]

RESP = [
 ("Major 1", "Novelty and original contribution",
  "Agreed. Beat-to-beat LVEF is part of EchoNet-Dynamic and is no longer claimed as new. The contribution is reframed as an evaluation of the quantities built around the pretrained models: a stated mask-to-volume method, cycle detection scored against expert frames, a statistically careful agreement analysis of EDV, ESV and SV, and a noise-floor test of beat-to-beat variability (Sections 1, 2.5–2.7, 2.9 and the Core contribution statement). "
  f"Our LVEF results are compared with the published ones in Section 4: MAE {f(ef5.MAE)} points here against 4.1 reported [1], noting that ours is a {N}-video random subset."),
 ("Major 2", "Missing experimental results",
  f"All [XX] placeholders are replaced by computed values (abstract, Sections 3.1–3.7, Tables 1–12, Figures 1–5). Headline results: LVEF MAE {f(ef5.MAE)} points (r = {f(ef5.r, 2)}); Dice {f(SEG['dice_ED_mean'], 3)} (ED) and {f(SEG['dice_ES_mean'], 3)} (ES); SV MAE {f(sv.MAE)} mL. Every number is generated from the project’s output files."),
 ("Major 3", "Ambiguity in EDV and ESV estimation",
  "Section 2.6 now specifies the method (single-plane method of disks with 20 slices along the principal axis, with an area–length alternative), the single global pixel-to-mL scale fitted on the validation split only, and a fixed-field-of-view ablation. Validation against the clinical EDV/ESV is Table 6 and Figure 4. We state that the reference is biplane and our estimate single-plane, and we give the limits of the approach (no pixel spacing, one view, foreshortening not checked)."),
 ("Major 4", "Insufficient architectural details",
  "Sections 2.4, 2.5 and 2.7, Table 2 and Figure 1 give the input shapes (3×112×112 and 3×32×112×112), temporal window (32 frames, stride 2), layer configuration (ASPP rates 12/24/36, output stride 8; four R(2+1)D stages of 64–512 channels), output heads (one mask channel; one scalar LVEF), parameter counts, and the original losses and training settings (checked in the original code). There is no feature fusion and no training in this study, which also resolves the integration question: the two networks are independent branches."),
 ("Major 5", "Dataset partitioning and data leakage",
  "Section 2.2: the dataset’s official split (7,465 / 1,288 / 1,277 videos, counts checked) was used; the networks were trained by the original authors on the training split only; the pixel-to-mL scale was fitted on validation videos only and frozen; test videos were processed once in a fixed random order and nothing was tuned on them. We state honestly that patient identifiers are not released, so patient-level separation and repeat studies cannot be verified by us (also Section 6)."),
 ("Major 6", "Justification for the term “lightweight”",
  f"We agree it is not justified and have withdrawn it. Table 9 reports parameters, size, GMACs and CPU latency: the study networks have 39.6 M and 31.3 M parameters, about {f(gm('DeepLab'))} and {f(gm('R(2+1)D'), 0)} GMACs per forward pass. In the test run the median time per video was {f(TV.t_seg.median())} s (segmentation) plus {f(TV.t_ef.median())} s (five LVEF clips) on a laptop CPU. MobileNetV3 and other smaller networks were profiled for cost only and not evaluated for accuracy. Peak memory is not reported because our measurement was unreliable."),
 ("Major 7", "Stroke-volume validation and clinical accuracy",
  f"Table 6 and Figure 4 report MAE, RMSE, bias, 95% limits of agreement, ICC(2,1) and concordance correlation with bootstrap confidence intervals for EDV, ESV, SV and LVEF, against reference SV = EDV − ESV; correlation is not used alone. Result: SV bias {f(sv.bias)} mL, limits of agreement {f(sv.LoA_low, 0)} to {f(sv.LoA_high, 0)} mL, ICC {f(sv.ICC21, 2)}, and RMSE {f(sv.RMSE)} mL against a reference-SV SD of {f(ref_sd)} mL. "
  + ("The SV error is larger than the SD of the reference SV, so we state in the abstract, Section 3.4 and the conclusion that the derived SV is not accurate enough for clinical use. " if sv.RMSE > ref_sd else "")
  + "SV is described throughout as calculated from two estimates, not independently predicted."),
 ("Major 8", "Beat-to-beat cardiac-cycle detection",
  f"Section 2.5 describes the algorithm (Savitzky–Golay smoothing of the LV-area curve; end-systole as prominent minima at least 0.30 s apart; end-diastole as the maximum between them), the one-frame temporal resolution, the handling of incomplete cycles (never formed) and implausible beats (rejected, and counted), and the assumption-free treatment of irregular rhythm. Section 3.3, Table 5 and Figure 3 evaluate detection against expert frames: median error {f(R['phase_timing']['es_err']['median_ms'], 0)} ms for end-systole. Heart-rate and rhythm effects on LVEF are in Table 12. Only one expert pair exists per video, so beat-level sensitivity and precision cannot be computed; we say so."),
 ("Major 9", "Clinical suitability of the dataset for POCUS",
  "Agreed. The data are hospital echocardiograms. The title no longer implies point-of-care performance, Section 5 states that no point-of-care claim is supported, and a note in the Introduction explains that POCUS is the software’s name."),
 ("Major 10", "Statistical analysis and agreement assessment",
  "Section 2.9 specifies ICC(2,1) (two-way random effects, single measure, absolute agreement), Lin’s concordance correlation, Bland–Altman limits with parametric confidence intervals, percentile bootstrap intervals that resample whole videos (2,000 resamples), sample sizes, the treatment of repeated beats (nested within video, with variance components) and the software used."),
 ("Major 11", "Absence of comparative and ablation studies",
  "Ablations (Section 3.7, Tables 10–11): middle clip versus five clips, disks versus area–length, fitted scale versus fixed field of view, and blending the two LVEF estimates. Comparison with EchoNet-Dynamic is Section 4; because we use its released weights, a separate reproduction was not needed. We did not train new baselines or implement a frame-wise or 2-D CNN + recurrent baseline, and the report says so (Section 2.8); smaller networks were profiled for cost only."),
 ("Major 12", "Generalizability and robustness",
  "External validation is not possible with the data available and is listed as a limitation and as future work. Within the dataset, robustness is assessed by heart rate, LVEF range, beat-interval regularity and image-quality tertiles (Table 12), and by input-perturbation tests (Table 7)."),
 ("Major 13", "Interpretation of beat-to-beat variability",
  f"Section 2.9 defines SV variability (SD ÷ mean × 100 over at least three beats) and a variance-component analysis. To tell physiology from noise we re-segmented the same videos after changes that cannot alter physiology: variability stayed at {f(min(x for x in pert if x))}–{f(max(x for x in pert if x))}% against {f(base)}% unchanged (Section 3.5, Tables 7–8). We conclude it is mostly measurement noise and do not interpret it physiologically."),
 ("Major 14", "Reference quality and completeness",
  "The reference list now has 19 complete citations. All 15 DOIs were resolved through Crossref and the two preprints checked against arXiv; the corrections made (for example, separating DeepLabV3 from the earlier DeepLab paper) are logged in Appendix A of the report."),
 ("Major 15", "Figures, tables, and reproducibility",
  "The report now contains the architecture diagram (Figure 1), segmentation examples (Figure 2), a cycle-detection example (Figure 3), agreement and Bland–Altman plots (Figure 4), the variability figure (Figure 5), twelve tables including cohort characteristics, training configuration and cost, and a software and data availability section. All code is included, and run_study.bat regenerates every number, table and figure."),
 ("Minor 1", "Abstract", "Rewritten with the actual results."),
 ("Minor 2", "Terminology", "Section 1 keeps LVEF prediction, volume estimation and SV calculation apart; SV is described as derived, never predicted."),
 ("Minor 3", "Consistent terms", "LVEF and SV are used throughout."),
 ("Minor 4", "Counts", f"Tables 1 and 3 and Section 3.1 give the videos ({N} analysed), detected and usable cardiac cycles, and the samples behind each analysis; the number of patients cannot be given because identifiers are not released."),
 ("Minor 5", "Discussion", "The discussion (Section 4) compares the actual findings with the published results."),
 ("Minor 6", "Moderating claims", "Claims about clinical decision support and resource-constrained use are removed pending computational efficiency and clinical validation (Sections 5, 6 and 8)."),
]
L = Document(); st = L.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
for s in L.sections: s.left_margin = s.right_margin = Cm(2.2)
h = L.add_heading("Response to Reviewers", 0)
L.add_paragraph("We thank the reviewer. The report correctly noted that the original manuscript read as a proposed framework. We have completed the experiments, rewritten the manuscript as a finished and bounded evaluation, withdrawn claims the data cannot support, and generated every number from the project’s code and output files. Section, table and figure numbers refer to the revised report (POCUS_report.docx).")
for tag, topic, resp in RESP:
    hh = L.add_heading(f"{tag}: {topic}", 2); hh.runs[0].font.color.rgb = RGBColor(0x0B, 0x7F, 0xA6)
    L.add_paragraph(resp)
L.save(os.path.join(DEST, "response_to_reviewers.docx")); print("saved response_to_reviewers.docx")
