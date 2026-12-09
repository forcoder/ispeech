# VOCA-657 真机补跑 · MRR-W29（2026-12-09）

> **本文件不是准入凭据（2026-12-09 质检第 3 轮后重写）**
>
> 原版引用了 13 个从未入库的取证文件，已被质检判为不可复核。本次重写**删除了全部
> 指向不存在文件的引用**（缺失清单见 `docs/qa/VOCA-657-vc13-rerun-20261209-v2.md` §6），
> 并把 ⑥ 从 PASS 降为**未验**（原判据是自制 JSON，无 raw `dumpsys`，release 包下
> `StrictMode` 也不成立）。现行结论见同一份 v2 文件的 §7。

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

## 2. 逐项判定（本表已按 2026-12-09 质检第 3 轮整改）

| 项 | 判定 | 读数与证据 |
|---|---|---|
| ① AC-3.4① 连续拼两个不同单字不动光标 | **PASS** | 主凭据 `qa-evidence/voca657-vc13-final/case1.logcat.txt`：**10 行 `phrase_learn commit`、全部同一 pid `( 6659)`**，21:26:36.476→21:28:37.229（喂窗/喂园/喂石/喂雨/喂花/喂掊/喂上/喂的/喂年/喂您），`reason=interrupt` 0。辅助 `case1-gap090.json`（0.9 s 节奏 5/5，pid 2875）。**已按质检第 5 轮订正**：原引用的 `case1-0*.log` 是 10 个 1 字节空文件，不能作凭据；`case1-tight.json`（pid 8698）首行实产 `跑跑卡丁车`/`igpw text=清窗`，属并发污染行，仅作参考不作单证 |
| ③ AC-3.4③ 拼首字后开合短语面板 | **PASS（弱判据）** | 用 `mInputShown` 自证面板开合：点 (699,1643) 后 `true→false` 即面板打开（`case3-panel-fgd.json`、`case3-panel-geom.json`）；返回宿主再拼第二字，2 轮均**无** `phrase_learn commit`。本轮词库计数扫描不稳定（同 run 读到 0→40），故 ③ 只按「无 commit」判 |
| ④ AC-3.7 / 3.12 klqt 候选 index0 + 基线两条 | **原判 PASS 已撤回，见 `docs/qa/VOCA-657-vc13-rerun-20261209-v2.md` §1** | `klqt-cand-seq.json` 的读数 `[喂猫, 中国银行, 喂猪]` 是测试多轮点选枚举把两条系统词写进用户词库后的残留态；引擎侧结论改由 JVM 用例 `Voca657Ac37AttributionTest` 判定（6/6 PASS），真机「干净态 index0」本轮**未验** |
| ⑤ AC-3.8 关闭用户词频学习后不写入 | **PASS（核心分支）** | 设置页开关 `checked:true → false`（`case5.json`）；关闭后拼 klge+pwtq：`phrase_learn skipped reason=disabled` 1 次、`commit` 0 次（`case5-off-logcat.txt`） |
| ⑤ AC-3.10 词库可见 / 单条删除 / 清空 | **单条删除 PASS（12-09T12:2xZ 补测，见 §6）；「整体清空」未验** | 词库全量枚举 49→48；删除后 `klqt` 行只剩 `中国银行`/`喂猪`，`喂猫` 0 行（`dict-entries-after.json`）；回宿主拼 `klqt` → cand0 **中国银行**（`ac310-post.json`）。`ac310-delete.json` 判为无效样本（抓到的是宿主联系人页候选） |
| ⑥ AC-3.11 连续 10 次拼接无 ANR | **未验** | 原判据 `case6-anr.log`（仍在库，2 行）只有 `anr_hits=0 strict_hits=0` 汇总，**没有** 10 次逐次 `dumpsys activity | grep -i "not responding"` 的原始输出；`StrictMode` 在 release 包下不成立。另两个自制 JSON（`qa-evidence/voca657-vc13-final/case6.json`、`case6.log`）已从库中删除，不补造 |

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

结论：883 的判据函数在 1.6 里仍在；885 的类名不见但关闭开关的 `reason=disabled` 分支实测生效
（`case5-off-logcat.txt`）。不能从符号名缺失去反推「修复没进包」。

## 4. 本轮缺什么（一句话）

⑥ 缺 10 次逐次 `dumpsys activity` 原始输出；④ 缺一次「干净词库态」的候选序截图。
两者都必须在真机上重跑——2026-12-09 15:4xZ 复采：`ioreg` 华为/ALN 命中 0、
`adb mdns services` 空、5037–5052 各端口只有 `emulator-5554`、`192.168.111.204:5555` 握手失败。

## 5. 证据文件（仅列在库文件，逐条 `ls` 可核）

- `devices.txt`、`device.txt`、`device-selfcheck.txt` — adb 与包自证
- `dict-entries.json` — 词库 49 条全量
- `dict-entries-after.json` — 删除后 48 条
- `cand0.json`、`klqt-cand-seq.json` — klim / klqt 候选读数
- `case1-gap090.json`、`gap-sensitivity*.json` — ① 读数与节奏敏感性
- ⚠️ `case1-tight.json`（pid 8698，首行含并发污染 `igpw text=清窗`）仅参考；`case1-01.log`…`case1-10.log` 为 **1 字节空文件，已不作凭据**（① 的有效凭据见 `qa-evidence/voca657-vc13-final/case1.logcat.txt`）
- `case5.json`、`case5-off-logcat.txt` — ⑤ 关闭态读数
- `case3-panel-fgd.json`、`case3-panel-geom.json`、`case3-panel-probe2.json` — ③ 面板开合
- `wrap.json` — 会话包裹读数
- `ac310-post.json`、`ac310-delete.json`（已判无效样本）、`delete-test.json`、`delete-attempt2.json` — ⑤ 删除分支

## 6. ⑤ AC-3.10 单条删除补测（2026-12-09T12:2xZ，MRR-W29 同机同包）

上一轮失败原因是「删除」按钮与行的 y 漂移（缓存坐标点空），本轮改为**每次读当屏 dump，
按目标行文字 y 中心就近选「删除」**后即时点击，一次命中。

| 步骤 | 读数 | 证据 |
|---|---|---|
| 删除前 | 目标行 `五笔｜klqt → 喂猫 ×16`，行中心 y=584；同行「删除」中心 (1448,558) | 当屏 dump 仅在会话内使用，未入库 |
| 点击同行「删除」 | 无二次确认弹窗，该行立即消失 | 同上 |
| 词库条目总数 | **49 → 48**（只少 1 条，不是整类误删） | `dict-entries-after.json` |
| 删除后 klqt 行 | `五笔｜klqt → 中国银行 ×2`、`五笔｜klqt → 喂猪 ×2`；`喂猫` 0 行 | `dict-entries-after.json` |
| 回宿主拼 `klqt` | 候选序 **中国银行 / 喂猪**，cand0 ≠ `喂猫` | `ac310-post.json` |

结论：AC-3.10「可单条删除 + 删除后 klqt 不再置顶」**PASS（核心分支）**。
（「整体清空」本轮未点，避免清掉基线词库，记**未验**。）

设备与包自证：`device-selfcheck.txt` —— `UDTGK22212000004 / MRR-W29 / HWMRR-Q`，
`ro.kernel.qemu` 空，Android 12，`vc13 / 1.6`，base.apk sha256 `fb6b0f66…7223c4`。