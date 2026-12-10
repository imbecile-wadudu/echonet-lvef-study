"""Architecture / pipeline diagram (no data needed) -> outputs/figs/architecture.png"""
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = os.path.join(os.path.dirname(__file__), "outputs", "figs"); os.makedirs(OUT, exist_ok=True)
fig, ax = plt.subplots(figsize=(15, 7)); ax.set_xlim(0, 15); ax.set_ylim(0, 7); ax.axis("off")


def box(x, y, w, h, t, c="#dbeafe"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05", fc=c, ec="k", lw=1)); ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=8)


def arr(x1, y1, x2, y2): ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="->", lw=1.2))


box(.2, 3, 2, 1.2, "A4C echo video\nT x 112 x 112 x 3\n(mean/std normalised)", "#fef3c7")
# branch 1: segmentation
box(3, 4.6, 2.6, 1.4, "DeepLabV3-ResNet50\n39.6 M params\nper-frame, 1-channel logit\n(mask = logit > 0)")
box(6.2, 4.6, 2.2, 1.4, "Post-processing\nlargest component\nPCA long axis\n20-disk (Simpson) volume")
box(9, 4.6, 2.0, 1.4, "Calibration\nV_mL = k * V_px\n(k fitted on VAL only)", "#dcfce7")
box(11.6, 4.6, 3.1, 1.4, "Cycle detection\nSavitzky-Golay + peaks on LV area\nES = minima, ED = max between\nbeat-wise EDV, ESV, SV = EDV-ESV", "#dcfce7")
# branch 2: EF
box(3, 1.0, 2.6, 1.4, "R(2+1)D-18\n31.3 M params\n32 frames, stride 2 (64 raw)\n5 evenly spaced clips")
box(6.2, 1.0, 2.2, 1.4, "Scalar regression head\nfc: 512 -> 1\nclip-mean EF (%)")
box(9, 1.0, 2.0, 1.4, "Video-level EF\n(R(2+1)D; independent of\nvolume calibration)", "#dcfce7")
box(11.6, 1.0, 3.1, 1.4, "Reliability layer\nbeat-level SV CV, EF-from-volume\nagreement, noise-floor test", "#fde2e2")
for x1, x2 in ((5.6, 6.2), (8.4, 9), (11, 11.6)): arr(x1, 5.3, x2, 5.3)
for x1, x2 in ((5.6, 6.2), (8.4, 9), (11, 11.6)): arr(x1, 1.7, x2, 1.7)
arr(2.2, 3.8, 3, 5.3); arr(2.2, 3.4, 3, 1.7); arr(13.15, 4.6, 13.15, 2.4)
ax.text(7.5, 6.6, "Pretrained EchoNet-Dynamic models run as two parallel, independent branches; no joint training or learned fusion.", ha="center", fontsize=9)
ax.text(7.5, 0.3, "Loss/training: none in this study (inference only). Original EchoNet training: segmentation BCE; EF L2 regression.", ha="center", fontsize=8, style="italic")
plt.savefig(os.path.join(OUT, "architecture.png"), dpi=200, bbox_inches="tight")
