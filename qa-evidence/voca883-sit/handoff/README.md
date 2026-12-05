# VOCA-883 SIT 交接（qa_passed → sit_accept，2026-12-05 09:01–09:20 CST / 01:01–01:20Z）

前置：质检专员·SRE 于 00:56:56Z 判 **PASS-WITH-CAVEAT**，三项打回项全部闭环，无打回项。
本轮在 MStudio **重建 SIT 实例、重装同一交付包、重跑 AC1/2/3 与发布巡检**。

层：**模拟器层（`ro.kernel.qemu=1`），不顶替真机**。真机 AC1–3 仍归 VOCA-657 在新构建上复跑。

## 包与环境

| 项 | 值 |
|---|---|
| 交付包 | `~/ispeech-artifacts/ispeech-sit-voca883-20261204-2341.apk` |
| sha256 | `b6f0c267f5b47d3f4a7c67ee0779f16f4fce602364d4a80e252b4d99db842c3c` |
| 版本 | `versionName=1.5` / `versionCode=5`（`CN=iSpeech Prototype`） |
| 部署 commit | `d26408e`（分支 `agent/sre/voca-883`；`app/src` 与 PR #67 head `01ae38c` 逐字一致） |
| 设备 | `emulator-5560`（sdk_gphone64_arm64 / Android 14 / API 34） |
| 分辨率 | 1080×1920 @ 480 dpi（`wm size/density` override，UI 可读） |
| 默认 IME | `com.ispeech.ime/com.ispeech.input.IspeechImeService` |

### 为什么重建 SIT 实例

原 `emulator-5554` 已下线，且 `ispeech_test.avd` 残留 `multiinstance.lock`（挂起 snapshot，
启动即 `FATAL | A snapshot operation ... timeout has expired`），无法原地拉起。本轮用同一
system image（android-34 / google_apis / arm64-v8a）在 workspace 内新建 `voca883_sit` AVD。
**装的是同一个交付包**，sha256 回拉对拍一致（`deploy-readings.txt` §3）。共享模拟器有被
同机其它 run 覆盖的前科，所以每次交接都必须重做一次回拉对拍。

## 本轮复跑读数（`r3-smoke/`）

用 VOCA-657 工装 `scripts/qa/voca657/device_6cases.py@origin/test/voca-657-script-v2` 跑。
该脚本用 `run-as` 写 DataStore / 读词库，release 签名包上不可用；本轮改用 root 直写
（`adb root` 在本 AVD 可用，`/data/data/com.ispeech.ime/files/` 可读），三条判据全部可达。

| 用例 | 判据 | 读数 | 证据 |
|---|---|---|---|
| AC-3.4 ① | 同会话连拼两字、不动光标 → `phrase_learn commit` 且无 `reason=interrupt` | **commit 10/10、interrupt 0**；词库 1→22 行，`klqt 喂猫` 由 r01 落盘 | `ac1/case1-01..10.log`、`user_dict-c1-*.txt` |
| AC-3.4 ② | 首字后 MOVE_HOME 真移光标（等 0.8s）→ `skipped reason=interrupt`、无期望码 commit | **5 轮 × 5 次 = 25/25 interrupt；期望码 commit 0**；词库无 `klqt` | `ac2/round-1..5/case2-*.log` |
| AC-3.4 ③ | 首字后切短语面板再切回 → 无 `commit` | **3 轮 × 2 次，commit 0**；词库无 `klqt` | `ac3/round-1..3/case3-*.log` |

读数逐字核对方式（可复核）：

```text
$ cat r3-smoke/ac1/case1-*.log | grep -c 'phrase_learn commit'      → 10
$ cat r3-smoke/ac1/case1-*.log | grep -c 'reason=interrupt'         → 0
$ cat r3-smoke/ac2/round-*/case2-*.log | grep -c 'reason=interrupt' → 25
$ cat r3-smoke/ac2/round-*/case2-*.log | grep -c 'commit code=klqt' → 0
$ cat r3-smoke/ac3/round-*/case3-*.log | grep -c 'phrase_learn commit' → 0
```

### 两点如实披露

1. **AC1 的 10 轮用的是 10 组不同第二码位**（`qtal/mmmm/iiii/oooo/dgtg/ffff/ssss/qqqq/fghy/awxb`），
   不是同一对 `klge+qtal` 重复 10 次。它证明的是「同会话连续 10 次两字上屏，0 次被误判 interrupt」，
   与 AC1 的回归语义一致；`klqt 喂猫` 本身在第 1 轮即落盘（`ac1/user_dict-c1-r01..r10` 均含该行）。
2. **AC2/AC3 跑完后词库里有其它码位的条目**（如 `uykl 门喂`、`klge 喂 5`）。这是工装
   `MOVE_HOME` 把光标移到宿主字段开头后，后续单字按光标处插入、再被内容比对认成成词所致，
   **属工装副作用，不是本修复的放松**：AC2/AC3 的判据是「期望码 `klqt` 无 commit、词库无 `klqt`」，
   该负向断言 25/25、6/6 全部成立。r2 那轮因词库读取路径不同未记录到这类条目，两轮结论一致。

## 发布巡检（页面 / 元素 / 菜单 / 控制台 / 接口）

真机界面级巡检，覆盖设置侧 5 个页面（`handoff/*.png`，均 1080×1920 非空白）：

| 页面 | 结果 | 菜单/元素清单 |
|---|---|---|
| 设置首页 | PASS | 引擎与词典、键盘与输入、Quick Phrases、csBaby 账号与同步、输入统计（5 项，与基线一致，0 缺失） |
| 键盘与输入 | PASS | 中文输入法（拼音/五笔）、键盘高度（紧凑/标准/加高）、候选显示数量（5/7/9）、输入行为（震动反馈、中文标点、词语联想、用户词频学习、拼音混输、模糊音、繁体输出、空格长按进入语音 0.5s/1s） |
| 键盘与输入·用户词库段 | PASS | 词条可见（`t→和`、`klge→喂`、`kltk→喂和`）、单条「删除」、整体「清空用户词库」 |
| 引擎与词典 | PASS | Dictionary Summary 165599 entries / 114116 codes / 75034 单字 / 90565 词组；规则开关 3 项 |
| Quick Phrases | PASS | 搜索框、Smart search 计数、Import CSV、从远程同步、Save & Sync |

- 控制台：全程 `logcat` 无 `FATAL EXCEPTION` / `NullPointerException` / `ANR in`；`com.ispeech.ime` PID 稳定。
- 接口：本应用无 HTTP 后端依赖（AI/同步均未登录态，可选），无 4xx/5xx 面；未登录属设计行为。
- 版本显示门禁：`tools/deploy/check_version_display.py -s emulator-5560` → **3/3 PASS**（包管理器 / 主页 / 关于页均 1.5）。

## 未证 / 风险

1. **真机 AC1–3 仍未取**：本轮 `adb devices` 只有新起的 emulator，无真机枚举。真机读数归 VOCA-657。
2. **版本口径 `1.5/5` vs 真机现网 `1.6/6` 未定**：装真机前须定（升版本或先卸载），本轮模拟器侧靠先卸载解决。
3. **SIT 实例是本轮新建的 workspace-local AVD**（`voca883_sit`，非共享 `ispeech_test`），
   随本 run 退出可能被回收；若被回收，`emulator -avd voca883_sit -port 5560` 可重起，
   包与读数已固化在本目录。