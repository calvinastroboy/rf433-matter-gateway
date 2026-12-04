#!/usr/bin/env python3
"""Multi-view + connection close-up preview renders for RF433-C3 rev A v1.3 (S2)."""

from __future__ import annotations

import math
from collections import defaultdict
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont

import build_enclosure_revA_v1_3 as ba

OUT = Path(__file__).resolve().parent / "out" / "previews"
OUT.mkdir(parents=True, exist_ok=True)

BG = (247, 246, 242, 255)
BASE_COL = np.array([0.52, 0.58, 0.65])
LID_COL = np.array([0.82, 0.85, 0.88])
PCB_COL = np.array([0.16, 0.42, 0.24])
MOD_COL = np.array([0.18, 0.28, 0.44])
E07_COL = np.array([0.58, 0.22, 0.22])
HDR_COL = np.array([0.14, 0.14, 0.16])
BRASS_COL = np.array([0.78, 0.62, 0.22])
SIL_COL = np.array([0.72, 0.74, 0.78])
CAP_COL = np.array([0.86, 0.68, 0.20])

EDGE_COL = (35, 42, 50, 255)
DIM = (25, 65, 130, 255)
DIM_TEXT = (18, 42, 88, 255)
ACCENT = (185, 82, 32, 255)
TITLE = (22, 25, 30, 255)
MUTED = (88, 92, 98, 255)


def font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def load_mesh(path: Path) -> trimesh.Trimesh:
    m = trimesh.load(str(path), force="mesh")
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    return m


def make_reference_revA_meshes():
    items = []

    def add_box(x0, x1, y0, y1, z0, z1, col):
        m = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0])
        m.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
        items.append((m, col))

    # Carrier PCB (29 x 25 x 1.6, Z=0..1.6) + B-face header pin protrusion mockup (2.8 mm)
    add_box(0.0, ba.PCB_W, 0.0, ba.PCB_D, 0.0, ba.CARRIER_T, PCB_COL)
    add_box(8.4, 9.6, 3.0, 23.0, ba.CARRIER_T, ba.CARRIER_T + ba.PIN_PROTRUDE, BRASS_COL)
    add_box(23.6, 24.8, 3.0, 23.0, ba.CARRIER_T, ba.CARRIER_T + ba.PIN_PROTRUDE, BRASS_COL)

    # J1 & J2
    add_box(7.73, 10.27, 1.73, 24.59, ba.Z_SM_TOP, 0.0, HDR_COL)
    add_box(22.97, 25.51, 1.73, 24.59, ba.Z_SM_TOP, 0.0, HDR_COL)
    # J3
    add_box(1.23, 6.31, 5.92, 16.08, ba.Z_E07_TOP, 0.0, HDR_COL)

    # C1 electrolytic (D5 x 11)
    C1_H = 11.0  # v1 spec (D5 x 11)
    c1 = trimesh.creation.cylinder(radius=2.5, height=C1_H, sections=24)
    c1.apply_translation([3.35, 18.40, -C1_H / 2])
    items.append((c1, CAP_COL))
    add_box(0.83, 5.47, 2.92, 5.08, -5.0, 0.0, CAP_COL)

    # SuperMini (inverted, USB-C shifted up visually by USBC_Z_BIAS in mockup)
    add_box(7.62, 25.62, 0.60, 23.12, ba.Z_SM_BOT, ba.Z_SM_TOP, MOD_COL)
    add_box(
        ba.USBC_CENTER_X - ba.USBC_SHELL_W / 2, ba.USBC_CENTER_X + ba.USBC_SHELL_W / 2, 0.0, 6.9,
        ba.Z_USBC_BOT, ba.Z_USBC_TOP, SIL_COL
    )
    add_box(13.5, 19.7, 21.0, 23.0, ba.Z_SM_BOT - 1.4, ba.Z_SM_BOT, np.array([0.85, 0.85, 0.88]))

    # E07
    add_box(ba.E07_X0, ba.E07_X1, ba.E07_Y0, ba.E07_Y1, ba.Z_E07_BOT, ba.Z_E07_TOP, E07_COL)
    add_box(5.0, 25.0, 5.0, 17.0, ba.Z_E07_COMP_BOT, ba.Z_E07_BOT, np.array([0.35, 0.35, 0.38]))
    # SMA barrel at Z_SMA_AXIS
    sma = trimesh.creation.cylinder(radius=3.175, height=9.60, sections=28)
    sma.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
    sma.apply_translation([28.90 + 4.80, ba.SMA_AXIS_Y, ba.Z_SMA_AXIS])
    items.append((sma, BRASS_COL))
    return items


def rot_iso(azim_deg=-42.0, elev_deg=26.0):
    a = math.radians(azim_deg)
    b = math.radians(elev_deg)
    Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    P = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], dtype=float)
    return P @ Rx @ Rz


def rot_front_minus_y():
    return np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], dtype=float)


def rot_right_plus_x():
    return np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], dtype=float)


def rot_left_minus_x():
    return np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]], dtype=float)


def rasterize_items(items, R, w, h, bg=BG, margin=0.14, zoom_bounds=None, y_shift_frac=0.0):
    all_verts = np.vstack([np.asarray(m.vertices, dtype=float) for m, _ in items])
    center = (all_verts.min(0) + all_verts.max(0)) / 2.0

    if zoom_bounds is not None:
        lo = np.array(zoom_bounds[0]) - center
        hi = np.array(zoom_bounds[1]) - center
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        vc = corners @ R.T
        min_xy, max_xy = vc[:, :2].min(0), vc[:, :2].max(0)
    else:
        vc = (all_verts - center) @ R.T
        min_xy, max_xy = vc[:, :2].min(0), vc[:, :2].max(0)

    sx, sy = max_xy - min_xy
    span = max(sx, sy, 1.0)
    pad = span * margin
    min_xy = min_xy - pad
    max_xy = max_xy + pad
    cx, cy = (min_xy + max_xy) / 2.0
    cy -= (max_xy[1] - min_xy[1]) * y_shift_frac
    halfx, halfy = (max_xy[0] - min_xy[0]) / 2.0, (max_xy[1] - min_xy[1]) / 2.0
    aspect = w / h
    if halfx / halfy > aspect:
        halfy = halfx / aspect
    else:
        halfx = halfy * aspect
    min_xy = np.array([cx - halfx, cy - halfy])
    max_xy = np.array([cx + halfx, cy + halfy])

    def project(pts):
        p = np.asarray(pts)
        x = (p[:, 0] - min_xy[0]) / (max_xy[0] - min_xy[0]) * (w - 1)
        y = (1.0 - (p[:, 1] - min_xy[1]) / (max_xy[1] - min_xy[1])) * (h - 1)
        return np.stack([x, y, p[:, 2]], axis=1)

    img = np.zeros((h, w, 4), dtype=np.float32)
    img[:, :] = np.array(bg, dtype=np.float32) / 255.0
    zbuf = np.full((h, w), -1e9, dtype=np.float32)

    lights = [
        (np.array([0.4, 0.5, 0.8]), 0.80),
        (np.array([-0.6, 0.2, 0.5]), 0.30),
        (np.array([0.1, -0.3, 0.4]), 0.16),
    ]

    for mesh, col in items:
        if len(mesh.faces) == 0:
            continue
        verts = np.asarray(mesh.vertices, dtype=float)
        faces = np.asarray(mesh.faces, dtype=np.int64)
        v = (verts - center) @ R.T
        tris = v[faces]
        e1 = tris[:, 1] - tris[:, 0]
        e2 = tris[:, 2] - tris[:, 0]
        nrm = np.cross(e1, e2)
        area = np.linalg.norm(nrm, axis=1)
        good = area > 1e-12
        n_unit = np.zeros_like(nrm)
        n_unit[good] = nrm[good] / area[good, None]
        visible = (n_unit[:, 2] > 0.0) & good
        tris = tris[visible]
        n_unit = n_unit[visible]
        if len(tris) == 0:
            continue

        shade = np.full(len(tris), 0.24)
        for ld, inten in lights:
            ld = ld / np.linalg.norm(ld)
            shade += inten * np.clip(n_unit @ ld, 0, 1)
        shade = np.clip(shade, 0.10, 1.0)
        cols = np.clip(col[None, :] * shade[:, None], 0, 1)

        proj = project(tris.reshape(-1, 3)).reshape(-1, 3, 3)
        for i in range(len(proj)):
            p = proj[i]
            xs, ys = p[:, 0], p[:, 1]
            minx = int(max(0, np.floor(xs.min())))
            maxx = int(min(w - 1, np.ceil(xs.max())))
            miny = int(max(0, np.floor(ys.min())))
            maxy = int(min(h - 1, np.ceil(ys.max())))
            if minx > maxx or miny > maxy:
                continue
            x0, y0, z0 = p[0]
            x1, y1, z1 = p[1]
            x2, y2, z2 = p[2]
            denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(denom) < 1e-9:
                continue
            color4 = np.array([cols[i, 0], cols[i, 1], cols[i, 2], 1.0], dtype=np.float32)
            xs_r = np.arange(minx, maxx + 1)
            ys_r = np.arange(miny, maxy + 1)
            px, py = np.meshgrid(xs_r, ys_r)
            w0 = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / denom
            w1 = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / denom
            w2 = 1.0 - w0 - w1
            mask = (w0 >= -1e-5) & (w1 >= -1e-5) & (w2 >= -1e-5)
            if not np.any(mask):
                continue
            z = w0 * z0 + w1 * z1 + w2 * z2
            sl = zbuf[miny:maxy + 1, minx:maxx + 1]
            closer = mask & (z >= sl)
            sl[closer] = z[closer]
            img[miny:maxy + 1, minx:maxx + 1][closer] = color4

    rgba = (np.clip(img, 0, 1) * 255).astype(np.uint8)
    info = dict(R=R, center=center, min_xy=min_xy, max_xy=max_xy, w=w, h=h, project=project, zbuf=zbuf)
    return Image.fromarray(rgba, "RGBA"), info


def draw_edges(img, meshes, info, color=EDGE_COL, thresh_deg=32, width=2, z_slop=0.14):
    draw = ImageDraw.Draw(img)
    zbuf = info["zbuf"]
    h, w = zbuf.shape
    sharp = math.cos(math.radians(thresh_deg))
    for mesh in meshes:
        if len(mesh.faces) == 0:
            continue
        verts = np.asarray(mesh.vertices, dtype=float)
        faces = np.asarray(mesh.faces, dtype=np.int64)
        v = (verts - info["center"]) @ info["R"].T
        tris = v[faces]
        nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        ln = np.linalg.norm(nrm, axis=1, keepdims=True)
        ln[ln < 1e-12] = 1
        n_unit = nrm / ln
        adj = defaultdict(list)
        for fi, f in enumerate(faces):
            for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
                key = (a, b) if a < b else (b, a)
                adj[key].append(fi)
        for (a, b), fis in adj.items():
            keep = False
            if len(fis) == 1:
                keep = n_unit[fis[0], 2] > -0.02
            elif len(fis) == 2:
                i, j = fis
                ni, nj = n_unit[i], n_unit[j]
                if ((ni[2] > 0) != (nj[2] > 0)) or (np.dot(ni, nj) < sharp):
                    keep = (ni[2] > -0.02 or nj[2] > -0.02)
            if not keep:
                continue
            pa = info["project"](v[a][None, :])[0]
            pb = info["project"](v[b][None, :])[0]
            hits = 0
            for t in (0.2, 0.5, 0.8):
                x = int(round(pa[0] * (1 - t) + pb[0] * t))
                y = int(round(pa[1] * (1 - t) + pb[1] * t))
                z = pa[2] * (1 - t) + pb[2] * t
                if 0 <= x < w and 0 <= y < h and z >= zbuf[y, x] - z_slop:
                    hits += 1
            if hits >= 2:
                draw.line([(pa[0], pa[1]), (pb[0], pb[1])], fill=color, width=width)
    return img


def world_to_pix(info, pt):
    p = (np.asarray(pt, dtype=float)[None, :] - info["center"]) @ info["R"].T
    return info["project"](p)[0][:2]


def arrow_dim(draw, p0, p1, text, font_, color=DIM, text_color=DIM_TEXT, text_offset=(0, 0)):
    p0 = np.array(p0, dtype=float)
    p1 = np.array(p1, dtype=float)
    d = p1 - p0
    L = np.linalg.norm(d)
    if L < 1e-3:
        return
    u = d / L
    ah, aw = 10, 5
    for tip, direc in ((p0, -u), (p1, u)):
        left = tip - direc * ah + np.array([-direc[1], direc[0]]) * aw
        right = tip - direc * ah - np.array([-direc[1], direc[0]]) * aw
        draw.polygon([tuple(tip), tuple(left), tuple(right)], fill=color)
    draw.line([tuple(p0), tuple(p1)], fill=color, width=2)
    mid = (p0 + p1) / 2.0 + np.array(text_offset)
    bbox = draw.textbbox((0, 0), text, font=font_)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.rectangle([mid[0] - tw / 2 - 5, mid[1] - th / 2 - 3, mid[0] + tw / 2 + 5, mid[1] + th / 2 + 3], fill=(247, 246, 242, 235))
    draw.text((mid[0] - tw / 2, mid[1] - th / 2 - bbox[1]), text, font=font_, fill=text_color)


def dim_world(draw, info, w0, w1, text, shift_px, font_, color=DIM, text_offset=(0, 0)):
    p0 = world_to_pix(info, w0)
    p1 = world_to_pix(info, w1)
    s = np.array(shift_px, dtype=float)
    q0, q1 = p0 + s, p1 + s
    if np.linalg.norm(s) > 0:
        e = s / np.linalg.norm(s)
        draw.line([tuple(p0 + e * 3), tuple(q0 + e * 5)], fill=color, width=1)
        draw.line([tuple(p1 + e * 3), tuple(q1 + e * 5)], fill=color, width=1)
    arrow_dim(draw, q0, q1, text, font_, color=color, text_offset=text_offset)


def callout(draw, info, world_pt, text, offset_px, font_, color=ACCENT):
    p = world_to_pix(info, world_pt)
    q = p + np.array(offset_px, dtype=float)
    draw.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=color)
    draw.line([tuple(p), tuple(q)], fill=color, width=2)
    bbox = draw.textbbox((0, 0), text, font=font_)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = q[0] - tw / 2 if abs(offset_px[0]) < 30 else (q[0] + 6 if offset_px[0] > 0 else q[0] - tw - 6)
    ty = q[1] - th / 2
    draw.rectangle([tx - 4, ty - 2, tx + tw + 4, ty + th + 2], fill=(247, 246, 242, 235), outline=color, width=1)
    draw.text((tx, ty - bbox[1]), text, font=font_, fill=TITLE)


def add_header(img, title, subtitle_lines):
    draw = ImageDraw.Draw(img)
    tf = font(34, bold=True)
    sf = font(20)
    draw.text((36, 24), title, font=tf, fill=TITLE)
    y = 70
    for line in subtitle_lines:
        draw.text((36, y), line, font=sf, fill=MUTED)
        y += 28


def save_png(img, name: str):
    p = OUT / name
    img.convert("RGB").save(p)
    print("Saved", p)
    return p


def render_01_iso(base, lid):
    w, h = 1800, 1300
    items = [(base, BASE_COL), (lid, LID_COL)]
    img, info = rasterize_items(items, rot_iso(-40, 26), w, h, margin=0.22, y_shift_frac=-0.04)
    img = draw_edges(img, [base, lid], info, width=2)
    draw = ImageDraw.Draw(img)
    fs = font(21, bold=True)
    dim_world(draw, info, (ba.X_EXT_MIN, ba.Y_EXT_MIN, ba.Z_EXT_BOT), (ba.X_EXT_MAX, ba.Y_EXT_MIN, ba.Z_EXT_BOT), f"W {ba.EXT_W:.1f} mm", (-35, 45), fs)
    dim_world(draw, info, (ba.X_EXT_MAX, ba.Y_EXT_MIN, ba.Z_EXT_BOT), (ba.X_EXT_MAX, ba.Y_EXT_MAX, ba.Z_EXT_BOT), f"D {ba.EXT_D:.1f} mm", (45, 30), fs)
    dim_world(draw, info, (ba.X_EXT_MIN, ba.Y_EXT_MIN, ba.Z_EXT_BOT), (ba.X_EXT_MIN, ba.Y_EXT_MIN, ba.Z_EXT_TOP), f"H {ba.EXT_H:.1f} mm", (-68, 0), fs)
    callout(draw, info, (ba.USBC_CENTER_X, ba.Y_EXT_MIN, ba.Z_USBC_CENTER), f"USB-C {ba.USBC_OPEN_W:.1f}x{ba.USBC_OPEN_H:.1f} (as v1.2)", (-120, -85), fs)
    callout(draw, info, (ba.X_EXT_MAX, ba.SMA_AXIS_Y, ba.Z_SMA_AXIS), f"SMA D{ba.SMA_HOLE_D:.1f}, Z={ba.Z_SMA_AXIS:.1f} (as v1)", (60, 60), fs)
    callout(draw, info, (10.0, ba.Y_EXT_MIN, ba.Z_SPLIT), "Lid/base seam: friction lip", (-60, -125), fs, color=DIM)
    add_header(img, "01. Assembled Isometric  ·  RF433-C3 rev A v1.3 (S2)",
               [f"Overall {ba.EXT_W:.1f} x {ba.EXT_D:.1f} x {ba.EXT_H:.1f} mm  |  floor Z={ba.Z_INT_BOT:.1f} (v1.2: -19.2), lid headroom +{ba.Z_INT_TOP - ba.CARRIER_T:.1f} mm over B-face",
                "Lid joint: solid 1.6 mm skirt over 1.0 mm tongue, 0.2 mm clearance, 3.0 mm engagement; no slots or beams."])
    save_png(img, "01_iso_assembled.png")


def render_02_exploded(base, lid):
    w, h = 1800, 1450
    pcb_moved = []
    for m, col in make_reference_revA_meshes():
        mc = m.copy(); mc.apply_translation([0, 0, 30.0]); pcb_moved.append((mc, col))
    lid_moved = lid.copy(); lid_moved.apply_translation([0, 0, 58.0])
    items = [(base, BASE_COL)] + pcb_moved + [(lid_moved, LID_COL)]
    img, info = rasterize_items(items, rot_iso(-40, 26), w, h, margin=0.20, y_shift_frac=-0.04)
    img = draw_edges(img, [base, lid_moved] + [m for m, _ in pcb_moved], info, width=2)
    draw = ImageDraw.Draw(img)
    fs = font(21, bold=True)
    callout(draw, info, (10.0, 12.0, 64.0), "Lid: solid ring skirt, no snaps", (-110, -50), fs, color=DIM)
    callout(draw, info, (14.0, ba.Y_EXT_MIN + 1.0, ba.Z_RIB_TOP), "E07 floor shelves (front)", (-170, 70), fs, color=ACCENT)
    callout(draw, info, (ba.X_EXT_MAX, ba.SMA_AXIS_Y, 30.0 + ba.Z_SMA_AXIS), "E07 + SMA (axis = E07 mid-plane)", (60, 55), fs)
    add_header(img, "02. Exploded Isometric  ·  rev A v1.3",
               ["Carrier sits on Z=0 shelves; E07 hangs from J3 and rests 0.3 mm above two floor shelves.",
                "Lid plug closes the SMA U-slot; 1.2 mm collar pocket keeps 5.5 mm of SMA thread exposed."])
    save_png(img, "02_iso_exploded.png")


def render_03_front_usbc(base, lid):
    w, h = 1800, 1250
    items = [(base, BASE_COL), (lid, LID_COL)]
    img, info = rasterize_items(items, rot_front_minus_y(), w, h, margin=0.28, y_shift_frac=-0.04)
    img = draw_edges(img, [base, lid], info, width=2)
    draw = ImageDraw.Draw(img)
    fs = font(22, bold=True)
    dim_world(draw, info, (ba.X_EXT_MIN, ba.Y_EXT_MIN, ba.Z_EXT_BOT), (ba.X_EXT_MAX, ba.Y_EXT_MIN, ba.Z_EXT_BOT), f"Total W {ba.EXT_W:.1f} mm", (0, 65), fs)
    dim_world(draw, info, (ba.X_EXT_MIN, ba.Y_EXT_MIN, ba.Z_EXT_BOT), (ba.X_EXT_MIN, ba.Y_EXT_MIN, ba.Z_EXT_TOP), f"H {ba.EXT_H:.1f} mm", (-78, 0), fs)
    sx0, sx1 = ba.USBC_CENTER_X - ba.USBC_SHELL_W / 2, ba.USBC_CENTER_X + ba.USBC_SHELL_W / 2
    pa = world_to_pix(info, (sx0, ba.Y_EXT_MIN, ba.Z_USBC_TOP)); pb = world_to_pix(info, (sx1, ba.Y_EXT_MIN, ba.Z_USBC_BOT))
    draw.rectangle([pa[0], pa[1], pb[0], pb[1]], outline=ACCENT, width=2)
    callout(draw, info, (ba.USBC_CENTER_X, ba.Y_EXT_MIN, ba.Z_USBC_CENTER - ba.USBC_CBORE_H / 2),
            f"USB-C hole {ba.USBC_OPEN_W:.1f}x{ba.USBC_OPEN_H:.1f} @ X={ba.USBC_CENTER_X:.2f}, Z={ba.Z_USBC_CENTER:.1f} (unchanged)", (0, 70), fs, color=DIM)
    callout(draw, info, (ba.USBC_CENTER_X, ba.Y_EXT_MIN, ba.Z_E07_TOP), f"E07 top Z={ba.Z_E07_TOP:.1f}: now BELOW the hole (hole bottom {ba.Z_USBC_CENTER - ba.USBC_OPEN_H/2:.1f})", (0, 110), fs, color=ACCENT)
    add_header(img, "03. Front View (-Y)  ·  USB-C hole kept, E07 no longer visible through it",
               [f"Orange box = assumed USB-C shell 8.94x3.2 (Z {ba.Z_USBC_TOP:.1f}..{ba.Z_USBC_BOT:.1f}).",
                f"USB-C bottom to E07 top = {ba.E07_USBC_CLEAR:.1f} mm clear: the v1 E07 chain and v1.2 USB-C do not conflict."])
    save_png(img, "03_front_usbc.png")


def render_04_right_sma(base, lid):
    w, h = 1800, 1250
    items = [(base, BASE_COL), (lid, LID_COL)]
    img, info = rasterize_items(items, rot_right_plus_x(), w, h, margin=0.28, y_shift_frac=-0.04)
    img = draw_edges(img, [base, lid], info, width=2)
    draw = ImageDraw.Draw(img)
    fs = font(22, bold=True)
    dim_world(draw, info, (ba.X_EXT_MAX, ba.Y_EXT_MIN, ba.Z_EXT_BOT), (ba.X_EXT_MAX, ba.Y_EXT_MAX, ba.Z_EXT_BOT), f"Total D {ba.EXT_D:.1f} mm", (0, 65), fs)
    dim_world(draw, info, (ba.X_EXT_MAX, ba.Y_EXT_MIN, ba.Z_EXT_BOT), (ba.X_EXT_MAX, ba.Y_EXT_MIN, ba.Z_EXT_TOP), f"H {ba.EXT_H:.1f} mm", (-78, 0), fs)
    r = ba.SMA_HOLE_D / 2
    dim_world(draw, info, (ba.X_EXT_MAX, ba.SMA_AXIS_Y - r, ba.Z_SMA_AXIS + r), (ba.X_EXT_MAX, ba.SMA_AXIS_Y + r, ba.Z_SMA_AXIS + r), f"bore D={ba.SMA_HOLE_D:.1f}", (0, -50), fs, color=ACCENT)
    callout(draw, info, (ba.X_EXT_MAX, ba.SMA_AXIS_Y, ba.Z_SMA_AXIS - r), f"Axis Y=11.0, Z={ba.Z_SMA_AXIS:.1f} (v1 position)", (30, 95), fs, color=DIM)
    callout(draw, info, (ba.X_EXT_MAX, ba.SMA_AXIS_Y + ba.SMA_POCKET_R * 0.7, ba.Z_SMA_AXIS + ba.SMA_POCKET_R * 0.7), f"collar pocket R{ba.SMA_POCKET_R:.0f}, {ba.SMA_POCKET_DEPTH:.1f} deep", (150, -60), fs, color=ACCENT)
    callout(draw, info, (ba.X_EXT_MAX, ba.SMA_AXIS_Y, -3.0), "Lid SMA plug fills U-slot", (-170, -30), fs, color=ACCENT)
    add_header(img, "04. Right View (+X)  ·  SMA bore restored to v1 geometry",
               [f"Bore D{ba.SMA_HOLE_D:.1f} + {ba.SMA_SHOULDER_FLARE:.1f} mm flare, axis Z={ba.Z_SMA_AXIS:.1f} = E07 mid-plane (v1.2 had -5.8, which tilted the board).",
                f"Wall at the bore is {ba.WALL_SMA_T:.1f} mm (5.5 mm thread exposed as in v1); rest of the wall is {ba.WALL_T:.1f} mm."])
    save_png(img, "04_right_sma.png")


def render_05_joint_closeup(base, lid):
    w, h = 1800, 1280
    po, pn = [10.0, 0.0, 0.0], [1.0, 0.0, 0.0]     # section at X = 10 (inside bump pad 4..12)
    base_s = trimesh.intersections.slice_mesh_plane(base, plane_normal=pn, plane_origin=po, cap=True)
    lid_s = trimesh.intersections.slice_mesh_plane(lid, plane_normal=pn, plane_origin=po, cap=True)
    items = [(base_s, BASE_COL), (lid_s, LID_COL)]
    zoom = ([10.0, -3.6, -1.5], [10.5, 1.8, 9.5])
    img, info = rasterize_items(items, rot_left_minus_x(), w, h, margin=0.12, zoom_bounds=zoom, y_shift_frac=0.0)
    img = draw_edges(img, [base_s, lid_s], info, width=2)
    draw = ImageDraw.Draw(img)
    fs = font(21, bold=True)
    yt = ba.Y_INT_MIN - ba.TONGUE_T
    callout(draw, info, (10.0, ba.Y_EXT_MIN + 0.8, ba.Z_SPLIT + 2.5), f"Lid skirt {ba.SKIRT_T:.1f} mm solid", (-230, -70), fs, color=DIM)
    callout(draw, info, (10.0, yt + 0.5, ba.Z_SPLIT + 1.0), f"Base tongue {ba.TONGUE_T:.1f} mm, {ba.TONGUE_H:.1f} mm engaged", (210, 40), fs, color=ACCENT)
    callout(draw, info, (10.0, yt - ba.BUMP_H * 0.5, ba.BUMP_Z), f"bump {ba.BUMP_H:.1f} mm (0.2 mm gap)", (-230, 90), fs, color=ACCENT)
    callout(draw, info, (10.0, ba.Y_EXT_MIN + 1.4, ba.Z_SPLIT), "seat Z=+1.6", (-180, 140), fs, color=DIM)
    callout(draw, info, (10.0, 0.5, ba.Z_INT_TOP), f"ceiling Z={ba.Z_INT_TOP:.1f}", (130, -60), fs, color=DIM)
    add_header(img, "05. Joint Close-Up (section X = 10 mm)  ·  Friction lip",
               [f"Skirt {ba.SKIRT_T:.1f} + clearance {ba.JOINT_CLEAR:.1f} + tongue {ba.TONGUE_T:.1f} = wall {ba.WALL_T:.1f} mm. 5 triangular bumps (45-deg flanks) give a light press fit.",
                "All walls are solid rings printed as perimeters; nothing thinner than 1.0 mm and nothing that flexes."])
    save_png(img, "05_joint_closeup.png")


def render_06_section_e07(base, lid):
    w, h = 1800, 1280
    po, pn = [0.0, 11.0, 0.0], [0.0, 1.0, 0.0]     # section through SMA axis / J3 / E07 centre line
    base_s = trimesh.intersections.slice_mesh_plane(base, plane_normal=pn, plane_origin=po, cap=True)
    lid_s = trimesh.intersections.slice_mesh_plane(lid, plane_normal=pn, plane_origin=po, cap=True)
    pcb = []
    for m, col in make_reference_revA_meshes():
        ms = trimesh.intersections.slice_mesh_plane(m, plane_normal=pn, plane_origin=po, cap=True)
        if len(ms.faces) > 0:
            pcb.append((ms, col))
    items = [(base_s, BASE_COL), (lid_s, LID_COL)] + pcb
    img, info = rasterize_items(items, rot_front_minus_y(), w, h, margin=0.25, y_shift_frac=-0.04)
    img = draw_edges(img, [base_s, lid_s] + [m for m, _ in pcb], info, width=2)
    draw = ImageDraw.Draw(img)
    fs = font(20, bold=True)
    xL, xR = ba.X_EXT_MIN - 1.0, ba.X_EXT_MAX + 1.0
    for z, txt, col in ((ba.Z_E07_TOP, f"E07 top {ba.Z_E07_TOP:.1f}", ACCENT), (ba.Z_SMA_AXIS, f"SMA axis {ba.Z_SMA_AXIS:.1f} = E07 mid", ACCENT), (ba.Z_RIB_TOP, f"shelf top {ba.Z_RIB_TOP:.1f}", DIM)):
        pa = world_to_pix(info, (xL, 11.0, z)); pb = world_to_pix(info, (xR, 11.0, z))
        draw.line([tuple(pa), tuple(pb)], fill=col, width=1)
    callout(draw, info, (30.0, 11.0, ba.Z_E07_TOP), f"E07 top {ba.Z_E07_TOP:.1f} (level)", (90, -110), fs, color=ACCENT)
    callout(draw, info, (ba.X_INT_MAX + 1.0, 11.0, ba.Z_SMA_AXIS), f"SMA axis {ba.Z_SMA_AXIS:.1f} = E07 mid-plane", (-10, 140), fs, color=ACCENT)
    callout(draw, info, (10.0, 21.0, ba.Z_RIB_TOP), f"rear shelf top {ba.Z_RIB_TOP:.1f} (0.3 below E07)", (-150, 120), fs, color=DIM)
    callout(draw, info, (14.0, 11.0, ba.Z_INT_BOT), f"floor {ba.Z_INT_BOT:.1f}", (-90, 70), fs, color=DIM)
    callout(draw, info, (14.0, 11.0, ba.Z_USBC_BOT), f"USB-C bottom {ba.Z_USBC_BOT:.1f}: 5.0 above E07", (-170, -60), fs, color=DIM)
    callout(draw, info, (9.0, 11.0, ba.CARRIER_T + ba.PIN_PROTRUDE), f"pins +{ba.PIN_PROTRUDE:.1f} vs ceiling {ba.Z_INT_TOP:.1f}", (-150, -90), fs, color=DIM)
    add_header(img, "06. Section Y = 11 mm  ·  E07 level & SMA axis share one reference",
               [f"E07 Z {ba.Z_E07_BOT:.1f}..{ba.Z_E07_TOP:.1f}; SMA axis = E07 mid-plane; two floor shelves (Y bands, behind the cut) hold the board level.",
                f"Stack: pins {ba.PIN_PROTRUDE:.1f} + carrier 1.6 + {-ba.Z_E07_COMP_BOT:.1f} = {ba.PIN_PROTRUDE + 1.6 - ba.Z_E07_COMP_BOT:.1f} mm (reading 9 = 22)."])
    save_png(img, "06_section_e07_level.png")


def main():
    base = load_mesh(Path(__file__).resolve().parent / "out" / "rf433_revA_v1_3_base.stl")
    lid = load_mesh(Path(__file__).resolve().parent / "out" / "rf433_revA_v1_3_lid.stl")
    render_01_iso(base, lid); render_02_exploded(base, lid); render_03_front_usbc(base, lid)
    render_04_right_sma(base, lid); render_05_joint_closeup(base, lid); render_06_section_e07(base, lid)
    print("All revA v1.3 previews generated.")


if __name__ == "__main__":
    main()
