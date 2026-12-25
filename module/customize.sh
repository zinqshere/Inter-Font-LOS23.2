#!/system/bin/sh
# KernelSU Next / Magisk installer for Inter v1.0.8 (LineageOS 23.2 / Nothing Phone 2)

SKIPUNZIP=0

ui_print "********************************************"
ui_print "  Inter Font Module v1.0.8"
ui_print "  Target: Nothing Phone (2) / LineageOS 23.2"
ui_print "********************************************"

API=$(getprop ro.build.version.sdk 2>/dev/null)
DEV=$(getprop ro.product.device 2>/dev/null)
LOS=$(getprop ro.lineage.version 2>/dev/null)

[ -n "$DEV" ] && ui_print "- Device: $DEV"
[ -n "$API" ] && ui_print "- Android SDK: $API"
[ -n "$LOS" ] && ui_print "- LineageOS: $LOS"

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
if [ -f "$MODPATH/patch_fonts.sh" ]; then
  sh "$MODPATH/patch_fonts.sh" "$MODPATH"
fi

# Set standard Android permissions & SELinux file contexts
ui_print "- Setting permissions and SELinux contexts..."
set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/patch_fonts.sh" 0 0 0755
set_perm "$MODPATH/action.sh" 0 0 0755

if [ -d "$MODPATH/system" ]; then
  set_perm_recursive "$MODPATH/system" 0 0 0755 0644 u:object_r:system_file:s0
fi

# Clean up any stray temp files
rm -f "$MODPATH/system/etc/"*.tmp "$MODPATH/system/product/etc/"*.tmp

ui_print "- Installation files prepared. Reboot to apply Inter v1.0.8."
ui_print "- Tip: After a LineageOS OTA, re-flash this ZIP so"
ui_print "  any updated system/product font XMLs are re-synced."
