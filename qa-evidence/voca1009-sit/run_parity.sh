#!/usr/bin/env bash
# VOCA-1009 SIT 冒烟：对「质检 PASS 树」与「main 基线树」跑同一串固定输入，
# 逐帧比对像素 + 字段文本。本单是纯删除，行为等价应当表现为逐帧同一。
set -u
S=${SERIAL:-emulator-5578}
OUT=${1:?usage: run_parity.sh <outdir>}
mkdir -p "$OUT"
adbx() { adb -s "$S" "$@" 2>&1 | grep -v '^$'; }
shot() { adb -s "$S" exec-out screencap -p > "$OUT/$1.png" 2>/dev/null; }
field() { adbx shell "uiautomator dump /sdcard/f.xml >/dev/null 2>&1; cat /sdcard/f.xml" | tr -d '\r' \
  | grep -o 'text="[^"]*"' | grep -v 'text=""' | head -5 | tr '\n' ' '; echo; }

adbx shell "am force-stop com.google.android.contacts"
adbx shell "am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact" >/dev/null
sleep 3
adbx shell "input tap 534 919"; sleep 2.5
adbx logcat -c

shot f1-keyboard-wubi
for k in 45 33 35 40; do adbx shell "input keyevent $k"; sleep 0.15; done
sleep 1.2; shot f2-candidates
adbx shell "input keyevent 8"; sleep 1.0
shot f3-committed
field > "$OUT/f3-field.txt"
adbx shell "input tap 1004 1470"; sleep 2; shot f4-panel-gear
adbx shell "input keyevent 4"; sleep 1.5; shot f5-panel-back
adbx shell "input tap 74 1470"; sleep 2; shot f6-panel-ime-switch

adbx logcat -d -v time > "$OUT/logcat-full.txt"
echo "field: $(cat "$OUT/f3-field.txt")"
echo "crash/ANR: $(grep -cE 'FATAL EXCEPTION|ANR in' "$OUT/logcat-full.txt")"
