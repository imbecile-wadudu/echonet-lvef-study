import React, { useState, useEffect, useRef, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Upload, FileText, ChevronRight, ChevronLeft,
  CheckCircle2, AlertCircle, Loader2, X, ZoomIn, Heart, FileDown
} from 'lucide-react'
import StudyEvidence from './StudyEvidence.jsx'
import { EFGauge, AgreementMeter, CycleCard, VolumeMetrics, ResultSkeleton, Report } from './components.jsx'
import './App.css'

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

/* ─── ECG line — single PQRST complex, purely decorative ─── */
const ECGWave = ({ className }) => (
  <svg className={className} viewBox="0 0 500 52" preserveAspectRatio="none" fill="none">
    <g>
      <animateTransform 
        attributeName="transform" 
        type="translate" 
        from="0 0" 
        to="-500 0" 
        dur="2.8s" 
        repeatCount="indefinite"
      />
      <path
        d="M0,26 H70 Q76,23 82,26 H90 L94,29 98,4 102,48 106,26 H112 Q120,19 128,26 H500 M500,26 H570 Q576,23 582,26 H590 L594,29 598,4 602,48 606,26 H612 Q620,19 628,26 H1000"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </g>
  </svg>
)

/* ─── Extract frames from video via Canvas ─── */
const extractVideoFrames = (file, numFrames = 8) =>
  new Promise(resolve => {
    const video = document.createElement('video')
    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d')
    const url = URL.createObjectURL(file)
    const frames = []
    let idx = 0
    let times = []

    video.preload = 'auto'
    video.muted = true
    video.playsInline = true
    video.crossOrigin = 'anonymous'
    video.src = url

    const seekNext = () => {
      if (idx >= times.length) {
        URL.revokeObjectURL(url)
        resolve(frames)
        return
      }
      video.currentTime = times[idx]
    }

    video.onseeked = () => {
      try {
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
        frames.push(canvas.toDataURL('image/jpeg', 0.85))
      } catch { /* tainted canvas, skip */ }
      idx++
      seekNext()
    }

    video.onloadedmetadata = () => {
      canvas.width = Math.min(video.videoWidth || 320, 320)
      canvas.height = Math.round(canvas.width * (video.videoHeight || 240) / (video.videoWidth || 320))
      const dur = video.duration
      if (!dur || !isFinite(dur)) { URL.revokeObjectURL(url); return resolve([]) }
      // Start at 0.01s so seeking is always non-trivial and onseeked fires reliably
      times = Array.from({ length: numFrames }, (_, i) =>
        0.01 + (i / (numFrames - 1)) * (dur * 0.96 - 0.01)
      )
      seekNext()
    }

    video.onerror = () => { URL.revokeObjectURL(url); resolve([]) }
    setTimeout(() => { URL.revokeObjectURL(url); resolve(frames) }, 30_000)
  })

/* ─── Extract contour polygon points string ─── */
const getContourPoints = (result, i, total) => {
  if (!result?.contours?.length || !total) return null
  const cIdx = Math.min(Math.floor((i / total) * result.contours.length), result.contours.length - 1)
  const pts = result.contours[cIdx]
  if (!pts || pts.length < 3) return null
  return pts.map(p => `${p[0]},${p[1]}`).join(' ')
}

/* ══════════════════════════════════════════ */
export default function App() {
  const [uploads, setUploads] = useState([])
  const [activeTaskId, setActiveTaskId] = useState(null)
  const [result, setResult] = useState(null)
  const [isUploading, setIsUploading] = useState(false)
  const [frames, setFrames] = useState([])
  const [dragging, setDragging] = useState(false)
  const [lightbox, setLightbox] = useState(null)
  const [currentName, setCurrentName] = useState('')
  const [view, setView] = useState('analysis')
  const [resultAt, setResultAt] = useState(null)

  const fileRef = useRef(null)
  const dragCount = useRef(0)

  /* ── Keyboard Nav ── */
  useEffect(() => {
    if (lightbox === null || frames.length === 0) return
    const onKey = e => {
      if (e.key === 'Escape') setLightbox(null)
      if (e.key === 'ArrowLeft') setLightbox(p => Math.max(0, p - 1))
      if (e.key === 'ArrowRight') setLightbox(p => Math.min(frames.length - 1, p + 1))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [lightbox, frames.length])

  /* ── Poll backend ── */
  useEffect(() => {
    if (!activeTaskId) return
    const iv = setInterval(async () => {
      try {
        const d = await fetch(`${API_BASE}/results/${activeTaskId}`).then(r => r.json())
        if (d.status === 'completed') {
          setResult(d.result)
          setResultAt(new Date())
          setActiveTaskId(null)
          setUploads(p => p.map(u => u.id === activeTaskId ? { ...u, s: d.result?.error ? 'err' : 'ok' } : u))
          clearInterval(iv)
        } else if (d.status === 'failed') {
          alert('Analysis failed: ' + d.error)
          setActiveTaskId(null)
          setUploads(p => p.map(u => u.id === activeTaskId ? { ...u, s: 'err' } : u))
          clearInterval(iv)
        }
      } catch { /* keep polling */ }
    }, 2000)
    return () => clearInterval(iv)
  }, [activeTaskId])

  /* ── Upload ── */
  const handleFiles = useCallback(async (files) => {
    if (!files?.length) return
    setIsUploading(true)
    try {
      for (const file of Array.from(files)) {
        if (!file.type.startsWith('video/') && !/\.(mp4|avi)$/i.test(file.name)) continue
        setFrames([])
        setCurrentName(file.name)
        const framesP = extractVideoFrames(file, 8)
        const form = new FormData()
        form.append('file', file)
        const up = await fetch(`${API_BASE}/upload`, { method: 'POST', body: form })
        if (!up.ok) throw new Error()
        const { file_id, frames: serverFrames } = await up.json()
        const an = await fetch(`${API_BASE}/analyze?file_id=${file_id}`, { method: 'POST' })
        const { task_id } = await an.json()
        setUploads(p => [{ id: task_id, name: file.name, s: 'proc' }, ...p])
        setActiveTaskId(task_id)
        setResult(null)
        const browserFrames = await framesP
        // browsers can't decode .avi in <video>; use OpenCV frames from the backend then
        setFrames(browserFrames.length ? browserFrames : (serverFrames || []))
      }
    } catch {
      alert('Could not reach the backend server on port 8000.')
    } finally {
      setIsUploading(false)
    }
  }, [])

  /* ── Global drag-and-drop ── */
  useEffect(() => {
    const over = e => e.preventDefault()
    const enter = e => {
      e.preventDefault()
      if (e.dataTransfer?.types?.includes('Files')) { dragCount.current++; setDragging(true) }
    }
    const leave = e => {
      e.preventDefault()
      if (--dragCount.current <= 0) { dragCount.current = 0; setDragging(false) }
    }
    const drop = e => {
      e.preventDefault(); dragCount.current = 0; setDragging(false)
      if (e.dataTransfer?.files?.length) handleFiles(e.dataTransfer.files)
    }
    document.addEventListener('dragover', over)
    document.addEventListener('dragenter', enter)
    document.addEventListener('dragleave', leave)
    document.addEventListener('drop', drop)
    return () => {
      document.removeEventListener('dragover', over)
      document.removeEventListener('dragenter', enter)
      document.removeEventListener('dragleave', leave)
      document.removeEventListener('drop', drop)
    }
  }, [handleFiles])

  /* ── Lightbox keyboard nav ── */
  useEffect(() => {
    const fn = e => {
      if (lightbox === null) return
      if (e.key === 'Escape') setLightbox(null)
      if (e.key === 'ArrowRight') setLightbox(i => Math.min(i + 1, frames.length - 1))
      if (e.key === 'ArrowLeft') setLightbox(i => Math.max(i - 1, 0))
    }
    window.addEventListener('keydown', fn)
    return () => window.removeEventListener('keydown', fn)
  }, [lightbox, frames.length])

  const statusClass = d => {
    if (!d) return ''
    return d.includes('Normal') ? 'ok' : d.includes('Mild') ? 'mild' : 'sev'
  }

  const printReport = () => {
    const prev = document.title
    document.title = `POCUS_report_${(currentName || 'scan').replace(/\.[^.]+$/, '')}`
    const restore = () => { document.title = prev; window.removeEventListener('afterprint', restore) }
    window.addEventListener('afterprint', restore)
    window.print()
  }

  const EF_STROKE = ef => ef >= 55 ? '#0f9d6e' : ef >= 40 ? '#c9780a' : '#d1383d'
  const C = 2 * Math.PI * 40   // r = 40

  return (
    <div className="root">
      {/* ── Complex Background Animations ── */}
      <div className="bg-aurora"></div>
      <div className="bg-particles"></div>
      <div className="bg-radar"></div>
      <div className="vertical-grids"></div>
      <div className="tech-ring ring-1"></div>
      <div className="tech-ring ring-2"></div>
      <div className="tech-ring ring-3"></div>

      {/* ── Drop overlay ── */}
      <AnimatePresence>
        {dragging && (
          <motion.div className="drop-mask"
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="drop-mask-body">
              <ECGWave className="drop-ecg" />
              <p>Release to begin analysis</p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ══ Page ══ */}
      <div className="page">

        {/* Header */}
        <header className="hdr">
          <div className="brand">
            <Heart className="brand-logo" size={26} />
            <span className="brand-name">POCUS</span>
            <span className="brand-rule" />
            <div className="brand-meta">
              <span className="brand-full">Point of Care Cardiac Ultrasound</span>
            </div>
          </div>
          <nav className="hdr-nav">
            <button className={view === 'analysis' ? 'on' : ''} onClick={() => setView('analysis')}>Analysis</button>
            <button className={view === 'study' ? 'on' : ''} onClick={() => setView('study')}>Study evidence</button>
          </nav>
          <div className="hdr-right">
            <ECGWave className="hdr-ecg" />
            <span className="status-chip">
              <span className="status-dot" />
              System Active
            </span>
          </div>
        </header>

        {/* Body */}
        {view === 'study' && <StudyEvidence api={API_BASE} />}
        <div className="layout" style={view === 'study' ? { display: 'none' } : undefined}>

          {/* Sidebar */}
          <aside className="sidebar">
            {/* Upload */}
            <div className="card">
              <p className="lbl">New Scan</p>
              <div
                className={`dz${isUploading ? ' dz-busy' : ''}`}
                onClick={() => !isUploading && fileRef.current?.click()}
              >
                <span className="dz-ico">
                  {isUploading ? <Loader2 size={20} className="spin" /> : <Upload size={20} />}
                </span>
                <p className="dz-main">{isUploading ? 'Uploading…' : 'Upload Echocardiogram'}</p>
                <p className="dz-sub">MP4 · AVI · or drag anywhere</p>
                <input ref={fileRef} type="file" multiple hidden accept=".mp4,.avi"
                  onChange={e => handleFiles(e.target.files)} />
              </div>
            </div>

            {/* History */}
            <div className="card">
              <p className="lbl">Scan History</p>
              <div className="hist-list">
                {uploads.length === 0
                  ? <p className="hist-empty">No scans yet.</p>
                  : uploads.map(u => (
                    <div key={u.id} className={`hist-row${u.id === activeTaskId ? ' hist-row-active' : ''}`}>
                      <span className="hist-ico">
                        {u.id === activeTaskId
                          ? <Loader2 size={12} className="spin" />
                          : u.s === 'err'
                            ? <AlertCircle size={12} className="col-red" />
                            : <CheckCircle2 size={12} className="col-green" />}
                      </span>
                      <span className="hist-info">
                        <span className="hist-name">{u.name}</span>
                        <span className="hist-id">#{u.id.slice(0, 8)}</span>
                      </span>
                      <ChevronRight size={11} className="hist-arr" />
                    </div>
                  ))
                }
              </div>
            </div>
          </aside>

          {/* Main */}
          <main className="main">
            <AnimatePresence mode="wait">

              {/* Processing */}
              {activeTaskId && (
                <motion.div key="proc" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                <div className="card proc-card" style={{ marginBottom: '1rem' }}>
                  <ECGWave className="proc-wave" />
                  <p className="lbl" style={{ marginTop: '1.5rem' }}>Analysing</p>
                  <h2 className="proc-title">Analysing Cardiac Function</h2>
                  <p className="proc-sub">
                    Measuring left ventricular wall motion and ejection fraction…
                  </p>
                  {frames.length > 0 && (
                    <div className="proc-thumbs">
                      {frames.map((f, i) => <img key={i} src={f} alt="" className="proc-th" />)}
                    </div>
                  )}
                </div>
                <ResultSkeleton />
                </motion.div>
              )}

              {/* Results */}
              {!activeTaskId && result && !result.error && (
                <motion.div key="res" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                  <div className="res-stack">

                    {/* Diagnosis + EF */}
                    <div className="card diag-card">
                      <div className="diag-row">
                        <div className="diag-left">
                          <p className="lbl">LVEF Assessment</p>
                          <h2 className="diag-title">{result.diagnosis}</h2>
                          <span className={`verdict verdict-${statusClass(result.diagnosis)}`}>
                            {result.diagnosis?.includes('Normal')
                              ? <CheckCircle2 size={11} /> : <AlertCircle size={11} />}
                            Automated Verdict
                          </span>
                          <p className="diag-body">{result.explanation}</p>
                          <button className="btn-report" onClick={printReport}>
                            <FileDown size={15} /> Download report
                          </button>
                        </div>
                        <div className="ef-col">
                          <p className="lbl">AI-Predicted LVEF (Direct Video Regression)</p>
                          <EFGauge ef={result.ef} stroke={EF_STROKE(result.ef)} />
                          <p className={`ef-status ef-status-${statusClass(result.diagnosis)}`}>
                            {result.diagnosis}
                          </p>
                          <AgreementMeter sd={result.clip_sd} bench={result.clip_benchmark} level={result.consistency} />
                        </div>
                      </div>
                    </div>

                    {/* Frame strip */}
                    <div className="card">
                      <div className="frames-hdr">
                        <p className="lbl" style={{ marginBottom: 0 }}>Frame Playback</p>
                        <span className="frames-hint">Click to enlarge · ← → to navigate</span>
                      </div>
                      <div className="frames-strip">
                        {frames.length > 0
                          ? frames.map((fr, i) => {
                            const pts = getContourPoints(result, i, frames.length)
                            return (
                              <button key={i} className="frame" onClick={() => setLightbox(i)}>
                                <img src={fr} alt={`Frame ${i + 1}`} />
                                {pts && (
                                  <svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}>
                                    <polygon points={pts} fill="rgba(45, 212, 191, 0.22)" stroke="#2dd4bf" strokeWidth="1.8" />
                                  </svg>
                                )}
                                <span className="frame-n">{i + 1}</span>
                                <span className="frame-zoom"><ZoomIn size={10} /></span>
                              </button>
                            )
                          })
                          : Array.from({ length: 8 }, (_, i) => (
                            <div key={i} className="frame frame-ph">
                              <span className="frame-n">{i + 1}</span>
                            </div>
                          ))
                        }
                      </div>
                    </div>

                    {/* Beat-by-Beat Cardiac Rhythm Chart */}
                    <CycleCard cycles={result.cycles} />

                    {/* Metrics */}
                    <VolumeMetrics result={result} />
                  </div>
                </motion.div>
              )}

              {/* Analysis error (e.g. unreadable video) */}
              {!activeTaskId && result?.error && (
                <motion.div key="err" className="card empty-card" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                  <AlertCircle size={34} className="col-red" />
                  <h2 className="empty-title">This video could not be analysed</h2>
                  <p className="empty-body">{result.error}</p>
                </motion.div>
              )}

              {/* Empty */}
              {!activeTaskId && !result && (
                <motion.div key="empty" className="card empty-card"
                  initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                  <div className="empty-orb" aria-hidden="true">
                    <span className="ripple" /><span className="ripple r2" /><span className="ripple r3" />
                    <span className="orbit"><i /></span>
                    <span className="orb-core"><Heart size={30} /></span>
                  </div>
                  <h2 className="empty-title">No Active Scan</h2>
                  <p className="empty-body">
                    Upload an echocardiogram to begin automated cardiac analysis.
                    Drop a file anywhere on the screen or use the panel on the left.
                  </p>
                  <div className="empty-tags">
                    <span className="tag">Ejection Fraction</span>
                    <span className="tag">LV Segmentation</span>
                    <span className="tag">Wall Motion</span>
                  </div>
                </motion.div>
              )}

            </AnimatePresence>
          </main>
        </div>
      </div>

      {result && !result.error && <Report result={result} frames={frames} name={currentName} at={resultAt}
        contourPts={i => getContourPoints(result, i, frames.length)} />}

      {/* Lightbox / Frame Playback */}
      <AnimatePresence>
        {lightbox !== null && frames.length > 0 && (
          <motion.div className="lb-overlay"
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            onClick={() => setLightbox(null)}>
            <div className="lb-content" onClick={e => e.stopPropagation()}>
              <div style={{ position: 'relative', display: 'inline-block', maxWidth: '100%' }}>
                <img src={frames[lightbox]} alt="Frame" className="lb-img" />
                {(() => {
                  const pts = getContourPoints(result, lightbox, frames.length)
                  return pts ? (
                    <svg viewBox="0 0 100 100" preserveAspectRatio="none" style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none', borderRadius: 'var(--r2)' }}>
                      <polygon points={pts} fill="rgba(45, 212, 191, 0.22)" stroke="#2dd4bf" strokeWidth="1.5" />
                    </svg>
                  ) : null
                })()}
              </div>
              <button className="lb-close" onClick={() => setLightbox(null)}><X size={24} /></button>
              <div className="lb-nav">
                <button className="lb-btn" disabled={lightbox === 0} onClick={() => setLightbox(p => p - 1)}>
                  <ChevronLeft size={24} />
                </button>
                <div className="lb-count">{lightbox + 1} / {frames.length}</div>
                <button className="lb-btn" disabled={lightbox === frames.length - 1} onClick={() => setLightbox(p => p + 1)}>
                  <ChevronRight size={24} />
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
