#!/usr/bin/env bash
# VOCA-885 SIT 冒烟：AC-3.8 正/反两例（模拟器实例 emulator-5572，模拟器层，不顶替真机）
set -u
S=emulator-5572
PKG=com.ispeech.ime
IME=$PKG/com.ispeech.input.IspeechImeService
D=$(cd "$(dirname "$0")" && pwd)
CODE_klge="39 40 35 33"; CODE_qtal="45 48 29 40"

adbx() { adb -s $S "$@" 2>&1 | grep -v '^$'; }

set_prefs() { # $1 = learning true|false
  local val; [ "$1" = "true" ] && val=01 || val=00
  adbx shell "am force-stop $PKG"
  local hex="0a0e 0a08 6c65 6172 6e69 6e67 1202 08${val} 0a1b 0a11 696e 7075 745f 6d65 7468 6f64 5f6d 6f64 6512 062a 0457 5542 49"
  adbx shell "mkdir -p /data/data/$PKG/files/datastore && echo '$hex' | xxd -r -p > /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb && chown u0_a192:u0_a192 /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb"
  adbx shell "ime enable $IME"; adbx shell "ime set $IME"
}

reset_app() { adbx shell "pm clear $PKG"; sleep 2; }

fresh_host() {
  adbx shell "am force-stop com.google.android.contacts"; sleep 0.8
  adbx shell "am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact" >/dev/null
  sleep 2.5; adbx shell "input tap 500 920"; sleep 1.5
}

type_keys() { for k in $1; do adbx shell "input keyevent $k"; sleep 0.12; done; }
pick_first() { adbx shell "input keyevent 8"; sleep 0.9; }
dict() { adbx shell "cat /data/data/$PKG/files/user_dict.txt" | sed 's/\r//'; }

run_case() { # $1 tag  $2 learning
  local tag=$1 learn=$2
  reset_app
  set_prefs "$learn"
  fresh_host
  adbx shell "input keyevent $(printf '67 %.0s' $(seq 1 40))"; sleep 0.5
  adbx logcat -c
  dict > "$D/$tag-before-dict.txt"
  adbx shell "xxd /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb" > "$D/$tag-prefs.txt"
  type_keys "$CODE_klge"; pick_first
  type_keys "$CODE_qtal"; pick_first
  sleep 1.5
  adbx logcat -d -v time | grep -E "phrase_learn|StrictMode|ANR in" > "$D/$tag.logcat.txt"
  dict > "$D/$tag-after-dict.txt"
  adb -s $S exec-out screencap -p > "$D/$tag-shot.png"
  adbx shell "uiautomator dump /sdcard/$tag.xml" >/dev/null; adbx shell "cat /sdcard/$tag.xml" > "$D/$tag-ui.xml"
  echo "== $tag: learning=$learn"
  echo "-- prefs"; cat "$D/$tag-prefs.txt"
  echo "-- logcat"; cat "$D/$tag.logcat.txt"
  echo "-- dict before: $(wc -l < "$D/$tag-before-dict.txt") lines / after: $(wc -l < "$D/$tag-after-dict.txt") lines"
}

run_case ac38-off false
run_case ac38-on true
