# Inter Font for Nothing Phone (2) — LineageOS 23.2 (KernelSU Next)

Systemless **Inter v4.1** variable font module built from scratch for **Nothing Phone (2) (`Pong`)** running **LineageOS 23.2 (Android 16 QPR2)** with **KernelSU Next**.

## What's included (`v1.0.3`)

- **`Inter-LOS23.2-KSU-Next.zip`** (`v1.0.3`, `2.4 MB`, SHA-256 `207235642e63748be923f629d9a6d3d6392cfe5e20bbe5d4ba33751a7c855dfd`) — ready-to-flash KernelSU Next module.
- **`dist/`** — standalone tuned Inter v4.1 font binaries:
  - `InterVariable.ttf` — upright variable (`wght 100..900`, `opsz` pinned to `14`) — SHA-256 `29a85270cc4511a3e8cdde5afb3681e50ebcf711846f705e20996fb5a9f81653`
  - `InterVariable-Italic.ttf` — humanist italic variable (`wght 100..900`, `opsz` pinned to `14`) — SHA-256 `11c4f194bdb1170fec39f4dde291d7345a3b873cd065a68cf2a38249cc335343`
  - `InterStatic-Regular.ttf` — hinted static 400-weight font for `RobotoStatic-Regular.ttf` — SHA-256 `5792a5f54b749fd38e7d77ae19778c86331062f6f894e4e7c2514f977563fb4b`
- **`module/`** — KernelSU Next module source:
  - `module.prop`, `customize.sh`, `patch_fonts.sh`, `action.sh`, `LICENSE-Inter.txt`
  - `system/fonts/` and `system/product/fonts/` payloads
- **`build_inter_fonts.py`** — reproducible Python script (uses `fontTools`) to build the tuned TTFs from official Inter v4.1 (`rsms/inter`).

## Key LineageOS 23.2 / Android 16 fixes

1. **Covers `/product/fonts/` + `fonts_customization.xml`:** `Pong` inherits `common_mobile_full.mk` with the static `FontGoogleSansFlexOverlay`, so SystemUI, Settings, Launcher, lockscreen clock, and Material 3 Expressive typography use `GoogleSansFlex-Regular.ttf` in addition to `Roboto-Regular.ttf` / `RobotoFlex-Regular.ttf`.
2. **Split upright & italic variable fonts:** Inter v4.0+ removed the `ital` axis and ships separate upright and humanist italic files. `patch_fonts.sh` rewrites `font_fallback.xml`, `fonts.xml`, and `fonts_customization.xml` at install time so upright entries use `InterVariable.ttf`, italic/`slnt=-10` entries use `InterVariable-Italic.ttf`, and unsupported axes (`GRAD`, `ROND`, `wdth`, `slnt`, `opsz`) are dropped.
3. **Consistent Inter Text `opsz=14` x-height and width:** Pins `opsz` to `14` directly inside `InterVariable.ttf` and `InterVariable-Italic.ttf` (keeping full continuous `wght 100..900`) so `x-height` (`1118`), `cap-height` (`1490`), line height (`1984 / -494 / 0`), glyph widths, and heavy-weight stem thickness match Inter v4.1 static Text cuts across every UI surface, headline, clock, and browser.
4. **Continuous variable weights on `google-sans-flex`:** Collapses `google-sans-flex` into two `supportedAxes="wght"` entries (normal + true italic) so intermediate weights (`350`, `450`, `550`, `650`, etc.) render smoothly.
5. **Emoji & PUA sanitization:** Removes 10 emoji-collision codepoints absent from AOSP `Roboto-Regular.ttf` (including `U+2B1C` `⬜`, `U+2764` `❤`, `U+2665` `♥`, `U+2600` `☀`, `U+26A0` `⚠`, `U+2B06` `⬆`, `U+24C2` `Ⓜ`, `U+23CF` `⏏`, `U+25B6` `▶`, `U+25C0` `◀`) and 744 duplicate PUA entries (`U+E000..U+EEE1`, keeping `U+F6C3` to match Roboto) from all `cmap` subtables so Android falls back properly to `NotoColorEmoji.ttf`, `NotoSansSymbols2`, and icon fonts. OpenType `GSUB`/`GPOS` features remain intact.
6. **Untouched system assets:** `NotoSerif`, `DroidSansMono`, `SourceSansPro`, `NotoColorEmoji`, `AndroidClock`, and all non-Latin fallback scripts are left untouched.

## Install

1. If your KernelSU Next version uses the metamodule architecture, make sure a mounting metamodule (e.g., `meta-overlayfs` or `Hybrid Mount` on default OverlayFS backend) is installed. Do not stack multiple font modules.
2. Open **KernelSU Next → Modules → Install**, select `Inter-LOS23.2-KSU-Next.zip`, and reboot.
3. Use the module's **Action** button to verify mounted fonts and XML reference counts.
4. After a LineageOS OTA, re-flash the ZIP to re-patch updated font XMLs.

## Rebuild

Download and extract `InterVariable.ttf`, `InterVariable-Italic.ttf`, `extras/ttf/Inter-Regular.ttf`, and `LICENSE.txt` from [rsms/inter v4.1](https://github.com/rsms/inter/releases/tag/v4.1), then run:

```bash
pip install fonttools
python3 build_inter_fonts.py --src-dir /path/to/inter-4.1 --out-dir dist --metrics inter --pin-opsz 14
# Restore variable optical sizing (opsz 14..32):
# python3 build_inter_fonts.py --src-dir /path/to/inter-4.1 --out-dir dist --metrics inter --pin-opsz none
# Optional tighter Roboto vertical box (1900 / -500 / 0):
# python3 build_inter_fonts.py --src-dir /path/to/inter-4.1 --out-dir dist --metrics roboto --pin-opsz 14
```

## Notes & Caveats

- `sans-serif-condensed` renders at normal Inter width (`100`) because Inter v4.1 has no `wdth` axis.
- `U+200C`, `U+200D`, `U+200E`, `U+200F`, and `U+00AD` exist as zero-width glyphs in Roboto and are absent in Inter; HarfBuzz/Minikin handles them as default-ignorables and routes emoji/Indic runs to `NotoColorEmoji` / `NotoSans*`.
- To revert to stock fonts, disable or remove the module in KernelSU Next (or trigger KernelSU safe mode by pressing Volume Down repeatedly during boot).

## License

Inter is licensed under the SIL Open Font License 1.1 — see [LICENSE-Inter.txt](LICENSE-Inter.txt).
