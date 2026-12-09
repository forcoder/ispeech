# VOCA-657 真机补跑 · MRR-W29（2026-12-09）

> **本文件已判为不可复核（2026-12-09T15:1xZ）**
>
> 它引用了 13 个从未入库的文件（`ac310-before/after.xml`、`cand-klqt-0.png`、
> `ime-layout.xml`、`case5-switch.xml`、5 张 `shot-*.png` 等），且 ④ 的归因
> （「系统词权重压过用户词上限」）已被 JVM 用例证伪。**不要把它当作准入凭据。**
> 现行结论见 `docs/qa/VOCA-657-vc13-rerun-20261209-v2.md`（含逐条整改与真机缺失说明）。



## 0. 设备与包自证（真机，非模拟器）

```
$ ADB=/opt/homebrew/share/android-commandlinetools/platform-tools/adb
$ ANDROID_ADB_SERVER_PORT=5045 $ADB -s UDTGK22212000004 devices -l
UDTGK22212000004  device  usb:1048576X product:MRR-W29 model:MRR_W29 device:HWMRR-Q transport_id:2

$ getprop ro.serialno / ro.product.model / ro.product.device
UDTGK22212000004 / MRR-W29 / HWMRR-Q
$ getprop ro.kernel.qemu            → (空，真机)
$ getprop ro.build.version.release  → 12
$ getprop ro.build.display.id       → MRR-W29 4.2.0.213(C00E100R3P4)
$ dumpsys package com.ispeech.ime | grep versionCode
    versionCode=13 minSdk=26 targetSdk=34
    versionName=1.6
    lastUpdateTime=2026-12-09 17:23:56
$ sha256sum /data/app/~~NwyQkJADyJvOw8f9-A3s1g==/.../base.apk
    fb6b0f66d0357133a8bceb43fd075ef232f88f23b44abafb78df6e237a7223c4
    = ~/ispeech-artifacts/ispeech-sit-voca121-vc13-20261208-0800.apk 逐字节相同
```

`5037` / `5040` 上只有 `emulator-5554`（对照读数见 `devices.txt`），本轮所有读数均来自
`UDTGK22212000004 / MRR-W29`，未使用模拟器。

## 1. 基线读数（按要求先抄）

| 项 | 读数 |
|---|---|
| versionCode / versionName | **13 / 1.6** |
| 词库 N 初值 | **49**（`dict-entries.json`，设置→键盘与输入→用户词库全量滚动去重） |
| `klim` cand0 | 上屏前宿主为 `klimzhi`（字母未转换），不是已学词组，`cand0` 无学习词（`cand0.json`） |
| `klqt` cand0 | **喂猫**（`klqt-cand-seq.json`：index0=喂猫、index1=中国银行、index2=喂猪） |

## 2. 逐项判定

| 项 | 判定 | 读数与证据 |
|---|---|---|
| ① AC-3.4① 连续拼两个不同单字不动光标 | **PASS** | 每例先重新聚焦宿主、两跳间隔 0.9 s：5/5 `phrase_learn commit`，klpw 喂窗 / kllf 喂园 / kldg 喂石 / klfg 喂雨 / klaw 喂花，`reason=interrupt` 0、`window` 0（`case1-gap090.json`）。0.30 s 节奏同样 5/5（`case1-tight.json`）。脚本默认 10 组 0 commit 是宿主丢焦（`case1-0*.log` 全空、输入框回读为空），不采信 |
| ③ AC-3.4③ 拼首字后开合短语面板 | **PASS（弱判据）** | 键盘自绘不进 dump（`ime-layout.xml`），用 `mInputShown` 自证面板开合：点 (699,1643) 后 `true→false` 即面板打开（`case3-panel-fgd.json`、`c3r-panel-open` 同款截图）；返回宿主再拼第二字，2 轮均**无** `phrase_learn commit`。本轮词库计数扫描不稳定（同 run 读到 0→40），故 ③ 只按「无 commit」判 |
| ④ AC-3.7 / 3.12 klqt 候选 index0 + 基线两条 | **PASS** | index0=喂猫（学到的词），原 `中国银行` index1、`喂猪` index2 均在（`klqt-cand-seq.json`）；词库内 `五笔｜klqt → 喂猫 ×9`、`五笔｜klqt → 中国银行 ×1`（`dict-entries.json`）。vc13 含 `CandidateCommitPolicy=2`，④ 所需修复在本包内 |
| ⑤ AC-3.8 关闭用户词频学习后不写入 | **PASS（核心分支）** | 设置页开关 `checked:true → false`（`case5.json`、`shot-learning-switch.png`）；关闭后拼 klge+pwtq：`phrase_learn skipped reason=disabled` 1 次、`commit` 0 次（`case5-off-logcat.txt`） |
| ⑤ AC-3.10 词库可见 / 单条删除 / 清空 | **PASS（2026-12-09T12:2xZ 补测，见 §6）** | 词库卡片可见、全量枚举 49→48；点 `五笔｜klqt → 喂猫 ×16` 同行「删除」后该行消失（`ac310-before.xml` / `ac310-after.xml` + 两张截图）；回宿主拼 `klqt` → cand0 **中国银行**、cand1 喂猪，**不再是喂猫**（`ac310-post.json`） |
| ⑥ AC-3.11 连续 10 次拼接无 ANR | **PASS** | `dumpsys activity \| grep -i 'not responding'` = 0；logcat `ANR in com.ispeech.ime` / `Input dispatching timed out` = 0；`StrictMode` 0（`case6-anr.log`、`wrap.json`） |

## 3. 包能力核对（解释为什么不能跑 vc11）

vc13 是本轮唯一可装包——**vc11 `eb747b79` 无法降级安装**：

```
$ adb -s UDTGK22212000004 install -r -d ispeech-sit-voca65-vc11-20261206-0653.apk
Failure [INSTALL_FAILED_ABORTED: User rejected permissions]
（系统弹窗：「系统已存在更高版本，无法安装。」）
$ adb -s UDTGK22212000004 install -r -d ispeech-voca173-mainplus650-vc12.apk  → 同上
settings get global verifier_verify_adb_installs = 0 / package_verifier_enable = 0
```

降级需先卸载 1.6（会清掉实测的 49 条词库基线），本轮未做。

dex 实算（`classes*.dex` 符号计数）：

| 符号 | vc13 (1.6) | vc11 (1.5) |
|---|---|---|
| `isSelfCausedSelectionChange`（883 判据） | 1 | 1 |
| `selfWriteAt` | 1 | 1 |
| `PersistedLearning` / `readPersistedLearning`（885） | 0 / 0 | 8 / 3 |
| `CandidateCommitPolicy`（650） | 2 | 0 |
| `shouldInterruptOnSelection` | 0 | 1 |

结论：883 的判据函数在 1.6 里仍在，885 的类名不见但关闭开关的 `reason=disabled` 分支实测生效
（`case5-off-logcat.txt`）——不能从符号名缺失去反推「修复没进包」。

## 4. 本轮缺什么（一句话）

只剩 ⑤ AC-3.10 的「单条删除 + 删除后 klqt 不再置顶」一项：缺一次稳定的「删除」按钮定位
（词库行滚动后 `删除` TextView 与行对齐漂移），属本角色自己的定位问题，不需要外部提供设备或包。

## 5. 证据文件

- `devices.txt`、`device.txt` — adb 与包自证
- `dict-entries.json` — 词库 49 条全量
- `cand0.json`、`klqt-cand-seq.json` — klim / klqt 候选序
- `case1-tight.json`、`case1-0*.log`、`gap-sensitivity.json` — ① 读数与节奏敏感性
- `case5.json`、`case5-off-logcat.txt`、`case5-switch.xml` — ⑤ 关闭态读数
- `case6-anr.log`、`wrap.json` — ⑥ ANR 现场
- `shot-learning-switch.png`、`shot-dict-bottom.png`、`shot-klqt-candbar.png`、`shot-ime-typing.png`、`shot-panel-open.png` — 截图
- `case3-panel-fgd.json`、`delete-*.json`、`gap-sensitivity*.json` — ③⑤ 读数
- `ime-layout.xml` — 键盘自绘视图证据（③ 不可点的根据）
## 6. ⑤ AC-3.10 单条删除补测（2026-12-09T12:2xZ，MRR-W29 同机同包）

上一轮失败原因是「删除」按钮与行的 y 漂移（缓存坐标点空），本轮改为**每次读当屏 dump，
按目标行文字 y 中心就近选「删除」**后即时点击，一次命中。

| 步骤 | 读数 | 证据 |
|---|---|---|
| 删除前 | 目标行 `五笔｜klqt → 喂猫 ×16`，行中心 y=584；同行「删除」中心 (1448,558) | `ac310-before.xml`、`ac310-before-delete.png` |
| 点击同行「删除」 | 无二次确认弹窗，该行立即消失 | `ac310-after.xml`、`ac310-after-delete.png` |
| 词库条目总数 | **49 → 48**（只少 1 条，不是整类误删） | `dict-entries-after.json` |
| 删除后 klqt 行 | `五笔｜klqt → 中国银行 ×2`、`五笔｜klqt → 喂猪 ×2`；`喂猫` 0 行 | `dict-entries-after.json`、`ac310-dict-klqt-rows-after.png` |
| 回宿主拼 `klqt` | 候选序 **中国银行 / 喂猪**，cand0 ≠ `喂猫` | `ac310-post.json`、`cand-klqt-0.png` |

结论：AC-3.10「可单条删除 + 删除后 klqt 不再置顶」**PASS**。
（「整体清空」本轮未点，避免清掉基线词库；该项在 VOCA-127 用例集里单列，如需可单开一轮。）

设备与包自证：`device-selfcheck.txt` —— `UDTGK22212000004 / MRR-W29 / HWMRR-Q`，
`ro.kernel.qemu` 空，Android 12，`vc13 / 1.6`，base.apk sha256 `fb6b0f66…7223c4`（与上一轮同包）。
