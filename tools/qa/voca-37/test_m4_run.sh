#!/usr/bin/env bash
# test_m4_run.sh —— m4_run.sh 的**结论分支**回归：一条命令的四条出口各被触发一次。
#
# 为什么必须有它：M4 工装过去三轮的全部问题都不是「算错了」，而是**某条分支从没被执行过**
# ——「不达标」「缺一侧」两条出口在 +0.92pp 之后就一直没人走过，谁也不能保证它真会停。
# 这里用 QA_REPLAY 走离线重算（不碰设备），把四条出口钉住：
#
#   GO                    rc=0   ← 用已入库的真实证据 evidence/ev_r7_pp_target_geom.txt
#   NO_GO(criterion)      rc=50  ← 合成 Δpx=37 → +1.36pp
#   NO_GO(ppsum 缺一侧)   rc=41  ← 删掉 iSpeech 段，不许拿半帧出结论
#   NOT_READY(dependency) rc=33  ← 用没有 Pillow 的解释器
#
# 跑法：bash tools/qa/voca-37/test_m4_run.sh    （需要 Pillow；rc=0 全绿）
set -u
Q="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$Q"
PY="${QA_PYTHON:-python3}"
# 临时目录只在脚本目录下的 .m4_tmp 里建：/var/folders 在某些沙箱里不可写，回落到 "." 会把
# 回归产物撒进仓库（本次真踩过）。固定路径 + 退出时清掉，两边都不留垃圾。
TMP="$Q/.m4_tmp"
rm -rf "$TMP"; mkdir -p "$TMP"
export QA_OUT="$TMP"
export QA_EVIDENCE_DIR="$TMP"
KEEP_ALL=0

fail=0
pass() { printf 'PASS\t%s\texpected=%s\tgot=%s\n' "$1" "$2" "$3"; }
bad()  { printf 'FAIL\t%s\texpected=%s\tgot=%s\t%s\n' "$1" "$2" "$3" "${4:-}"; fail=$((fail+1)); }

# 合成两份证据（工作区内，不写 /tmp 之外的共享路径）
mk() { # mk <file> <sogou_h> <ispeech_h> [omit_ispeech]
  local f="$1" hs="$2" hi="$3" omit="${4:-0}"
  {
    printf 'PANEL\tpanel=1260x2720\trequested=1260x2720\tdens_now=520\tlogic_w_dp=387.7\tts=T\n'
    printf 'FRAME\ttag=SOGOU_520_1.0\time=x\ttop=%d\th=%d\tpp=1.0\tts=T\tdens=520\tfs=1.0\n' "$((2720-hs))" "$hs"
      printf 'RAW\ttag=SOGOU_520_1.0\tline=InsetsSource id=3 type=ime frame=[0,%d][1260,2720] visibleFrame=[0,%d][1260,2720] visible=true\tts=T\n' "$((2720-hs))" "$((2720-hs))"
    if [ "$omit" -eq 0 ]; then
      printf 'FRAME\ttag=ISPEECH_520_1.0\time=x\ttop=%d\th=%d\tpp=1.0\tts=T\tdens=520\tfs=1.0\n' "$((2720-hi))" "$hi"
        printf 'RAW\ttag=ISPEECH_520_1.0\tline=InsetsSource id=3 type=ime frame=[0,%d][1260,2720] visibleFrame=[0,%d][1260,2720] visible=true\tts=T\n' "$((2720-hi))" "$((2720-hi))"
    fi
  } > "$f"
}

mk "$TMP/go.txt"    1143 1168 0
mk "$TMP/nogo.txt"  1143 1180 0
mk "$TMP/one.txt"   1143 1168 1

trap '[ "$KEEP_ALL" -eq 0 ] && rm -rf "$TMP"' EXIT

run() { # run <replay-file> -> rc
  QA_PYTHON="$PY" QA_REPLAY="$1" bash m4_run.sh >"$TMP/out.$2" 2>&1
  return $?
}

echo "## 1/4 GO（真实证据复算）"
if run "evidence/ev_r7_pp_target_geom.txt" a; then
  grep -q 'delta_pp=+0.92' "$TMP/out.a" && grep -q 'verdict=GO' "$TMP/out.a" \
    && pass "GO" 0 "$(grep -c 'verdict=GO' "$TMP/out.a") GO行" || bad "GO" 0 "无 +0.92/GO"
else
  bad "GO" 0 "$?" "$(grep -m1 VERDICT "$TMP/out.a")"
fi

echo "## 2/4 NO_GO（判据不达标）"
run "$TMP/nogo.txt" b; rc=$?
if [ "$rc" -eq 50 ] && grep -q 'delta_pp=+1.36' "$TMP/out.b" && grep -q 'stage=criterion' "$TMP/out.b"; then
  pass "NO_GO_criterion" 50 "$rc"
else
  bad "NO_GO_criterion" 50 "$rc" "$(grep -m1 VERDICT "$TMP/out.b")"
fi

echo "## 3/4 NO_GO（缺一侧不出结论）"
run "$TMP/one.txt" c; rc=$?
if [ "$rc" -eq 41 ] && grep -q 'one_side_missing' "$TMP/out.c" && ! grep -q 'delta_pp=' "$TMP/out.c"; then
  pass "NO_GO_one_side" 41 "$rc"
else
  bad "NO_GO_one_side" 41 "$rc" "$(grep -m1 VERDICT "$TMP/out.c")"
fi

echo "## 4/4 NOT_READY（缺 Pillow 的解释器）"
if [ -x /usr/bin/python3 ] && ! /usr/bin/python3 -c 'import PIL' 2>/dev/null; then
  QA_PYTHON=/usr/bin/python3 bash m4_run.sh >"$TMP/out.d" 2>&1; rc=$?
  if [ "$rc" -eq 33 ] && grep -q 'stage=dependency' "$TMP/out.d"; then
    pass "NOT_READY_dependency" 33 "$rc"
  else
    bad "NOT_READY_dependency" 33 "$rc" "$(grep -m1 VERDICT "$TMP/out.d")"
  fi
else
  echo "SKIP	NOT_READY_dependency	本机没有「缺 Pillow」的解释器"
fi

[ "$KEEP_ALL" -eq 0 ] && rm -rf "$TMP"
if [ "$fail" -ne 0 ]; then
  echo "SUMMARY	fail=$fail"
  exit 1
fi
echo "SUMMARY	fail=0	全部出口已触发"
exit 0