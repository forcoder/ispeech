#!/usr/bin/env bash
# VOCA-1009 SIT 冒烟：本单唯一代码改动是「删 3 处无引用 import + 2 个无调用私有成员」，
# 其中 2 个成员属 InputMethodPanel / SettingsPanel（键盘上面的两个自绘面板）。
# 冒烟口径：① 五笔上屏通路仍可用；② 两个自绘面板仍能渲染出内容（非空白、非崩溃）；
#          ③ 全流程 FATAL/ANR = 0。
set -u
S=${SERIAL:-emulator-5578}
PKG=com.ispeech.ime
OUT=${1:?usage: run_smoke.sh <outdir>}
mkdir -p "$OUT"
adbx() { adb -s "$S" "$@" 2>&1 | grep -v '^$'; }
shot() { adb -s "$S" exec-out screencap -p > "$OUT/$1.png" 2>/dev/null; }
field() { adbx shell "uiautomator dump /sdcard/f.xml >/dev/null 2>&1; cat /sdcard/f.xml" | tr -d '\r' \
  | grep -o 'text="[^"]*"' | grep -v 'text=""' | head -5; }
ink() { python3 - "$OUT/$1.png" <<'PY'
import sys, collections
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGB')
w, h = im.size
top = 1330
ink = 0; rows = set()
for y in range(top, h, 3):
    for x in range(0, w, 3):
        r, g, b = im.getpixel((x, y))
        if r < 150 and g < 150 and b < 150:
            ink += 1; rows.add(y)
print(f"ink_px={ink} text_rows={len(rows)}")
PY
}

adbx shell "am force-stop com.google.android.contacts"
adbx shell "am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact" >/dev/null
sleep 3
adbx shell "input tap 534 919"; sleep 2.5
adbx logcat -c

# ① 五笔上屏：w(45) q(33) k(35) l(40) -> 候选首条（1=KEYCODE_1 选择）
for k in 45 33 35 40; do adbx shell "input keyevent $k"; sleep 0.15; done
sleep 1.2
shot smoke-1-candidates
adbx shell "input keyevent 8"; sleep 1.0
field > "$OUT/smoke-1-field.txt"
shot smoke-2-committed

# ② 设置面板（SettingsPanel，删过 textSecondary）
adbx shell "input tap 1004 1470"; sleep 2
shot smoke-3-settings-panel
# ③ 切换输入法面板（InputMethodPanel，删过 solidFill）
adbx shell "input tap 74 1470"; sleep 2
shot smoke-4-switchime-panel

adbx logcat -d -v time > "$OUT/logcat-full.txt"
grep -cE "FATAL EXCEPTION|ANR in" "$OUT/logcat-full.txt" > "$OUT/crash-count.txt" || true
echo "field text: $(cat "$OUT/smoke-1-field.txt" | tr '\n' ' ')"
echo "settings panel: $(ink smoke-3-settings-panel)"
echo "switch-ime panel: $(ink smoke-4-switchime-panel)"
echo "crash/ANR: $(cat "$OUT/crash-count.txt")"
