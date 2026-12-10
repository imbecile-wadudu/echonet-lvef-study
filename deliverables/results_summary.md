# POCUS study: results summary
_Generated 2026-11-04 from study/outputs by study/make_results_summary.py. Every number below is computed from the result files._

## 1. What was done
* **Aim:** quantify how trustworthy the quantities built around the pretrained EchoNet-Dynamic models are (LVEF, single-plane EDV/ESV, stroke volume SV = EDV - ESV, cardiac-cycle detection, beat-to-beat SV variability). No network was trained or modified.
* **Data:** EchoNet-Dynamic (Stanford, 10,030 apical-4-chamber videos, 112x112 px, expert-traced end-diastolic and end-systolic frames, clinical reference EDV/ESV/EF in FileList.csv). The dataset's own patient-level TRAIN/VAL/TEST split was used.
* **Models:** DeepLabV3-ResNet50 (LV segmentation, 39.6 M params) and R(2+1)D-18 (LVEF regression, 31.3 M params), both pretrained EchoNet-Dynamic weights, run as two independent branches (no learned fusion).
* **LVEF:** mean of 5 evenly spaced 32-frame (stride 2) clips per video; the centre clip alone is reported as an ablation.
* **Volumes:** per-frame LV mask (largest component) -> 20-disk method-of-disks volume along the PCA long axis (area-length formula as ablation) -> millilitres with ONE global scale k fitted by least squares through the origin on the VAL split only (expert ED/ES frames vs clinical reference volumes), then frozen. A fixed 16 cm field-of-view scale is an ablation.
* **Cycle detection:** Savitzky-Golay smoothing of the LV-area curve; end-systole = prominent area minima (>=0.30 s apart, prominence >=25% of the 5th-95th percentile range); end-diastole = area maximum between consecutive end-systoles; truncated cycles discarded; a beat is used only if EDV > ESV > 0.
* **Statistics:** video-level medians over beats; MAE, RMSE, Pearson r, bias, SD of differences, Bland-Altman 95% limits of agreement (bias +/- 1.96 SD, parametric CI), proportional-bias slope, ICC(2,1) (two-way random, absolute agreement), Lin's CCC; 95% CIs by percentile cluster bootstrap over videos (2000 resamples); beats nested in video.
* **Reference caveat:** reference EDV/ESV are clinical BIPLANE values; ours are SINGLE-PLANE from one view, so a systematic difference is expected independent of model quality.
* **Test sample:** TEST videos processed in a seeded random order (random_state=0); nothing tuned on TEST.

## 2. Cohort (TEST subset)
| Characteristic | Value |
|---|---|
| Test videos analysed | 300 |
| Videos with >=1 usable cardiac cycle | 297 |
| Cardiac cycles detected / used | 908 / 908 |
| Median cycles per video | 3 |
| Frame rate, fps (median, range) | 50 (27-106) |
| Frames per video (median, range) | 169 (46-575) |
| Reference LVEF % (mean +/- SD) | 55.3 +/- 12.1 |
| LVEF <40 / 40-54 / >=55 (n) | 37 / 64 / 199 |
| Reference EDV mL (mean +/- SD) | 88.5 +/- 40.9 |
| Reference ESV mL (mean +/- SD) | 42.3 +/- 32.0 |
| Reference SV mL (mean +/- SD) | 46.2 +/- 17.2 |

## 3. Calibration (fitted on VAL only)
* VAL videos used: 400; disks scale k = 0.00214907 mL/px^3 (implied pixel size 0.129 cm); fixed-FOV alternative scale = 0.00291545.
* VAL Dice (expert ED/ES frames): ED 0.924, ES 0.898.

## 4. Segmentation and cycle detection (TEST)
* Dice vs expert tracing: ED 0.924 (SD 0.035, 95% CI 0.920-0.928); ES 0.897 (SD 0.060, 95% CI 0.890-0.903).
* Detected end-systole vs expert frame (nearest detected event): median 3.0 frames (60 ms), IQR 1-5; 48% within 2 frames.
* Detected end-diastole: median 2.0 frames (40 ms), IQR 1-4; 54% within 2 frames.
* Videos with no detected cycle: 0.0%; videos with no beat passing the EDV>ESV>0 rule: 3.
* Caveat: only ONE expert ED/ES pair exists per video, so this scores the nearest detected event to the expert frame; the other beats are unvalidated. Expert frames themselves carry about one frame of uncertainty.

## 5. Agreement with the clinical reference (video level; 95% bootstrap CI in parentheses)
| Method | Quantity | n | MAE | RMSE | r | Bias | 95% LoA | ICC(2,1) | CCC | Prop. bias p |
|---|---|---|---|---|---|---|---|---|---|---|
| Disks, calibrated (MAIN) | EDV (mL) | 297 | 41.8 (37.7-46.2) | 56.5 | 0.23 (0.13-0.34) | -15.4 (-21.7--9.4) | -122.2 to 91.3 | 0.22 (0.12-0.32) | 0.22 | 0.019 |
| Disks, calibrated (MAIN) | ESV (mL) | 297 | 20.8 (18.1-23.8) | 32.2 | 0.43 (0.32-0.57) | -11.6 (-15.1--8.3) | -70.5 to 47.3 | 0.37 (0.28-0.47) | 0.37 | <0.001 |
| Disks, calibrated (MAIN) | SV = EDV-ESV (mL) | 297 | 22.8 (20.5-25.3) | 30.8 | 0.22 (0.11-0.34) | -4.1 (-7.4--0.7) | -64.1 to 55.8 | 0.19 (0.09-0.30) | 0.19 | <0.001 |
| Disks, calibrated (MAIN) | LVEF from volumes (%) | 297 | 7.4 (6.7-8.1) | 9.6 | 0.70 (0.61-0.76) | 2.3 (1.2-3.4) | -16.0 to 20.7 | 0.68 (0.60-0.75) | 0.68 | 0.412 |
| Area-length, calibrated | EDV (mL) | 297 | 42.0 (37.8-46.4) | 56.9 | 0.23 (0.13-0.34) | -15.1 (-21.3--8.6) | -122.8 to 92.6 | 0.22 (0.12-0.32) | 0.22 | 0.011 |
| Area-length, calibrated | ESV (mL) | 297 | 21.0 (18.3-24.0) | 32.3 | 0.43 (0.31-0.57) | -11.8 (-15.4--8.2) | -70.8 to 47.3 | 0.37 (0.28-0.46) | 0.37 | <0.001 |
| Area-length, calibrated | SV = EDV-ESV (mL) | 297 | 22.8 (20.4-25.3) | 30.9 | 0.22 (0.11-0.33) | -3.7 (-7.2--0.2) | -63.8 to 56.4 | 0.19 (0.09-0.29) | 0.19 | <0.001 |
| Area-length, calibrated | LVEF from volumes (%) | 297 | 7.4 (6.8-8.1) | 9.6 | 0.71 (0.63-0.77) | 2.7 (1.7-3.8) | -15.3 to 20.8 | 0.69 (0.61-0.75) | 0.69 | 0.555 |
| Disks, fixed 16 cm FOV | EDV (mL) | 297 | 45.5 (39.9-51.1) | 67.7 | 0.23 (0.13-0.34) | 10.7 (3.3-18.5) | -120.6 to 142.0 | 0.21 (0.12-0.32) | 0.21 | <0.001 |
| Disks, fixed 16 cm FOV | ESV (mL) | 297 | 20.8 (18.1-23.9) | 33.0 | 0.43 (0.32-0.57) | -0.7 (-4.3-3.1) | -65.5 to 64.2 | 0.43 (0.31-0.56) | 0.43 | 0.193 |
| Disks, fixed 16 cm FOV | SV = EDV-ESV (mL) | 297 | 26.4 (23.0-30.2) | 41.1 | 0.22 (0.11-0.33) | 10.9 (6.7-15.9) | -67.0 to 88.8 | 0.15 (0.08-0.24) | 0.15 | <0.001 |
| Disks, fixed 16 cm FOV | LVEF from volumes (%) | 297 | 7.4 (6.7-8.1) | 9.6 | 0.70 (0.62-0.76) | 2.3 (1.3-3.4) | -16.0 to 20.7 | 0.68 (0.60-0.75) | 0.68 | 0.412 |
| R(2+1)D video model | LVEF, 5-clip mean (%) | 300 | 3.8 (3.5-4.2) | 4.9 | 0.91 (0.89-0.93) | 0.3 (-0.3-0.8) | -9.3 to 9.9 | 0.91 (0.89-0.93) | 0.91 | <0.001 |
| R(2+1)D video model | LVEF, centre clip (%) | 300 | 4.1 (3.7-4.5) | 5.3 | 0.90 (0.87-0.92) | 0.2 (-0.4-0.8) | -10.2 to 10.5 | 0.90 (0.87-0.92) | 0.90 | 0.002 |

_Bias = model - reference. LoA = limits of agreement. Prop. bias p = p-value of the slope of (model - reference) on their mean._

## 6. Key takeaways (generated from the numbers above)
* **LVEF (video model) is accurate:** MAE 3.8 points, r=0.91, bias 0.31, LoA -9.3 to 9.9, ICC 0.91. The original EchoNet-Dynamic report gives LVEF MAE 4.1 points and Dice 0.92 (verified from the abstract of the Nature paper, PubMed 32269341); this is a random subset of 300 videos, so the comparison is indicative.
* **5-clip mean vs centre clip:** MAE 3.84 vs 4.07.
* **Volumes and SV are not accurate:** calibrated single-plane r = 0.23 (EDV), 0.43 (ESV), 0.22 (SV); SV MAE 22.8 mL, bias -4.1 mL, LoA -64 to 56 mL, ICC 0.19.
* **SV error vs spread of the truth:** reference SV is 46.2 +/- 17.2 mL; SV RMSE 30.8 mL is LARGER than the SD of the reference SV, so the SV estimates carry no more information than assigning every patient the mean SV.
* **Ratio vs absolute:** EF from the volumes has MAE 7.4 points, r=0.70 (scale errors cancel in a ratio) but remains worse than the video model.
* **Calibration choice:** fixed 16 cm FOV changes SV bias from -4.1 to 10.9 mL without improving correlation (r=0.22); area-length behaves like disks. The limit is the unknown pixel size and single view, not the volume formula.
* **Beat-to-beat SV variability is indistinguishable from measurement noise** (section 8).
* **Not claimed:** clinical decision support, point-of-care use, resource-constrained deployment, 'lightweight' models, external generalisability (single hospital, single view, single dataset).

## 7. Ablation: fusing the two EF estimates
EF = w * (video model) + (1 - w) * (EF from volumes). w=1 is the video model alone.

| w_R2+1D | n | MAE | RMSE | r | bias |
|---|---|---|---|---|---|
| 0.0 | 297.0 | 7.38 | 9.61 | 0.7 | 2.35 |
| 0.25 | 297.0 | 6.07 | 7.8 | 0.79 | 1.83 |
| 0.5 | 297.0 | 4.9 | 6.25 | 0.86 | 1.31 |
| 0.75 | 297.0 | 4.06 | 5.17 | 0.91 | 0.8 |
| 1.0 | 297.0 | 3.85 | 4.91 | 0.92 | 0.28 |

## 8. Beat-to-beat variability and measurement noise
* Within-video SV variability (CV = SD/mean x 100, videos with >=3 usable beats, n=253): median 9.7% (IQR 5.0-20.1).
* Variance components of beat-level SV: between videos 870, within video 221; share between videos (ICC) 0.80. This reflects differences between patients, not beat-to-beat change.
* SV-CV vs RR-interval CV: Spearman rho = 0.56, p <0.001. Caveat: both come from the same detected cycles, so a mis-detected cycle inflates both; this is not physiological evidence.
* **Noise-floor test** (52 videos re-segmented under perturbations that cannot change physiology; medians): unperturbed SV-CV 8.5%; +gaussian pixel noise (sd 3) 8.9%; +random 1-px shift 8.5%; +5% gain 9.2%. Median absolute change of a beat's SV: 0.27 / 1.48 / 0.41 mL.
* Interpretation rule: if perturbed SV-CV is close to the unperturbed SV-CV, the observed variability is mostly measurement noise. That is the case here (all within 15%).

## 9. Robustness within the dataset (video-level error by subgroup)
| target | factor | group | n | MAE | bias | r |
|---|---|---|---|---|---|---|
| LVEF (video model) | hr_bin | 60-80 | 143 | 3.57 | 0.35 | 0.9 |
| LVEF (video model) | hr_bin | 80-100 | 74 | 3.89 | 1.25 | 0.93 |
| LVEF (video model) | hr_bin | <60 | 59 | 3.99 | 0.16 | 0.9 |
| LVEF (video model) | hr_bin | >100 | 21 | 5.14 | -3.31 | 0.94 |
| LVEF (video model) | ef_bin | 40-55 | 64 | 4.81 | 1.31 | 0.52 |
| LVEF (video model) | ef_bin | <40 | 37 | 5.71 | 4.27 | 0.83 |
| LVEF (video model) | ef_bin | >=55 | 196 | 3.18 | -0.81 | 0.58 |
| LVEF (video model) | rhythm | irregular (>10%) | 94 | 4.44 | 0.0 | 0.92 |
| LVEF (video model) | rhythm | mild (5-10%) | 72 | 3.57 | 0.32 | 0.89 |
| LVEF (video model) | rhythm | nan | 5 | 4.59 | 2.81 | 0.96 |
| LVEF (video model) | rhythm | regular (<5%) | 126 | 3.53 | 0.36 | 0.91 |
| LVEF (video model) | sharpness_tertile | high | 99 | 4.07 | -0.11 | 0.9 |
| LVEF (video model) | sharpness_tertile | low | 99 | 3.59 | 0.28 | 0.92 |
| LVEF (video model) | sharpness_tertile | mid | 99 | 3.88 | 0.66 | 0.92 |
| LVEF (video model) | contrast_tertile | high | 99 | 3.43 | 0.91 | 0.94 |
| LVEF (video model) | contrast_tertile | low | 99 | 3.61 | -0.57 | 0.92 |
| LVEF (video model) | contrast_tertile | mid | 99 | 4.5 | 0.5 | 0.88 |
| LVEF (video model) | brightness_tertile | high | 99 | 3.7 | 0.61 | 0.92 |
| LVEF (video model) | brightness_tertile | low | 99 | 3.5 | -0.01 | 0.93 |
| LVEF (video model) | brightness_tertile | mid | 99 | 4.33 | 0.24 | 0.9 |
| SV (calibrated disks) | hr_bin | 60-80 | 143 | 22.51 | -5.45 | 0.06 |
| SV (calibrated disks) | hr_bin | 80-100 | 74 | 19.69 | -4.61 | 0.35 |
| SV (calibrated disks) | hr_bin | <60 | 59 | 28.84 | 0.61 | 0.18 |
| SV (calibrated disks) | hr_bin | >100 | 21 | 18.18 | -6.47 | 0.45 |
| SV (calibrated disks) | ef_bin | 40-55 | 64 | 22.04 | -7.35 | 0.2 |
| SV (calibrated disks) | ef_bin | <40 | 37 | 21.42 | -4.04 | -0.27 |
| SV (calibrated disks) | ef_bin | >=55 | 196 | 23.25 | -3.06 | 0.25 |
| SV (calibrated disks) | rhythm | irregular (>10%) | 94 | 23.53 | -4.26 | 0.27 |
| SV (calibrated disks) | rhythm | mild (5-10%) | 72 | 23.9 | -4.2 | 0.15 |
| SV (calibrated disks) | rhythm | nan | 5 | 14.45 | -5.34 | 0.87 |
| SV (calibrated disks) | rhythm | regular (<5%) | 126 | 21.86 | -3.9 | 0.18 |
| SV (calibrated disks) | sharpness_tertile | high | 99 | 19.65 | -5.89 | 0.3 |
| SV (calibrated disks) | sharpness_tertile | low | 99 | 28.53 | -2.57 | 0.06 |
| SV (calibrated disks) | sharpness_tertile | mid | 99 | 20.1 | -3.87 | 0.38 |
| SV (calibrated disks) | contrast_tertile | high | 99 | 24.12 | -1.52 | 0.17 |
| SV (calibrated disks) | contrast_tertile | low | 99 | 23.37 | -4.27 | 0.19 |
| SV (calibrated disks) | contrast_tertile | mid | 99 | 20.79 | -6.53 | 0.28 |
| SV (calibrated disks) | brightness_tertile | high | 99 | 20.72 | -2.51 | 0.26 |
| SV (calibrated disks) | brightness_tertile | low | 99 | 24.86 | -8.74 | 0.18 |
| SV (calibrated disks) | brightness_tertile | mid | 99 | 22.69 | -1.09 | 0.24 |

_Rhythm groups use the RR-interval CV of the detected cycles (so they inherit detection errors). Groups with n<5 are omitted. No external validation was possible._

## 10. Computational cost (CPU, batch 1, median of 10 runs)
| model | task | params_M | size_MB_fp32 | GMACs | latency_ms_median |
|---|---|---|---|---|---|
| DeepLabV3-ResNet50 (study, pretrained) | segmentation, 1 frame 112x112 | 39.63 | 151.19 | 7.84 | 72.07 |
| LRASPP-MobileNetV3-L (untrained comparator) | segmentation, 1 frame 112x112 | 3.22 | 12.28 | 0.1 | 13.06 |
| R(2+1)D-18 (study, pretrained) | EF, 1 clip 32x112x112 | 31.3 | 119.4 | 81.29 | 627.09 |
| R3D-18 (untrained comparator) | EF, 1 clip 32x112x112 | 33.17 | 126.52 | 81.48 | 503.27 |
| MC3-18 (untrained comparator) | EF, 1 clip 32x112x112 | 11.49 | 43.83 | 86.81 | 573.71 |

* Per video in the test run (median): segmentation 9.3 s + five EF clips 3.2 s on a laptop CPU (timings vary with load).
* Comparators marked 'untrained' were profiled for cost only; their accuracy was NOT evaluated. The study models are not lightweight.

## 11. Limitations to state in the report
* Single dataset, centre, view (A4C) and scanner population; hospital echocardiography, NOT point-of-care ultrasound; no external validation.
* Reference volumes are biplane clinical values; ours are single-plane with one global pixel scale (the videos carry no pixel spacing).
* One expert ED/ES pair per video: other beats, beat-level SV and variability cannot be validated against experts.
* Pretrained, unmodified networks: no architectural novelty is claimed; beat-to-beat EF is part of the original EchoNet-Dynamic work.
* Repeated studies of one patient inside TEST cannot be excluded from the released metadata (treated as independent).
* Reference DOIs were verified through Crossref; the dataset access date is not recorded and must be added by the authors.

## 12. Files
* Tables: study/outputs/tables/agreement.csv, ablation_fusion.csv, subgroups.csv, phase_detection_errors.csv; study/outputs/efficiency.csv, noise_floor.csv, test_videos.csv (one row per video), calibration.json, results.json.
* Figures (study/outputs/figs): architecture.png, segmentation_overlays.png, agreement_scatter_ba.png (scatter + Bland-Altman for EDV, ESV, SV, EF), cycle_detection_example.png, variability_and_timing.png.
* Documents: deliverables/POCUS_report.docx, deliverables/response_to_reviewers.docx.
