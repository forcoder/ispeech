# VOCA-883 SIT 部署巡检证据（2026-12-05 07:39–07:53 CST / 23:39–23:53Z）

层：模拟器层（`ro.kernel.qemu=1`），**不顶替真机**。真机 AC 仍归 VOCA-657 复跑。
包：`ispeech-sit-voca883-20261204-2341.apk`，sha256 `b6f0c267f5b47d3f4a7c67ee0779f16f4fce602364d4a80e252b4d99db842c3c`，1.5/5，CN=iSpeech Prototype
设备：`emulator-5554`（sdk_gphone64_arm64 / Android 14 / API 34）

| 文件 | 内容 |
|---|---|
| `ac1-10x.log` | AC-1：同一输入框、五笔态、连续 10 次「klge 喂 + qtal 猫」，`commit code=klqt` 10/10，`reason=interrupt` 0 |
| `ac1-field.png` | AC-1 结束时输入框实为 10×「喂猫」 |
| `ac2-cursor-move.log` | AC-2：首字后 MOVE_HOME 真移光标再拼第二字，5 轮共 10 条 `reason=interrupt`（pos/prev 可见），`commit code=klqt` 0 |
| `ac3-panel-open.png` | AC-3：首字后点「短语」键，IME 面板 top 从 1429 抬到 585（面板自证真的打开） |
| `ac3-panel-switch.log` | AC-3：返回键关面板再拼第二字，**空**（无 commit、无 skipped） |
| `ac3-final-field.png` | AC-3 结束输入框仍只有首字，未成词 |

> **本目录为已被质检 FAIL 的首轮证据，保留仅作追溯，读数不可作为验收依据。**
> 有效证据见 `qa-evidence/voca883-sit-r2/`。此处曾引用 `case3-0*`，该文件从未入库（`git ls-files` 0 命中），
> 已删除该引用；AC-3 的实文件证据见 `voca883-sit-r2/ac3/`。

## 词库侧证据（设置 → 键盘与输入 → 用户词库）
AC-1 后 `喂猫` 计数 ×13（AC-1 前 ×9）；AC-3 前后均 ×13，**无新增**。
条目形态：`喂猫 / 五笔｜klqt → 喂猫 ×13 / 删除`。
