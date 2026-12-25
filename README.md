# Inter Font for Nothing Phone (2) — LineageOS 23.2 (KernelSU Next)

Systemless **Inter v4.1** variable font module built from scratch for **Nothing Phone (2) (`Pong`)** running **LineageOS 23.2 (Android 16 QPR2)** with **KernelSU Next**.

## What's included (`v1.0.8 source`)

- The v1.0.8 source is committed under `module/`. This source-only update does not publish a binary ZIP.
- **`dist/`** — standalone tuned Inter v4.1 font binaries:
  - `InterVariable.ttf` — upright variable (`wght 100..900`, `opsz=14`, `r=32` rounded corners, softened bold `700→620` / `800→680`) — SHA-256 `d0c7ca6ce148e25807d15c9a54398dd957ae5ec046e321b97b80656a949f752f`
  - `InterVariable-Italic.ttf` — humanist italic variable (`wght 100..900`, `opsz=14`, `r=32` rounded corners, softened bold `700→620` / `800→680`) — SHA-256 `e7734d311bce7f998804ca150296ce13609a6f839d571b73d7883629a83097fc`
  - `InterStatic-Regular.ttf` — static 400-weight font (`r=32` rounded corners) for `RobotoStatic-Regular.ttf` — SHA-256 `0ab8febc66e107433c412c9e960b0404f90e5b84edfcc8b8cfae62a7bbcf19b3`
- **`module/`** — KernelSU Next module source:
  - `module.prop`, `customize.sh`, `patch_fonts.sh`, `action.sh`, `LICENSE-Inter.txt`
  - `system/fonts/` and `system/product/fonts/` payloads
- **`build_inter_fonts.py`** — reproducible Python script (uses `fontTools`) to build the tuned TTFs from official Inter v4.1 (`rsms/inter`).

## Key features & LineageOS 23.2 fixes

1. **Preserves the stock lockscreen clock:** `google-sans-clock` and `google-sans-flex-clock` families are passed through unchanged in `fonts_customization.xml`; the module does not redirect them to Inter.
2. **Split upright & italic variable fonts:** `patch_fonts.sh` rewrites `font_fallback.xml`, `fonts.xml`, and `fonts_customization.xml` at install time so upright entries use `InterVariable.ttf`, italic/`slnt=-10` entries use `InterVariable-Italic.ttf`, and unsupported axes (`GRAD`, `ROND`, `wdth`, `slnt`, `opsz`) are dropped.
3. **Consistent Inter Text `opsz=14` x-height and width:** Pins `opsz` to `14` directly inside `InterVariable.ttf` and `InterVariable-Italic.ttf` (keeping full continuous `wght 100..900`) so `x-height` (`1118`), `cap-height` (`1490`), line height (`1984 / -494 / 0`), and glyph widths match Inter v4.1 static Text cuts everywhere.
4. **Softer UI Bold (`avar` curve):** Gently softens `600` (`-5.8%`), `700` (`→620`, `-10.1%`), and `800` (`→680`, `-15.5%`) while leaving `100–500` (including Regular `400` and Medium `500`) untouched.
5. **Subtle rounded corners (`--corner-radius 32`):** Native TrueType quadratic Bézier fillets applied identically across `glyf` contours and `gvar` master deltas so variable weight interpolation stays smooth.
6. **Emoji & PUA sanitization:** Removes 10 emoji-collision codepoints absent from AOSP `Roboto-Regular.ttf` (`U+2B1C`, `U+2764`, `U+2665`, `U+2600`, `U+26A0`, `U+2B06`, `U+24C2`, `U+23CF`, `U+25B6`, `U+25C0`) and 744 duplicate PUA entries (`U+E000..U+EEE1`, keeping `U+F6C3` to match Roboto) from all `cmap` subtables. OpenType `GSUB`/`GPOS` features remain intact.
7. **Untouched system assets:** `NotoSerif`, `DroidSansMono`, `SourceSansPro`, `NotoColorEmoji`, `AndroidClock`, and all non-Latin fallback scripts are left untouched.

## Install

1. If your KernelSU Next version uses the metamodule architecture, make sure a mounting metamodule (e.g., `meta-overlayfs` or `Hybrid Mount` on default OverlayFS backend) is installed. Do not stack multiple font modules.
2. Open **KernelSU Next → Modules → Install**, select `Inter-LOS23.2-KSU-Next.zip`, and reboot.
3. Use the module's **Action** button to verify mounted fonts and XML reference counts.
4. After a LineageOS OTA, re-flash the ZIP to re-patch updated font XMLs.

## Rebuild

Download and extract `InterVariable.ttf`, `InterVariable-Italic.ttf`, `extras/ttf/Inter-Regular.ttf`, and `LICENSE.txt` from [rsms/inter v4.1](https://github.com/rsms/inter/releases/tag/v4.1), then run:

```bash
pip install fonttools
python3 build_inter_fonts.py --src-dir /path/to/inter-4.1 --out-dir dist --metrics inter --pin-opsz 14 --bold-target 620 --corner-radius 32
# Sharp corners: --corner-radius 0
# Stock bold weight: --bold-target 700
# Variable optical sizing (opsz 14..32): --pin-opsz none
```

## License

Inter is licensed under the SIL Open Font License 1.1 — see [LICENSE-Inter.txt](LICENSE-Inter.txt).


## v1.0.8 source changes

- Preserves the original LineageOS `google-sans-clock` and `google-sans-flex-clock` family definitions verbatim in the customization XML.
- Removes the clock-family rewrite to `InterVariable.ttf`; the lockscreen clock remains on the ROM-provided font.
- Updates module metadata and installer / Action version labels to v1.0.8.
- This is a source-only update; no binary ZIP is published by this commit.
