#!/usr/bin/env bash
# VOCA-930 SIT 冒烟（vc12）：AC-3.4② 移光标→不学；AC-3.4① 不移光标→学 +1
# 层：SIT = Android 模拟器实例 emulator-5576（ro.kernel.qemu=1），不顶替真机。
#
# 判据（与本单 AC-3.4 口径一致，见 docs/requirements/VOCA-65-acceptance.md §3.5）：
#   主判据 = user_dict.txt 前后两次 dump 行级 diff，不新增 `klqt<TAB>喂猫<TAB>n<TAB>wb` 行；
#   logcat 为辅（`phrase_learn skipped reason=interrupt` / `commit code=klqt`）。
#
# 工装：宿主 = 系统「新建联系人」名字栏；键盘固定五笔态；每轮 pm clear 独立起点。
# 整轮重试（不是在轮内重打）：轮内补打会把两跳拉开到 >5s 窗口，产生假「window」跳过。
set -u
S=${SERIAL:-emulator-5576}
PKG=com.ispeech.ime
IME=$PKG/com.ispeech.input.IspeechImeService
D=$(cd "$(dirname "$0")" && pwd)
KLGE="39 40 35 33" # 喂
QTAL="45 48 29 40" # 猫

adbx() { adb -s "$S" "$@" 2>&1 | grep -v '^$'; }
dict() { adbx shell "cat /data/data/$PKG/files/user_dict.txt" | tr -d '\r'; }
field_text() { adbx shell "uiautomator dump /sdcard/f.xml >/dev/null 2>&1; cat /sdcard/f.xml" | tr -d '\r' | grep -o 'text="[^"]*"' | grep -v 'text=""'; }

set_prefs() { # 固定 五笔态 WUBI + 学习开关 = $1
  local val; [ "$1" = "true" ] && val=01 || val=00
  local uid gid
  uid=$(adbx shell stat -c %u /data/data/$PKG | tr -d '\r')
  gid=$(adbx shell stat -c %g /data/data/$PKG | tr -d '\r')
  adbx shell "am force-stop $PKG"
  local hex="0a0e 0a08 6c65 6172 6e69 6e67 1202 08${val} 0a1b 0a11 696e 7075 745f 6d65 7468 6f64 5f6d 6f64 6512 062a 0457 5542 49"
  adbx shell "mkdir -p /data/data/$PKG/files/datastore && echo '$hex' | xxd -r -p > /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb && chown ${uid}:${gid} /data/data/$PKG/files/datastore/ispeech_settings.preferences_pb"
  adbx shell "ime enable $IME"; adbx shell "ime set $IME"
}

fresh_host() {
  adbx shell "am force-stop com.google.android.contacts"; sleep 0.8
  adbx shell "am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact" >/dev/null
  sleep 2.5
  # 点「First name」输入框：坐标从当前层级实时取（不同键盘高度下布局会变，写死会点偏）
  local xy
  xy=$(adbx shell "uiautomator dump /sdcard/h.xml >/dev/null 2>&1; cat /sdcard/h.xml" | tr -d '\r' \
    | python3 -c "
import sys,re
x=sys.stdin.read()
for m in re.finditer(r'<node[^>]*>', x):
    n=m.group(0)
    if 'text=\"First name\"' in n:
        b=re.search(r'bounds=\"\[(\d+),(\d+)\]\[(\d+),(\d+)\]\"', n)
        if b:
            x1,y1,x2,y2=map(int,b.groups()); print((x1+x2)//2, (y1+y2)//2); break
")
  adbx shell "input tap ${xy:-540 920}"; sleep 1.2
}

type_keys() { for k in $1; do adbx shell "input keyevent $k"; sleep 0.1; done; }
pick_first() { adbx shell "input keyevent 8"; sleep 0.8; }

# 一次完整尝试；成功返回 0 并落盘证据
attempt() { # $1 tag  $2 move(1=移光标)
  local tag=$1 move=$2
  adbx shell "pm clear $PKG" >/dev/null; sleep 1.2
  set_prefs true
  fresh_host
  adbx shell "input keyevent $(printf '67 %.0s' $(seq 1 40))"; sleep 0.4
  adbx logcat -c
  dict > "$D/$tag-dict-before.txt"
  type_keys "$KLGE"; pick_first              # 上屏「喂」
  sleep 0.3                                   # 累计 ≥500 ms，越过 SELF_WRITE_GRACE_MILLIS=300
  if [ "$move" = "1" ]; then
    # KEYCODE_MOVE_HOME(122)：同一输入框内把宿主光标移到行首。
    # 真机故障用的是 DPAD_LEFT，模拟器上 DPAD_LEFT 会跨输入框跳焦，MOVE_HOME 等价且可自证。
    adbx shell "input keyevent 122"
    sleep 0.5
  fi
  adb -s "$S" exec-out screencap -p > "$D/$tag-shot-at-cursor-move.png" 2>/dev/null
  type_keys "$QTAL"; pick_first              # 上屏「猫」
  sleep 1.8
  adbx logcat -d -v time | grep -E "phrase_learn" > "$D/$tag-logcat.txt"
  dict > "$D/$tag-dict-after.txt"
  field_text > "$D/$tag-field-final.txt"
  adb -s "$S" exec-out screencap -p > "$D/$tag-shot.png" 2>/dev/null
  # 工装自证：两个字都真上屏了；① 还要求相邻（喂猫）
  local txt; txt=$(tr -d '\n' < "$D/$tag-field-final.txt")
  case "$txt" in
    *喂*猫*|*猫*喂*) : ;;
    *) return 1 ;;
  esac
  if [ "$move" = "0" ]; then case "$txt" in *"喂猫"*) : ;; *) return 1 ;; esac; fi
  return 0
}

run_round() { # $1 tag  $2 move
  local tag=$1 move=$2 i
  for i in 1 2 3; do
    if attempt "$tag" "$move"; then
      echo "== $tag (move=$move) attempt=$i"
      echo "-- 字段最终文本（自证上屏顺序）:"; sed 's/^/     /' "$D/$tag-field-final.txt"
      echo "-- logcat:"; sed 's/^/     /' "$D/$tag-logcat.txt"
      echo "-- dict lines before=$(wc -l < "$D/$tag-dict-before.txt" | tr -d ' ') after=$(wc -l < "$D/$tag-dict-after.txt" | tr -d ' ')"
      echo "-- klqt rows before=$(grep -c '^klqt' "$D/$tag-dict-before.txt" || true) after=$(grep -c '^klqt' "$D/$tag-dict-after.txt" || true)"
      echo "-- dict diff:"; diff "$D/$tag-dict-before.txt" "$D/$tag-dict-after.txt" | sed 's/^/     /' || true
      return 0
    fi
    echo "   [$tag] 第 $i 次工装自证未过，整轮重试"
  done
  echo "== $tag SKIP：3 次尝试均未取到可信读数（不伪造）"
  return 1
}

run_round ac34-2-move 1
run_round ac34-1-nomove 0