# VOCA-883 SIT 复部署 + 巡检证据（r2，2026-12-05 08:16–08:28 CST / 00:16–00:28Z）

替代 `qa-evidence/voca883-sit/`（首轮证据的读数与 SIT 实机不符，已被质检 FAIL 打回）。

层：模拟器层（`ro.kernel.qemu=1`），**不顶替真机**。真机 AC1–3 仍归 VOCA-657 在新构建上复跑。
包：`ispeech-sit-voca883-20261204-2341.apk`
sha256 `b6f0c267f5b47d3f4a7c67ee0779f16f4fce602364d4a80e252b4d99db842c3c`，`1.5/5`，`CN=iSpeech Prototype`
设备：`emulator-5554`（sdk_gphone64_arm64 / Android 14 / API 34）

## 打回项 ①：包是否真的在 SIT 上

首轮的包在 07:57–07:58 被同机其它 run 覆盖成了 1.6（`CN=Android Debug`，`shouldInterruptOnSelection` 0 命中）。
本轮先 `adb uninstall`（签名不同，`-r` 装不上）再全新 `install`，随后从设备**回拉 base.apk 自证**：

见 `deploy-readings.txt`：

| 读数 | 值 |
|---|---|
| `dumpsys package` versionName / versionCode | `1.5` / `5` |
| `lastUpdateTime` | `2026-12-05 08:16:40` |
| 设备 base.apk sha256 | `b6f0c267…db842c3c`（= 交付包） |
| `classes3.dex` 中 `shouldInterruptOnSelection` | **1**（首轮为 0） |
| `default_input_method` | `com.ispeech.ime/com.ispeech.input.IspeechImeService` |

## 打回项 ②：AC-1 词库读数补齐

直读 `/data/data/com.ispeech.ime/files/user_dict.txt`（root 读，不走 `run-as`），
同一轮 run 的**起点**与**终点**各落一次快照（`ac1/ac1-dict-before.txt` / `ac1-dict-after.txt`）：

| 读数 | 值 |
|---|---|
| `phrase_learn commit code=klqt` | **10 / 10**（`ac1/ac1-01..10.log`，每轮恰 1 条，无重复 commit） |
| `reason=interrupt` | **0** |
| 词库 `klqt→喂猫` 计数 | **0 → 10**（起点无该条目，终点 `klqt 喂猫 10 wb`） |
| 输入框终态 | 10×「喂猫」（`ac1/ac1-field.png`） |

首轮 `×9 → ×13`（+4）与 10 条 commit 差 6：那两次读数取自设置页 UI，不是同一次 run 的落盘前后快照，无法逐条对齐，也不再作为 AC-1 词库判据。本次改为同一次 run 的文件前后快照，10 条 commit 对 10 次落盘。

## 打回项 ③：首轮 README 的悬空文件引用

首轮 README 引用了一个从未入库的旧取证文件（`git ls-files` / `git rev-list --all --objects` 均 0 命中）。
该行已从 `qa-evidence/voca883-sit/README.md` 删除，本轮 AC-3 证据改为随本次评论入库的实文件（见 `ac3/`）。

## AC-2 / AC-3（首轮跨轮串味，本轮逐轮 `pm clear` 干净态）

首版 AC2/AC3 在同一进程里连跑多轮，上一轮的 `pendingText` 会串到下一轮（曾串出 `qtkl 猫喂`）。
本轮每轮 `pm clear` + 重写 prefs（五笔 / 学习开）+ 重新起宿主输入框，判据不变：

| 用例 | 判据 | 读数 |
|---|---|---|
| AC-2 首字上屏 → 等 0.8s → MOVE_HOME 真移光标 → 拼第二字 | 每轮 `reason=interrupt`、无任何 commit、词库零新增 | **3/3 轮 interrupt，commit 0，词库 +0**（`ac2/`） |
| AC-3 首字上屏 → 点「短语」并自证面板打开（IME 高度变大）→ BACK 关面板 → 拼第二字 | 面板自证打开、无任何 commit、词库零新增 | **2/2 自证打开（1020→1917），commit 0，词库 +0**（`ac3/`） |

AC-3 的 `ac3/ac3-0N.log` 为空文件 = 该轮既无 `commit` 也无 `skipped`，与判据一致；面板是否真开由
`ac3/ac3-0N-panel-open.png` + IME 高度读数双重自证。

## 未证 / 风险

1. **真机 AC1–3 仍未取**：00:16–00:28Z 本轮 `adb devices` 只有 emulator、USB 无手机；交付时（00:5x）复核 `adb devices -l` 已空表、真机与模拟器均不在线。读数按约定归 VOCA-657 新构建复跑。
2. 模拟器在本轮中途掉过一次线（`emulator-5554` 消失，系统另起 `emulator-5558`）。受影响的那次 AC-1 跑到一半即中止，**其产物未入库、不计入任何结论**；上表 AC-1 读数来自掉线前完整跑完的那轮（`ac1/ac1-01..10.log` 同一 pid `10497`，10 条 commit 落在 08:21:21–08:22:02 同一连续窗口，可自证未被中断）。
3. 交付包 `1.5/5`，与真机现网 `1.6/6` 基线不同：装真机前需先定版本口径（本轮模拟器侧靠先卸载解决）。