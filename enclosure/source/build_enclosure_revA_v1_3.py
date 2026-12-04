#!/usr/bin/env python3
"""
RF433-C3 rev A Enclosure — v1.3 (E07 level fix + friction-lip lid joint, Stack-up S2).

Changes vs v1.2:
  1. Tilt fix: E07/SMA Z chain reverted to the v1 chain (E07 top -13.2, SMA axis -13.8 = E07 mid-plane,
     bore D7.6 + 1.2 flare). Ruler reading (6)=9 is rejected: the total (9)=22 only closes with E07 at ~13.2
     (pins 4.0 + 1.6 + 16.4). v1.2 USB-C hole is kept. Floor shelves under the E07 long edges rest the
     board level (0.3 mm gap), referenced to Z_E07_BOT, same parameter as the SMA axis.
  2. Floor lowered 1.8 mm (Z_INT_BOT -19.2 -> -17.4).
  3. Lid joint: slotted snap cantilevers removed. Thick friction lip: lid skirt 1.6 mm, base tongue 1.0 mm,
     0.2 mm clearance, 3.0 mm engagement, 5 small 0.3 mm retention bumps on the tongue. No thin beams.
Print orientations (FDM, no supports): base upright on Z_EXT_BOT, lid upside-down on Z_EXT_TOP.
"""

from __future__ import annotations

import json
from pathlib import Path

from build123d import (
    Align,
    BuildLine,
    BuildSketch,
    Compound,
    Cylinder,
    Location,
    Locations,
    Plane,
    Polyline,
    Rectangle,
    RectangleRounded,
    Solid,
    chamfer,
    export_stl,
    extrude,
    make_face,
)

OUT = Path(__file__).resolve().parent / "out"
PREV = OUT / "previews"
PREV.mkdir(parents=True, exist_ok=True)

# ===========================================================================
# 1. MEASURED CARRIER PCB & COMPONENT XY GEOMETRY (from KiCad rev A + E07 spec)
# ===========================================================================
PCB_W = 29.0               # X: 0 .. 29.0 mm
PCB_D = 25.0               # Y: 0 .. 25.0 mm
CARRIER_T = 1.6            # Z: 0 .. +1.6 mm

# Headers & components on F-face
J1_X = 9.00                # 1x9, Y = 3.00 .. 23.32
J2_X = 24.24               # 1x9, Y = 3.00 .. 23.32
J3_ODD_X = 2.50            # 2x4
J3_EVEN_X = 5.04           # Y = 7.19 .. 14.81

C1_KEEPOUT_X = (0.85, 5.85)
C1_KEEPOUT_Y = (15.90, 20.90)
C2_KEEPOUT_X = (0.83, 5.47)
C2_KEEPOUT_Y = (2.92, 5.08)

# E07-M1101D-SMA (15.0 x 28.0 x 1.2 mm)
E07_X0 = 0.90
E07_X1 = 28.90
E07_Y0 = 3.50
E07_Y1 = 18.50
E07_PCB_T = 1.2
SMA_AXIS_Y = 11.00
SMA_TIP_X = 38.50

# 2.4 GHz antenna keepout (+Y edge)
ANT2G4_KEEPOUT_X = (7.0, 26.5)
ANT2G4_KEEPOUT_Y = (21.7, 25.0)

# ===========================================================================
# 2. STACK Z CHAIN (all Z parameters live here). Z = 0 is the carrier F-face, negative = down.
# ===========================================================================
STACK_MODE = "S2"
RULER_TOL = 1.0            # user's ruler readings are +-1 mm

# --- ruler readings kept for the record ---
M1_USBC_TOP_DEPTH = 5.0    # (1) carrier -> USB-C shell top      (USED, user says port now aligned)
M2_USBC_BOT_DEPTH = 8.0    # (2) carrier -> USB-C shell bottom   (USED)
M4_LEFT, M4_RIGHT = 14.0, 9.0   # (4)                           (USED, see v1.2 notes)
M5_USBC_PROTRUDE = 0.0     # (5)
M6_E07_TOP_DEPTH_RULER = 9.0    # (6) REJECTED: tilted E07 in v1.2; (9) only closes with E07 ~13.2 deep
M9_STACK_TOTAL = 22.0      # (9) pin tip -> lowest point         (USED, now consistent)

# --- SuperMini / USB-C (unchanged from v1.2) ---
SM_W, SM_L, SM_PCB_T = 18.0, 22.52, 1.0
USBC_SHELL_W, USBC_SHELL_H = 8.94, 3.2
USBC_H = USBC_SHELL_H
HEADER_SPACER_H = 0.0
USBC_PROTRUDE_Y = M5_USBC_PROTRUDE
USBC_CENTER_X_M4FIT = M4_LEFT + (PCB_W - M4_LEFT - M4_RIGHT - USBC_SHELL_W) / 2.0 + USBC_SHELL_W / 2.0
USBC_CENTER_X_J1J2 = (J1_X + J2_X) / 2.0
USBC_CENTER_X = round((USBC_CENTER_X_M4FIT + USBC_CENTER_X_J1J2) / 2.0, 2)          # 16.81
Z_USBC_TOP = -M1_USBC_TOP_DEPTH                                                      # -5.0
Z_USBC_BOT = Z_USBC_TOP - USBC_SHELL_H                                               # -8.2
USBC_HOLE_Z_SHIFT = 0.5
Z_USBC_CENTER = -(M1_USBC_TOP_DEPTH + M2_USBC_BOT_DEPTH) / 2.0 + USBC_HOLE_Z_SHIFT  # -6.0
Z_SM_BOT = Z_USBC_TOP
Z_SM_TOP = Z_SM_BOT + SM_PCB_T                                                       # -4.0
HDR_SM_H = -Z_SM_TOP                                                                 # 4.0 (mock only)

# --- E07 / SMA: v1 chain.  E07 hangs from J3, so its depth = J3 height ---
E07_TOP_DEPTH = 13.2       # v1 chain value (v1.2's 9.0 tilted the board)
E07_COMP_H = 2.0           # assumed height of parts under the E07 board
Z_E07_TOP = -E07_TOP_DEPTH                                                           # -13.2
Z_E07_BOT = Z_E07_TOP - E07_PCB_T                                                    # -14.4
Z_E07_COMP_BOT = Z_E07_BOT - E07_COMP_H                                              # -16.4
SMA_AXIS_ABOVE_E07_MID = 0.0                                                         # v1: axis at E07 mid-plane
Z_SMA_AXIS = (Z_E07_TOP + Z_E07_BOT) / 2.0 + SMA_AXIS_ABOVE_E07_MID                  # -13.8
E07_USBC_CLEAR = Z_USBC_BOT - Z_E07_TOP                                              # 5.0 (gap between USB-C bottom and E07 top)

# --- level rest for the E07: floor shelves under the long board edges (outer 1.0 mm band only) ---
E07_REST_GAP = 0.3                                   # board hangs free by 0.3 mm, shelves stop any tilt/sag
E07_EDGE_BAND = 1.0                                  # shelves overlap board only 1.0 mm (assumed component keepout starts at 1.5 mm)
Z_RIB_TOP = Z_E07_BOT - E07_REST_GAP                                                 # -14.7
RIB_X0, RIB_X1 = -0.5, 27.0                      # stops short of the SMA end (bore supports that)

# --- stack height: (9) closes with the v1 chain ---
PIN_PROTRUDE = M9_STACK_TOTAL - CARRIER_T + Z_E07_COMP_BOT                           # 22 - 1.6 - 16.4 = 4.0
FLOOR_CLEAR = 1.0                                    # below E07 parts (covers +-1 ruler on (9) exactly)
Z_INT_BOT = Z_E07_COMP_BOT - FLOOR_CLEAR                                             # -17.4  (v1.2: -19.2)
LID_CLEAR = 0.6
Z_INT_TOP = CARRIER_T + PIN_PROTRUDE + RULER_TOL + LID_CLEAR                         # 7.2
Z_SPLIT = CARRIER_T                                                                  # 1.6

# ===========================================================================
# 3. ENCLOSURE WALLS, OPENINGS, FRICTION-LIP JOINT (mm)
# ===========================================================================
SKIRT_T = 1.6              # lid skirt thickness (solid ring, no slots)
JOINT_CLEAR = 0.2          # lip clearance per side
TONGUE_T = 1.0             # base inner tongue thickness
WALL_T = SKIRT_T + JOINT_CLEAR + TONGUE_T            # 2.8
TONGUE_H = 3.0             # engagement depth
BUMP_H = 0.3               # retention bump height (0.1 interference); tune 0.2..0.4
BUMP_LEN = 8.0
BUMP_Z = Z_SPLIT + 1.5     # bump apex height (45-deg flanks, self-supporting)
BUMP_X_PADS = [(4.0, 12.0), (20.0, 28.0)]            # on both +-Y tongues
BUMP_Y_PAD = (8.0, 16.0)                              # on -X tongue

WALL_SMA_T = 1.6           # wall left at the SMA bore (exposed thread 5.5 mm, as v1)
SMA_POCKET_R = 5.0         # antenna-collar pocket on +X outer face
SMA_POCKET_DEPTH = WALL_T - WALL_SMA_T               # 1.2
BASE_FLOOR_T = 2.0
LID_ROOF_T = 2.0

PCB_CLEAR_XY = 0.50
SMA_FLANGE_ROOM = 2.50

X_INT_MIN = -PCB_CLEAR_XY
X_INT_MAX = E07_X1 + SMA_FLANGE_ROOM                 # 31.40
Y_INT_MIN = -(USBC_PROTRUDE_Y + PCB_CLEAR_XY)
Y_INT_MAX = PCB_D + PCB_CLEAR_XY

X_EXT_MIN = X_INT_MIN - WALL_T
X_EXT_MAX = X_INT_MAX + WALL_T
Y_EXT_MIN = Y_INT_MIN - WALL_T
Y_EXT_MAX = Y_INT_MAX + WALL_T

Z_EXT_BOT = Z_INT_BOT - BASE_FLOOR_T                 # -19.4
Z_EXT_TOP = Z_INT_TOP + LID_ROOF_T                   # 9.2

EXT_W = X_EXT_MAX - X_EXT_MIN
EXT_D = Y_EXT_MAX - Y_EXT_MIN
EXT_H = Z_EXT_TOP - Z_EXT_BOT

# USB-C opening: unchanged from v1.2
USBC_CLR, USBC_X_EXTRA, USBC_Z_EXTRA = 0.8, 1.0, 1.6
USBC_OPEN_W = round(USBC_SHELL_W + 2 * USBC_CLR + USBC_X_EXTRA, 1)    # 11.5
USBC_OPEN_H = round(USBC_SHELL_H + 2 * USBC_CLR + USBC_Z_EXTRA, 1)    # 6.4
USBC_OPEN_R = 1.6
USBC_CBORE_W, USBC_CBORE_H, USBC_CBORE_DEPTH, USBC_CBORE_R = 14.6, 8.6, 1.3, 1.9

# SMA opening: v1 geometry
SMA_HOLE_D = 7.60
SMA_SHOULDER_FLARE = 1.20
TONGUE_SIDE_CLR = 0.15     # lid SMA plug side clearance

# 2.4 GHz rear wall grille (+Y wall)
ANT2G4_WALL_T = 1.2
ANT2G4_WIN_X0, ANT2G4_WIN_X1 = 7.0, 24.8
ANT2G4_WIN_Z0, ANT2G4_WIN_Z1 = -10.5, -0.4
ANT2G4_SLOT_XS = [9.0, 12.5, 16.0, 19.5, 23.0]
ANT2G4_SLOT_W, ANT2G4_SLOT_H = 2.0, 8.0

EXT_CORNER_R = 2.0
EDGE_CHAMFER = 0.5


# ===========================================================================
# HELPERS
# ===========================================================================
def box_at(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Solid:
    return Solid.make_box(
        x1 - x0, y1 - y0, z1 - z0,
        Plane(origin=(x0, y0, z0)),
    )


def rounded_rect_prism(
    x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, r: float
) -> Solid:
    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    w = x1 - x0
    d = y1 - y0
    h = z1 - z0
    with BuildSketch(Plane.XY.offset(z0)) as sk:
        with Locations((cx, cy)):
            if r > 1e-4:
                RectangleRounded(w, d, r)
            else:
                Rectangle(w, d)
    sol = extrude(sk.sketch, amount=h)
    return sol.solid() if hasattr(sol, "solid") else list(sol.solids())[0]


def stadium_prism_y(cx: float, cz: float, w: float, h: float, y0: float, y1: float, r: float) -> Solid:
    pln = Plane(origin=(cx, y0, cz), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    with BuildSketch(pln) as sk:
        RectangleRounded(w, h, r)
    sol = extrude(sk.sketch, amount=(y1 - y0))
    return sol.solid() if hasattr(sol, "solid") else list(sol.solids())[0]


def only_solid(shape, label="part") -> Solid:
    sols = list(shape.solids()) if hasattr(shape, "solids") else [shape]
    if len(sols) != 1:
        raise RuntimeError(f"{label}: expected 1 solid, got {len(sols)}")
    return sols[0]


def bbox_dict(shape) -> dict:
    bb = shape.bounding_box()
    return {
        "min": [round(bb.min.X, 3), round(bb.min.Y, 3), round(bb.min.Z, 3)],
        "max": [round(bb.max.X, 3), round(bb.max.Y, 3), round(bb.max.Z, 3)],
        "size": [
            round(bb.max.X - bb.min.X, 3),
            round(bb.max.Y - bb.min.Y, 3),
            round(bb.max.Z - bb.min.Z, 3),
        ],
    }


def export_step_ocp(shape, path: Path):
    from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
    from OCP.IFSelect import IFSelect_ReturnStatus

    writer = STEPControl_Writer()
    solids = list(shape.solids()) if hasattr(shape, "solids") else [shape]
    if not solids:
        solids = [shape]
    for s in solids:
        wrapped = s.wrapped if hasattr(s, "wrapped") else s
        writer.Transfer(wrapped, STEPControl_AsIs)
    status = writer.Write(str(path))
    if int(status) != int(IFSelect_ReturnStatus.IFSelect_RetDone):
        raise RuntimeError(f"STEP write failed for {path}: {status}")


def check_watertight(path: Path) -> dict:
    import trimesh

    m = trimesh.load(str(path), force="mesh")
    if isinstance(m, trimesh.Scene):
        m = m.dump(concatenate=True)
    comps = m.split(only_watertight=False)
    return {
        "file": str(path),
        "vertices": int(len(m.vertices)),
        "faces": int(len(m.faces)),
        "is_watertight": bool(m.is_watertight),
        "components": len(comps),
        "all_components_watertight": bool(all(c.is_watertight for c in comps)),
        "is_winding_consistent": bool(getattr(m, "is_winding_consistent", False)),
        "is_volume": bool(getattr(m, "is_volume", False)),
        "euler_number": int(m.euler_number) if m.is_watertight else None,
        "volume_mm3": round(float(m.volume), 2) if m.is_volume else None,
        "extents_mm": [round(float(x), 3) for x in m.extents],
        "degenerate_faces": int((m.area_faces < 1e-12).sum()) if hasattr(m, "area_faces") else None,
    }


# ===========================================================================
# BUILD BASE
# ===========================================================================
def sma_pocket(x_ext_face: float) -> Solid:
    h = SMA_POCKET_DEPTH + 1.0
    return Cylinder(
        radius=SMA_POCKET_R, height=h, rotation=(0, 90, 0),
        align=(Align.CENTER, Align.CENTER, Align.CENTER),
    ).move(Location((x_ext_face - SMA_POCKET_DEPTH + h / 2.0, SMA_AXIS_Y, Z_SMA_AXIS)))


def build_base() -> Solid:
    outer = rounded_rect_prism(X_EXT_MIN, X_EXT_MAX, Y_EXT_MIN, Y_EXT_MAX, Z_EXT_BOT, Z_SPLIT, EXT_CORNER_R)
    bot_edges = [
        e for e in outer.edges()
        if abs(e.bounding_box().min.Z - Z_EXT_BOT) < 1e-4 and abs(e.bounding_box().max.Z - Z_EXT_BOT) < 1e-4
    ]
    outer = chamfer(bot_edges, EDGE_CHAMFER)

    # Inner tongue: 1.0 mm thick ring, Z = Z_SPLIT .. Z_SPLIT + TONGUE_H
    t_x0, t_x1 = X_INT_MIN - TONGUE_T, X_INT_MAX + TONGUE_T
    t_y0, t_y1 = Y_INT_MIN - TONGUE_T, Y_INT_MAX + TONGUE_T
    tongue = rounded_rect_prism(t_x0, t_x1, t_y0, t_y1, Z_SPLIT - 0.1, Z_SPLIT + TONGUE_H, 0.5)
    t_top = [
        e for e in tongue.edges()
        if abs(e.bounding_box().min.Z - (Z_SPLIT + TONGUE_H)) < 1e-3 and abs(e.bounding_box().max.Z - (Z_SPLIT + TONGUE_H)) < 1e-3
    ]
    tongue = chamfer(t_top, 0.3)
    part = outer.fuse(tongue)

    cavity = box_at(X_INT_MIN, X_INT_MAX, Y_INT_MIN, Y_INT_MAX, Z_INT_BOT, Z_SPLIT + TONGUE_H + 1.0)
    part = part.cut(cavity)

    # Retention bumps on the tongue outer faces (triangular, 45-deg flanks -> print without support)
    b = BUMP_H
    for (xa, xb) in BUMP_X_PADS:
        pln = Plane(origin=(xa, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        for yface, sgn in ((t_y0, -1.0), (t_y1, 1.0)):
            with BuildSketch(pln) as sk:
                with BuildLine():
                    Polyline((yface - sgn * 0.1, BUMP_Z - b - 0.1), (yface + sgn * b, BUMP_Z),
                             (yface - sgn * 0.1, BUMP_Z + b + 0.1), close=True)
                make_face()
            part = part.fuse(only_solid(extrude(sk.sketch, amount=(xb - xa)), "bump_y"))
    ya, yb = BUMP_Y_PAD
    pln = Plane(origin=(0.0, ya, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    with BuildSketch(pln) as sk:
        with BuildLine():
            Polyline((t_x0 + 0.1, BUMP_Z - b - 0.1), (t_x0 - b, BUMP_Z), (t_x0 + 0.1, BUMP_Z + b + 0.1), close=True)
        make_face()
    part = part.fuse(only_solid(extrude(sk.sketch, amount=-(yb - ya)), "bump_x"))

    # Carrier PCB support shoulders (Z_top = 0.0, 45-deg self-supporting underside)
    def add_ledge_x(x_wall: float, x_tip: float, y0: float, y1: float, ledge_h: float = 1.6):
        dx = abs(x_tip - x_wall)
        pln = Plane(origin=(0.0, y0, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
        with BuildSketch(pln) as sk:
            with BuildLine():
                if x_tip > x_wall:
                    Polyline(
                        (x_wall - 0.1, -ledge_h - dx),
                        (x_tip, -ledge_h),
                        (x_tip, 0.0),
                        (x_wall - 0.1, 0.0),
                        (x_wall - 0.1, -ledge_h - dx),
                        close=True,
                    )
                else:
                    Polyline(
                        (x_wall + 0.1, -ledge_h - dx),
                        (x_tip, -ledge_h),
                        (x_tip, 0.0),
                        (x_wall + 0.1, 0.0),
                        (x_wall + 0.1, -ledge_h - dx),
                        close=True,
                    )
            make_face()
        sol = extrude(sk.sketch, amount=-(y1 - y0))
        return only_solid(sol, "ledge_x")

    def add_ledge_y(y_wall: float, y_tip: float, x0: float, x1: float, ledge_h: float = 1.6):
        dy = abs(y_tip - y_wall)
        pln = Plane(origin=(x0, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        with BuildSketch(pln) as sk:
            with BuildLine():
                if y_tip > y_wall:
                    Polyline(
                        (y_wall - 0.1, -ledge_h - dy),
                        (y_tip, -ledge_h),
                        (y_tip, 0.0),
                        (y_wall - 0.1, 0.0),
                        (y_wall - 0.1, -ledge_h - dy),
                        close=True,
                    )
                else:
                    Polyline(
                        (y_wall + 0.1, -ledge_h - dy),
                        (y_tip, -ledge_h),
                        (y_tip, 0.0),
                        (y_wall + 0.1, 0.0),
                        (y_wall + 0.1, -ledge_h - dy),
                        close=True,
                    )
            make_face()
        sol = extrude(sk.sketch, amount=(x1 - x0))
        return only_solid(sol, "ledge_y")

    part = part.fuse(add_ledge_x(X_INT_MIN, 0.65, 0.0, 25.0))
    part = part.fuse(add_ledge_y(Y_INT_MIN, 2.30, 0.0, 6.8))
    part = part.fuse(add_ledge_y(Y_INT_MAX, 21.6, 0.0, 6.8))

    part = part.fuse(add_ledge_x(X_INT_MAX, 26.20, Y_INT_MIN, 5.2))
    part = part.fuse(add_ledge_x(X_INT_MAX, 26.20, 17.5, Y_INT_MAX))
    part = part.fuse(add_ledge_y(Y_INT_MIN, 2.30, 25.8, 29.4))
    part = part.fuse(add_ledge_y(Y_INT_MAX, 22.0, 25.8, 29.4))

    part = part.fuse(box_at(29.40, X_INT_MAX + 0.1, Y_INT_MIN, 5.2, -4.5, CARRIER_T))
    part = part.fuse(box_at(29.40, X_INT_MAX + 0.1, 17.5, Y_INT_MAX, -4.5, CARRIER_T))
    part = part.fuse(add_ledge_x(X_INT_MAX, 29.40, Y_INT_MIN, 5.2, ledge_h=4.5))
    part = part.fuse(add_ledge_x(X_INT_MAX, 29.40, 17.5, Y_INT_MAX, ledge_h=4.5))

    # -----------------------------------------------------------------------
    # E07 level rest: solid floor shelves under the two long E07 edges (Y outer 1.0 mm band only).
    # Top = Z_E07_BOT - E07_REST_GAP; vertical sides, fused to floor and walls -> no supports.
    # -----------------------------------------------------------------------
    part = part.fuse(box_at(RIB_X0, RIB_X1, Y_INT_MIN - 0.1, E07_Y0 + E07_EDGE_BAND, Z_INT_BOT - 0.1, Z_RIB_TOP))
    part = part.fuse(box_at(RIB_X0, RIB_X1, E07_Y1 - E07_EDGE_BAND, Y_INT_MAX + 0.1, Z_INT_BOT - 0.1, Z_RIB_TOP))

    # 1) USB-C (-Y wall)
    part = part.cut(stadium_prism_y(USBC_CENTER_X, Z_USBC_CENTER, USBC_OPEN_W, USBC_OPEN_H,
                                    Y_EXT_MIN - 0.5, Y_INT_MIN + 0.5, USBC_OPEN_R))
    part = part.cut(stadium_prism_y(USBC_CENTER_X, Z_USBC_CENTER, USBC_CBORE_W, USBC_CBORE_H,
                                    Y_EXT_MIN - 0.2, Y_EXT_MIN + USBC_CBORE_DEPTH, USBC_CBORE_R))

    # 2) SMA bore + U-slot through the full +X wall, open to the top
    sma_r = SMA_HOLE_D / 2.0
    sma_cyl = Cylinder(radius=sma_r, height=(WALL_T + 2.0), rotation=(0, 90, 0),
                       align=(Align.CENTER, Align.CENTER, Align.CENTER)
                       ).move(Location(((X_INT_MAX + X_EXT_MAX) / 2.0, SMA_AXIS_Y, Z_SMA_AXIS)))
    pln_sma = Plane(origin=(X_INT_MAX - 0.8, SMA_AXIS_Y, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    with BuildSketch(pln_sma) as sk:
        with BuildLine():
            Polyline((-sma_r, Z_SMA_AXIS), (-sma_r - SMA_SHOULDER_FLARE, Z_SMA_AXIS + SMA_SHOULDER_FLARE),
                     (-sma_r - SMA_SHOULDER_FLARE, Z_SPLIT + TONGUE_H + 1.0),
                     (sma_r + SMA_SHOULDER_FLARE, Z_SPLIT + TONGUE_H + 1.0),
                     (sma_r + SMA_SHOULDER_FLARE, Z_SMA_AXIS + SMA_SHOULDER_FLARE),
                     (sma_r, Z_SMA_AXIS), (-sma_r, Z_SMA_AXIS), close=True)
        make_face()
    sma_slot = extrude(sk.sketch, amount=(WALL_T + 1.6))
    part = part.cut(sma_cyl).cut(only_solid(sma_slot, "sma_slot"))
    part = part.cut(sma_pocket(X_EXT_MAX))

    # 3) 2.4 GHz rear window + RF slots
    rec_d = WALL_T - ANT2G4_WALL_T
    pln_rec = Plane(origin=(ANT2G4_WIN_X0, 0.0, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    with BuildSketch(pln_rec) as sk:
        with BuildLine():
            Polyline((Y_EXT_MAX - rec_d, ANT2G4_WIN_Z0), (Y_EXT_MAX + 0.5, ANT2G4_WIN_Z0),
                     (Y_EXT_MAX + 0.5, ANT2G4_WIN_Z1 + rec_d), (Y_EXT_MAX - rec_d, ANT2G4_WIN_Z1),
                     (Y_EXT_MAX - rec_d, ANT2G4_WIN_Z0), close=True)
        make_face()
    part = part.cut(only_solid(extrude(sk.sketch, amount=(ANT2G4_WIN_X1 - ANT2G4_WIN_X0)), "ant_rec"))
    slot_cz = (ANT2G4_WIN_Z0 + ANT2G4_WIN_Z1) / 2.0
    for sx in ANT2G4_SLOT_XS:
        part = part.cut(stadium_prism_y(sx, slot_cz, ANT2G4_SLOT_W, ANT2G4_SLOT_H,
                                        Y_INT_MAX - 0.5, Y_EXT_MAX + 0.5, ANT2G4_SLOT_W / 2.0 - 0.05))
    return only_solid(part, "base")


# ===========================================================================
# BUILD LID
# ===========================================================================
def build_lid() -> Solid:
    outer = rounded_rect_prism(X_EXT_MIN, X_EXT_MAX, Y_EXT_MIN, Y_EXT_MAX, Z_SPLIT, Z_EXT_TOP, EXT_CORNER_R)
    top_edges = [
        e for e in outer.edges()
        if abs(e.bounding_box().min.Z - Z_EXT_TOP) < 1e-4 and abs(e.bounding_box().max.Z - Z_EXT_TOP) < 1e-4
    ]
    outer = chamfer(top_edges, EDGE_CHAMFER)

    # Skirt interior = tongue outer face + JOINT_CLEAR  -> 1.6 mm solid skirt all round
    sk_x0 = X_INT_MIN - TONGUE_T - JOINT_CLEAR
    sk_x1 = X_INT_MAX + TONGUE_T + JOINT_CLEAR
    sk_y0 = Y_INT_MIN - TONGUE_T - JOINT_CLEAR
    sk_y1 = Y_INT_MAX + TONGUE_T + JOINT_CLEAR
    part = outer.cut(rounded_rect_prism(sk_x0, sk_x1, sk_y0, sk_y1, Z_SPLIT - 0.5, Z_INT_TOP, 0.7))

    # 4 corner pads pressing the carrier B-face (pad-free corners)
    for bx0, bx1, by0, by1 in [(0.0, 2.2, 0.0, 2.2), (0.0, 2.2, 22.2, 25.0), (26.2, 28.9, 0.0, 2.8), (26.2, 28.9, 22.2, 25.0)]:
        part = part.fuse(box_at(bx0, bx1, by0, by1, CARRIER_T + 0.10, Z_INT_TOP + 0.2))

    # +X SMA plug: fills the U-slot down to the SMA axis, full wall thickness
    sma_r = SMA_HOLE_D / 2.0
    w_half = sma_r + SMA_SHOULDER_FLARE - TONGUE_SIDE_CLR
    pln_lt = Plane(origin=(X_INT_MAX, SMA_AXIS_Y, 0.0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    with BuildSketch(pln_lt) as sk:
        with BuildLine():
            Polyline((-sma_r + TONGUE_SIDE_CLR, Z_SMA_AXIS), (-w_half, Z_SMA_AXIS + SMA_SHOULDER_FLARE),
                     (-w_half, Z_INT_TOP + 0.2), (w_half, Z_INT_TOP + 0.2),
                     (w_half, Z_SMA_AXIS + SMA_SHOULDER_FLARE), (sma_r - TONGUE_SIDE_CLR, Z_SMA_AXIS),
                     (-sma_r + TONGUE_SIDE_CLR, Z_SMA_AXIS), close=True)
        make_face()
    plug = only_solid(extrude(sk.sketch, amount=WALL_T), "sma_plug")
    bore = Cylinder(radius=sma_r, height=(WALL_T + 2.0), rotation=(0, 90, 0),
                    align=(Align.CENTER, Align.CENTER, Align.CENTER)
                    ).move(Location(((X_INT_MAX + X_EXT_MAX) / 2.0, SMA_AXIS_Y, Z_SMA_AXIS)))
    plug = plug.cut(bore).cut(sma_pocket(X_EXT_MAX))
    part = part.fuse(plug)
    return only_solid(part, "lid")


def main():
    print("Building RF433-C3 rev A v1.3 base...")
    base = build_base()
    print("  base bbox:", bbox_dict(base))
    print("Building v1.3 lid...")
    lid = build_lid()
    print("  lid bbox:", bbox_dict(lid))
    assembled = Compound(children=[base, lid])
    files = {k: OUT / f"rf433_revA_v1_3_{k.split('_')[0]}.{k.split('_')[1]}" for k in
             ("base_step", "base_stl", "lid_step", "lid_stl", "assembled_step", "assembled_stl")}
    export_step_ocp(base, files["base_step"]); export_stl(base, str(files["base_stl"]), tolerance=0.04, angular_tolerance=0.12)
    export_step_ocp(lid, files["lid_step"]); export_stl(lid, str(files["lid_stl"]), tolerance=0.04, angular_tolerance=0.12)
    export_step_ocp(assembled, files["assembled_step"]); export_stl(assembled, str(files["assembled_stl"]), tolerance=0.04, angular_tolerance=0.12)
    watertight = {}
    for key in ("base_stl", "lid_stl", "assembled_stl"):
        rep = check_watertight(files[key]); watertight[key] = rep
        print(f"  {key}: watertight={rep['is_watertight']} comps={rep['components']} vol={rep['volume_mm3']} extents={rep['extents_mm']}")
    meta = {
        "project": "RF433-C3 rev A Enclosure v1.3 (E07 level fix + friction-lip joint)",
        "based_on": "v1.2",
        "units": "mm",
        "external_dimensions_mm": {"width_X": round(EXT_W, 3), "depth_Y": round(EXT_D, 3), "height_Z": round(EXT_H, 3)},
        "z_chain": {
            "Z_USBC_TOP": Z_USBC_TOP, "Z_USBC_BOT": Z_USBC_BOT, "Z_USBC_hole_center": Z_USBC_CENTER,
            "Z_E07_TOP": Z_E07_TOP, "Z_E07_BOT": Z_E07_BOT, "Z_E07_COMP_BOT": Z_E07_COMP_BOT,
            "Z_SMA_AXIS": Z_SMA_AXIS, "Z_RIB_TOP": Z_RIB_TOP, "E07_REST_GAP": E07_REST_GAP,
            "E07_USBC_CLEAR": E07_USBC_CLEAR, "PIN_PROTRUDE_derived": PIN_PROTRUDE,
            "Z_INT_BOT": Z_INT_BOT, "Z_INT_TOP": Z_INT_TOP, "Z_EXT_BOT": Z_EXT_BOT, "Z_EXT_TOP": Z_EXT_TOP, "Z_SPLIT": Z_SPLIT,
        },
        "usbc_opening": {"center_xz": [USBC_CENTER_X, Z_USBC_CENTER], "through_wh": [USBC_OPEN_W, USBC_OPEN_H],
                         "counterbore_wh_depth": [USBC_CBORE_W, USBC_CBORE_H, USBC_CBORE_DEPTH]},
        "sma_opening": {"center_yz": [SMA_AXIS_Y, Z_SMA_AXIS], "diameter": SMA_HOLE_D, "flare": SMA_SHOULDER_FLARE,
                        "pocket_r_depth": [SMA_POCKET_R, SMA_POCKET_DEPTH]},
        "joint": {"type": "friction lip (solid ring skirt over base tongue) + 5 retention bumps",
                  "skirt_t": SKIRT_T, "tongue_t": TONGUE_T, "clearance_per_side": JOINT_CLEAR,
                  "engagement": TONGUE_H, "bump_h": BUMP_H, "wall_t": WALL_T},
        "bbox": {"base": bbox_dict(base), "lid": bbox_dict(lid)},
        "watertight": watertight,
        "files": {k: str(v) for k, v in files.items()},
    }
    (OUT / "dimensions_revA_v1_3.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Wrote", OUT / "dimensions_revA_v1_3.json")


if __name__ == "__main__":
    main()
