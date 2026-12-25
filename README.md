# Inter Font for Nothing Phone (2) — LineageOS 23.2 (KernelSU Next)

Systemless **Inter v4.1** variable font module for Nothing Phone (2) (Pong), LineageOS 23.2 / Android 16, and KernelSU Next.

## Current source status

The module source under `module/` has been updated through **v1.1.3**. The existing `Inter-LOS23.2-KSU-Next.zip` is the older v1.0.8 archive; it is retained rather than silently overwritten. The v1.1.3 installable package should be published as a separately named ZIP.

## Cumulative changes through v1.1.3

- Preserves the stock LineageOS `google-sans-clock` and `google-sans-flex-clock` families.
- Repairs those exact clock families when an older module redirected their font filename to an Inter file.
- Detects clock-family names independent of XML opening-tag attribute order.
- Restricts font substitution to explicitly targeted Roboto / GoogleSansFlex filenames, leaving unrelated Noto, emoji, symbols, CJK, serif and monospace fallback fonts unchanged.
- Maintains Inter upright and italic variable font mappings.
- Uses a multiline-aware structural XML validator that handles quoted attributes, comments and CDATA.
- Aborts installation if an existing XML configuration cannot be safely patched and validated.
- Checks required font payloads before overlay preparation and reports device / Android / mounting-metamodule information.

## Repository contents

- `module/` — KernelSU Next / Magisk module source, installer, Action script, XML patcher, fonts and license.
- `dist/` — tuned Inter v4.1 font binaries.
- `build_inter_fonts.py` — reproducible font build script.
- `Inter-LOS23.2-KSU-Next.zip` — retained v1.0.8 archive; do not use it for a v1.1.3 install.

## Installation

Use a separately published v1.1.3 ZIP containing the updated `module/` source and payload. Disable and remove an older Inter module, reboot, install the new package, verify successful XML patching, and reboot. A compatible KernelSU mounting metamodule may be required for /system and /product overlays.

## Limitations

- Designed for Nothing Phone 2 (Pong), LineageOS 23.2, Android 16, and KernelSU Next.
- XML validation checks structural well-formedness; it is not a full Android framework schema validator.
- A successful installation does not guarantee every app uses Inter; app-specific font selection and ROM overlays may override system defaults.
- Recheck after LineageOS OTAs that modify system font XML files.

## License

Inter is licensed under the SIL Open Font License 1.1. See `LICENSE-Inter.txt`.
