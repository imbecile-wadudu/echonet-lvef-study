# POCUS — LV function from echocardiograms

Research prototype and accompanying study. Given an apical four-chamber echocardiogram it estimates

* **LVEF** directly with the pretrained EchoNet-Dynamic R(2+1)D-18 video network,
* **cardiac cycles** (end-diastole / end-systole) from the LV-area curve of the pretrained DeepLabV3-ResNet50 segmentation,
* **EDV, ESV and SV = EDV − ESV** per beat from single-plane disk volumes, scaled to mL with one factor fitted on the validation split,
* **beat-to-beat variability** and a **clip-agreement** indicator.

The study (`study/`) uses [EchoNet-Dynamic](https://echonet.github.io/dynamic/), a dataset of 10,030 echocardiography videos collected at Stanford University Hospital and distributed through Stanford AIMI. We evaluate the pipeline on 300 held-out videos against the dataset reference measurements and
reports agreement, cycle-detection error, robustness, noise floor and compute cost.
No network is retrained: the contribution is the analysis layer and its honest validation.
**Not for clinical use. Not validated on point-of-care devices.**

## Run the app

Double-click **`run.bat`** (or `start.bat`). First run installs missing Python / Node packages, then opens

* backend  http://localhost:8000 (FastAPI)
* app      http://localhost:5173 (Vite + React)

Upload an `.mp4` or `.avi`. Millilitre values are only produced for 112×112 frames (the scale is fitted
for that format); other videos get timing and the volume-ratio EF only. "Download report" opens a printable summary
(save as PDF from the print dialog).

Requirements: Python 3.10+ and Node 18+. Download `deeplabv3_resnet50_random.pt` and `r2plus1d_18_32_2_pretrained.pt` from the [official EchoNet-Dynamic release](https://github.com/echonet/dynamic/releases/tag/v1.0.0) and place both files in `backend/models/`. The repository includes source code and aggregate results. Download the dataset from Stanford AIMI to regenerate the individual-video outputs and reports.

## Reproduce the study

1. Get EchoNet-Dynamic (Stanford AIMI) and place it at
   `dataset/Echocardiogram Dataset/EchoNet-Dynamic/{Videos/, FileList.csv, VolumeTracings.csv}` (not in git, ~7.5 GB).
2. Double-click **`run_study.bat`** (optionally `run_study.bat 150` for fewer test videos). Every step is resumable.

It runs, in order: calibration (VAL split) → test-split inference → efficiency benchmark → noise-floor test →
statistics and figures → architecture / segmentation figures → report and response letter.
All numbers in the documents are generated from `study/outputs/`; nothing is typed in by hand.

## Layout

```
backend/
  api/main.py             FastAPI: /upload, /analyze, /results/{id}
  models/pocus_analyzer.py    LVEF (R(2+1)D-18), clip agreement
  models/cycle_analysis.py    segmentation -> cycles -> EDV/ESV/SV (reuses study/core.py)
  models/*.pt             pretrained weights (download separately)
  utils/convert_video.py  crop/resize a video to 112x112
  tests/smoke_test.py     end-to-end check on one dataset video
frontend/                 React UI (src/App.jsx, src/components.jsx, src/App.css)
study/
  core.py                 segmentation, volumes, cycle detection, EF, Dice  (shared with the app)
  run_calibration.py      pixel->mL scale, fitted on VAL only
  run_test.py             TEST-split inference (seeded, resumable)
  run_noise_floor.py      measurement-noise floor of beat-to-beat SV variability
  analysis.py             agreement, Bland-Altman, ICC/CCC, subgroups, ablations, figures
  efficiency.py           parameters, GMACs, latency
  make_*_figure.py        architecture and segmentation-overlay figures
  extra_seg_metrics.py    IoU, precision, recall, Hausdorff distance at the expert frames
  build_report.py         writes deliverables/POCUS_report.docx from study/outputs
  build_response_letter.py writes deliverables/response_to_reviewers.docx
  make_results_summary.py writes deliverables/results_summary.md (all results in one text file)
  outputs/                results (csv/json/npz, tables/, figs/)
deliverables/             results_summary.md (reports can be regenerated)
run.bat, start.bat        launch the app        run_study.bat   run the study
```

## Method notes

* Split: the dataset's own patient-level TRAIN/VAL/TEST split. The pixel→mL scale is fitted on VAL only; TEST is processed
  once in a seeded order and nothing is tuned on it.
* Reference EDV/ESV in the dataset are clinical biplane values; ours are single-plane A4C, so a systematic difference is expected.
* Cycle detection: Savitzky–Golay smoothing of LV area, end-systole = prominent minima, end-diastole = maximum between them,
  truncated cycles discarded.
* Clip agreement (app) is the spread of the 5 clip predictions placed against the study sample's distribution. In the study
  sample it did not predict EF error, so it describes prediction stability, not accuracy.
