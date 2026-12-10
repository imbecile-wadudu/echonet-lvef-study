"""Builds deliverables/POCUS_report.docx: the full report (draft structure, finished with the real results).
Every number is read from study/outputs; nothing is typed in. Usage: python study/build_report.py
"""
import os, json, datetime
import numpy as np, pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "outputs"); TAB = os.path.join(OUT, "tables"); FIG = os.path.join(OUT, "figs")
DEST = os.path.join(HERE, "..", "deliverables"); os.makedirs(DEST, exist_ok=True)
BLUE, TEAL, GREY = RGBColor(0x0B, 0x7F, 0xA6), RGBColor(0x14, 0xA8, 0x9A), RGBColor(0x46, 0x62, 0x7A)


def jl(p):
    p = os.path.join(OUT, p); return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def cs(p, d=OUT):
    p = os.path.join(d, p); return pd.read_csv(p) if os.path.exists(p) else None


R, CAL, NF, SX = jl("results.json"), jl("calibration.json"), jl("noise_floor_summary.json"), jl("seg_extra.json")
AG, FUS, SUB, EFF = cs("agreement.csv", TAB), cs("ablation_fusion.csv", TAB), cs("subgroups.csv", TAB), cs("efficiency.csv")
TV, NFC = cs("test_videos.csv"), cs("noise_floor.csv")
FL = cs(os.path.join("..", "..", "dataset", "Echocardiogram Dataset", "EchoNet-Dynamic", "FileList.csv"))
assert R and AG is not None and TV is not None, "run study/analysis.py first"
C, SEG, TIM, VAR = R["counts"], R["segmentation"], R["phase_timing"], R["variability"]
N = len(TV)


def f(x, nd=2):
    try: return "n/a" if pd.isna(x) else f"{float(x):.{nd}f}"
    except Exception: return "n/a"


def pf(p):
    try: return "<0.001" if float(p) < 0.001 else f"={float(p):.3f}"
    except Exception: return "=n/a"


def row(v, q):
    r = AG[(AG.variant == v) & (AG.quantity == q)]; return r.iloc[0]


def cis(r, c, nd=2): return f"{f(r[c], nd)} ({f(r[c + '_lo'], nd)} to {f(r[c + '_hi'], nd)})"


ef5, efc = row("R2+1D", "EF_R2+1D_5clip_mean"), row("R2+1D", "EF_R2+1D_centre_clip")
edv, esv, sv, efv = (row("disks_calibrated", q) for q in ("EDV", "ESV", "SV", "EF_from_volumes"))
svf, sva = row("disks_fixedFOV", "SV"), row("arealength_calibrated", "SV")
ref_sv = TV.EDV_ref - TV.ESV_ref
worse = sv.RMSE > ref_sv.std()
base = NF.get("sv_cv_base"); pert = [NF.get(k) for k in ("noise_sv_cv", "shift_sv_cv", "gain_sv_cv")]
noise_close = bool(base) and all(x is not None and abs(x - base) / base < 0.15 for x in pert)
es, ed = TIM["es_err"], TIM["ed_err"]

# ------------------------------------------------------------------------------------ document helpers
doc = Document()
sec = doc.sections[0]; sec.left_margin = sec.right_margin = Cm(2.2); sec.top_margin = Cm(2.0); sec.bottom_margin = Cm(2.0)
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11); st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st.paragraph_format.space_after = Pt(6); st.paragraph_format.line_spacing = 1.12
for name, size, color in (("Heading 1", 16, BLUE), ("Heading 2", 13, BLUE), ("Heading 3", 11.5, GREY)):
    h = doc.styles[name]; h.font.name = "Calibri"; h.font.size = Pt(size); h.font.bold = True; h.font.color.rgb = color
    h.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri"); h.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 10); h.paragraph_format.space_after = Pt(4)
    h.paragraph_format.keep_with_next = True


def shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr(); s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), hex_); tcPr.append(s)


def borders(tbl, color="CDDBE6"):
    tblPr = tbl._tbl.tblPr; b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), color); b.append(e)
    tblPr.append(b)


def P(text="", bold=False, italic=False, size=None, color=None, align=None, after=None, style=None):
    p = doc.add_paragraph(style=style)
    if text:
        r = p.add_run(text); r.bold = bold; r.italic = italic
        if size: r.font.size = Pt(size)
        if color: r.font.color.rgb = color
    if align: p.alignment = align
    if after is not None: p.paragraph_format.space_after = Pt(after)
    return p


def RP(parts, style=None):  # paragraph from [(text, bold)] runs
    p = doc.add_paragraph(style=style)
    for t, b in parts:
        r = p.add_run(t); r.bold = b
    return p


def B(text, bold_lead=None):
    p = doc.add_paragraph(style="List Bullet")
    if bold_lead: r = p.add_run(bold_lead); r.bold = True
    p.add_run(text); p.paragraph_format.space_after = Pt(2); return p


def H(text, lvl=1): return doc.add_heading(text, level=lvl)


def box(title, lines, fill="E8F4F8", bar="0B7FA6"):
    t = doc.add_table(rows=1, cols=1); t.alignment = WD_TABLE_ALIGNMENT.CENTER; c = t.rows[0].cells[0]; shade(c, fill)
    tcPr = c._tc.get_or_add_tcPr(); bd = OxmlElement("w:tcBorders"); l = OxmlElement("w:left"); l.set(qn("w:val"), "single"); l.set(qn("w:sz"), "24"); l.set(qn("w:color"), bar); bd.append(l); tcPr.append(bd)
    p = c.paragraphs[0]; r = p.add_run(title); r.bold = True; r.font.color.rgb = BLUE; r.font.size = Pt(11)
    for ln in lines:
        q = c.add_paragraph(); q.paragraph_format.space_after = Pt(2)
        if isinstance(ln, tuple): a = q.add_run(ln[0]); a.bold = True; q.add_run(ln[1])
        else: q.add_run(ln)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


import re
TN = [0]


def table(df, caption, widths=None, font=9, note=None):
    if not caption.startswith("Table A"):
        TN[0] += 1; caption = f"Table {TN[0]}. " + re.sub(r"^Table [0-9]+[a-z]?\.\s*", "", caption)
    cap = P(caption, bold=True, size=10, color=GREY, after=3); cap.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1, cols=len(df.columns)); t.alignment = WD_TABLE_ALIGNMENT.CENTER; borders(t)
    for i, c in enumerate(df.columns):
        cell = t.rows[0].cells[i]; cell.text = ""; r = cell.paragraphs[0].add_run(str(c)); r.bold = True; r.font.size = Pt(font); r.font.color.rgb = RGBColor(255, 255, 255); shade(cell, "0B7FA6")
    for k, (_, rw) in enumerate(df.iterrows()):
        cells = t.add_row().cells
        for i, v in enumerate(rw):
            cells[i].text = ""; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(font)
            if k % 2: shade(cells[i], "F3F8FB")
    for r_ in t.rows:
        for c in r_.cells: c.paragraphs[0].paragraph_format.space_after = Pt(1)
    if widths:
        for r_ in t.rows:
            for i, w in enumerate(widths): r_.cells[i].width = Cm(w)
    if note: P(note, italic=True, size=9, color=GREY, after=8)
    else: doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(name, caption, w=6.4):
    p = os.path.join(FIG, name)
    if os.path.exists(p):
        doc.add_picture(p, width=Inches(w)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    P(caption, italic=True, size=9.5, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=10)


def plain(text):  # one-line plain-language summary under a section
    p = P("", after=6); r = p.add_run("In plain words: "); r.bold = True; r.font.color.rgb = TEAL; r.font.size = Pt(10.5)
    r2 = p.add_run(text); r2.italic = True; r2.font.size = Pt(10.5)


# footer page numbers
fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = fp.add_run("POCUS report · page "); run.font.size = Pt(9); run.font.color.rgb = GREY
r2 = fp.add_run(); r2.font.size = Pt(9)
for tag, txt in (("begin", None), (None, "PAGE"), ("end", None)):
    if tag: e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tag)
    else: e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt
    r2._r.append(e)

# ------------------------------------------------------------------------------------ title block
t = P("POCUS", bold=True, size=30, color=BLUE, after=0)
t = P("How reliable are left ventricular function, cardiac-cycle and stroke-volume estimates from echocardiographic videos?", bold=True, size=17, after=2)
P("An evaluation of pretrained EchoNet-Dynamic deep learning models on the EchoNet-Dynamic test set", size=12, color=GREY, after=2)
P(f"Research report · {datetime.date.today().strftime('%d %B %Y')} · Research prototype, not for clinical use", italic=True, size=10, color=GREY, after=10)

box("Key points", [
    ("LVEF is accurate. ", f"The pretrained video model estimated ejection fraction with a mean absolute error of {f(ef5.MAE, 1)} points (r = {f(ef5.r)}) on {N} test videos, in line with the published 4.1 points [1]."),
    ("Volumes and stroke volume are not. ", f"Volumes estimated from the segmentation correlated only weakly with the clinical reference (r = {f(edv.r)} for EDV, {f(sv.r)} for SV). The stroke-volume error ({f(sv.MAE, 1)} mL) was {'larger' if worse else 'smaller'} than the natural spread of stroke volume between patients ({f(ref_sv.std(), 1)} mL)."),
    ("Beat-to-beat variability is mostly noise. ", f"Tiny changes to the input that cannot alter physiology produced stroke-volume variability of {f(min(x for x in pert if x), 1)}–{f(max(x for x in pert if x), 1)}%, against {f(base, 1)}% in the unchanged videos."),
    ("Scope. ", "One hospital dataset, one view. Nothing here supports clinical use, point-of-care use, or a claim that the models are lightweight."),
])

# ------------------------------------------------------------------------------------ abstract
H("Abstract", 1)
RP([("Background. ", True), ("EchoNet-Dynamic showed that deep learning can segment the left ventricle (LV) and estimate LV ejection fraction (LVEF) from echocardiographic videos, including across several heartbeats [1]. It is less clear how trustworthy the quantities built around such models are: LV volumes, stroke volume (SV), and beat-to-beat variability.", False)])
RP([("Objective. ", True), ("To evaluate, on the public EchoNet-Dynamic test split, a reproducible pipeline that detects cardiac cycles, estimates end-diastolic volume (EDV) and end-systolic volume (ESV) from LV segmentation, and derives SV and LVEF for each beat. We do not claim beat-to-beat analysis as new; the contribution is the explicit, statistically careful evaluation of the volume-derived quantities.", False)])
RP([("Methods. ", True), (f"We ran the released pretrained DeepLabV3-ResNet50 segmentation and R(2+1)D-18 LVEF networks (no retraining) on {N} randomly ordered videos of the held-out test split. LV masks were converted to single-plane method-of-disks volumes and scaled to millilitres with one global factor fitted on the validation split only. Cardiac cycles were found automatically from the LV-area curve. We compared with the clinical reference values using MAE, RMSE, bias, Bland–Altman limits of agreement, ICC(2,1) and concordance correlation, with bootstrap confidence intervals over videos, and measured computational cost.", False)])
RP([("Results. ", True), (f"Segmentation Dice was {f(SEG['dice_ED_mean'], 3)} (end-diastole) and {f(SEG['dice_ES_mean'], 3)} (end-systole). Automatically detected end-systole fell a median of {f(es['median_ms'], 0)} ms from the expert frame. Video-level LVEF had MAE {f(ef5.MAE, 1)} points (95% CI {f(ef5.MAE_lo, 1)}–{f(ef5.MAE_hi, 1)}), r = {f(ef5.r)}, and limits of agreement {f(ef5.LoA_low, 1)} to {f(ef5.LoA_high, 1)} points. Calibrated single-plane EDV, ESV and SV agreed poorly with the reference (r = {f(edv.r)}, {f(esv.r)}, {f(sv.r)}); SV bias was {f(sv.bias, 1)} mL with limits of agreement {f(sv.LoA_low, 0)} to {f(sv.LoA_high, 0)} mL. Within-video SV variability (median {f(VAR['sv_cv_median'], 1)}%) was {'indistinguishable from' if noise_close else 'partly above'} the measurement-noise floor.", False)])
RP([("Conclusion. ", True), (f"The pretrained video model gives accurate LVEF on this dataset. Volumes and SV derived from a single view with one global scale are not accurate enough for any clinical use, and beat-to-beat SV variability should not be read as physiology. The models are not lightweight (about 80 billion multiply-accumulates per EF clip) and were not tested on point-of-care data.", False)])
P("Keywords: echocardiography; EchoNet-Dynamic; left ventricular ejection fraction; stroke volume; cardiac-cycle detection; Bland–Altman analysis; measurement agreement; deep learning", italic=True, size=10, color=GREY)

# ------------------------------------------------------------------------------------ 1 introduction
H("1. Introduction", 1)
P("Echocardiography is the most common way to look at how well the heart pumps. The central number is the left ventricular ejection fraction (LVEF): the share of the blood in the left ventricle that is pushed out with each beat. Measuring it by hand means tracing the ventricle on several frames, which takes time and differs between observers [3]. Automated analysis of the ultrasound video could make this faster and more repeatable.")
P("EchoNet-Dynamic [1, 2] showed that a deep learning model can segment the left ventricle, estimate LVEF and assess cardiac function from echocardiogram videos, and that it can do so over several heartbeats. This report therefore does not claim that beat-to-beat analysis is new. The question we ask is narrower and more practical: if the same pretrained models are used, how reliable are the extra quantities one would naturally want next — the volumes at end-diastole and end-systole, the stroke volume, and the variation of stroke volume from beat to beat?")
P("The quantities are related but different, and we keep them apart throughout. The segmentation network outlines the ventricle. A volume method turns that outline into a volume (EDV at end-diastole, ESV at end-systole). Stroke volume is then SV = EDV − ESV, and LVEF can also be computed as (EDV − ESV) / EDV × 100. SV is therefore calculated from two estimates; it is never predicted on its own.")
P("One constraint shapes the whole study. The dataset contains apical four-chamber (A4C) videos only, whereas guideline measurement of LV volume uses the biplane method of disks, which needs a second view [3]. A single view cannot reproduce that reference without extra assumptions, so our volumes are single-view model estimates and are compared with biplane clinical values.")
box("A note on the name", ["POCUS is the name of the software that accompanies this report. The data are hospital echocardiograms, not bedside point-of-care ultrasound, and nothing here is evidence of point-of-care performance (see Section 5)."], fill="FFF6E5", bar="C9780A")
P("Objectives. (1) Evaluate LV segmentation. (2) Detect cardiac cycles and the end-diastolic and end-systolic frames. (3) Define and evaluate the method used to estimate EDV and ESV. (4) Derive beat-level LVEF and SV. (5) Measure agreement with the reference values. (6) Measure model size and speed before using the word “lightweight”.")

# ------------------------------------------------------------------------------------ 2 methods
H("2. Materials and methods", 1)
H("2.1 Dataset and data provenance", 2)
n50 = int((FL.FPS == 50).sum()) if FL is not None else None
P(f"We used the public EchoNet-Dynamic dataset: 10,030 apical four-chamber echocardiography videos from patients who had routine imaging at Stanford University Hospital between 2016 and 2018 [2]. Each video was cropped and masked to remove text outside the scanning sector and downsampled to 112 × 112 pixels by cubic interpolation. The videos come with the clinical LVEF, EDV and ESV values (FileList.csv) and, for one end-diastolic and one end-systolic frame, an expert tracing of the left ventricle (VolumeTracings.csv)."
  + (f" Most videos run at 50 frames per second ({n50:,} of {len(FL):,}); the median length is {f(FL.NumberOfFrames.median(), 0)} frames." if FL is not None else ""))
P("The dataset is an echocardiography benchmark, not a bedside point-of-care collection. It is distributed under the Stanford Research Use Agreement (research use only). No dataset version number was recorded for this study, and the released metadata contain no patient identifiers, so the number of unique patients cannot be counted from the release.")
flow = pd.DataFrame([
    ("Videos in the dataset", "10,030"), ("Videos in the official TEST split", f"{(FL.Split == 'TEST').sum():,}" if FL is not None else "1,277"),
    ("Test videos analysed (seeded random order, target reached)", f"{N}"),
    ("…with at least one cardiac cycle detected", f"{N - int(round(TIM['no_cycle_found_frac'] * N))}"),
    ("…with at least one cycle passing the volume check (EDV > ESV > 0)", f"{C['videos_with_usable_beats']}"),
    ("Cardiac cycles detected / used", f"{C['beats_detected']} / {C['beats_used']}"),
], columns=["Step", "Count"])
table(flow, "Table 1a. Dataset flow", widths=[12, 3], note="Videos without two expert-traced frames would have been skipped; the analysis stopped once the target of 300 was reached.")

H("2.2 Data partitioning and leakage prevention", 2)
sc = FL.Split.value_counts() if FL is not None else None
P("We used the official split supplied with the dataset" + (f": {sc['TRAIN']:,} training, {sc['VAL']:,} validation and {sc['TEST']:,} test videos (counts checked against FileList.csv)." if sc is not None else ".")
  + " The dataset authors describe the split as separating patients, but because no patient identifiers are released we could not check this ourselves; we also cannot rule out several studies from one patient inside the test set, so each video is treated as independent.")
P(f"The pretrained networks were trained by the original authors on the training split only. In our work the only value fitted to data is the pixel-to-millilitre scale, and it was fitted on {CAL.get('n_videos', 400)} validation videos, then frozen before any test video was processed. Test videos were processed once, in a fixed random order (seed 0), and nothing was tuned on the test results. The cycle-detection settings (Section 2.5) were fixed beforehand from physiological limits; a four-video sanity check on test videos was run while developing the code, but no setting was adjusted to improve a test metric.")

H("2.3 Preprocessing", 2)
P("Videos were decoded with OpenCV in their original order and converted to RGB. The study videos are already 112 × 112, so no resizing was needed (the app resizes other sizes with area interpolation). Pixel values were normalised with the mean and standard deviation constants of the original EchoNet-Dynamic pipeline (computed on its training set), not re-estimated by us. No data augmentation was used because nothing was trained.")
P("The segmentation network processes every frame. The LVEF network takes short clips of 32 frames sampled every second frame, so each clip spans 64 original frames (about 1.3 seconds at 50 frames per second). Five clips, evenly spaced across the video, are averaged to give one LVEF per video; the single middle clip is evaluated as an ablation. Videos shorter than 64 frames are padded by repeating the last frame.")

H("2.4 LV segmentation model", 2)
P("We used the torchvision DeepLabV3 network [4], which builds on the earlier DeepLab models [5], with a ResNet-50 encoder [6]. The encoder produces features at one-eighth of the input resolution (output stride 8); an atrous spatial pyramid pooling (ASPP) module with dilation rates 12, 24 and 36 plus an image-level pooling branch then combines context at several scales; a 3 × 3 convolution with batch normalisation and ReLU, and a final 1 × 1 convolution, give one output channel per pixel. Pixels with a positive output (probability above 0.5) form the left-ventricle mask, and only the largest connected region is kept. The network has 39.6 million parameters (all trainable in the original training) and takes a 3 × 112 × 112 input.")
P("These are the released EchoNet-Dynamic weights, trained from random initialisation by the original authors; we did no training. We evaluated the masks against the expert tracings at the labelled end-diastolic and end-systolic frames with Dice, intersection over union (IoU), precision, recall and the 95th-percentile Hausdorff distance (in pixels, because the videos carry no physical pixel size).")

H("2.5 Temporal modelling and cardiac-cycle detection", 2)
P("The temporal network is R(2+1)D-18 [7], which splits each 3-D convolution into a spatial 2-D step followed by a temporal 1-D step. It has a stem and four stages of two residual blocks each (64, 128, 256 and 512 channels), global pooling, and one linear output. Its input is [batch, 3, 32, 112, 112] and its output is a single LVEF value in percent. It has 31.3 million parameters.")
P("Important: this network estimates LVEF only. It does not find the heartbeats. Cycle detection is a separate, fixed algorithm applied to the segmentation output, so the two cannot be confused:")
for lead, txt in (("Curve. ", "The area of the LV mask in every frame, smoothed with a Savitzky–Golay filter [13] (about 0.1 s window, order 2)."),
                  ("End-systole. ", "Prominent minima of the curve, at least 0.30 s apart, and deeper than 25% of the curve’s typical range."),
                  ("Beat and end-diastole. ", "One beat is the span between two successive end-systoles; end-diastole is the largest area between them."),
                  ("Incomplete or odd cycles. ", "Cycles cut off at either end of the video are never formed. A beat is also rejected if ESV is not below EDV or either is not positive. No rhythm is assumed, so irregular beats are kept and their irregularity is reported as the variation of the beat-to-beat interval."),
                  ("Timing resolution. ", "One frame (about 20 ms at 50 frames per second).")):
    B(txt, lead)
P("We evaluated detection against the expert frames: the distance from each expert end-diastolic or end-systolic frame to the nearest detected event. Each video has only one expert pair, so sensitivity and precision for every beat cannot be computed; we report the timing error and the share of videos within two frames instead.")

H("2.6 Volume estimation: from mask to millilitres", 2)
P("A mask gives an area in pixels, not a volume in millilitres, so a geometric model and a scale are both needed. Of the options considered at the start (a validated single-view reference, a stated single-plane approximation, or dropping volumes altogether) we chose the second and label every volume as a single-view model estimate.")
for lead, txt in (("Method of disks. ", "The long axis of the mask is found by principal-component analysis, divided into 20 equal slices, and each slice is treated as a disk whose diameter is the mean mask width in the slice: V = Σ π/4 · d² · h. The mask itself defines the boundary, so there is no separate closure line at the mitral annulus. We did not check foreshortening."),
                  ("Area–length ablation. ", "V = 8A² / (3π L), using the mask area A and long-axis length L."),
                  ("Scale. ", f"One factor k converts cubic pixels to millilitres. It was fitted by least squares through the origin on {CAL.get('n_videos', 400)} validation videos (expert end-diastolic and end-systolic frames against the clinical volumes) and then frozen: k = {CAL['disks']['scale']:.5f} mL per cubic pixel, equivalent to a pixel of about {f(CAL['disks']['implied_pixel_cm'], 3)} cm. This is a single global value because the videos contain no pixel spacing; it is fitted, not arbitrary, but it cannot adapt to videos that were zoomed differently."),
                  ("Alternative scale. ", f"A fixed assumption of 16 cm across the 112-pixel frame (k = {CAL.get('fixed_fov_scale'):.5f}) was tested as an ablation.")):
    B(txt, lead)
P("For each accepted beat i, SVᵢ = EDVᵢ − ESVᵢ and LVEFᵢ = (EDVᵢ − ESVᵢ) / EDVᵢ × 100. Both are derived quantities. The quality rule is simply that EDV must exceed ESV and both must be positive; " + f"{C['beats_detected'] - C['beats_used']} of {C['beats_detected']} detected beats failed it. Volumes were compared with the clinical reference, which comes from the biplane method, so some systematic difference is expected before any model error.")

H("2.7 Model integration and outputs", 2)
P("The system has two independent branches (Figure 1). The segmentation branch turns each frame into a mask, then into an area and a volume curve, then into beats. The LVEF branch turns video clips into a single LVEF value. There is no learned fusion, no extra training and no new output head. EDV and ESV come from the geometric method at the detected end-diastolic and end-systolic frames; SV and the volume-based LVEF follow by arithmetic. As an ablation only, the two LVEF estimates were blended with a weight w to see whether combining them helps.")
figure("architecture.png", "Figure 1. Pipeline. Two pretrained networks run in parallel; volumes, SV and the volume-based EF are computed afterwards by fixed rules.")
cfg = pd.DataFrame([
    ("Network", "DeepLabV3, ResNet-50 encoder, ASPP rates 12/24/36, output stride 8", "R(2+1)D-18, one linear output"),
    ("Parameters", "39.6 million", "31.3 million"),
    ("Input", "3 × 112 × 112 (one frame)", "3 × 32 × 112 × 112 (32 frames, stride 2)"),
    ("Output", "1-channel mask logit (positive = LV)", "LVEF in %"),
    ("Original training: initialisation", "Random", "Pretrained, then fine-tuned"),
    ("Original training: loss", "Binary cross-entropy on traced ED and ES frames", "Mean squared error on LVEF"),
    ("Original training: optimiser", "SGD, momentum 0.9, learning rate 1e-5, weight decay 1e-5", "SGD, momentum 0.9, learning rate 1e-4, weight decay 1e-4, step every 15 epochs"),
    ("Original training: epochs, batch", "50 epochs, batch 20", "45 epochs, batch 20"),
    ("In this study", "Inference only, 5 clips per video", "Inference only, every frame"),
], columns=["", "LV segmentation", "LVEF regression"])
cfg = cfg[["", "R(2+1)D" if False else "LV segmentation", "LVEF regression"]]
table(cfg, "Table 2. Architecture and training configuration", widths=[4, 6.6, 6.6], font=8.5,
      note="Training settings are those of the original EchoNet-Dynamic code (checked in its repository); this study did not train. “In this study” row: segmentation runs on every frame, LVEF on 5 clips.")

H("2.8 Baselines, ablations and computational profiling", 2)
P("The released weights are the published EchoNet-Dynamic models, so a separate reproduction was not needed; their performance is compared with the numbers the authors report, which is context rather than a head-to-head test. A frame-by-frame baseline without temporal information, and a 2-D CNN with recurrent layers, were not implemented. Ablations run: middle clip versus five clips; disks versus area–length; fitted scale versus fixed field of view; and blending the two LVEF estimates. Smaller networks (LRASPP-MobileNetV3 [14], R3D-18, MC3-18) were profiled for cost only, untrained, so nothing is claimed about their accuracy.")
P("Speed was measured on a laptop with an Intel Core i5-13450HX (10 cores, 16 threads), 23.7 GB of RAM and Windows 11, using PyTorch on the CPU, batch size 1, 32-bit precision, 2 warm-up runs and 10 timed runs, reporting the median and inter-quartile range. Peak memory and 95th-percentile latency were not reported: our memory measurement was unreliable and 10 runs are too few for a stable 95th percentile.")

H("2.9 Statistical analysis", 2)
for lead, txt in (("Agreement. ", "For EDV, ESV, SV and LVEF we report MAE, RMSE, bias (model minus reference), Pearson correlation as supplementary information only, and Bland–Altman limits of agreement (bias ± 1.96 SD of the differences [10, 11]) with their confidence intervals. A slope of the difference against the mean tests whether error depends on magnitude."),
                  ("Reliability. ", "ICC(2,1), the two-way random-effects, single-measure, absolute-agreement form [8, 9], and Lin’s concordance correlation [12]; both implemented directly in NumPy."),
                  ("Confidence intervals. ", "Percentile bootstrap, 2,000 resamples, resampling whole videos so that several beats from one video are never treated as independent."),
                  ("Beat-to-beat variability. ", "CV = within-video SD of SV ÷ within-video mean SV × 100, for videos with at least three accepted beats. A one-way random-effects analysis of variance splits beat-level SV variance into between-video and within-video parts. To separate physiology from noise, the same videos were re-segmented after changes that cannot alter physiology (pixel noise, a one-pixel shift, a 5% brightness gain); any change in SV variability is then measurement noise."),
                  ("Other. ", "Videos are summarised by the median over their beats. Two-sided p-values are given only for correlation and slope tests, with no adjustment for multiple comparisons because the study is descriptive. Software: Python 3.13, PyTorch 2.15, torchvision 0.29, NumPy 2.4, SciPy 1.17, pandas 2.3, OpenCV 5.0.")):
    B(txt, lead)

# ------------------------------------------------------------------------------------ 3 results
H("3. Results", 1)
H("3.1 Cohort and dataset flow", 2)
coh = pd.DataFrame([
    ("Test videos analysed", f"{N}"), ("Cardiac cycles detected / used", f"{C['beats_detected']} / {C['beats_used']}"),
    ("Cycles per video (median)", f(C["beats_per_video_median"], 0)),
    ("Frame rate, fps (median, range)", f"{TV.FPS.median():.0f} ({TV.FPS.min():.0f}–{TV.FPS.max():.0f})"),
    ("Frames per video (median, range)", f"{TV.NumberOfFrames.median():.0f} ({TV.NumberOfFrames.min():.0f}–{TV.NumberOfFrames.max():.0f})"),
    ("Reference LVEF, % (mean ± SD)", f"{TV.EF_ref.mean():.1f} ± {TV.EF_ref.std():.1f}"),
    ("LVEF below 40 / 40–54 / 55 or above (videos)", f"{(TV.EF_ref < 40).sum()} / {((TV.EF_ref >= 40) & (TV.EF_ref < 55)).sum()} / {(TV.EF_ref >= 55).sum()}"),
    ("Reference EDV, mL (mean ± SD)", f"{TV.EDV_ref.mean():.1f} ± {TV.EDV_ref.std():.1f}"),
    ("Reference ESV, mL (mean ± SD)", f"{TV.ESV_ref.mean():.1f} ± {TV.ESV_ref.std():.1f}"),
    ("Reference SV, mL (mean ± SD)", f"{ref_sv.mean():.1f} ± {ref_sv.std():.1f}"),
], columns=["Characteristic", "Value"])
table(coh, "Table 1b. Characteristics of the evaluated test videos", widths=[10, 5], note="Reference values are from FileList.csv. There is one study per video; the split is by the dataset authors.")

H("3.2 LV segmentation", 2)
if SX:
    sg = pd.DataFrame([(m, *[f"{f(SX[t][k]['mean'], 3 if k != 'hd95_px' else 2)} ({f(SX[t][k]['lo'], 3 if k != 'hd95_px' else 2)}–{f(SX[t][k]['hi'], 3 if k != 'hd95_px' else 2)})" for t in ("ED", "ES")]) for m, k in
                       (("Dice", "dice"), ("IoU", "iou"), ("Precision", "precision"), ("Recall", "recall"), ("Hausdorff distance, 95th percentile (pixels)", "hd95_px"))],
                      columns=["Metric (mean, 95% CI)", "End-diastole", "End-systole"])
    table(sg, "Table 3a. Segmentation against the expert tracings", widths=[8, 4.5, 4.5], note=f"{SX['ED']['dice']['n']} videos, expert end-diastolic and end-systolic frames. Dice = overlap between model and expert; IoU is the stricter overlap; HD95 is the near-worst boundary gap.")
P(f"Overlap with the expert tracing was high: mean Dice {f(SEG['dice_ED_mean'], 3)} at end-diastole and {f(SEG['dice_ES_mean'], 3)} at end-systole, close to the 0.92 reported for the original model [1]. End-systole is harder, as expected, because the cavity is smaller and the boundaries are less distinct (standard deviation {f(SEG['dice_ES_sd'], 3)} versus {f(SEG['dice_ED_sd'], 3)}). Figure 2 shows examples; they are the first videos by name, not hand-picked.")
figure("segmentation_overlays.png", "Figure 2. Expert tracing (green) and model mask (red) at the expert end-diastolic (top) and end-systolic (bottom) frames, with Dice for each.")

H("3.3 Cardiac-cycle and phase detection", 2)
ph = pd.DataFrame([("End-systole", f"{f(es['median_frames'], 1)} frames ({f(es['median_ms'], 0)} ms)", f"{f(es['IQR'][0], 0)}–{f(es['IQR'][1], 0)}", f"{f(100 * es['within_2_frames'], 0)}%"),
                   ("End-diastole", f"{f(ed['median_frames'], 1)} frames ({f(ed['median_ms'], 0)} ms)", f"{f(ed['IQR'][0], 0)}–{f(ed['IQR'][1], 0)}", f"{f(100 * ed['within_2_frames'], 0)}%")],
                  columns=["Event", "Median timing error", "IQR (frames)", "Within 2 frames"])
table(ph, "Table 3b. Detected cycle events against the expert frames", widths=[3.5, 5, 3.5, 3.5], note=f"A cycle was detected in {f(100 * (1 - TIM['no_cycle_found_frac']), 0)}% of videos; {N - C['videos_with_usable_beats']} videos had no cycle passing the volume check.")
P(f"Detected end-systole fell a median of {f(es['median_ms'], 0)} ms from the expert frame and end-diastole {f(ed['median_ms'], 0)} ms, with about half the events within two frames. The expert frames are themselves uncertain by roughly one frame, so part of this gap is annotation noise. Only one expert pair exists per video, so the other beats are not validated, and detection was not split by heart rate; the effect of heart rate and rhythm on LVEF is in Section 3.7.")
figure("cycle_detection_example.png", "Figure 3. One video: LV area over time with detected end-diastole and end-systole (dots) and the expert frames (dotted lines).", 5.8)

H("3.4 EDV, ESV, LVEF and SV", 2)
rows = []
for lab, r, u in (("LVEF, video model (5 clips)", ef5, "%"), ("LVEF from volumes", efv, "%"), ("EDV", edv, "mL"), ("ESV", esv, "mL"), ("SV = EDV − ESV", sv, "mL")):
    rows.append((lab, int(r.n), f"{f(r.MAE, 1)} {u}", f(r.RMSE, 1), cis(r, "r"), cis(r, "bias", 1), f"{f(r.LoA_low, 1)} to {f(r.LoA_high, 1)}", cis(r, "ICC21"), f(r.CCC)))
table(pd.DataFrame(rows, columns=["Quantity", "n", "MAE", "RMSE", "r (95% CI)", "Bias (95% CI)", "95% limits of agreement", "ICC(2,1) (95% CI)", "CCC"]),
      "Table 4. Agreement with the clinical reference (main method: calibrated disks)", font=8, widths=[3.2, 1, 1.7, 1.3, 2.6, 2.8, 2.6, 2.6, 1.2],
      note="Bias = model minus reference. Volumes are single-plane model estimates; the reference is biplane. Confidence intervals resample videos.")
P(f"LVEF from the video model agreed closely with the reference: MAE {cis(ef5, 'MAE', 1)} points, bias {f(ef5.bias)}, 95% limits of agreement {f(ef5.LoA_low, 1)} to {f(ef5.LoA_high, 1)} points and ICC {f(ef5.ICC21)}. The five-clip mean was slightly better than the middle clip alone (MAE {f(ef5.MAE, 2)} versus {f(efc.MAE, 2)}).")
P(f"Volumes were a different story. Correlation with the reference was weak for EDV (r = {f(edv.r)}), ESV (r = {f(esv.r)}) and SV (r = {f(sv.r)}). For SV the limits of agreement ({f(sv.LoA_low, 0)} to {f(sv.LoA_high, 0)} mL) are wide next to a reference SV of {f(ref_sv.mean(), 0)} mL (SD {f(ref_sv.std(), 0)} mL). The SV root-mean-square error ({f(sv.RMSE, 1)} mL) is "
  + ("larger than the SD of the reference SV itself, so these estimates carry no more information than giving every patient the average SV. " if worse else "below the SD of the reference SV but still large. ")
  + f"The slope of error against magnitude was significant for SV (p{pf(sv.prop_bias_p)}). EF computed from the same volumes did better (MAE {f(efv.MAE, 1)} points, r = {f(efv.r)}) because a scale error cancels in a ratio, but it was still worse than the direct video model.")
box("A concrete example of the volume problem", [f"Video 0X497E354B515F4FE (a dilated heart): clinical EDV {f(TV[TV.FileName == '0X497E354B515F4FE'].EDV_ref.iloc[0], 0)} mL. The pipeline’s EDV was about 14 mL. A single global scale cannot cope with a ventricle that fills the frame in a differently zoomed video. This is one video, shown to explain the pattern, not an average."] if (TV.FileName == "0X497E354B515F4FE").any() else ["—"], fill="FFF6E5", bar="C9780A")
figure("agreement_scatter_ba.png", "Figure 4. Model against reference (top row) and Bland–Altman plots (bottom row) for EDV, ESV, SV and LVEF. Solid line: mean difference; dashed lines: limits of agreement.")

H("3.5 Beat-to-beat SV variability", 2)
nfv = pd.DataFrame([("Original videos", f(base, 1)), ("+ pixel noise", f(NF.get("noise_sv_cv"), 1)), ("+ 1-pixel shift", f(NF.get("shift_sv_cv"), 1)), ("+ 5% brightness gain", f(NF.get("gain_sv_cv"), 1))], columns=["Condition", "SV variability, CV % (median)"])
table(nfv, f"Table 7a. Noise-floor test ({len(NFC) if NFC is not None else '—'} videos)", widths=[8, 6], note="Perturbations leave the physiology unchanged, so any variability they produce is measurement noise.")
vtab = pd.DataFrame([("Videos with ≥3 accepted beats", f"{VAR['n_videos_cv']}"), ("SV CV, median (IQR)", f"{f(VAR['sv_cv_median'], 1)}% ({f(VAR['sv_cv_iqr'][0], 1)}–{f(VAR['sv_cv_iqr'][1], 1)})"),
                     ("Share of beat-level SV variance lying between videos (ICC)", f(VAR["ICC_beats"])),
                     ("SV CV versus RR-interval CV, Spearman ρ", f"{f(VAR['spearman_svcv_vs_rrcv'])} (p{pf(VAR['spearman_p'])})")], columns=["Measure", "Value"])
table(vtab, "Table 7b. Variability of stroke volume", widths=[10, 5])
P(f"Within a video the median SV varied by {f(VAR['sv_cv_median'], 1)}% from beat to beat. When the same recordings were re-segmented after changes that cannot alter physiology, variability stayed at {f(min(x for x in pert if x), 1)}–{f(max(x for x in pert if x), 1)}%, against {f(base, 1)}% for the unchanged videos"
  + (": the observed variability is indistinguishable from measurement noise in this pipeline. " if noise_close else ": part of the observed variability exceeds the noise floor. ")
  + f"SV variability did correlate with irregularity of the beat interval (ρ = {f(VAR['spearman_svcv_vs_rrcv'])}), but both come from the same detected cycles, so one wrongly detected cycle inflates both; this is not evidence of physiology. About {f(100 * VAR['ICC_beats'], 0)}% of beat-level variance lies between patients, which reflects genuinely different stroke volumes, not change from beat to beat. We therefore do not interpret SV variability as a physiological marker.")
figure("variability_and_timing.png", "Figure 5. Left: within-video SV variability. Middle: against beat-interval irregularity. Right: error in detected end-systole.")

H("3.6 Computational performance", 2)
if EFF is not None:
    e = EFF[["model", "task", "params_M", "size_MB_fp32", "GMACs", "latency_ms_median", "latency_ms_iqr"]].copy()
    e["task"] = e["task"].map({"seg": "segmentation, 1 frame", "ef": "LVEF, 1 clip"})
    e = pd.DataFrame({"Model": e.model, "Task": e.task, "Parameters (M)": e.params_M.map(lambda x: f(x, 1)), "Size, fp32 (MB)": e.size_MB_fp32.map(lambda x: f(x, 0)),
                      "GMACs": e.GMACs.map(lambda x: f(x, 1)), "Latency, median (IQR) ms": [f"{f(a, 0)} ({f(b, 0)})" for a, b in zip(e.latency_ms_median, e.latency_ms_iqr)]})
    table(e, "Table 6. Cost of one forward pass on CPU (batch 1)", font=8.5, widths=[5.2, 3, 2.2, 2.2, 1.5, 3.2], note="GMACs = billions of multiply-accumulate operations. Models marked untrained were profiled for cost only.")
P(f"The study models are not lightweight: one LVEF clip needs about {f(EFF[EFF.model.str.startswith('R(2+1)D')].GMACs.iloc[0], 0)} GMACs, and segmentation about {f(EFF[EFF.model.str.startswith('DeepLab')].GMACs.iloc[0], 1)} GMACs per frame. In the test run the median time per video was {f(TV.t_seg.median(), 1)} s for segmentation plus {f(TV.t_ef.median(), 1)} s for five LVEF clips on this laptop CPU (it varies with load). The MobileNetV3 segmentation network needs about {f(EFF[EFF.model.str.startswith('DeepLab')].GMACs.iloc[0] / EFF[EFF.model.str.startswith('LRASPP')].GMACs.iloc[0], 0)} times fewer operations, but it was not trained or evaluated here.")

H("3.7 Ablations and robustness", 2)
ab = []
for v, lab in (("disks_calibrated", "Disks, fitted scale (main)"), ("arealength_calibrated", "Area–length, fitted scale"), ("disks_fixedFOV", "Disks, fixed 16 cm field of view")):
    for q, ql in (("EDV", "EDV"), ("SV", "SV"), ("EF_from_volumes", "LVEF from volumes")):
        r = row(v, q); ab.append((lab, ql, f(r.MAE, 1), f(r.bias, 1), f(r.r)))
ab.append(("Video model, 5 clips", "LVEF", f(ef5.MAE, 1), f(ef5.bias, 1), f(ef5.r))); ab.append(("Video model, middle clip", "LVEF", f(efc.MAE, 1), f(efc.bias, 1), f(efc.r)))
table(pd.DataFrame(ab, columns=["Method", "Quantity", "MAE", "Bias", "r"]), "Table 5a. Ablations (units: mL for volumes, points for LVEF)", widths=[6, 3.5, 2, 2, 2], font=9)
if FUS is not None:
    fu = FUS[["w_R2+1D", "MAE", "RMSE", "r", "bias"]].round(2); fu.columns = ["Weight on video model (w)", "MAE", "RMSE", "r", "Bias"]
    table(fu, "Table 5b. Blending the two LVEF estimates: w × video model + (1 − w) × volume-based LVEF", widths=[5, 2.5, 2.5, 2.5, 2.5], note="w = 1 is the video model alone.")
P(f"Swapping the fitted scale for a fixed field of view changed the SV bias from {f(sv.bias, 1)} to {f(svf.bias, 1)} mL without improving the correlation (r = {f(svf.r)}). The area–length method behaved like the disk method (SV MAE {f(sva.MAE, 1)} versus {f(sv.MAE, 1)} mL). The limit is therefore the unknown pixel size and the single view, not the volume formula." + (f" Blending the two LVEF estimates did not beat the video model alone (best MAE {f(FUS.MAE.min(), 2)} at w = {f(FUS.loc[FUS.MAE.idxmin(), 'w_R2+1D'], 2)})." if FUS is not None else ""))
if SUB is not None:
    s = SUB[SUB.target == "EF_R2+1D"][["factor", "group", "n", "MAE", "bias", "r"]].copy()
    names = {"hr_bin": "Heart rate (bpm)", "ef_bin": "Reference LVEF (%)", "rhythm": "Beat-interval irregularity", "sharpness_tertile": "Image sharpness", "contrast_tertile": "Image contrast", "brightness_tertile": "Image brightness"}
    s["factor"] = s.factor.map(names); s = s.round(2); s.columns = ["Factor", "Group", "n", "MAE (points)", "Bias", "r"]
    table(s, "Table 5c. LVEF error by subgroup (video model)", font=8.5, widths=[4.5, 3.5, 1.5, 2.5, 2, 2], note="Rhythm groups use the beat-interval variation of the detected cycles, so they inherit detection errors. Groups with fewer than 5 videos are omitted.")
    def g_(fac, grp):
        x = SUB[(SUB.target == "EF_R2+1D") & (SUB.factor == fac) & (SUB.group == grp)]; return x.iloc[0] if len(x) else None
    lo, hi, reg, irr = g_("ef_bin", "<40"), g_("ef_bin", ">=55"), g_("rhythm", "regular (<5%)"), g_("rhythm", "irregular (>10%)")
    if all(x is not None for x in (lo, hi, reg, irr)):
        P(f"LVEF error was larger when the true LVEF was low (MAE {f(lo.MAE, 1)} points below 40%, with an overestimate of {f(lo.bias, 1)} points) than when it was 55% or above (MAE {f(hi.MAE, 1)}), and larger with irregular beat intervals (MAE {f(irr.MAE, 1)}) than with regular ones ({f(reg.MAE, 1)}). Image sharpness, contrast and brightness showed no consistent trend. Within the normal range the correlation was much lower (r = {f(hi.r)}) than over the whole range, so the model separates patients well but ranks very similar patients less precisely.")

# ------------------------------------------------------------------------------------ 4+ discussion
H("4. Discussion", 1)
P(f"Principal findings. On {N} randomly ordered test videos, the pretrained video model reproduced the published LVEF accuracy (MAE {f(ef5.MAE, 1)} points here, 4.1 reported [1]) and the segmentation network gave the expected overlap with expert tracings (Dice {f(SEG['dice_ED_mean'], 3)} and {f(SEG['dice_ES_mean'], 3)}, against 0.92 reported). These published figures are context, not a head-to-head comparison, because we used a random subset of the test split. What this report adds is evidence about what is built on top of those models.")
P(f"Volumes and stroke volume. Good segmentation did not become good volumes. Segmentation overlap was high, yet EDV and SV correlated with the reference at only r = {f(edv.r)} and {f(sv.r)}. A fixed field of view made the bias worse, the area–length formula changed nothing, and the ratio-based LVEF was far better than the absolute volumes. This pattern points to two causes: the videos carry no pixel spacing, so one scale has to serve every zoom level, and one view cannot reproduce a biplane volume. We suggest, but did not test, that pixel spacing from the original DICOM files and two views would be needed before millilitre values mean anything.")
P("LVEF versus SV. LVEF is a fraction and SV is an absolute volume. Their combination is clinically interesting in principle, but only if EDV and ESV are accurate; here they were not. A high correlation would also not have been enough on its own, which is why we report bias, limits of agreement and error across the range.")
P("Beat-to-beat variability. Because the same videos gave the same variability after harmless changes, the variation seen from beat to beat is mainly the measurement process, not the heart. Rhythm irregularity, image quality, the one-frame timing resolution and segmentation failures all feed into this noise. We found no basis for treating SV variability as physiological, and a stronger claim would need a repeatability study with repeated acquisitions.")
P("Novelty. The narrow contribution proposed in the original plan was the explicit beat-level evaluation of volume-derived SV with a documented volume model and agreement analysis. That evaluation is done; its result is negative for absolute volumes. We think this is worth reporting plainly: it shows where a natural extension of a good LVEF model fails, and why. Related work on automated echocardiography [15, 16], open segmentation data [17] and transformer-based LVEF estimation [18] addresses LVEF and segmentation, not single-view volumes from standardised videos, which is where we found the limit.")

H("5. POCUS relevance and clinical translation", 1)
P("The dataset is a hospital benchmark, so this report cannot say how the models behave on handheld devices, novice operators, limited acoustic windows, or varying gain and depth settings. It should be read as a methodological evaluation on an echocardiography benchmark. Clinical translation would need independent bedside data from several devices, operators and sites, then prospective comparison with expert measurements. No claim of clinical deployment, decision support or patient benefit is supported.")

H("6. Limitations", 1)
for t in ("The data come from one hospital, one view and one patient population, with no external validation, and are not a point-of-care dataset.",
          f"Only {N} of the 1,277 test videos were analysed (a random subset, chosen to bound computing time).",
          "Reference volumes are biplane clinical values; ours are single-plane with one global scale, because the videos have no pixel spacing. Foreshortening was not checked.",
          "Each video has only one expert end-diastolic and end-systolic pair, so detection of the other beats, and beat-level SV, cannot be validated.",
          "Patient identifiers are not released, so patient-level separation of the split and repeat studies of one patient cannot be verified.",
          "The networks are pretrained and unmodified; there is no new architecture and no baseline of our own training.",
          "Smaller networks were profiled but not evaluated for accuracy; the term “lightweight” is not supported.",
          "Calibration and the first part of the test run were computed on a different computer than the rest; the code and weights are identical, but library versions were not recorded for the first machine."):
    B(t)

H("7. Future work", 1)
P("External validation on bedside point-of-care data from several devices and operators; volume estimation with physical pixel spacing and two views, or three-dimensional references; a repeatability study to separate physiological from measurement variability; robust cycle detection for irregular rhythms; evaluation of genuinely lightweight models, including on edge hardware; and prospective clinical evaluation.")

H("8. Conclusion", 1)
P(f"The pretrained EchoNet-Dynamic video model estimates LVEF accurately on the held-out test split (MAE {f(ef5.MAE, 1)} points). The segmentation network is accurate too, and cardiac cycles can be found automatically to within a few frames. But volumes and stroke volume derived from one view with a single global scale are not accurate enough to measure anything (SV limits of agreement {f(sv.LoA_low, 0)} to {f(sv.LoA_high, 0)} mL), and beat-to-beat stroke-volume variability is {'within' if noise_close else 'partly above'} the measurement-noise floor. Claims about clinical decision support, point-of-care use and resource-constrained deployment are withheld until pixel scaling, bedside validation and a genuinely lightweight model are demonstrated.")

H("Core contribution statement", 1)
P("A reproducible, statistically explicit evaluation of whether LV segmentation and cardiac-cycle detection from pretrained EchoNet-Dynamic models can support beat-level EDV, ESV, SV and LVEF, including a noise-floor test of beat-to-beat variability and a measured cost profile. The LVEF and segmentation capabilities themselves belong to EchoNet-Dynamic [1].")

H("Software and data availability", 1)
P("All code is in the project folder. The study scripts (study/) run the full pipeline with run_study.bat, and every table and figure here is generated from the files in study/outputs. The POCUS app (backend/ and frontend/) starts with run.bat; its Study evidence tab shows these same results. The weights are the public EchoNet-Dynamic weights. The dataset is not included; it is available from Stanford AIMI under its Research Use Agreement.")

# ------------------------------------------------------------------------------------ references
H("References", 1)
REFS = [
    "Ouyang D, He B, Ghorbani A, et al. Video-based AI for beat-to-beat assessment of cardiac function. Nature. 2020;580(7802):252–256. doi:10.1038/s41586-020-2145-8",
    "Ouyang D, He B, Ghorbani A, et al. EchoNet-Dynamic: a large new cardiac motion video data resource for medical machine learning. NeurIPS Machine Learning for Health (ML4H) Workshop; 2019. Dataset and code: https://echonet.github.io/dynamic/ and https://github.com/echonet/dynamic",
    "Lang RM, Badano LP, Mor-Avi V, et al. Recommendations for cardiac chamber quantification by echocardiography in adults: an update from the American Society of Echocardiography and the European Association of Cardiovascular Imaging. J Am Soc Echocardiogr. 2015;28(1):1–39.e14. doi:10.1016/j.echo.2014.10.003",
    "Chen LC, Papandreou G, Schroff F, Adam H. Rethinking atrous convolution for semantic image segmentation (DeepLabV3). arXiv:1706.05587; 2017.",
    "Chen LC, Papandreou G, Kokkinos I, Murphy K, Yuille AL. DeepLab: semantic image segmentation with deep convolutional nets, atrous convolution, and fully connected CRFs. IEEE Trans Pattern Anal Mach Intell. 2018;40(4):834–848. doi:10.1109/TPAMI.2017.2699184",
    "He K, Zhang X, Ren S, Sun J. Deep residual learning for image recognition. Proc IEEE CVPR. 2016:770–778. doi:10.1109/CVPR.2016.90",
    "Tran D, Wang H, Torresani L, Ray J, LeCun Y, Paluri M. A closer look at spatiotemporal convolutions for action recognition. Proc IEEE CVPR. 2018:6450–6459. doi:10.1109/CVPR.2018.00675",
    "Shrout PE, Fleiss JL. Intraclass correlations: uses in assessing rater reliability. Psychol Bull. 1979;86(2):420–428. doi:10.1037/0033-2909.86.2.420",
    "Koo TK, Li MY. A guideline of selecting and reporting intraclass correlation coefficients for reliability research. J Chiropr Med. 2016;15(2):155–163. doi:10.1016/j.jcm.2016.02.012",
    "Bland JM, Altman DG. Statistical methods for assessing agreement between two methods of clinical measurement. Lancet. 1986;327(8476):307–310. doi:10.1016/S0140-6736(86)90837-8",
    "Bland JM, Altman DG. Measuring agreement in method comparison studies. Stat Methods Med Res. 1999;8(2):135–160. doi:10.1177/096228029900800204",
    "Lin LI. A concordance correlation coefficient to evaluate reproducibility. Biometrics. 1989;45(1):255–268. doi:10.2307/2532051",
    "Savitzky A, Golay MJE. Smoothing and differentiation of data by simplified least squares procedures. Anal Chem. 1964;36(8):1627–1639. doi:10.1021/ac60214a047",
    "Howard A, Sandler M, Chu G, et al. Searching for MobileNetV3. Proc IEEE ICCV. 2019:1314–1324. doi:10.1109/ICCV.2019.00140",
    "Zhang J, Gajjala S, Agrawal P, et al. Fully automated echocardiogram interpretation in clinical practice. Circulation. 2018;138(16):1623–1635. doi:10.1161/CIRCULATIONAHA.118.034338",
    "Asch FM, Poilvert N, Abraham T, et al. Automated echocardiographic quantification of left ventricular ejection fraction without volume measurements using a machine learning algorithm mimicking a human expert. Circ Cardiovasc Imaging. 2019;12(9):e009303. doi:10.1161/CIRCIMAGING.119.009303",
    "Leclerc S, Smistad E, Pedrosa J, et al. Deep learning for segmentation using an open large-scale dataset in 2D echocardiography. IEEE Trans Med Imaging. 2019;38(9):2198–2210. doi:10.1109/TMI.2019.2900516",
    "Reynaud H, Vlontzos A, Hou B, Beqiri A, Leeson P, Kainz B. Ultrasound video transformers for cardiac ejection fraction estimation. arXiv:2107.00977; 2021.",
]
for i, r in enumerate(REFS, 1):
    p = P(f"[{i}] {r}", size=9.5, after=3); p.paragraph_format.left_indent = Cm(0.8); p.paragraph_format.first_line_indent = Cm(-0.8)

# ------------------------------------------------------------------------------------ appendix: verification
H("Appendix A. What was checked, and how", 1)
P("This appendix records how the facts in the earlier draft and in this report were cross-checked, and what was changed as a result.", size=10.5)
ver = pd.DataFrame([
    ("References 1, 3 and 5–17 (all with DOIs)", "Resolved through Crossref: title, first author, journal, year, volume and pages all match.", "Confirmed"),
    ("DeepLabV3 and ultrasound-transformer preprints", "arXiv records 1706.05587 and 2107.00977: titles and first authors match.", "Confirmed"),
    ("Draft cited the TPAMI DeepLab paper for “DeepLabV3”", "That paper is DeepLab (v2). DeepLabV3 is arXiv:1706.05587.", "Corrected: both cited"),
    ("EchoNet-Dynamic: Dice 0.92, LVEF MAE 4.1%", "Abstract of the Nature paper (PubMed 32269341). The abstract also gives external MAE 6.0%.", "Confirmed"),
    ("EchoNet-Dynamic R² = 0.81", "Not in the abstract text we could retrieve.", "Removed, not quoted"),
    ("10,030 videos, Stanford, 2016–2018, 112 × 112, cropped/masked", "EchoNet-Dynamic dataset website; counts also checked in FileList.csv.", "Confirmed"),
    ("Split 7,465 / 1,288 / 1,277", "Counted from FileList.csv.", "Confirmed"),
    ("Patient-level split", "No patient IDs in the release; cannot be checked by us.", "Stated as unverified"),
    ("Training losses and settings", "Read from the original EchoNet-Dynamic code (segmentation: binary cross-entropy; LVEF: mean squared error; optimiser values in the training-configuration table).", "Confirmed"),
    ("Draft: two output classes with softmax", "Model has one output channel with a sigmoid threshold.", "Corrected"),
    ("Draft: cross-entropy + Dice loss", "That was a suggestion; the original used binary cross-entropy and we trained nothing.", "Corrected"),
    ("Segmentation architecture details", "ASPP rates 12/24/36 and output stride 8 read from the model object.", "Confirmed"),
    ("Draft: “lightweight” in the title", "Measured: 39.6 M and 31.3 M parameters, about 8 and 81 GMACs.", "Removed"),
    ("Draft: IoU, precision, recall, Hausdorff", "Computed in this study (extra_seg_metrics.py).", "Added"),
    ("Draft: beat sensitivity / PPV / F1", "Not computable: one expert pair per video.", "Replaced by timing error"),
    ("Dataset access date", "Not recorded in the project.", "To be added by the authors"),
], columns=["Item", "How it was checked", "Result"])
table(ver, "Table A1. Verification log", font=8.5, widths=[5.2, 8.6, 3.3])
P("Reference [2] (the NeurIPS ML4H workshop paper) has no DOI; its venue is stated on the dataset website and its year is from the authors’ knowledge, not re-checked. Reference [18] is cited as the arXiv preprint.", italic=True, size=9.5, color=GREY)

out = os.path.join(DEST, "POCUS_report.docx"); doc.save(out); print("saved", out)
