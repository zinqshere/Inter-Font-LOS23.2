#!/system/bin/sh
# KernelSU Next Action button: prints active status and checks font mounts.
MODDIR="${0%/*}"

echo "=== Inter v1.1.3 (LineageOS 23.2 / Android 16) ==="
echo "Module dir: $MODDIR"
[ -f "$MODDIR/module.prop" ] && grep -E "^(version|versionCode|description)=" "$MODDIR/module.prop"

for p in \
  /system/fonts/InterVariable.ttf \
  /system/fonts/InterVariable-Italic.ttf \
  /system/fonts/Roboto-Regular.ttf \
  /system/fonts/RobotoStatic-Regular.ttf \
  /product/fonts/InterVariable.ttf \
  /product/fonts/InterVariable-Italic.ttf \
  /product/fonts/GoogleSansFlex-Regular.ttf; do
  if [ -f "$p" ]; then
    sz=$(wc -c < "$p" 2>/dev/null || echo "?")
    echo "  OK  $p ($sz B)"
  else
    echo "  --  $p (not mounted)"
  fi
done

echo ""
echo "Stock lockscreen clock family mappings:"
CLOCK_XML=/product/etc/fonts_customization.xml
if [ -f "$CLOCK_XML" ]; then
  awk '
    BEGIN {
      wanted["google-sans-clock"] = 1
      wanted["google-sans-flex-clock"] = 1
    }
    {
      if (index($0, "<family") && match($0, /name="(google-sans-clock|google-sans-flex-clock)"/)) {
        tag = substr($0, RSTART, RLENGTH)
        sub(/^name="/, "", tag)
        sub(/"$/, "", tag)
        active = tag
        seen[tag] = 1
        print "  [" tag "]"
        print
        if (/<\/family>/) active = ""
        next
      }
      if (active != "") {
        print
        if (/<\/family>/) active = ""
      }
    }
    END {
      for (name in wanted) if (!seen[name]) print "  [" name "] NOT FOUND"
    }
  ' "$CLOCK_XML"
else
  echo "  $CLOCK_XML -> (absent)"
fi

echo ""
echo "XML configs referencing InterVariable:"
for x in \
  /system/etc/font_fallback.xml \
  /system/etc/fonts.xml \
  /product/etc/fonts_customization.xml; do
  if [ -f "$x" ]; then
    cnt=$(grep -c 'InterVariable' "$x" 2>/dev/null) || true
    [ -n "$cnt" ] || cnt=0
    echo "  $x -> $cnt refs"
  else
    echo "  $x -> (absent)"
  fi
done

echo ""
echo "Mounting support:"
if [ -d /data/adb/ksu ]; then
  found=0
  for m in /data/adb/modules/*; do
    [ -f "$m/module.prop" ] || continue
    [ -f "$m/disable" ] && continue
    [ -f "$m/remove" ] && continue
    if grep -q '^metamodule=1' "$m/module.prop" 2>/dev/null || echo "${m##*/}" | grep -qiE 'meta[-_]?overlay|hybrid[-_]?mount|mountify|nanomount'; then
      echo "  Candidate metamodule: ${m##*/}"
      found=1
    fi
  done
  [ "$found" -eq 1 ] || echo "  WARNING: no active mounting metamodule detected"
else
  echo "  KernelSU path not detected (Magisk/other root may be in use)"
fi
