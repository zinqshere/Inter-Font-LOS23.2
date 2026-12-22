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
import shutil
import time
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont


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


def build_font(
    src_path: Path,
    dst_path: Path,
    *,
    is_italic: bool,
    metrics_mode: str,
    expect_variable: bool,
    pin_opsz: float | None = 14.0,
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
        axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue) for a in font["fvar"].axes}
    else:
        if "fvar" in font:
            raise ValueError(f"{src_path.name}: expected static font without fvar")
        axes = {}

    configure_metrics(font, metrics_mode)
    verify_style_flags(font, is_italic=is_italic)
    removed_emoji, removed_pua = sanitize_cmap(font)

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
    print(f"Building Inter v4.1 fonts for LineageOS 23.2 (metrics={args.metrics}, opsz={opsz_label})")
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


if __name__ == "__main__":
    main()
