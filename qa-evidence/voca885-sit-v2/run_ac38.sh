#!/usr/bin/env bash
# VOCA-885 v2 SIT 冒烟：AC-3.8 反例（关闭）/ 正例（开启）/ Corrupted 兜底
# 层：SIT = Android 模拟器实例（ro.kernel.qemu=1），不顶替真机。
set -u
S=${SERIAL:-emulator-5572}
PKG=com.ispeech.ime
IME=$PKG/com.ispeech.input.IspeechImeService
D=$(cd "$(dirname "$0")" && pwd)
CODE_klge="39 40 35 33"; CODE_qtal="45 48 29 40"

adbx() { adb -s $S "$@" 2>&1 | grep -v '^$'; }

# $1 = learning true|false  ; hex protobuf 由 learning 值与 input_method_mode=WUBI 组成
set_prefs() {
  local val; [ "$1" = "true" ] && val=01 || val=00
  adbx shell "am force-stop $PKG"
  local hex="0a0e 0a08 6c65 6172 6e69 6e67 1202 08${val} 0a1b 0a11 696e 7075 745f 6d65 7468 6f64 5f6d 6f64 6512 062a 0457 5542 49"
  adbx shell "mkdir -p /data/data/$PKG/files/datastore && echo '$hex' | xxd -r -p > /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb && chown u0_a192:u0_a192 /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb"
  adbx shell "ime enable $IME"; adbx shell "ime set $IME"
}

# Corrupted：设置文件截成 0 字节（fail-closed 兜底）
set_corrupted() {
  adbx shell "am force-stop $PKG"
  adbx shell "mkdir -p /data/data/$PKG/files/datastore && printf '' > /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb && chown -R u0_a192:u0_a192 /data/data/$PKG/files/datastore"
  adbx shell "ime enable $IME"; adbx shell "ime set $IME"
}

reset_app() { adbx shell "pm clear $PKG"; sleep 2; adbx shell "ime enable $IME" >/dev/null; adbx shell "ime set $IME" >/dev/null; }

# 宿主输入框：起新建联系人 → 从 uiautomator 层级里找 EditText，点它的中心（不写死坐标）
fresh_host() {
  adbx shell "am force-stop com.google.android.contacts"; sleep 0.8
  adbx shell "am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact" >/dev/null
  sleep 2.5
  local bounds
  bounds=$(adbx shell "uiautomator dump /sdcard/h.xml >/dev/null; cat /sdcard/h.xml" \
    | grep -o 'class="android.widget.EditText"[^>]*bounds="\[[0-9]*,[0-9]*\]\[[0-9]*,[0-9]*\]"' \
    | head -1 | grep -o 'bounds="\[[0-9]*,[0-9]*\]\[[0-9]*,[0-9]*\]"')
  local x1 y1 x2 y2
  x1=$(echo "$bounds" | sed -E 's/.*\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\].*/\1/')
  y1=$(echo "$bounds" | sed -E 's/.*\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\].*/\2/')
  x2=$(echo "$bounds" | sed -E 's/.*\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\].*/\3/')
  y2=$(echo "$bounds" | sed -E 's/.*\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\].*/\4/')
  if [ -z "${x1:-}" ]; then echo "!! 宿主输入框未找到"; return 1; fi
  adbx shell "input tap $(( (x1+x2)/2 )) $(( (y1+y2)/2 ))"
  sleep 1.5
  # 自证输入法真的起来了（mInputShown=true），否则本例作废
  adbx shell "dumpsys input_method | grep -E 'mInputShown'"
}

type_keys() { for k in $1; do adbx shell "input keyevent $k"; sleep 0.15; done; }
pick_first() { adbx shell "input keyevent 8"; sleep 0.9; }
dict() { adbx shell "cat /data/data/$PKG/files/user_dict.txt" | sed 's/\r//'; }

# 连拼两不同单字：klge → 上屏「喂」；qtal → 上屏「猫」→ 合起来是一跳词组
spell_two() {
  adbx shell "input keyevent $(printf '67 %.0s' $(seq 1 40))" >/dev/null; sleep 0.5
  type_keys "$CODE_klge"; pick_first
  type_keys "$CODE_qtal"; pick_first
  sleep 1.5
}

run_case() { # $1 tag  $2 mode: false|true|corrupted
  local tag=$1 mode=$2
  reset_app
  if [ "$mode" = "corrupted" ]; then set_corrupted; else set_prefs "$mode"; fi
  fresh_host || { echo "== $tag: 宿主未就绪，作废"; return 1; }
  adbx logcat -c
  dict > "$D/$tag-before-dict.txt"
  adbx shell "xxd /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb" > "$D/$tag-prefs.txt"
  spell_two
  adbx logcat -d -v time | grep -E "phrase_learn|StrictMode|ANR in" > "$D/$tag.logcat.txt"
  dict > "$D/$tag-after-dict.txt"
  adb -s $S exec-out screencap -p > "$D/$tag-shot.png" 2>/dev/null
  adbx shell "uiautomator dump /sdcard/$tag.xml" >/dev/null; adbx shell "cat /sdcard/$tag.xml" > "$D/$tag-ui.xml"
  echo "== $tag: mode=$mode"
  echo "-- prefs"; cat "$D/$tag-prefs.txt"
  echo "-- logcat"; cat "$D/$tag.logcat.txt"
  echo "-- dict lines: before=$(wc -l < "$D/$tag-before-dict.txt") after=$(wc -l < "$D/$tag-after-dict.txt")"
}

run_case ac38-off false
run_case ac38-on true
run_case ac38-corrupted corrupted
