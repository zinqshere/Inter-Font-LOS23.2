#!/system/bin/sh
# KernelSU Next Action button: prints active status and checks font mounts.
MODDIR="${0%/*}"

echo "=== Inter v1.0.8 (LineageOS 23.2) ==="
echo "Module dir: $MODDIR"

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
