# Inter Font — Nothing Phone (2) / LineageOS 23.2

Systemless Inter v4.1 font module targeting Nothing Phone (2) (`Pong`), Android 16 / LineageOS 23.2, and KernelSU Next.

## Latest source: v1.1.3

The v1.1.3 source is maintained under `module/`. It includes the installer, Action diagnostic, module metadata, XML patcher, font assets, and Inter license.

### Changes through v1.1.3

- **v1.1.1:** Action diagnostics detect `google-sans-clock` and `google-sans-flex-clock` even when `customizationType` appears before `name` in a family tag.
- **v1.1.2:** Restricts XML rewriting to explicitly targeted font filenames so unrelated Noto, emoji, symbol, CJK, serif, and monospace fallback entries are preserved.
- **v1.1.3:** Makes XML validation scan tags across line boundaries and handle quoted attributes, comments, and CDATA; intended to avoid rejecting valid multiline LineageOS XML.

Earlier v1.0.8–v1.1.0 changes preserved the two stock LineageOS lockscreen clock families, repaired their font mappings, and retained their font attributes and axis entries.

## Source layout

- `module/action.sh` — KernelSU Action diagnostics
- `module/customize.sh` — installer and compatibility checks
- `module/module.prop` — module metadata
- `module/patch_fonts.sh` — XML font patcher and validator
- `module/system/` — font payloads and systemless overlay structure
- `dist/` — tuned Inter font binaries
- `build_inter_fonts.py` — font build script
- `LICENSE-Inter.txt` — SIL Open Font License

## Install and verify

Install the matching ZIP through KernelSU Next. A compatible mounting metamodule may be required for systemless `/system` and `/product` overlays. A successful installer run alone does not prove the overlays mounted at boot; use the module Action diagnostics after reboot.

Designed for Pong / Android 16 / LineageOS 23.2. Other ROMs and devices are not guaranteed.
