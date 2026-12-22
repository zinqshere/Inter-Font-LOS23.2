#!/system/bin/sh
# Shared POSIX sh + awk font XML patcher for LineageOS 23.2 (Android 16 QPR2).
# Safe for BusyBox awk, Toybox, and GNU awk (no gawk-only extensions).
#
# Usage:
#   sh patch_fonts.sh <MODPATH> [SRC_ROOT]
#     SRC_ROOT defaults to "" (real device root /system and /product).

set -u

MODPATH="${1:-}"
SRC_ROOT="${2:-}"

if [ -z "$MODPATH" ]; then
  echo "Usage: $0 <MODPATH> [SRC_ROOT]" >&2
  exit 1
fi

log() {
  if command -v ui_print >/dev/null 2>&1; then
    ui_print "$1"
  else
    echo "$1"
  fi
}

# Validate basic XML structural balance (root close tag + matched <family>/<font>).
validate_xml() {
  _file="$1"
  _root="$2"
  [ -s "$_file" ] || return 1
  grep -q "</${_root}>" "$_file" || return 1
  awk -v root="$_root" '
    {
      s = $0
      # Count opening/closing family tags (avoid matching <family-list)
      tmp = s
      while (match(tmp, /<family([ \t>]|$)/)) {
        fam_open++
        tmp = substr(tmp, RSTART + RLENGTH)
      }
      tmp = s
      while (match(tmp, /<\/family>/)) {
        fam_close++
        tmp = substr(tmp, RSTART + RLENGTH)
      }
      tmp = s
      while (match(tmp, /<font([ \t>]|$)/)) {
        font_open++
        tmp = substr(tmp, RSTART + RLENGTH)
      }
      tmp = s
      while (match(tmp, /<\/font>/)) {
        font_close++
        tmp = substr(tmp, RSTART + RLENGTH)
      }
    }
    END {
      if (fam_open != fam_close) exit 2
      if (font_open != font_close) exit 3
      if (font_open == 0) exit 4
    }
  ' "$_file"
}

# Rewrite target <font> blocks inside Android XML configs using strictly POSIX awk.
# Parameters:
#   mode: "fallback" | "legacy" | "customization"
#   src: input XML path
#   dst: output XML path
#   targets: pipe-separated filenames to rewrite (e.g. "Roboto-Regular.ttf|RobotoFlex-Regular.ttf")
patch_xml() {
  _mode="$1"
  _src="$2"
  _dst="$3"
  _targets="$4"

  _tmp="${_dst}.tmp"
  mkdir -p "$(dirname "$_dst")"

  awk -v mode="$_mode" -v targets="$_targets" '
    function trim(s) {
      sub(/^[ \t\r\n]+/, "", s)
      sub(/[ \t\r\n]+$/, "", s)
      return s
    }

    function get_attr(line, name,    pat, rest, qpos) {
      pat = name "=\""
      if (index(line, pat) == 0) return ""
      rest = substr(line, index(line, pat) + length(pat))
      qpos = index(rest, "\"")
      if (qpos == 0) return ""
      return substr(rest, 1, qpos - 1)
    }

    function is_target_file(fname,    n, arr, i) {
      n = split(targets, arr, "|")
      for (i = 1; i <= n; i++) {
        if (fname == arr[i]) return 1
      }
      return 0
    }

    function clamp_opsz(val,    num) {
      num = val + 0
      if (num < 14.0) return "14.0"
      if (num > 32.0) return "32.0"
      return val
    }

    function extract_indent(line) {
      if (match(line, /^[ \t]*/)) {
        return substr(line, 1, RLENGTH)
      }
      return ""
    }

    function emit_font_entry(indent, weight, style, supported, fallback_for, fname, axis_count, axis_tags, axis_vals,    attrs, i) {
      attrs = ""
      if (weight != "") attrs = attrs " weight=\"" weight "\""
      if (style != "")  attrs = attrs " style=\"" style "\""
      if (supported != "") attrs = attrs " supportedAxes=\"" supported "\""
      if (fallback_for != "") attrs = attrs " fallbackFor=\"" fallback_for "\""

      if (axis_count == 0) {
        print indent "<font" attrs ">" fname "</font>"
      } else {
        print indent "<font" attrs ">" fname
        for (i = 1; i <= axis_count; i++) {
          print indent "    <axis tag=\"" axis_tags[i] "\" stylevalue=\"" axis_vals[i] "\" />"
        }
        print indent "</font>"
      }
    }

    function flush_font(    i, has_ital_axis, has_opsz, has_wght, out_n, out_t, out_v, eff_weight, eff_style, eff_sup, out_file, t, v, raw_n, raw_t, raw_v) {
      if (!is_target_file(f_file) && !(mode == "customization" && fam_name == "google-sans-flex" && (f_file == "InterVariable.ttf" || f_file == "InterVariable-Italic.ttf"))) {
        for (i = 1; i <= raw_count; i++) print raw_lines[i]
        return
      }

      has_ital_axis = (index(f_sup, "ital") > 0)
      eff_weight = (f_weight != "" ? f_weight : "400")
      eff_style  = (f_style  != "" ? f_style  : "normal")

      # Parse captured <axis> elements
      out_n = 0
      has_opsz = 0
      has_wght = 0
      for (i = 1; i <= ax_count; i++) {
        t = ax_tags[i]
        v = ax_vals[i]
        if (t == "wght") {
          has_wght = 1
          # Omit redundant wght axis if font is already marked supportedAxes="wght"
          if (mode == "fallback" && index(f_sup, "wght") > 0) continue
          out_n++
          out_t[out_n] = "wght"
          out_v[out_n] = v
        } else if (t == "opsz") {
          has_opsz = 1
          out_n++
          out_t[out_n] = "opsz"
          out_v[out_n] = clamp_opsz(v)
        } else if (t == "slnt") {
          # GoogleSansFlex encodes italic via slnt=-10; Inter uses a dedicated italic file.
          if ((v + 0) < 0) eff_style = "italic"
        }
        # Drop unsupported axes: ital, wdth, GRAD, ROND, etc.
      }

      # In fallback XML, split variable fonts that originally used the ital axis into
      # separate upright (InterVariable.ttf) and true italic (InterVariable-Italic.ttf) entries.
      if (mode == "fallback" && has_ital_axis) {
        eff_sup = "wght"
        emit_font_entry(f_indent, eff_weight, "normal", eff_sup, f_fallback, "InterVariable.ttf", out_n, out_t, out_v)
        emit_font_entry(f_indent, eff_weight, "italic", eff_sup, f_fallback, "InterVariable-Italic.ttf", out_n, out_t, out_v)
        return
      }

      # In customization XML, clock families have no weight/style and only ROND=100.
      # Map them to InterVariable.ttf with continuous wght + Display optical size (32.0).
      if (mode == "customization" && (fam_name == "google-sans-clock" || fam_name == "google-sans-flex-clock")) {
        out_n = 1
        out_t[1] = "opsz"
        out_v[1] = "32.0"
        emit_font_entry(f_indent, "400", "normal", "wght", f_fallback, "InterVariable.ttf", out_n, out_t, out_v)
        return
      }

      # In customization XML, google-sans-flex is LineageOS 23.2 primary UI font.
      # Emit two continuous supportedAxes="wght" entries (normal + true italic) so
      # intermediate weights (350, 450, 550, 650, etc.) render smoothly instead of snapping.
      if (mode == "customization" && fam_name == "google-sans-flex") {
        if (!gsf_emitted) {
          gsf_emitted = 1
          emit_font_entry(f_indent, "400", "normal", "wght", f_fallback, "InterVariable.ttf", 0, out_t, out_v)
          emit_font_entry(f_indent, "400", "italic", "wght", f_fallback, "InterVariable-Italic.ttf", 0, out_t, out_v)
        }
        return
      }

      # Standard Inter rewrite: upright vs true humanist italic.
      eff_sup = f_sup
      if (eff_sup != "") {
        if (index(eff_sup, "wght") > 0) eff_sup = "wght"
        else eff_sup = ""
      }

      out_file = (eff_style == "italic" ? "InterVariable-Italic.ttf" : "InterVariable.ttf")
      emit_font_entry(f_indent, eff_weight, eff_style, eff_sup, f_fallback, out_file, out_n, out_t, out_v)
    }

    BEGIN {
      in_font = 0
      fam_name = ""
      gsf_emitted = 0
    }

    {
      # Track enclosing <family name="...">
      if (index($0, "<family") > 0 && index($0, "<family-list") == 0) {
        fn = get_attr($0, "name")
        if (fn != "") {
          fam_name = fn
          gsf_emitted = 0
        }
      }
      if (index($0, "</family>") > 0) {
        fam_name = ""
        gsf_emitted = 0
      }

      if (!in_font) {
        if (match($0, /<font([ \t>]|$)/)) {
          # Begin a <font> element
          f_indent   = extract_indent($0)
          f_weight   = get_attr($0, "weight")
          f_style    = get_attr($0, "style")
          f_sup      = get_attr($0, "supportedAxes")
          f_fallback = get_attr($0, "fallbackFor")
          ax_count   = 0
          raw_count  = 1
          raw_lines[1] = $0

          # Extract filename text after >
          gt = index($0, ">")
          after = (gt > 0 ? substr($0, gt + 1) : "")
          cl = index(after, "</font>")
          if (cl > 0) {
            f_file = trim(substr(after, 1, cl - 1))
            flush_font()
          } else {
            f_file = trim(after)
            in_font = 1
          }
          next
        }
        print $0
        next
      }

      # Inside multi-line <font>
      raw_count++
      raw_lines[raw_count] = $0

      if (index($0, "<axis") > 0) {
        at = get_attr($0, "tag")
        av = get_attr($0, "stylevalue")
        if (at != "") {
          ax_count++
          ax_tags[ax_count] = at
          ax_vals[ax_count] = av
        }
      } else if (f_file == "" && index($0, "</font>") == 0) {
        tline = trim($0)
        if (tline != "" && substr(tline, 1, 1) != "<") f_file = tline
      }

      if (index($0, "</font>") > 0) {
        flush_font()
        in_font = 0
      }
    }
  ' "$_src" > "$_tmp"

  _rc=$?
  if [ "$_rc" -ne 0 ]; then
    rm -f "$_tmp"
    log "! Failed to parse $(basename "$_src") (awk exit $_rc)"
    return 1
  fi

  _root="familyset"
  [ "$_mode" = "customization" ] && _root="fonts-modification"

  if ! validate_xml "$_tmp" "$_root"; then
    rm -f "$_tmp"
    log "! Validation failed for patched $(basename "$_src"); skipping"
    return 1
  fi

  mv -f "$_tmp" "$_dst"
  log "  Patched $_dst"
  return 0
}

PATCHED_ANY=0

# 1. Android 16 primary Minikin font config
if [ -f "${SRC_ROOT}/system/etc/font_fallback.xml" ]; then
  if patch_xml "fallback" \
    "${SRC_ROOT}/system/etc/font_fallback.xml" \
    "${MODPATH}/system/etc/font_fallback.xml" \
    "Roboto-Regular.ttf|RobotoFlex-Regular.ttf"; then
    PATCHED_ANY=1
  fi
fi

# 2. Legacy fonts.xml (read by older apps / browsers)
if [ -f "${SRC_ROOT}/system/etc/fonts.xml" ]; then
  if patch_xml "legacy" \
    "${SRC_ROOT}/system/etc/fonts.xml" \
    "${MODPATH}/system/etc/fonts.xml" \
    "Roboto-Regular.ttf|RobotoFlex-Regular.ttf"; then
    PATCHED_ANY=1
  fi
fi

# 3. LineageOS 23.2 product customization XML (GoogleSansFlex + Material 3 Expressive)
if [ -f "${SRC_ROOT}/product/etc/fonts_customization.xml" ]; then
  if patch_xml "customization" \
    "${SRC_ROOT}/product/etc/fonts_customization.xml" \
    "${MODPATH}/system/product/etc/fonts_customization.xml" \
    "GoogleSansFlex-Regular.ttf|Roboto-Regular.ttf|RobotoFlex-Regular.ttf"; then
    PATCHED_ANY=1
  fi
fi

if [ "$PATCHED_ANY" -eq 0 ]; then
  log "! No system font XMLs matched; direct TTF overrides remain active."
fi
exit 0
