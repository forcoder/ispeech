#!/usr/bin/env bash
# m4_run.sh —— M4「真机 pp 定稿」的一条命令：门禁 → 同窗两侧测量 → 离线判据 → 结论。
#
# 以前这一步是散在评论里的 6 条手敲命令（ppwin sogou 段 / ppwin ispeech 段 / ppsum / 手抄
# Δpp / 人肉判断 / 贴图），漏一步就出一份不可采信的证据。这里把 4 步钉成一条：
#
#   1. m4_gate.py            设备/两侧输入法/几何 前置门，NOT_READY 直接停（不出半份证据）
#   2. ppwin --ime sogou     同一窗口内量搜狗各档
#   3. ppwin --ime ispeech   紧接同一窗口量 iSpeech（IDENT 行逐条目比包）
#   4. ppsum                 用设备读数现算 Δpp，判据只有一份（规格 ≤ 对照 +1.0pp）
#
# 用法：
#   QA_APK=/path/app-debug.apk bash tools/qa/voca-37/m4_run.sh
#   QA_APK=... QA_SERIAL=UDTGK22212000004 bash tools/qa/voca-37/m4_run.sh
#   工装自检（产物不可定稿）：QA_ALLOW_EMULATOR=1 QA_APK=... bash tools/qa/voca-37/m4_run.sh
#
# 第 4 步「结论」可脱离设备自检（门禁那三段不许在没有设备时假跑）：
#   QA_REPLAY=<已有 ppwin 证据> bash tools/qa/voca-37/m4_run.sh
#   → 跳过 1~3 步，只拿那份证据重算 Δpp 并走结论分支。用途：证明 GO/NO_GO 两条分支真的能触发，
#     以及任何历史证据都能被第三人重算（这正是「判据只有一份」的可验证形态）。
#
# 产物：tools/qa/voca-37/evidence/ev_m4_<ts>.txt（一份完整可 grep 的证据）
# 退出码：0 判据达标 / 31 前置门未过 / 32 只有模拟器 / 33 缺 Pillow / 41 ppsum 缺一侧 / 50 判据不达标
set -o pipefail

Q="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$Q"

ADB="${QA_ADB:-/opt/homebrew/share/android-commandlinetools/platform-tools/adb}"
SERIAL="${QA_SERIAL:-}"
APK="${QA_APK:-}"
GEOM="${QA_GEOM:-1260x2720@520}"
TIERS="${QA_TIERS:-520:1.0,520:1.15}"
PANEL="${GEOM%@*}"
ROUND="${QA_ROUND:-m4}"
PY="${QA_PYTHON:-python3}"

ts() { date +%Y-%m-%dT%H:%M:%S%z; }
STAMP="$(date +%Y%m%d-%H%M%S)"
# 证据目录可覆盖：回归脚本（test_m4_run.sh）要往临时目录写，
# 否则每跑一次测试就朝 evidence/ 里丢一份假证据。
EVID="${QA_EVIDENCE_DIR:-evidence}"
OUT="$EVID/ev_m4_${STAMP}.txt"
mkdir -p "$EVID" shots
: > "$OUT"

# 每一步都先落盘再进下一步 —— ppsum 读的就是已经完整的那份文件，不读正在 tee 的流
step() {
  printf '\n## %s\n' "$1" >> "$OUT"
  echo "## $1"
  shift
  "$@" 2>&1 | tee -a "$OUT"
  return "${PIPESTATUS[0]}"
}

say() { printf '%s\n' "$*" | tee -a "$OUT"; }

say "# ev_m4_${STAMP}.txt · M4 真机 pp 定稿（一条命令出的完整证据）"
say "# cmd: QA_APK=$APK QA_SERIAL=${SERIAL:-<auto>} bash tools/qa/voca-37/m4_run.sh"
say "# ts=$(ts)"
say "# 口径：判据=规格 §6.5「相对搜狗 ≤ 1.0pp」；分母=ime inset 帧底；档界=band.TIER_SPLIT_DP"

# 依赖前置：band/ppwin 在 import 期就要 Pillow。缺了会在第 2 步抛 traceback，而那份 traceback
# 一旦进证据文件就会被读成「跑了但崩了」。所以先单独判一次，用独立 rc=33 与「设备问题」分开。
if ! $PY -c "import PIL" >/dev/null 2>&1; then
  say "# dep_rc=33 pypath=$($PY -c 'import sys;print(sys.executable)')"
  say "VERDICT	verdict=NOT_READY	stage=dependency	rc=33	detail=$PY 缺 Pillow（band.py/ppwin.py 依赖）；用 QA_PYTHON=<带 Pillow 的解释器> 或 pip install pillow"
  exit 33
fi
say "# dep_ok	$($PY -c 'import sys,PIL;print(sys.executable, "PIL="+PIL.__version__)')"

GATE_ARGS=(--geom "$GEOM")
[ -n "$SERIAL" ] && GATE_ARGS+=(--serial "$SERIAL")
[ -n "$APK" ] && GATE_ARGS+=(--apk "$APK")
[ -n "$QA_ALLOW_EMULATOR" ] && GATE_ARGS+=(--allow-emulator)

REPLAY="${QA_REPLAY:-}"
if [ -n "$REPLAY" ]; then
  # 结论段自检：只重算，不碰设备。这样 GO / NO_GO 两条分支都能在没有真机时被证明真的会触发。
  say "## 1-3/4 跳过（QA_REPLAY=$REPLAY）"
  say "# replay_src=$REPLAY"
  [ -f "$REPLAY" ] || { say "VERDICT	verdict=NO_GO	stage=replay	rc=41	detail=QA_REPLAY 文件不存在"; exit 41; }
  cat "$REPLAY" >> "$OUT"
else
  step "1/4 前置门" $PY m4_gate.py "${GATE_ARGS[@]}"
  GATE_RC=$?
  say "# gate_rc=$GATE_RC"
  if [ "$GATE_RC" -ne 0 ]; then
    say "VERDICT	verdict=NOT_READY	stage=gate	rc=$GATE_RC	detail=M4 不开跑，缺项见上一段 CHECK 行"
    exit "$GATE_RC"
  fi

  # 门禁过了才让 ppwin 有确定的目标：ppwin 从 QA_SERIAL 取串号，不是自己扫。
  if [ -z "$SERIAL" ]; then
    SERIAL="$($ADB devices -l | awk '/ device /{print $1; exit}')"
    say "# serial_from_gate=$SERIAL"
    export QA_SERIAL="$SERIAL"
  fi

  step "2/4 搜狗侧（同窗对照的左半）" $PY ppwin.py --ime sogou --panel "$PANEL" --tiers "$TIERS" --round "$ROUND"
  say "# sogou_rc=$?"

  step "3/4 iSpeech 侧（IDENT 行逐条目比包）" $PY ppwin.py --ime ispeech --apk "$APK" --panel "$PANEL" --tiers "$TIERS" --round "$ROUND"
  say "# ispeech_rc=$?"
fi

say "## 4/4 Δpp 现算（psum，判据只有一份）"
$PY ppsum.py "$OUT" 2>&1 | tee -a "$OUT"
PPSUM_RC=${PIPESTATUS[0]}
say "# ppsum_rc=$PPSUM_RC"

echo
echo "## 结论"
if [ "$PPSUM_RC" -ne 0 ]; then
  say "VERDICT	verdict=NO_GO	stage=ppsum	rc=$PPSUM_RC	detail=读数缺一侧或 FRAME 读不出，不出结论"
  exit 41
fi
if grep -q 'verdict=不达标' "$OUT"; then
  say "VERDICT	verdict=NO_GO	stage=criterion	rc=50	detail=至少一档 Δpp > +1.0pp"
  exit 50
fi
say "VERDICT	verdict=GO	stage=criterion	rc=0	detail=各档 Δpp ≤ +1.0pp；证据=$OUT"
exit 0