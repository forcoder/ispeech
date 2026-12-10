#!/usr/bin/env bash
# VOCA-37 · 重新生成 M4 就绪门证据（A/B/C/C2/D/E/F 各段），供质检独立复跑。
#
# 为什么要有它：12-10 的 FAIL 里「证据头 commit=d2892af 不含本工具」这一条，
# 根子是没有一条可复跑的路——证据只能手工拼，拼的时候自然会把过期提交号写进去。
# 这里把每一段都写成「命令 + 原样输出 + rc」，任何人重跑都应得到同形的结果。
#
# 用法：bash tools/qa/voca-37/regen_evidence.sh > /tmp/ev.txt   （从仓库根跑）
#      QA_ADB=/path/to/adb bash tools/qa/voca-37/regen_evidence.sh
set -u
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$ROOT"
T=tools/qa/voca-37
ADB=${QA_ADB:-/opt/homebrew/share/android-commandlinetools/platform-tools/adb}
TOOL_COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)

echo "# VOCA-37 / M4 就绪门 + 反漂移自证 · host=$(hostname) · $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "# 生成: bash tools/qa/voca-37/regen_evidence.sh（每段=命令+原样输出+rc，可独立复跑）"
echo "# tool_commit=$TOOL_COMMIT  branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)"
echo "# 采信口径：单次 adb devices 采样不足为凭（11-24 已误判 2 次），故三连采样"
echo "# 提交号按 commit 取，不手抄：12-10 打回项 3 就是手抄了一个不含本工具的基线提交"

echo
echo "## A. 真机就绪门（三连采样）"
for i in 1 2 3; do
  echo "PROBE	idx=$i	ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)	adb_list=[$("$ADB" devices -l 2>/dev/null | tail -n +2 | awk 'NF{printf "%s:%s%s", $1, $2, (NR?" ":"")}')]"
  [ "$i" -lt 3 ] && sleep 3
done
echo "USB_ANDROID_ENUM	count=$(ioreg -p IOUSB -l -w 0 2>/dev/null | grep -ciE 'HUAWEI|ALN-AL00|MRR-W29|FMR0224913042917')"

echo
echo "## B. 就绪门（无 --allow-emulator：M4 不接受模拟器读数）"
python3 "$T/ppcompare.py" --check
echo "check_rc=$?"

echo
echo "## C. 就绪门（--allow-emulator：仅自检，列缺口）"
python3 "$T/ppcompare.py" --check --allow-emulator
echo "allow_emulator_rc=$?"

echo
echo "## C2. 被测包在手（rc=16 先于设备闸门判：无真机也拿得到 16）"
python3 "$T/ppcompare.py" --check --apk /nonexistent/app-debug.apk
echo "apk_missing_rc=$?"

echo
echo "## D. 测量链路活性自证（单侧取帧 + 状态复原）"
python3 "$T/ppcompare.py" --selftest
echo "selftest_rc=$?"

echo
echo "## E. 反漂移：对 PR#25 已入库证据离线复算（ppsum.py 既出：+0.92 / +7.09,+0.43,+0.43）"
echo "# rc=30 是「有读数但不达标」，不是失败；rc=40/41 才是拒绝出数"
for f in ev_r7_pp_target_geom.txt ev_r8_pp_window.txt; do
  echo "## $T/evidence/$f"
  out=$(python3 "$T/ppcompare.py" --replay "$T/evidence/$f"); rc=$?
  # rc 必须取 ppcompare 的退出码，不能取管道末端 grep 的
  echo "$out" | grep -E 'delta_pp|delta_px|available_h=|verdict|tier='
  echo "replay_rc=$rc"
done

echo
echo "## F. 离线单测"
python3 "$T/test_ppcompare.py" 2>&1 | tail -4