#!/usr/bin/env bash
# VOCA-930 SIT 界面巡检：设置四页逐页抓菜单项 + 截图 + 崩溃/ANR 计数（真实设备层 = 模拟器实例）
set -u
S=${SERIAL:-emulator-5576}
PKG=com.ispeech.ime
D=$(cd "$(dirname "$0")" && pwd)
OUT="$D/settings"; mkdir -p "$OUT"

adbx() { adb -s "$S" "$@" 2>&1 | grep -v '^$'; }
items() { adbx shell "uiautomator dump /sdcard/s.xml >/dev/null 2>&1; cat /sdcard/s.xml" | tr -d '\r' \
  | python3 -c "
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

adbx logcat -c
adbx shell "am force-stop $PKG"; sleep 1
adbx shell "am start -n $PKG/com.ispeech.settings.MainActivity" >/dev/null; sleep 2.5
items > "$OUT/p1-home.txt"; shot p1-home

# 键盘与输入
adbx shell "input tap $(adbx shell "uiautomator dump /sdcard/s.xml >/dev/null 2>&1; cat /sdcard/s.xml" | tr -d '\r' | python3 -c "
import sys,re
x=sys.stdin.read()
for m in re.finditer(r'<node[^>]*>', x):
    n=m.group(0)
    if 'text=\"键盘与输入\"' in n:
        b=re.search(r'bounds=\"\[(\d+),(\d+)\]\[(\d+),(\d+)\]\"',n)
        if b:
            a,b1,c,d=map(int,b.groups()); print((a+c)//2,(b1+d)//2); break
")"
sleep 2; items > "$OUT/p2-keyboard.txt"; shot p2-keyboard

# 下滚
adbx shell "input swipe 540 1800 540 700 300"; sleep 1.2
items > "$OUT/p3-keyboard-scrolled.txt"; shot p3-keyboard-scrolled

# 引擎与词典（回退后找）
adbx shell "input keyevent 4"; sleep 1.2
adbx shell "input swipe 540 1800 540 700 300"; sleep 1.2
items > "$OUT/p4-home-scrolled.txt"; shot p4-home-scrolled

items > "$OUT/p5-final.txt"; shot p5-final
adbx logcat -d -v time | grep -cE "FATAL EXCEPTION|NullPointerException|ANR in" > "$OUT/crash-count.txt"
echo "crash/ANR count: $(cat "$OUT/crash-count.txt")"
for f in "$OUT"/p*.txt; do echo "== $f"; sed 's/^/   /' "$f"; done