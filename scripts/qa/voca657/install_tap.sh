#!/usr/bin/env bash
# 真机安装受「风险提示」确认框拦截，adb 直装会返回 INSTALL_FAILED_ABORTED。
# 本脚本：后台起 pm install，前台轮询 dump，点掉确认框的「继续安装」。
# 用法：install_tap.sh <serial> <apk>
set -u
ADB=${ADB:-/opt/homebrew/share/android-commandlinetools/platform-tools/adb}
S=$1
APK=$2
TMP=/data/local/tmp/$(basename "$APK")

$ADB -s "$S" push "$APK" "$TMP" >/dev/null 2>&1 || { echo "PUSH_FAIL"; exit 3; }

OUT="$(dirname "$0")/.pmout.$$"
( $ADB -s "$S" shell pm install -r -t "$TMP" > "$OUT" 2>&1 ) &
PID=$!

TAPPED=0
for i in $(seq 1 60); do
  sleep 2
  xml=$($ADB -s "$S" shell uiautomator dump /sdcard/it.xml >/dev/null 2>&1; $ADB -s "$S" shell cat /sdcard/it.xml 2>/dev/null)
  hit=$(printf '%s' "$xml" | python3 -c '
import sys,re
x=sys.stdin.read()
for m in re.finditer(r"<node\b([^>]*)/?>",x):
    a=dict(re.findall(r"([\w:-]+)=\"([^\"]*)\"",m.group(1)))
    t=(a.get("text") or "").strip()
    if t in ("继续安装","安装","确定","同意","仍要安装","继续"):
        b=a.get("bounds","")
        mm=re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]",b)
        if mm:
            x1,y1,x2,y2=map(int,mm.groups())
            print((x1+x2)//2,(y1+y2)//2); break
')
  if [ -n "${hit:-}" ]; then
    echo "tap dialog at $hit (round $i)"
    $ADB -s "$S" shell input tap $hit >/dev/null 2>&1
    TAPPED=$((TAPPED+1))
    sleep 3
  fi
  if ! kill -0 $PID 2>/dev/null; then break; fi
done
wait $PID 2>/dev/null
echo "--- pm output ---"
cat "$OUT"
rm -f "$OUT"
$ADB -s "$S" shell rm -f "$TMP" >/dev/null 2>&1
grep -q "^Success" /dev/null 2>&1