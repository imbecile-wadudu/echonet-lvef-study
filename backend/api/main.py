from fastapi import FastAPI, File, UploadFile, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import base64
import cv2
import shutil
import os
import uuid
import time
import traceback
from models.pocus_analyzer import PocusAnalyzer
from models.cycle_analysis import sample_indices
from models.study_summary import study_summary, FIGS as STUDY_FIGS
import uvicorn

# ── Configuration ──────────────────────────────────────────────────────────
UPLOAD_DIR  = "temp_uploads"
EF_WEIGHTS  = "models/r2plus1d_18_32_2_pretrained.pt"

os.makedirs(UPLOAD_DIR, exist_ok=True)

# ── App setup ──────────────────────────────────────────────────────────────
app = FastAPI(title="POCUS API")

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
os.makedirs(STUDY_FIGS, exist_ok=True)
app.mount("/study-figs", StaticFiles(directory=STUDY_FIGS), name="study-figs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Lazy-loaded analyser (EF model at start; segmentation model on first analysis) ──
_analyzer: PocusAnalyzer | None = None

def get_analyzer() -> PocusAnalyzer:
    global _analyzer
    if _analyzer is None:
        _analyzer = PocusAnalyzer(EF_WEIGHTS)
    return _analyzer

# ── In-memory task store ───────────────────────────────────────────────────
tasks: dict = {}

# ── Routes ────────────────────────────────────────────────────────────────

@app.get("/")
def read_root():
    return {"message": "POCUS API is running"}


def _preview_frames(path: str, n: int = 8, width: int = 320) -> list:
    """Evenly spaced JPEG data-URL frames via OpenCV. Browsers cannot decode .avi in <video>,
    so the frontend falls back to these when its own canvas extraction returns nothing."""
    cap = cv2.VideoCapture(path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
    fps = fps if 5 <= fps <= 200 else 50.0          # same fallback as cycle_analysis
    out = []
    if total > 0:
        for idx in sample_indices(total, fps, n):    # same time grid as the browser extractor and the LV contours
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, f = cap.read()
            if not ok:
                continue
            h = round(f.shape[0] * width / f.shape[1])
            ok, buf = cv2.imencode(".jpg", cv2.resize(f, (width, h)), [cv2.IMWRITE_JPEG_QUALITY, 85])
            if ok:
                out.append("data:image/jpeg;base64," + base64.b64encode(buf).decode())
    cap.release()
    return out


@app.get("/study")
def get_study():
    """Results of the validation study, read from study/outputs (see models/study_summary.py)."""
    return study_summary()


@app.post("/upload")
async def upload_video(file: UploadFile = File(...)):
    if not file.filename.lower().endswith((".mp4", ".avi")):
        raise HTTPException(status_code=400, detail="Only .mp4 and .avi videos are supported")

    file_id   = str(uuid.uuid4())
    extension = file.filename.rsplit(".", 1)[-1]
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.{extension}")

    with open(file_path, "wb") as buf:
        shutil.copyfileobj(file.file, buf)

    return {"file_id": file_id, "file_path": file_path, "frames": _preview_frames(file_path)}


def _run_analysis_task(task_id: str, file_path: str) -> None:
    """Background worker: runs analyze() and writes result (or error) into tasks[]."""
    try:
        tasks[task_id]["status"] = "processing"
        ana = get_analyzer()
        result = ana.analyze(file_path)
        tasks[task_id]["status"]       = "completed"
        tasks[task_id]["result"]       = result
        tasks[task_id]["completed_at"] = time.time()
    except Exception as exc:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error"]  = (
            f"{type(exc).__name__}: {exc}\n"
            f"{traceback.format_exc()}"
        )


@app.post("/analyze")
async def analyze_video(file_id: str, background_tasks: BackgroundTasks):
    # Locate the uploaded file
    file_path = None
    for name in os.listdir(UPLOAD_DIR):
        if name.startswith(file_id):
            file_path = os.path.join(UPLOAD_DIR, name)
            break

    if file_path is None:
        raise HTTPException(status_code=404, detail="File not found — upload first")

    task_id = str(uuid.uuid4())
    tasks[task_id] = {
        "status":     "queued",
        "created_at": time.time(),
        "file_id":    file_id,
    }

    background_tasks.add_task(_run_analysis_task, task_id, file_path)
    return {"task_id": task_id}


@app.get("/results/{task_id}")
async def get_results(task_id: str):
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    return tasks[task_id]


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
