"""Segmentation overlays at expert ED/ES frames -> outputs/figs/segmentation_overlays.png
Reads the fig_*.npz files saved by run_test.py (frames, pred, ref). Green = expert trace, red = model mask contour.
Usage: python study/make_overlay_figure.py [n_videos=6]   (picks the first n by file name: no cherry-picking)
"""
import os, sys, glob
import numpy as np
import cv2
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

HERE = os.path.dirname(__file__); OUT = os.path.join(HERE, "outputs")
sys.path.insert(0, HERE)
import core

n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
files = sorted(glob.glob(os.path.join(OUT, "curves", "fig_*.npz")))[:n]
if not files: sys.exit("no fig_*.npz files found (run run_test.py first)")


def contour(ax, m, c):
    for cn in cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        ax.plot(cn[:, 0, 0], cn[:, 0, 1], c=c, lw=1.2)


fig, ax = plt.subplots(2, len(files), figsize=(2.6 * len(files), 5.6), squeeze=False)
for j, p in enumerate(files):
    d = np.load(p)
    for i, lab in enumerate(("ED", "ES")):
        a = ax[i, j]; a.imshow(d["frames"][i]); contour(a, d["ref"][i], "lime"); contour(a, core.largest_component(d["pred"][i]), "red")
        a.set_xticks([]); a.set_yticks([]); a.set_title(f"{lab}  Dice {core.dice(core.largest_component(d['pred'][i]), d['ref'][i]):.2f}", fontsize=8)
fig.suptitle("Expert trace (green) vs model mask (red) at expert ED/ES frames; first videos by name, not selected", fontsize=9)
plt.tight_layout(); os.makedirs(os.path.join(OUT, "figs"), exist_ok=True)
plt.savefig(os.path.join(OUT, "figs", "segmentation_overlays.png"), dpi=200); print("saved", len(files))
