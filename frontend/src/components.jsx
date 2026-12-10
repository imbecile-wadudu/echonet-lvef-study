import React, { useState, useEffect, useRef } from 'react'
import { AlertCircle } from 'lucide-react'

/* ─── Count-up (eases from 0; instant when the user prefers reduced motion) ─── */
const useCountUp = (target, ms = 1100) => {
  const [v, setV] = useState(0)
  useEffect(() => {
    if (target == null || Number.isNaN(target)) return
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) { setV(target); return }
    let raf, t0
    const tick = t => {
      t0 ??= t
      const p = Math.min(1, (t - t0) / ms)
      setV(target * (1 - Math.pow(1 - p, 3)))
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target, ms])
  return v
}

export const CountUp = ({ value, decimals = 0, suffix = '' }) => {
  const v = useCountUp(value)
  return <>{v.toFixed(decimals)}{suffix}</>
}

const f1 = x => (x == null ? '—' : Number(x).toFixed(1))

/* ─── EF gauge: number and arc are driven by the same animated value ─── */
const R = 40
const CIRC = 2 * Math.PI * R
export const EFGauge = ({ ef, stroke }) => {
  const v = useCountUp(ef)
  return (
    <div className="ef-gauge">
      <svg viewBox="0 0 100 100" className="ef-svg">
        <circle cx="50" cy="50" r={R} className="ef-track" />
        <circle cx="50" cy="50" r={R} className="ef-arc" stroke={stroke}
          strokeDasharray={`${(CIRC * Math.min(v, 100) / 100).toFixed(1)} ${CIRC.toFixed(1)}`} />
      </svg>
      <div className="ef-center">
        <span className="ef-val">{v.toFixed(1)}</span>
        <span className="ef-unit">% EF</span>
      </div>
    </div>
  )
}

/* ─── Clip-agreement meter ───
   SD of the EF predicted on 5 clips of the same video, placed on a scale whose zones are the 67th / 90th
   percentile of that spread in the study's TEST sample (benchmark comes from the backend, not hard-coded).
   It describes prediction stability only; in the study sample it did not predict EF error. */
export const AgreementMeter = ({ sd, bench, level }) => {
  const [on, setOn] = useState(false)
  useEffect(() => { const t = setTimeout(() => setOn(true), 80); return () => clearTimeout(t) }, [])
  if (sd == null || !bench) return null
  const max = Math.max(bench.p90 * 1.6, sd * 1.05)
  const pct = v => Math.min(100, (v / max) * 100)
  const lab = { HIGH: 'Typical', MODERATE: 'Elevated', LOW: 'High spread' }[level]
  const tone = { HIGH: 'ok', MODERATE: 'mild', LOW: 'sev' }[level]
  return (
    <div className="meter">
      <div className="meter-top">
        <span className="meter-k">Clip agreement</span>
        <span className={`meter-badge meter-${tone}`}>{lab}</span>
      </div>
      <div className="meter-track">
        <span className="z z-ok" style={{ width: `${pct(bench.p67)}%` }} />
        <span className="z z-mild" style={{ width: `${pct(bench.p90) - pct(bench.p67)}%` }} />
        <span className="z z-sev" style={{ width: `${100 - pct(bench.p90)}%` }} />
        <span className="meter-pin" style={{ left: on ? `${pct(sd)}%` : '0%' }} />
      </div>
      <p className="meter-note">
        SD {sd.toFixed(1)} pts across clips · zones from {bench.n} study videos
      </p>
    </div>
  )
}

/* ─── Detected cardiac cycles: LV-area curve with ED/ES markers + per-beat table ─── */
const W = 600, H = 180, PL = 36, PR = 14, PT = 14, PB = 28
export const CycleCard = ({ cycles }) => {
  const svgRef = useRef(null)
  const [hover, setHover] = useState(null)   // { i: frame index, mark: {kind, frame} | null }
  if (!cycles) return null
  if (cycles.error) {
    return (
      <div className="card">
        <p className="lbl">Detected Cardiac Cycles</p>
        <p className="cyc-warn"><AlertCircle size={13} /> Cycle analysis unavailable: {cycles.error}</p>
      </div>
    )
  }
  const n = cycles.curve.length
  const dur = (n - 1) / cycles.fps
  const x = i => PL + (i / (n - 1)) * (W - PL - PR)
  const y = v => PT + (1 - v) * (H - PT - PB)
  const line = cycles.curve.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')
  const area = `${PL},${H - PB} ${line} ${x(n - 1).toFixed(1)},${H - PB}`
  const step = dur > 6 ? 1 : 0.5
  const ticks = Array.from({ length: Math.floor(dur / step) + 1 }, (_, k) => k * step)
  const mL = cycles.volumes_in_mL
  const a = (cycles.beats || [])

  // Mouse/touch position -> nearest frame; snap to an ED/ES marker when within 9 svg units of it.
  const onMove = e => {
    const r = svgRef.current.getBoundingClientRect()
    const px = ((e.touches ? e.touches[0].clientX : e.clientX) - r.left) / r.width * W
    const i = Math.max(0, Math.min(n - 1, Math.round(((px - PL) / (W - PL - PR)) * (n - 1))))
    const marks = [...cycles.ed_frames.map(f => ({ kind: 'ED', frame: f })), ...cycles.es_frames.map(f => ({ kind: 'ES', frame: f }))]
    const near = marks.filter(m => Math.abs(x(m.frame) - px) <= 9).sort((p, q) => Math.abs(x(p.frame) - px) - Math.abs(x(q.frame) - px))[0] || null
    setHover({ i: near ? near.frame : i, mark: near })
  }
  const tip = (() => {
    if (!hover) return null
    const t = (hover.i / cycles.fps).toFixed(2)
    const rel = Math.round(cycles.curve[hover.i] * 100)
    if (!hover.mark) return { head: `${t} s`, lines: [`LV area ${rel}% of max`, `frame ${hover.i}`] }
    const k = hover.mark.kind === 'ED'
      ? a.findIndex(b => b.ed_frame === hover.mark.frame)
      : a.findIndex(b => b.es_frame === hover.mark.frame)
    const b = k >= 0 ? a[k] : null
    const name = hover.mark.kind === 'ED' ? 'End-diastole' : 'End-systole'
    const lines = [`${t} s · LV area ${rel}% of max`]
    if (b && mL) lines.push(hover.mark.kind === 'ED' ? `EDV ${b.edv} mL` : `ESV ${b.esv} mL`)
    return { head: b ? `${name} · beat ${k + 1}` : name, lines }
  })()
  const tipLeft = hover ? (x(hover.i) / W) * 100 : 0

  return (
    <div className="card cyc-card">
      <div className="frames-hdr">
        <p className="lbl" style={{ marginBottom: 0 }}>Detected Cardiac Cycles</p>
        <span className="cyc-legend">
          <i className="dot dot-ed" /> End-diastole <i className="dot dot-es" /> End-systole
        </span>
      </div>

      <div className="cyc-chart" style={{ position: 'relative' }}>
        <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} onMouseMove={onMove} onMouseLeave={() => setHover(null)}
          onTouchStart={onMove} onTouchMove={onMove} onTouchEnd={() => setHover(null)}>
          <defs>
            <linearGradient id="cycfill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#0b7fa6" stopOpacity="0.22" />
              <stop offset="1" stopColor="#0b7fa6" stopOpacity="0" />
            </linearGradient>
          </defs>
          {[0, 0.5, 1].map(g => (
            <g key={g}>
              <line x1={PL} x2={W - PR} y1={y(g)} y2={y(g)} stroke="var(--b0)" strokeDasharray="3 4" />
              <text x={PL - 6} y={y(g) + 3} textAnchor="end" className="cyc-axis">{g === 1 ? 'max' : g === 0 ? '0' : '½'}</text>
            </g>
          ))}
          {ticks.map(t => (
            <text key={t} x={PL + (t / dur) * (W - PL - PR)} y={H - 8} textAnchor="middle" className="cyc-axis">{t}s</text>
          ))}
          <polygon points={area} fill="url(#cycfill)" className="cyc-fill" />
          <polyline points={line} pathLength="1" className="cyc-line" />
          {hover && !hover.mark && (
            <g className="cyc-hover" pointerEvents="none">
              <line x1={x(hover.i)} x2={x(hover.i)} y1={PT} y2={H - PB} className="cyc-guide" />
              <circle cx={x(hover.i)} cy={y(cycles.curve[hover.i])} r="4" className="cyc-cursor" />
            </g>
          )}
          {hover && hover.mark && (
            <line x1={x(hover.i)} x2={x(hover.i)} y1={PT} y2={H - PB} className="cyc-guide" pointerEvents="none" />
          )}
          {cycles.es_frames.map(i => (
            <circle key={`s${i}`} cx={x(i)} cy={y(cycles.curve[i])} r="4.5" className={`mk mk-es${hover?.mark?.kind === 'ES' && hover.mark.frame === i ? ' mk-active' : ''}`} pointerEvents="none" />
          ))}
          {cycles.ed_frames.map(i => (
            <circle key={`d${i}`} cx={x(i)} cy={y(cycles.curve[i])} r="4.5" className={`mk mk-ed${hover?.mark?.kind === 'ED' && hover.mark.frame === i ? ' mk-active' : ''}`} pointerEvents="none" />
          ))}
        </svg>
        {tip && (
          <div className="cyc-tip" style={{ left: `${tipLeft}%`, transform: `translateX(${tipLeft > 70 ? '-105%' : '12px'})` }}>
            <b>{tip.head}</b>
            {tip.lines.map(l => <span key={l}>{l}</span>)}
          </div>
        )}
        <p className="cyc-ax-title">Relative LV area (segmentation) over time</p>
      </div>

      <div className="cyc-sum">
        <div><span>Beats used</span><b>{cycles.n_beats_used}<small> / {cycles.n_beats_detected} detected</small></b></div>
        <div><span>Heart rate</span><b>{cycles.hr_bpm != null ? <CountUp value={cycles.hr_bpm} /> : '—'}<small> bpm</small></b></div>
        <div><span>RR variability</span><b>{f1(cycles.rr_cv_pct)}<small> % CV</small></b></div>
        <div title="Variability of SV between beats. It includes measurement noise as well as physiology.">
          <span>SV variability</span><b>{mL ? f1(cycles.sv_cv_pct) : '—'}<small> % CV</small></b>
        </div>
      </div>

      {a.length > 0 && (
        <table className="cyc-table">
          <thead>
            <tr><th>Beat</th><th>ED</th><th>ES</th><th>EDV</th><th>ESV</th><th>SV</th><th>EF</th></tr>
          </thead>
          <tbody>
            {a.map((b, i) => (
              <tr key={i} style={{ animationDelay: `${0.08 * i}s` }}>
                <td>{i + 1}</td><td>{b.ed_t.toFixed(2)} s</td><td>{b.es_t.toFixed(2)} s</td>
                <td>{mL ? `${b.edv} mL` : '—'}</td><td>{mL ? `${b.esv} mL` : '—'}</td>
                <td>{mL ? `${b.sv} mL` : '—'}</td><td>{b.ef}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {a.length === 0 && <p className="cyc-warn"><AlertCircle size={13} /> No complete cycle with a valid ED→ES volume change was found in this video.</p>}
      {!mL && a.length > 0 && (
        <p className="cyc-warn"><AlertCircle size={13} /> Millilitre scaling is only defined for 112×112 frames (the format it was fitted on); this video is {cycles.native_size[0]}×{cycles.native_size[1]}, so only timing and the volume-ratio EF are shown.</p>
      )}
      {cycles.fps_assumed && (
        <p className="cyc-warn"><AlertCircle size={13} /> The file reports no valid frame rate; 50 fps was assumed, so times and heart rate are approximate.</p>
      )}
    </div>
  )
}

/* ─── Volume cards ─── */
export const VolumeMetrics = ({ result }) => {
  const c = result.cycles || {}
  const ref = result.volume_reference_error
  const items = [
    { k: 'End-Diastolic Vol (EDV)', v: result.edv, d: 1, u: ' mL', e: ref?.EDV },
    { k: 'End-Systolic Vol (ESV)', v: result.esv, d: 1, u: ' mL', e: ref?.ESV },
    { k: 'Stroke Volume (SV)', v: result.sv, d: 1, u: ' mL', e: ref?.SV },
    { k: 'LVEF from volumes', v: c.ef_vol, d: 1, u: ' %', e: ref?.EF_from_volumes, eu: 'pts' },
  ]
  return (
    <div className="card">
      <p className="lbl">Estimated Volumetric Metrics · median over detected beats</p>
      <div className="metrics">
        {items.map(m => (
          <div key={m.k} className="metric">
            <p className="metric-k">{m.k}</p>
            <p className="metric-v">{m.v != null ? <CountUp value={m.v} decimals={m.d} suffix={m.u} /> : '—'}</p>
            {m.v != null && m.e && <p className="metric-err">average gap to clinical reference in study: {m.e.mae.toFixed(m.eu ? 1 : 0)} {m.eu || 'mL'} · research estimate</p>}
          </div>
        ))}
      </div>
      {c.volumes_in_mL === false && (
        <p className="cyc-warn"><AlertCircle size={13} /> Volumes in mL are not shown: this video is {c.native_size?.join('×')} px, and the pixel-to-mL scale was calibrated only for 112×112 EchoNet-Dynamic frames. LVEF from volumes is a ratio, so it is still valid.</p>
      )}
      <div className="note-amber">
        <AlertCircle size={13} style={{ flexShrink: 0 }} />
        <span>
          Single-plane (method-of-disks) estimate with one pixel-to-mL scale fitted on the EchoNet-Dynamic validation split. Not a validated clinical measurement.
          {ref && ` Typical error is the mean absolute difference from the clinical reference over ${ref.SV?.n} study videos; individual errors can be much larger.`}
        </span>
      </div>
    </div>
  )
}

/* ─── Loading skeleton shaped like the results page ─── */
export const ResultSkeleton = () => (
  <div className="res-stack sk-stack" aria-hidden="true">
    <div className="card">
      <div className="sk sk-w30 sk-h10" />
      <div className="sk-row">
        <div style={{ flex: 1 }}>
          <div className="sk sk-w70 sk-h26" />
          <div className="sk sk-w25 sk-h14" />
          <div className="sk sk-w90 sk-h10" /><div className="sk sk-w80 sk-h10" />
        </div>
        <div className="sk sk-circle" />
      </div>
    </div>
    <div className="card">
      <div className="sk sk-w20 sk-h10" />
      <div className="sk-row">{Array.from({ length: 6 }, (_, i) => <div key={i} className="sk sk-frame" />)}</div>
    </div>
    <div className="card">
      <div className="sk sk-w25 sk-h10" />
      <div className="sk sk-chart" />
    </div>
  </div>
)

/* ─── Printable report (hidden on screen; shown by @media print → "Save as PDF") ─── */
export const Report = ({ result, frames, name, at, contourPts }) => {
  if (!result) return null
  const c = result.cycles || {}
  const mL = c.volumes_in_mL
  const ref = result.volume_reference_error
  return (
    <div className="report">
      <h1>POCUS — Echocardiogram Analysis Report</h1>
      <p className="r-meta">File: <b>{name || '—'}</b> · Generated: {at ? at.toLocaleString() : '—'} · Research prototype, not for clinical use</p>

      <h2>Left ventricular ejection fraction</h2>
      <p><b>{result.ef}%</b> — {result.diagnosis}</p>
      <p>R(2+1)D-18 prediction averaged over {result.num_clips} clips (per clip: {result.clip_ef_values?.join(', ')}%). Centre-clip prediction: {result.center_clip_ef}%.
        Clip spread SD {result.clip_sd} pts{result.clip_benchmark ? ` (study sample: median ${result.clip_benchmark.median.toFixed(1)}, 90th percentile ${result.clip_benchmark.p90.toFixed(1)}, n=${result.clip_benchmark.n})` : ''}.
        Clip spread describes prediction stability only; it is not an accuracy estimate.</p>

      {frames?.length > 0 && (
        <div className="r-frames">
          {frames.map((fr, i) => (
            <div key={i} className="r-frame">
              <img src={fr} alt="" />
              {contourPts(i) && (
                <svg viewBox="0 0 100 100" preserveAspectRatio="none"><polygon points={contourPts(i)} fill="rgba(45,212,191,.25)" stroke="#14b8a6" strokeWidth="1.5" /></svg>
              )}
            </div>
          ))}
        </div>
      )}

      {!c.error && c.beats && (
        <>
          <h2>Detected cardiac cycles</h2>
          <p>{c.n_beats_used} usable beats of {c.n_beats_detected} detected · heart rate {c.hr_bpm ?? '—'} bpm · RR variability {f1(c.rr_cv_pct)}% · SV variability {mL ? f1(c.sv_cv_pct) : '—'}% (includes measurement noise).</p>
          <table className="r-table">
            <thead><tr><th>Beat</th><th>ED</th><th>ES</th><th>EDV</th><th>ESV</th><th>SV</th><th>EF</th></tr></thead>
            <tbody>
              {c.beats.map((b, i) => (
                <tr key={i}><td>{i + 1}</td><td>{b.ed_t.toFixed(2)} s</td><td>{b.es_t.toFixed(2)} s</td>
                  <td>{mL ? `${b.edv} mL` : '—'}</td><td>{mL ? `${b.esv} mL` : '—'}</td><td>{mL ? `${b.sv} mL` : '—'}</td><td>{b.ef}%</td></tr>
              ))}
            </tbody>
          </table>
          {mL && <p>Median EDV {result.edv} mL · ESV {result.esv} mL · SV {result.sv} mL · LVEF from volumes {c.ef_vol}%.</p>}
        </>
      )}

      <h2>Method and limitations</h2>
      <ul>
        <li>Models: pretrained EchoNet-Dynamic R(2+1)D-18 (LVEF) and DeepLabV3-ResNet50 (LV segmentation); no retraining.</li>
        <li>Cycles: Savitzky-Golay smoothing of the LV-area curve; end-systole = area minima, end-diastole = area maximum between them; truncated cycles discarded.</li>
        <li>Volumes: single-plane method of disks (20 slices); one pixel-to-mL scale fitted on the EchoNet-Dynamic validation split. Valid only for 112×112 frames.</li>
        {ref && <li>Study sample (n={ref.SV?.n}) typical absolute error against the clinical reference: EDV ±{Math.round(ref.EDV?.mae)} mL, ESV ±{Math.round(ref.ESV?.mae)} mL, SV ±{Math.round(ref.SV?.mae)} mL.</li>}
        <li>Trained and evaluated on hospital apical four-chamber echocardiograms; not validated for point-of-care devices or any clinical decision.</li>
      </ul>
      <p className="r-foot">Inference time {result.inference_time_sec} s on CPU.</p>
    </div>
  )
}
