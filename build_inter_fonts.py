#!/usr/bin/env python3
"""Build Android 16 / LineageOS 23.2 tuned Inter v4.1 font files from official source.

Produces:
  - InterVariable.ttf          (upright variable: opsz 14..32, wght 100..900)
  - InterVariable-Italic.ttf   (humanist italic variable: opsz 14..32, wght 100..900)
  - InterStatic-Regular.ttf    (hinted static 400 weight for RobotoStatic-Regular.ttf)

By default, preserves Inter v4.1's natural metrics (1984 / -494 / 0, USE_TYPO_METRICS=1),
whose cap height (1490) sits mathematically dead-center at y=745 inside the line box
((1984 - 494) / 2 = 745.0). Pass --metrics roboto to match Roboto's tighter 1900 / -500 / 0
vertical box while keeping usWinAscent/usWinDescent safe against diacritic clipping.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import shutil
import time
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import _g_l_y_f as glyf_mod
from fontTools.ttLib.tables import ttProgram
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.iup import iup_delta


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def configure_metrics(font: TTFont, metrics_mode: str) -> None:
    os2 = font["OS/2"]
    hhea = font["hhea"]

    if metrics_mode == "roboto":
        # Match Roboto's 1900 / -500 / 0 line-box height (UPM=2048),
        # while keeping win metrics large enough to avoid vertical clipping.
        asc, desc, gap = 1900, -500, 0
        os2.usWinAscent = max(os2.usWinAscent, 1984)
        os2.usWinDescent = max(os2.usWinDescent, 494)
    elif metrics_mode == "inter":
        # Inter v4.1 natural UI metrics (UPM=2048): exact cap-height centering.
        asc, desc, gap = 1984, -494, 0
        os2.usWinAscent = 1984
        os2.usWinDescent = 494
    else:
        raise ValueError(f"Unsupported metrics mode: {metrics_mode}")

    hhea.ascent = asc
    hhea.descent = desc
    hhea.lineGap = gap

    os2.sTypoAscender = asc
    os2.sTypoDescender = desc
    os2.sTypoLineGap = gap

    # Ensure USE_TYPO_METRICS (bit 7) is enabled so Android/Skia/Minikin/WebView agree.
    os2.fsSelection |= 0x0080


def verify_style_flags(font: TTFont, is_italic: bool) -> None:
    head = font["head"]
    os2 = font["OS/2"]
    post = font["post"]

    if is_italic:
        head.macStyle |= 0x02
        head.macStyle &= ~0x01
        os2.fsSelection |= 0x0001  # ITALIC
        os2.fsSelection &= ~0x0040  # clear REGULAR
        os2.fsSelection &= ~0x0020  # clear BOLD
        if post.italicAngle >= 0:
            raise ValueError(f"Expected negative italicAngle, got {post.italicAngle}")
    else:
        head.macStyle &= ~0x03
        os2.fsSelection |= 0x0040  # REGULAR
        os2.fsSelection &= ~0x0021  # clear BOLD & ITALIC
        if post.italicAngle != 0:
            raise ValueError(f"Expected italicAngle == 0, got {post.italicAngle}")

    os2.usWeightClass = 400
    os2.usWidthClass = 5


# Emoji codepoints present in stock Inter v4.1 but absent from AOSP Roboto-Regular.ttf.
# Unmapping them from cmap lets Android's Minikin fall back to NotoColorEmoji.ttf /
# NotoSansSymbols2 just like stock Android, preventing monochrome emoji hijacking.
EMOJI_COLLISION_CODEPOINTS = frozenset(
    {
        0x2B1C,  # WHITE LARGE SQUARE (Emoji_Presentation=Yes!)
        0x2764,  # HEAVY BLACK HEART
        0x2665,  # BLACK HEART SUIT
        0x2600,  # BLACK SUN WITH RAYS
        0x26A0,  # WARNING SIGN
        0x2B06,  # UPWARDS BLACK ARROW
        0x24C2,  # CIRCLED LATIN CAPITAL LETTER M
        0x23CF,  # EJECT SYMBOL
        0x25B6,  # BLACK RIGHT-POINTING TRIANGLE
        0x25C0,  # BLACK LEFT-POINTING TRIANGLE
    }
)

# Keep only legacy PUA codepoint also present in AOSP Roboto (U+F6C3, comma accent).
# All other Inter PUA entries (U+E000..U+EEE1) are duplicate alternate glyphs already
# reachable via OpenType GSUB features, so unmapping them avoids hijacking icon fonts.
KEEP_PUA_CODEPOINTS = frozenset({0xF6C3})


def sanitize_cmap(font: TTFont) -> tuple[int, int]:
    """Remove emoji-collision and unnecessary PUA mappings from all cmap subtables.

    Leaves glyphOrder, glyf, gvar, HVAR, GSUB, and GPOS glyph IDs untouched.
    """
    removed_emoji = set()
    removed_pua = set()
    for table in font["cmap"].tables:
        if not hasattr(table, "cmap"):
            continue
        for cp in list(table.cmap.keys()):
            if cp in EMOJI_COLLISION_CODEPOINTS:
                del table.cmap[cp]
                removed_emoji.add(cp)
            elif 0xE000 <= cp <= 0xF8FF and cp not in KEEP_PUA_CODEPOINTS:
                del table.cmap[cp]
                removed_pua.add(cp)
    return len(removed_emoji), len(removed_pua)


def _eval_avar(segments: dict[float, float], x: float) -> float:
    """Evaluate a piecewise-linear OpenType avar mapping at normalized coordinate x."""
    pts = sorted(segments.items())
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            if x1 == x0:
                return y1
            return y0 + (x - x0) / (x1 - x0) * (y1 - y0)
    return x


def apply_soft_bold_avar(font: TTFont, bold_target: float) -> dict[float, float]:
    """Remap upper wght avar segments so requested 700 renders as bold_target.

    Leaves 100..500 (including Regular 400 and Medium 500) completely unchanged
    and preserves required OpenType avar endpoints (-1.0, 0.0, 1.0).
    """
    if "avar" not in font or "wght" not in font["avar"].segments:
        return {}
    if not (550.0 <= bold_target <= 700.0):
        raise ValueError(f"--bold-target must be in [550, 700], got {bold_target}")
    if abs(bold_target - 700.0) < 0.5:
        return dict(font["avar"].segments["wght"])

    stock = dict(font["avar"].segments["wght"])
    # Interpolate target master coords using Inter's own stock avar curve:
    # - 600 softens gently (half the reduction applied to 700)
    # - 700 renders at bold_target (e.g. 620)
    # - 800 renders at bold_target + 60 (e.g. 680, taming Medium+Bold = 800)
    delta = 700.0 - bold_target
    w600_eff = max(540.0, 600.0 - 0.5 * delta)
    w700_eff = bold_target
    w800_eff = min(780.0, bold_target + 60.0)

    def norm(w: float) -> float:
        return (w - 400.0) / 500.0

    new_seg = {
        -1.0: -1.0,
        0.0: 0.0,
        0.2: _eval_avar(stock, 0.2),  # keep Medium (500) exact
        0.4: round(_eval_avar(stock, norm(w600_eff)), 5),
        0.6: round(_eval_avar(stock, norm(w700_eff)), 5),
        0.8: round(_eval_avar(stock, norm(w800_eff)), 5),
        1.0: 1.0,
    }
    # Ensure strict monotonicity
    vals = [v for _, v in sorted(new_seg.items())]
    if not all(a < b for a, b in zip(vals, vals[1:])):
        raise ValueError(f"Non-monotonic avar curve generated: {new_seg}")
    font["avar"].segments["wght"] = new_seg
    return new_seg


def _round_corner_pts(
    pts: list[tuple[float, float]],
    i: int,
    radius: float,
    max_frac: float = 0.40,
) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]] | None:
    """Return quadratic Bezier fillet (A_on, P_off, B_on) for vertex i."""
    n = len(pts)
    p_prev = pts[(i - 1) % n]
    p = pts[i]
    p_next = pts[(i + 1) % n]
    vx1, vy1 = p_prev[0] - p[0], p_prev[1] - p[1]
    vx2, vy2 = p_next[0] - p[0], p_next[1] - p[1]
    l1 = math.hypot(vx1, vy1)
    l2 = math.hypot(vx2, vy2)
    if l1 < 2.0 or l2 < 2.0:
        return None
    r = min(radius, l1 * max_frac, l2 * max_frac)
    if r < 1.0:
        return None
    a = (round(p[0] + vx1 / l1 * r), round(p[1] + vy1 / l1 * r))
    b = (round(p[0] + vx2 / l2 * r), round(p[1] + vy2 / l2 * r))
    return a, (round(p[0]), round(p[1])), b


def _is_sharp_corner(
    pts: list[tuple[float, float]],
    flags: list[int],
    i: int,
    cos_thresh: float = 0.85,
) -> bool:
    n = len(pts)
    if not (flags[i] & 1):
        return False
    if not (flags[(i - 1) % n] & 1) or not (flags[(i + 1) % n] & 1):
        return False
    p_prev = pts[(i - 1) % n]
    p = pts[i]
    p_next = pts[(i + 1) % n]
    vx1, vy1 = p[0] - p_prev[0], p[1] - p_prev[1]
    vx2, vy2 = p_next[0] - p[0], p_next[1] - p[1]
    l1 = math.hypot(vx1, vy1)
    l2 = math.hypot(vx2, vy2)
    if l1 < 4.0 or l2 < 4.0:
        return False
    return (vx1 * vx2 + vy1 * vy2) / (l1 * l2) < cos_thresh


def apply_corner_rounding(
    font: TTFont,
    radius: float,
    max_frac: float = 0.40,
    cos_thresh: float = 0.85,
) -> int:
    """Slightly round sharp line-to-line corners using native quadratic Beziers.

    Updates both glyf contours and gvar master deltas identically so variable
    weight interpolation stays smooth and mathematically exact.
    """
    if radius <= 0:
        return 0
    glyf = font["glyf"]
    gvar = font["gvar"] if "gvar" in font else None
    rounded = 0

    for gname in font.getGlyphOrder():
        g = glyf[gname]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        coords = list(g.coordinates)
        flags = list(g.flags)
        end_pts = list(g.endPtsOfContours)
        n_pts = len(coords)

        tvs = []
        dense_deltas = []
        if gvar is not None and gname in gvar.variations:
            tvs = gvar.variations[gname]
            for tv in tvs:
                dc = list(tv.coordinates)
                if any(c is None for c in dc):
                    dc = iup_delta(dc, coords + [(0, 0)] * 4, end_pts)
                dense_deltas.append(dc)

        new_coords: list[tuple[int, int]] = []
        new_flags: list[int] = []
        new_end_pts: list[int] = []
        new_deltas: list[list[tuple[int, int]]] = [[] for _ in tvs]

        start = 0
        for end in end_pts:
            c_pts = coords[start : end + 1]
            c_flags = flags[start : end + 1]
            c_len = len(c_pts)
            c_masters = [
                [
                    (c_pts[k][0] + dense_deltas[t][start + k][0], c_pts[k][1] + dense_deltas[t][start + k][1])
                    for k in range(c_len)
                ]
                for t in range(len(tvs))
            ]

            for k in range(c_len):
                fil = _round_corner_pts(c_pts, k, radius, max_frac) if _is_sharp_corner(c_pts, c_flags, k, cos_thresh) else None
                if fil is not None:
                    a, p, b = fil
                    new_coords.extend([a, p, b])
                    new_flags.extend([1, 0, 1])
                    rounded += 1
                    for t in range(len(tvs)):
                        mfil = _round_corner_pts(c_masters[t], k, radius, max_frac)
                        if mfil is not None:
                            ma, mp, mb = mfil
                        else:
                            mp = (round(c_masters[t][k][0]), round(c_masters[t][k][1]))
                            ma = mp
                            mb = mp
                        new_deltas[t].extend([
                            (ma[0] - a[0], ma[1] - a[1]),
                            (mp[0] - p[0], mp[1] - p[1]),
                            (mb[0] - b[0], mb[1] - b[1]),
                        ])
                else:
                    new_coords.append((round(c_pts[k][0]), round(c_pts[k][1])))
                    new_flags.append(c_flags[k] & 0x01)
                    for t in range(len(tvs)):
                        dx, dy = dense_deltas[t][start + k]
                        new_deltas[t].append((round(dx), round(dy)))

            new_end_pts.append(len(new_coords) - 1)
            start = end + 1

        g.coordinates = glyf_mod.GlyphCoordinates(new_coords)
        g.flags = bytearray(new_flags)
        g.endPtsOfContours = new_end_pts
        # Clear legacy per-glyph TT bytecode hints if static so point indices never mismatch.
        if gvar is None and hasattr(g, "program"):
            g.program = ttProgram.Program()
        g.recalcBounds(glyf)

        for t, tv in enumerate(tvs):
            phantoms = dense_deltas[t][n_pts : n_pts + 4]
            tv.coordinates = new_deltas[t] + [(round(c[0]), round(c[1])) for c in phantoms]

    return rounded


def build_font(
    src_path: Path,
    dst_path: Path,
    *,
    is_italic: bool,
    metrics_mode: str,
    expect_variable: bool,
    pin_opsz: float | None = 14.0,
    bold_target: float = 620.0,
    corner_radius: float = 32.0,
) -> dict[str, object]:
    font = TTFont(src_path, recalcTimestamp=False)

    upm = font["head"].unitsPerEm
    if upm != 2048:
        raise ValueError(f"{src_path.name}: expected UPM=2048, got {upm}")

    if expect_variable:
        if "fvar" not in font or "STAT" not in font:
            raise ValueError(f"{src_path.name}: expected variable font with fvar+STAT")
        src_axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in font["fvar"].axes}
        if "wght" not in src_axes or "opsz" not in src_axes:
            raise ValueError(f"{src_path.name}: expected wght and opsz axes, got {src_axes}")
        if pin_opsz is not None:
            font = instantiateVariableFont(
                font,
                {"opsz": float(pin_opsz)},
                inplace=False,
                updateFontNames=False,
            )
        apply_soft_bold_avar(font, bold_target)
        axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in font["fvar"].axes}
    else:
        if "fvar" in font:
            raise ValueError(f"{src_path.name}: expected static font without fvar")
        axes = {}

    configure_metrics(font, metrics_mode)
    verify_style_flags(font, is_italic=is_italic)
    removed_emoji, removed_pua = sanitize_cmap(font)
    rounded_corners = apply_corner_rounding(font, corner_radius)

    # Keep table checksums fresh.
    font["head"].modified = int(time.time() + 2082844800)  # Mac epoch (1904-01-01)
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    font.save(dst_path)

    # Re-open from disk to validate table integrity and checksums.
    check = TTFont(dst_path)
    cmap = check.getBestCmap()
    info = {
        "file": dst_path.name,
        "bytes": dst_path.stat().st_size,
        "sha256": sha256_file(dst_path),
        "upm": check["head"].unitsPerEm,
        "hhea": (check["hhea"].ascent, check["hhea"].descent, check["hhea"].lineGap),
        "typo": (
            check["OS/2"].sTypoAscender,
            check["OS/2"].sTypoDescender,
            check["OS/2"].sTypoLineGap,
        ),
        "win": (check["OS/2"].usWinAscent, check["OS/2"].usWinDescent),
        "fsSelection": hex(check["OS/2"].fsSelection),
        "macStyle": hex(check["head"].macStyle),
        "italicAngle": round(check["post"].italicAngle, 2),
        "axes": axes,
        "codepoints": len(cmap),
        "removed_emoji": removed_emoji,
        "removed_pua": removed_pua,
        "psName": check["name"].getName(6, 3, 1, 0x409).toUnicode(),
    }
    return info


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--src-dir",
        type=Path,
        default=Path("/home/antigravity/inter-build/src"),
        help="Directory containing extracted Inter v4.1 files",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("/home/antigravity/inter-build/dist"),
        help="Output directory for built TTF files",
    )
    parser.add_argument(
        "--metrics",
        choices=("inter", "roboto"),
        default="inter",
        help="Vertical metrics profile (default: inter)",
    )
    parser.add_argument(
        "--pin-opsz",
        default="14",
        help="Pin optical size axis (14..32) to lock x-height/width across all sizes, or 'none' to keep variable opsz (default: 14)",
    )
    parser.add_argument(
        "--clock-opsz",
        type=float,
        default=32.0,
        help="Optical size for InterClock.ttf (default: 32.0 Display)",
    )
    parser.add_argument(
        "--clock-weight",
        type=float,
        default=200.0,
        help="Weight for InterClock.ttf (default: 200.0 ExtraLight)",
    )
    parser.add_argument(
        "--clock-width",
        type=float,
        default=1.16,
        help="Horizontal width multiplier for InterClock.ttf (default: 1.16)",
    )
    parser.add_argument(
        "--clock-tracking",
        type=int,
        default=25,
        help="Extra horizontal advance spacing (UPM units) for InterClock.ttf (default: 25)",
    )
    parser.add_argument(
        "--bold-target",
        type=float,
        default=620.0,
        help="Effective visual weight when UI requests Bold 700 (550..700; 700=stock, default: 620)",
    )
    parser.add_argument(
        "--corner-radius",
        type=float,
        default=32.0,
        help="Subtle quadratic corner-rounding radius in UPM units (0=sharp, default: 32)",
    )
    args = parser.parse_args()

    pin_opsz = None if str(args.pin_opsz).lower() == "none" else float(args.pin_opsz)
    if pin_opsz is not None and not (14.0 <= pin_opsz <= 32.0):
        raise ValueError(f"--pin-opsz must be between 14 and 32 (or 'none'), got {args.pin_opsz}")

    if args.out_dir.exists():
        shutil.rmtree(args.out_dir)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    targets = [
        (
            args.src_dir / "InterVariable.ttf",
            args.out_dir / "InterVariable.ttf",
            False,
            True,
        ),
        (
            args.src_dir / "InterVariable-Italic.ttf",
            args.out_dir / "InterVariable-Italic.ttf",
            True,
            True,
        ),
        (
            args.src_dir / "extras" / "ttf" / "Inter-Regular.ttf",
            args.out_dir / "InterStatic-Regular.ttf",
            False,
            False,
        ),
    ]

    opsz_label = "variable (14..32)" if pin_opsz is None else f"pinned {pin_opsz:g}"
    print(f"Building Inter v4.1 fonts for LineageOS 23.2 (metrics={args.metrics}, opsz={opsz_label}, bold={args.bold_target:g}, radius={args.corner_radius:g})")
    for src, dst, is_italic, expect_var in targets:
        if not src.exists():
            raise FileNotFoundError(f"Missing source font: {src}")
        info = build_font(
            src,
            dst,
            is_italic=is_italic,
            metrics_mode=args.metrics,
            expect_variable=expect_var,
            pin_opsz=pin_opsz,
            bold_target=args.bold_target,
            corner_radius=args.corner_radius,
        )
        print(
            f"  OK {info['file']:25s} {info['bytes']:>9,} B  "
            f"cp={info['codepoints']} (dropped {info['removed_emoji']} emoji, {info['removed_pua']} PUA)  "
            f"hhea={info['hhea']}  typo={info['typo']}  win={info['win']}  "
            f"fs={info['fsSelection']}  mac={info['macStyle']}  ital={info['italicAngle']}"
        )
        if info["axes"]:
            print(f"     axes={info['axes']}")
        print(f"     sha256={info['sha256']}")

    license_src = args.src_dir / "LICENSE.txt"
    if license_src.exists():
        shutil.copy2(license_src, args.out_dir / "LICENSE-Inter.txt")


def scale_x_inplace(font: TTFont, sx: float, tracking: int = 0) -> None:
    """Horizontally widen glyph outlines, advance widths, and GPOS X values."""
    glyf = font["glyf"]
    hmtx = font["hmtx"]

    for gname in font.getGlyphOrder():
        g = glyf[gname]
        if g.isComposite():
            for comp in g.components:
                comp.x = round(comp.x * sx)
        elif g.numberOfContours > 0:
            coords = g.coordinates
            for i in range(len(coords)):
                x, y = coords[i]
                coords[i] = (round(x * sx), y)
        if hasattr(g, "xMin"):
            g.recalcBounds(glyf)

    if "gvar" in font:
        for variations in font["gvar"].variations.values():
            for tv in variations:
                if tv.coordinates is not None:
                    tv.coordinates = [
                        None if c is None else (round(c[0] * sx), c[1])
                        for c in tv.coordinates
                    ]

    for gname, (adv, lsb) in list(hmtx.metrics.items()):
        extra = tracking if adv > 0 else 0
        new_adv = max(0, round(adv * sx) + extra)
        new_lsb = round(lsb * sx) + (extra // 2)
        if extra and gname in glyf:
            g = glyf[gname]
            shift = extra // 2
            if not g.isComposite() and g.numberOfContours > 0:
                g.coordinates.translate((shift, 0))
                g.recalcBounds(glyf)
            elif g.isComposite():
                for comp in g.components:
                    comp.x += shift
                g.recalcBounds(glyf)
        hmtx.metrics[gname] = (new_adv, new_lsb)

    if "HVAR" in font:
        del font["HVAR"]

    if "GPOS" in font:
        def scale_vr(vr: object) -> None:
            if vr is None:
                return
            if getattr(vr, "XAdvance", 0):
                vr.XAdvance = round(vr.XAdvance * sx)
            if getattr(vr, "XPlacement", 0):
                vr.XPlacement = round(vr.XPlacement * sx)

        def scale_anchor(anc: object) -> None:
            if anc is not None and hasattr(anc, "XCoordinate"):
                anc.XCoordinate = round(anc.XCoordinate * sx)

        for lk in font["GPOS"].table.LookupList.Lookup:
            for sub in lk.SubTable:
                st = sub.ExtSubTable if lk.LookupType == 9 else sub
                fmt = getattr(st, "Format", None)
                ltype = getattr(st, "LookupType", lk.LookupType)
                if ltype == 1:
                    if fmt == 1:
                        scale_vr(st.Value)
                    elif fmt == 2:
                        for v in st.Value:
                            scale_vr(v)
                elif ltype == 2:
                    if fmt == 1:
                        for ps in st.PairSet:
                            for pvr in ps.PairValueRecord:
                                scale_vr(pvr.Value1)
                                scale_vr(pvr.Value2)
                    elif fmt == 2:
                        for c1 in st.Class1Record:
                            for c2 in c1.Class2Record:
                                scale_vr(c2.Value1)
                                scale_vr(c2.Value2)
                elif ltype == 4:
                    for mr in st.MarkArray.MarkRecord:
                        scale_anchor(mr.MarkAnchor)
                    for br in st.BaseArray.BaseRecord:
                        for a in br.BaseAnchor:
                            scale_anchor(a)
                elif ltype == 6:
                    for mr in st.Mark1Array.MarkRecord:
                        scale_anchor(mr.MarkAnchor)
                    for mr in st.Mark2Array.Mark2Record:
                        for a in mr.Mark2Anchor:
                            scale_anchor(a)

    font["hhea"].recalc(font)
    vals = [a for a, _ in hmtx.metrics.values() if a > 0]
    if vals and "OS/2" in font:
        font["OS/2"].xAvgCharWidth = round(sum(vals) / len(vals))


def set_clock_names(font: TTFont) -> None:
    """Assign unique Inter Clock name records so it never collides with InterVariable."""
    name = font["name"]
    updates = {
        1: "Inter Clock",
        2: "Regular",
        3: "4.001;RSMS;InterClock-Regular",
        4: "Inter Clock",
        6: "InterClock-Regular",
        16: "Inter Clock",
        17: "Regular",
    }
    for nid, val in updates.items():
        name.setName(val, nid, 3, 1, 0x409)
        name.setName(val, nid, 1, 0, 0)


def build_clock_font(
    src_path: Path,
    dst_path: Path,
    *,
    metrics_mode: str,
    opsz: float = 32.0,
    weight: float = 200.0,
    scale_x: float = 1.16,
    tracking: int = 25,
) -> dict[str, object]:
    """Build a dedicated wide, skinny static clock TTF for LineageOS 23.2 lock screen."""
    font = TTFont(src_path, recalcTimestamp=False)
    font = instantiateVariableFont(
        font,
        {"opsz": float(opsz), "wght": float(weight)},
        inplace=False,
        updateFontNames=False,
    )
    scale_x_inplace(font, scale_x, tracking)
    configure_metrics(font, metrics_mode)
    # Report usWeightClass=400 so Android never applies synthetic bold over the light clock face.
    verify_style_flags(font, is_italic=False)
    removed_emoji, removed_pua = sanitize_cmap(font)
    set_clock_names(font)
    font["head"].modified = int(time.time() + 2082844800)
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    font.save(dst_path)

    check = TTFont(dst_path)
    return {
        "file": dst_path.name,
        "bytes": dst_path.stat().st_size,
        "sha256": sha256_file(dst_path),
        "codepoints": len(check.getBestCmap()),
        "removed_emoji": removed_emoji,
        "removed_pua": removed_pua,
        "psName": check["name"].getName(6, 3, 1, 0x409).toUnicode(),
    }


if __name__ == "__main__":
    main()
