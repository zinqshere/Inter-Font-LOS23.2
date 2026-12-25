#!/system/bin/sh
# KernelSU Next / Magisk installer for Inter v1.1.3 (LineageOS 23.2 / Nothing Phone 2)

SKIPUNZIP=0

ui_print "********************************************"
ui_print "  Inter Font Module v1.1.3"
ui_print "  Target: Android 16 / LineageOS 23.2 / Pong"
ui_print "********************************************"

API=$(getprop ro.build.version.sdk 2>/dev/null)
DEV=$(getprop ro.product.device 2>/dev/null)
LOS=$(getprop ro.lineage.version 2>/dev/null)
BRAND=$(getprop ro.product.vendor.brand 2>/dev/null)
MODEL=$(getprop ro.product.model 2>/dev/null)

[ -n "$DEV" ] && ui_print "- Device: $DEV"
[ -n "$API" ] && ui_print "- Android SDK: $API"
[ -n "$LOS" ] && ui_print "- LineageOS: $LOS"
[ -n "$MODEL" ] && ui_print "- Model: $MODEL"

# Refuse incomplete archives before preparing a partial system overlay.
for _font in \
  "$MODPATH/system/fonts/InterVariable.ttf" \
  "$MODPATH/system/fonts/InterVariable-Italic.ttf" \
  "$MODPATH/system/fonts/Roboto-Regular.ttf" \
  "$MODPATH/system/fonts/RobotoFlex-Regular.ttf" \
  "$MODPATH/system/fonts/RobotoStatic-Regular.ttf"; do
  if [ ! -s "$_font" ]; then
    ui_print "! Required font is missing: ${_font#"$MODPATH"/}"
    abort "Incomplete Inter module archive; installation cancelled."
  fi
done

# Compatibility is advisory: do not hard-abort on ROMs that expose different properties.
if [ -n "$API" ] && [ "$API" -lt 35 ]; then
  ui_print "! Warning: Android SDK $API is older than the Android 16 target."
fi
if [ -n "$DEV" ] && [ "$DEV" != "Pong" ]; then
  ui_print "! Warning: device codename is $DEV (module was designed for Pong)."
fi
if [ -n "$BRAND" ]; then ui_print "- Vendor: $BRAND"; fi

# Check KernelSU Next metamodule presence (modern KernelSU delegates /system mounting)
if [ "${KSU:-false}" = "true" ] || [ -d /data/adb/ksu ]; then
  ui_print "- Root manager: KernelSU / KernelSU Next"
  HAS_META=0
  for _m in /data/adb/modules/*; do
    [ -f "$_m/module.prop" ] || continue
    [ -f "$_m/disable" ] && continue
    [ -f "$_m/remove" ] && continue
    if grep -q '^metamodule=1' "$_m/module.prop" 2>/dev/null || \
       echo "$(basename "$_m")" | grep -qiE 'meta[-_]?overlay|hybrid[-_]?mount|mountify|nanomount'; then
      ui_print "- Mounting metamodule detected: $(basename "$_m")"
      HAS_META=1
      break
    fi
  done
  if [ "$HAS_META" -eq 0 ]; then
    ui_print "! Notice: No mounting metamodule detected."
    ui_print "! If you run KernelSU Next with metamodule support,"
    ui_print "! install meta-overlayfs or Hybrid Mount so /system"
    ui_print "! and /product fonts mount at boot."
  fi
fi

# Patch the device's live font XMLs cleanly (idempotent on re-flash)
ui_print "- Patching font XML configs..."
if [ ! -f "$MODPATH/patch_fonts.sh" ]; then
  abort "Font XML patcher is missing; installation cancelled."
fi
if ! sh "$MODPATH/patch_fonts.sh" "$MODPATH"; then
  abort "Font XML patching failed validation; installation cancelled to avoid a partial overlay."
fi

# Set standard Android permissions & SELinux file contexts
ui_print "- Setting permissions and SELinux contexts..."
set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/patch_fonts.sh" 0 0 0755
set_perm "$MODPATH/action.sh" 0 0 0755
if [ -d "$MODPATH/system" ]; then
  set_perm_recursive "$MODPATH/system" 0 0 0755 0644 u:object_r:system_file:s0
fi

rm -f "$MODPATH/system/etc/"*.tmp "$MODPATH/system/product/etc/"*.tmp

ui_print "- Installation files and XML overlays prepared."
ui_print "- Reboot to apply Inter v1.1.3."
ui_print "- Tip: For the cleanest upgrade, disable the previous Inter module and"
ui_print "  reboot before installing. The patcher also repairs the two known"
ui_print "  stock clock families if their XML entries still reference Inter."
ui_print "- After a ROM OTA, reinstall this module if font XMLs changed."
ui_print "- If fonts do not change, verify that a KSU mounting metamodule"
ui_print "  is installed, enabled, and supports /system and /product."
