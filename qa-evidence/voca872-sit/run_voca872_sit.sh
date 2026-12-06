#!/usr/bin/env bash
# VOCA-872 SIT 冒烟：符号1 / 符号2 底行回删键。
# 层：Android 模拟器实例（ro.kernel.qemu=1），不顶替真机。
# 键位坐标一律由 probe.py 从 uiautomator 层级里按「键面文字 / content-desc」实时解析：
# 各布局页行数不同，工具栏与底行的 y 会随之移动，写死像素必然错位。
set -u
S=${VOCA872_SERIAL:-emulator-5574}
PKG=com.ispeech.ime
IME=$PKG/com.ispeech.input.IspeechImeService
D=$(cd "$(dirname "$0")" && pwd)
OUT=$D/readings.txt

adbx() { adb -s "$S" "$@" 2>&1 | grep -v '^$'; }
say() { echo "$@" | tee -a "$OUT"; }

dumpxml() { # $1 = 远端文件名，stdout = XML
  adbx shell "rm -f /sdcard/$1" >/dev/null
  adbx shell "uiautomator dump --windows /sdcard/$1" >/dev/null
  adbx shell "cat /sdcard/$1"
}

probe() { local f=$1; shift; dumpxml "$f" | python3 "$D/probe.py" "$@"; }

# 按标签点键：先精确匹配，再包含匹配
tap_key() {
  local want=$1 pos
  pos=$(probe k find "$want")
  if [ -z "$pos" ]; then
    echo "KEY-NOT-FOUND: $want" >&2
    return 1
  fi
  adbx shell input tap $pos >/dev/null
  sleep 0.7
}

shot() { adb -s "$S" exec-out screencap -p > "$D/$1"; }
savedump() { dumpxml d > "$D/$1"; }

# 每次动手前确认默认输入法仍是智语（系统会在部分页面/重启后回落）
ensure_ime() {
  local cur
  cur=$(adbx shell settings get secure default_input_method | tr -d '\r')
  if [ "$cur" != "$IME" ]; then
    adbx shell "ime enable $IME" >/dev/null
    adbx shell "ime set $IME" >/dev/null
    sleep 1
    cur=$(adbx shell settings get secure default_input_method | tr -d '\r')
    say "(ime reset → $cur)"
  fi
  if [ "$cur" != "$IME" ]; then
    say "FATAL: 默认输入法不是智语（$cur），读数无效"
    exit 1
  fi
}

# 等键盘窗口出现（最多 ~15s）
wait_keyboard() {
  local i
  for i in $(seq 1 15); do
    if [ -n "$(probe w keys)" ]; then return 0; fi
    sleep 1
  done
  say "FATAL: 键盘未出现，读数无效"
  exit 1
}

# 宿主应用重启，把焦点放到 First name 栏
fresh_host() {
  ensure_ime
  adbx shell "am force-stop com.google.android.contacts" >/dev/null
  sleep 1
  adbx shell "am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact" >/dev/null
  sleep 3
  local pos
  pos=$(probe h fieldpos)
  if [ -z "$pos" ]; then
    say "FATAL: 找不到宿主应用的姓名栏，读数无效"
    exit 1
  fi
  adbx shell input tap $pos >/dev/null
  wait_keyboard
  sleep 0.5
  # 键盘弹出后宿主会 adjust=pan，姓名栏位置会变；重新取一次
  pos=$(probe h fieldpos)
  [ -n "$pos" ] && adbx shell input tap $pos >/dev/null
  sleep 1
}

: > "$OUT"
say "host_utc  $(date -u +%Y-%m-%dT%H:%M:%SZ)"
say "host      MStudio"
say "layer     SIT = Android 模拟器实例（ro.kernel.qemu=$(adbx shell getprop ro.kernel.qemu | tr -d '\r')），不顶替真机"
say "serial    ${S}（本单专用 AVD $(adbx shell getprop ro.boot.qemu.avd_name | tr -d '\r')，独立于他人实例）"
say "android   $(adbx shell getprop ro.build.version.release | tr -d '\r') / sdk $(adbx shell getprop ro.build.version.sdk | tr -d '\r') / $(adbx shell getprop ro.product.cpu.abi | tr -d '\r') / $(adbx shell wm size | tr -d '\r')"
say ""

say "## 1) 交付包（release 签名，本任务分支 agent/sre/voca-872 出包）"
say "\$ adb -s ${S} shell dumpsys package ${PKG} | grep -E 'versionCode=|versionName='"
adbx shell dumpsys package "$PKG" | grep -E 'versionCode=|versionName=' | sed 's/^/  /' | tee -a "$OUT"
adbx shell "ime enable $IME" >/dev/null
adbx shell "ime set $IME" >/dev/null
CUR_IME=$(adbx shell settings get secure default_input_method | tr -d '\r')
say "\$ adb -s ${S} shell ime set ${IME}  → ${CUR_IME}"
if [ "$CUR_IME" != "$IME" ]; then
  say "FATAL: 默认输入法不是智语，后续读数无效，中止"
  exit 1
fi
say ""

say "## 2) 字母页 / 数字页底行（本次未改动，作回归对照）"
fresh_host
say "letter     : $(probe l title)"
say "letter 底行: $(probe l bottom)"
shot pages/letter.png; savedump pages/letter.xml
tap_key "123"
say "numbers    : $(probe n title)"
say "numbers 底行: $(probe n bottom)"
shot pages/numbers.png; savedump pages/numbers.xml
say ""

say "## 3) 符号1：底行应为 123 / ABC / 空格 / ⌫ / 换行"
fresh_host
ensure_ime
tap_key "符"
say "page       : $(probe s1 title)"
say "符号1 底行 : $(probe s1 bottom)"
shot pages/symbol-p1.png; savedump pages/symbol-p1.xml
say "键面渲染  : $(python3 "$D/check_icon_render.py" "$D/pages/symbol-p1.png" "$D/pages/symbol-p1.xml" 2>/dev/null)"
say ""

say "## 4) 符号1 功能：上屏「，」→ 点 ⌫ → 删除"
say "before     : $(probe f fields)"
tap_key "，"
say "typed ，   : $(probe f2 fields)"
shot shots/symbol1-typed.png; savedump shots/symbol1-typed-ui.xml
tap_key "⌫"
say "after ⌫    : $(probe f3 fields)"
shot shots/symbol1-after-backspace.png; savedump shots/symbol1-after-backspace-ui.xml
say ""

say "## 5) 符号2：底行同上；功能「＋×÷」→ 连点 ⌫ 三次 → 清空"
tap_key "点此翻页"
say "page       : $(probe s2 title)"
say "符号2 底行 : $(probe s2 bottom)"
shot pages/symbol-p2.png; savedump pages/symbol-p2.xml
say "键面渲染  : $(python3 "$D/check_icon_render.py" "$D/pages/symbol-p2.png" "$D/pages/symbol-p2.xml" 2>/dev/null)"
tap_key "＋"; tap_key "×"; tap_key "÷"
say "typed ＋×÷ : $(probe f4 fields)"
shot shots/symbol2-typed.png; savedump shots/symbol2-typed-ui.xml
for i in 1 2 3; do
  tap_key "⌫"
  say "⌫ #${i}      : $(probe "f5$i" fields)"
done
shot shots/symbol2-after-backspace.png; savedump shots/symbol2-after-backspace-ui.xml
tap_key "⌫"
say "空栏再 ⌫   : $(probe f6 fields)"
say ""

say "## 6) 符号布局全 8 页底行巡检（符号1 / 符号2 + 更多符号 6 页）"
i=1
: > "$D/pages/symbol-pages.txt"
while : ; do
  t=$(probe "pp$i" title | tr -d '\r')
  b=$(probe "pb$i" bottom | tr -d '\r')
  echo "p${i}  ${t}  | 底行: ${b}" | tee -a "$D/pages/symbol-pages.txt" | tee -a "$OUT"
  nxt=$(probe "pn$i" find "点此翻页")
  [ -z "$nxt" ] && break
  adbx shell input tap $nxt >/dev/null
  sleep 1.0
  i=$((i+1))
  [ $i -gt 8 ] && break
done
say ""

say "## 7) 稳定性（冒烟全程 logcat）"
adbx logcat -c
sleep 1
tap_key "⌫"
adbx logcat -d -v time > "$D/logcat-after-smoke.txt" 2>&1
say "FATAL EXCEPTION / ANR 计数: $(grep -cE 'FATAL EXCEPTION|ANR in' "$D/logcat-after-smoke.txt")"
say ""

say "## 8) 版本显示门禁"
(cd "$D/../.." && python3 tools/deploy/check_version_display.py -s "$S" 2>&1 | tail -5) | tee -a "$OUT"