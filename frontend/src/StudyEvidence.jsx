import React, { useState, useEffect } from 'react'
import { AlertCircle, Loader2, X } from 'lucide-react'

/* All numbers on this page come from the backend /study endpoint, which reads study/outputs.
   Nothing here is typed in: a missing section is simply not drawn. */

const n = (x, d = 2) => (x == null || Number.isNaN(Number(x)) ? '—' : Number(x).toFixed(d))
const ci = (x, lo, hi, d = 2) => (x == null ? '—' : `${n(x, d)} (${n(lo, d)}–${n(hi, d)})`)

const VARIANTS = [
  ['disks_calibrated', 'Disks · calibrated (main)'],
  ['arealength_calibrated', 'Area-length · calibrated'],
  ['disks_fixedFOV', 'Disks · fixed 16 cm FOV'],
]
const QUANT = {
  EDV: ['End-diastolic volume', 'mL'], ESV: ['End-systolic volume', 'mL'], SV: ['Stroke volume (EDV − ESV)', 'mL'],
  EF_from_volumes: ['LVEF from volumes', '%'],
}

const Tile = ({ k, v, s }) => (
  <div className="metric"><p className="metric-k">{k}</p><p className="metric-v">{v}</p>{s && <p className="se-sub">{s}</p>}</div>
)

export default function StudyEvidence({ api }) {
  const [d, setD] = useState(null)
  const [err, setErr] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const [variant, setVariant] = useState('disks_calibrated')
  const [zoom, setZoom] = useState(null)

  useEffect(() => {
    fetch(`${api}/study`).then(r => { if (!r.ok) throw new Error(r.status); return r.json() }).then(setD).catch(() => setErr(true))
  }, [api, attempt])

  if (err) return (
    <div className="card">
      <p className="cyc-warn"><AlertCircle size={13} /> Could not reach the backend at {api}. Start the app with run.bat (or start the backend), then retry.</p>
      <button className="btn-report" onClick={() => { setErr(false); setAttempt(a => a + 1) }}>Retry</button>
    </div>
  )
  if (!d) return <div className="card se-load"><Loader2 size={22} className="spin" /></div>

  const seg = d.segmentation, tim = d.phase_timing, cnt = d.counts, nf = d.noise_floor, vr = d.variability
  const ag = d.agreement || []
  const ef = ag.find(r => r.variant === 'R2+1D' && r.quantity === 'EF_R2+1D_5clip_mean')
  const efC = ag.find(r => r.variant === 'R2+1D' && r.quantity === 'EF_R2+1D_centre_clip')
  const rows = ag.filter(r => r.variant === variant)
  const final = d.n_test_videos >= 300
  const nfBars = nf ? [
    ['Observed (original video)', nf.sv_cv_base], ['+ pixel noise', nf.noise_sv_cv], ['+ 1-px shift', nf.shift_sv_cv], ['+ 5% gain', nf.gain_sv_cv],
  ].filter(b => b[1] != null) : []
  const nfMax = Math.max(...nfBars.map(b => b[1]), 1)

  return (
    <div className="res-stack se">
      <div className="card">
        <p className="lbl">Validation study · held-out EchoNet-Dynamic test split</p>
        <p className={`se-banner ${final ? 'ok' : 'prov'}`}>
          {final ? `Final run: ${d.n_test_videos} test videos` : `Provisional: ${d.n_test_videos} test videos so far (target 300)`}
          {cnt && ` · ${cnt.beats_used} usable cardiac cycles`}
        </p>
        <div className="metrics">
          <Tile k="LVEF error (MAE)" v={ef ? `${n(ef.MAE, 1)} pts` : '—'} s={ef ? `r ${n(ef.r)} · R(2+1)D, 5 clips` : null} />
          <Tile k="Segmentation Dice" v={seg ? `${n(seg.dice_ED_mean, 3)} / ${n(seg.dice_ES_mean, 3)}` : '—'} s="end-diastole / end-systole" />
          <Tile k="ES timing error" v={tim ? `${n(tim.es_err?.median_ms, 0)} ms` : '—'} s={tim ? `median · ${n(100 * tim.es_err?.within_2_frames, 0)}% within 2 frames` : null} />
          <Tile k="SV error (MAE)" v={rows.find(r => r.quantity === 'SV') ? `${n(rows.find(r => r.quantity === 'SV').MAE, 1)} mL` : '—'} s="calibrated disks vs clinical reference" />
        </div>
      </div>

      <div className="card">
        <div className="frames-hdr">
          <p className="lbl" style={{ marginBottom: 0 }}>Agreement with the clinical reference</p>
          <div className="se-pills">
            {VARIANTS.map(([k, label]) => (
              <button key={k} className={variant === k ? 'on' : ''} onClick={() => setVariant(k)}>{label}</button>
            ))}
          </div>
        </div>
        <div className="se-scroll">
          <table className="cyc-table se-table">
            <thead><tr><th>Quantity</th><th>n</th><th>MAE</th><th>RMSE</th><th>r (95% CI)</th><th>Bias (95% CI)</th><th>95% limits of agreement</th><th>ICC(2,1) (95% CI)</th></tr></thead>
            <tbody>
              {[['LVEF · R(2+1)D 5 clips', '%', ef], ['LVEF · R(2+1)D centre clip', '%', efC]].filter(r => r[2]).map(([lab, u, r]) => (
                <tr key={lab} className="se-ef"><td>{lab}</td><td>{r.n}</td><td>{n(r.MAE, 1)} {u}</td><td>{n(r.RMSE, 1)}</td><td>{ci(r.r, r.r_lo, r.r_hi)}</td><td>{ci(r.bias, r.bias_lo, r.bias_hi, 1)}</td><td>{n(r.LoA_low, 1)} to {n(r.LoA_high, 1)}</td><td>{ci(r.ICC21, r.ICC21_lo, r.ICC21_hi)}</td></tr>
              ))}
              {rows.map(r => (
                <tr key={r.quantity}><td>{QUANT[r.quantity]?.[0] || r.quantity}</td><td>{r.n}</td><td>{n(r.MAE, 1)} {QUANT[r.quantity]?.[1]}</td><td>{n(r.RMSE, 1)}</td><td>{ci(r.r, r.r_lo, r.r_hi)}</td><td>{ci(r.bias, r.bias_lo, r.bias_hi, 1)}</td><td>{n(r.LoA_low, 1)} to {n(r.LoA_high, 1)}</td><td>{ci(r.ICC21, r.ICC21_lo, r.ICC21_hi)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="note-amber">
          <AlertCircle size={13} style={{ flexShrink: 0 }} />
          <span>Reference volumes are clinical biplane values; ours are single-plane from one view with a single pixel-to-mL scale, so a systematic difference is expected. Bootstrap CIs resample videos; beats are nested within video.</span>
        </div>
      </div>

      {nfBars.length > 0 && (
        <div className="card">
          <p className="lbl">Is beat-to-beat SV variability real?</p>
          <p className="se-sub" style={{ marginBottom: '0.8rem' }}>
            Median within-video SV variability (CV %) of the original video, and after tiny perturbations that cannot change physiology.
            The closer the bars, the more of the variability is measurement noise.
          </p>
          {nfBars.map(([k, v]) => (
            <div key={k} className="se-bar"><span>{k}</span><i style={{ width: `${(v / nfMax) * 100}%` }} /><b>{n(v, 1)} %</b></div>
          ))}
          {vr && <p className="se-sub" style={{ marginTop: '0.7rem' }}>
            Across test videos: median SV CV {n(vr.sv_cv_median, 1)} %{vr.spearman_svcv_vs_rrcv != null && <> · correlation with RR-interval irregularity ρ = {n(vr.spearman_svcv_vs_rrcv)} (p = {n(vr.spearman_p, 3)})</>}.
          </p>}
        </div>
      )}

      {d.efficiency && (
        <div className="card">
          <p className="lbl">Computational cost · CPU, one sample</p>
          <div className="se-scroll">
            <table className="cyc-table se-table">
              <thead><tr><th>Model</th><th>Task</th><th>Parameters</th><th>Size (fp32)</th><th>GMACs</th><th>Latency</th></tr></thead>
              <tbody>
                {d.efficiency.map(r => (
                  <tr key={r.model}><td>{r.model}</td><td>{r.task === 'seg' ? 'segmentation (1 frame)' : 'EF (1 clip)'}</td><td>{n(r.params_M, 1)} M</td><td>{n(r.size_MB_fp32, 0)} MB</td><td>{n(r.GMACs, 1)}</td><td>{n(r.latency_ms_median, 0)} ms</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="se-sub" style={{ marginTop: '0.6rem' }}>Comparators marked untrained were profiled for cost only; their accuracy was not evaluated.</p>
        </div>
      )}

      {d.figures?.length > 0 && (
        <div className="card">
          <p className="lbl">Figures</p>
          <div className="se-figs">
            {d.figures.map(f => (
              <button key={f.url} className="se-fig" onClick={() => setZoom(f)}>
                <img src={`${api}${f.url}`} alt={f.title} loading="lazy" />
                <span><b>{f.title}</b>{f.caption}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {zoom && (
        <div className="lb-overlay" onClick={() => setZoom(null)}>
          <div className="lb-content" style={{ maxWidth: 1200 }} onClick={e => e.stopPropagation()}>
            <img src={`${api}${zoom.url}`} alt={zoom.title} className="lb-img" style={{ background: '#fff' }} />
            <p className="lb-count">{zoom.title} — {zoom.caption}</p>
            <button className="lb-close" onClick={() => setZoom(null)}><X size={22} /></button>
          </div>
        </div>
      )}
    </div>
  )
}
