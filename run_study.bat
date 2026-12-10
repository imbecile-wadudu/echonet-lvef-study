@echo off
setlocal
title POCUS - Study pipeline
cd /d "%~dp0"

:: Reproduces every number, table and figure of the manuscript from the EchoNet-Dynamic dataset.
:: Needs the dataset under dataset\Echocardiogram Dataset\EchoNet-Dynamic\  (see README.md).
:: Every step is resumable; re-running continues where it stopped.
::   run_study.bat            full pipeline (300 test videos)
::   run_study.bat 150        fewer test videos

set "N=%~1"
if "%N%"=="" set "N=300"
set "PY=python"
set "PYARG="
if exist "%~dp0backend\venv\Scripts\python.exe" (
  set "PY=%~dp0backend\venv\Scripts\python.exe"
) else (
  python --version >nul 2>&1
  if errorlevel 1 ( set "PY=py" & set "PYARG=-3" )
)

"%PY%" %PYARG% -c "import torch, torchvision, cv2, scipy, pandas, skimage, matplotlib, docx, fvcore, psutil" >nul 2>&1
if errorlevel 1 (
  echo Installing study packages ^(first run only^)...
  "%PY%" %PYARG% -m pip install -r study\requirements.txt
)

if not exist "dataset\Echocardiogram Dataset\EchoNet-Dynamic\FileList.csv" (
  echo ERROR: EchoNet-Dynamic dataset not found under dataset\. See README.md.
  pause
  exit /b 1
)

if not exist "study\outputs\calibration.json" ( echo [1/7] Calibration ^(validation split^) & "%PY%" %PYARG% study\run_calibration.py ) else ( echo [1/7] Calibration already done )
echo [2/7] Test split inference, target %N% videos ^(resumable^)
"%PY%" %PYARG% study\run_test.py %N%
echo [3/7] Efficiency benchmark
"%PY%" %PYARG% study\efficiency.py
echo [4/7] Noise-floor test
"%PY%" %PYARG% study\run_noise_floor.py 60
echo [5/7] Statistics and figures
"%PY%" %PYARG% study\analysis.py
echo [6/7] Architecture and segmentation figures
"%PY%" %PYARG% study\make_arch_figure.py
"%PY%" %PYARG% study\make_overlay_figure.py
echo [7/7] Extra segmentation metrics, report, response letter and results summary
"%PY%" %PYARG% study\extra_seg_metrics.py
"%PY%" %PYARG% study\build_report.py
"%PY%" %PYARG% study\build_response_letter.py
"%PY%" %PYARG% study\make_results_summary.py

echo.
echo Done. Outputs: study\outputs\   Documents: deliverables\
pause
endlocal
