#!/usr/bin/env python3
"""v1.3 checks: watertight per part, overhang analysis (print orientations), stack-vs-enclosure interference, joint gaps."""
import json, math, sys
from pathlib import Path
import numpy as np, trimesh
sys.path.insert(0, str(Path(__file__).parent))
import build_enclosure_revA_v1_3 as ba
from render_previews_revA_v1_3 import make_reference_revA_meshes

D = Path(__file__).parent
base = trimesh.load(ba.OUT / "rf433_revA_v1_3_base.stl"); lid = trimesh.load(ba.OUT / "rf433_revA_v1_3_lid.stl")
out = {"watertight": {"base": bool(base.is_watertight), "lid": bool(lid.is_watertight)}}

def overhang(m, flip):
    m = m.copy()
    if flip: m.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
    z0 = m.bounds[0][2]; n = m.face_normals; a = m.area_faces; c = m.triangles_center
    flat = (n[:, 2] < -0.99) & (c[:, 2] > z0 + 0.05)
    steep = (n[:, 2] < -0.7075) & (n[:, 2] >= -0.99) & (c[:, 2] > z0 + 0.05)
    levels = {}
    for i in np.where(flat)[0]:
        levels.setdefault(round(float(c[i, 2]) - z0, 1), []).append(i)
    br = []
    for z, idx in sorted(levels.items()):
        t = m.triangles[idx].reshape(-1, 3); e = t.max(0) - t.min(0)
        br.append({"z_print": z, "area_mm2": round(float(a[idx].sum()), 2), "bbox_xy": [round(float(e[0]), 1), round(float(e[1]), 1)]})
    return {"flat_downfacing_levels": br, "curved_steep_area_mm2": round(float(a[steep].sum()), 1)}
out["base_upright"] = overhang(base, False); out["lid_upside_down"] = overhang(lid, True)

names = []
items = make_reference_revA_meshes()
rng = np.random.default_rng(3); inter = {}
for k, (m, _) in enumerate(items):
    lo, hi = m.bounds
    p = rng.uniform(lo, hi, (6000, 3)); p = p[m.contains(p)]
    inter[f"mock_{k}"] = {"bounds_z": [round(float(lo[2]), 2), round(float(hi[2]), 2)], "in_base": int(base.contains(p).sum()), "in_lid": int(lid.contains(p).sum())}
out["stack_interference"] = inter
lo = np.maximum(base.bounds[0], lid.bounds[0]); hi = np.minimum(base.bounds[1], lid.bounds[1])
cnt = 0
for _ in range(16):
    p = rng.uniform(lo, hi, (5000, 3))
    cnt += int((base.contains(p) & lid.contains(p)).sum())
out["base_lid_overlap_pts_of_80000"] = cnt

# joint gap check: sample a line across the front wall at X=14 (no bump), Z=3.0 and at X=8 (bump pad), Z=BUMP_Z
def runs(x, z):
    ys = np.linspace(ba.Y_EXT_MIN - 0.5, 0.5, 1601)
    pts = np.stack([np.full_like(ys, x), ys, np.full_like(ys, z)], 1)
    res = []
    for name, m in (("base", base), ("lid", lid)):
        ins = m.contains(pts)
        edges = np.diff(ins.astype(int)); st = ys[1:][edges == 1]; en = ys[1:][edges == -1]
        res.append((name, [(round(float(a), 2), round(float(b), 2)) for a, b in zip(st, en)]))
    return res
out["joint_probe_X14_Z3.0"] = runs(14.0, 3.0)
out["joint_probe_X8_bumpZ"] = runs(8.0, ba.BUMP_Z)
print(json.dumps(out, indent=1))
(ba.OUT / "verify_v1_3.json").write_text(json.dumps(out, indent=2))
