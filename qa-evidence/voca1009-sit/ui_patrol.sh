#!/usr/bin/env bash
# VOCA-1009 SIT 界面巡检：设置页逐页抓菜单项 + 截图 + 崩溃/ANR 计数
# 设备层 = 本 issue 专用模拟器实例 voca1009_sit（不给真机读数背书）
set -u
S=${SERIAL:-emulator-5578}
PKG=com.ispeech.ime
OUT=${1:?usage: ui_patrol.sh <outdir>}
mkdir -p "$OUT"

adbx() { adb -s "$S" "$@" 2>&1 | grep -v '^$'; }
xml() { adbx shell "uiautomator dump /sdcard/s.xml >/dev/null 2>&1; cat /sdcard/s.xml" | tr -d '\r'; }
items() { xml | python3 -c "
import sys,re
x=sys.stdin.read(); seen=[]
for m in re.finditer(r'<node[^>]*>', x):
    n=m.group(0)
    t=re.search(r'text=\"([^\"]*)\"',n)
    if not t: continue
    v=t.group(1).strip().replace('\n',' ')
    if not v or len(v)>28: continue
    if v not in seen: seen.append(v)
print('\n'.join(seen))
"; }
shot() { adb -s "$S" exec-out screencap -p > "$OUT/$1.png" 2>/dev/null; }
tap_text() { xml | python3 -c "
import sys,re
x=sys.stdin.read(); want='''$1'''
for m in re.finditer(r'<node[^>]*>', x):
    n=m.group(0)
    if 'text=\"'+want+'\"' in n:
        b=re.search(r'bounds=\"\[(\d+),(\d+)\]\[(\d+),(\d+)\]\"',n)
        if b:
            a,b1,c,d=map(int,b.groups()); print((a+c)//2,(b1+d)//2); break
"; }

adbx logcat -c
adbx shell "am force-stop $PKG"; sleep 1
adbx shell "am start -n $PKG/com.ispeech.settings.MainActivity" >/dev/null; sleep 3
items > "$OUT/p1-home.txt"; shot p1-home

XY=$(tap_text "键盘与输入"); adbx shell "input tap ${XY:-540 900}"; sleep 2.5
items > "$OUT/p2-keyboard.txt"; shot p2-keyboard

adbx shell "input swipe 540 1800 540 700 300"; sleep 1.5
items > "$OUT/p3-keyboard-scrolled.txt"; shot p3-keyboard-scrolled

adbx shell "input keyevent 4"; sleep 1.5
adbx shell "input swipe 540 1800 540 700 300"; sleep 1.5
items > "$OUT/p4-home-scrolled.txt"; shot p4-home-scrolled

XY=$(tap_text "语音识别"); adbx shell "input tap ${XY:-540 1200}"; sleep 2.5
items > "$OUT/p5-asr.txt"; shot p5-asr

adbx shell "input keyevent 4"; sleep 1.2
XY=$(tap_text "关于智语"); adbx shell "input tap ${XY:-540 1600}"; sleep 2.5
items > "$OUT/p6-about.txt"; shot p6-about

adbx logcat -d -v time | grep -cE "FATAL EXCEPTION|ANR in" > "$OUT/crash-count.txt"
echo "crash/ANR count: $(cat "$OUT/crash-count.txt")"
for f in "$OUT"/p*.txt; do echo "== $(basename $f) ($(wc -l < $f) items)"; sed 's/^/   /' "$f"; done
