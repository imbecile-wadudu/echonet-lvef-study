"""Efficiency table (no dataset needed). Pretrained = the two study models; others are untrained comparators (profiling only).
Latency: CPU, batch 1, median of N runs after warm-up. Peak memory: process RSS delta (psutil) during forward."""
import sys, os, time, json, gc
import numpy as np, pandas as pd, torch, torch.nn as nn, torchvision
from torchvision.models import segmentation as S, video as V
sys.path.insert(0, os.path.dirname(__file__))
import core
from fvcore.nn import FlopCountAnalysis
try: import psutil
except ImportError: psutil = None
torch.set_num_threads(os.cpu_count() or 1)
OUT = os.path.join(os.path.dirname(__file__), "outputs"); os.makedirs(OUT, exist_ok=True)

def build():
    def head1(m):
        m.classifier[-1] = nn.Conv2d(m.classifier[-1].in_channels, 1, 1); return m
    def lr(): 
        m = S.lraspp_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=1); return m
    def fcn_head(m): return m
    def vid(f):
        m = f(weights=None); m.fc = nn.Linear(m.fc.in_features, 1); return m
    img, vd = torch.zeros(1, 3, 112, 112), torch.zeros(1, 3, 32, 112, 112)
    return [
        ("DeepLabV3-ResNet50 (study, pretrained)", "seg", core.load_seg_model(), img),
        ("LRASPP-MobileNetV3-L (untrained comparator)", "seg", lr().eval(), img),
        ("R(2+1)D-18 (study, pretrained)", "ef", core.load_ef_model(), vd),
        ("R3D-18 (untrained comparator)", "ef", vid(V.r3d_18).eval(), vd),
        ("MC3-18 (untrained comparator)", "ef", vid(V.mc3_18).eval(), vd),
    ]

def fwd(m, x):
    with torch.inference_mode():
        o = m(x); return o["out"] if isinstance(o, dict) else o

rows = []
for name, kind, m, x in build():
    p = sum(q.numel() for q in m.parameters())
    mb = p * 4 / 2 ** 20
    class W(nn.Module):
        def __init__(s, m): super().__init__(); s.m = m
        def forward(s, x): 
            o = s.m(x); return o["out"] if isinstance(o, dict) else o
    flops = FlopCountAnalysis(W(m), x); flops.unsupported_ops_warnings(False); flops.uncalled_modules_warnings(False)
    gmac = flops.total() / 1e9
    for _ in range(2): fwd(m, x)
    gc.collect(); r0 = psutil.Process().memory_info().rss if psutil else 0; peak = r0
    ts = []
    for _ in range(10):
        t = time.perf_counter(); fwd(m, x); ts.append(time.perf_counter() - t)
        if psutil: peak = max(peak, psutil.Process().memory_info().rss)
    rows.append(dict(model=name, task=kind, params_M=p / 1e6, size_MB_fp32=mb, GMACs=gmac,
                     latency_ms_median=1000 * np.median(ts), latency_ms_iqr=1000 * (np.percentile(ts, 75) - np.percentile(ts, 25)),
                     rss_delta_MB=(peak - r0) / 2 ** 20, input=str(tuple(x.shape))))
    print(rows[-1], flush=True)
df = pd.DataFrame(rows); df.to_csv(os.path.join(OUT, "efficiency.csv"), index=False)
print(df.round(2).to_string())
