# VOCA-657 复跑包 vc10 认证 + 取证平面核对

**结论**：vc10 包在 **MStudio** 上存在且自证完整（是第一个同时含「883 自因判定修复」与「885 学习闸」的包）；**MStudio 上没有真机**，真机在 MBP 平面。`06 项复跑`无法在 MStudio 执行，包需送到设备所在平面。

本轮不做任何判定变更，不改代码，不把模拟器读数计入真机验收。

## 1. 包自证（MStudio 实读，2026-12-05T07:2xZ）

```
$ hostname
MStudio

$ ls -l ~/ispeech-artifacts/ispeech-sit-voca657-vc10-20261205-1503.apk
-rw-r--r--@ 1 cookie staff 139229278 Dec  5 15:03 …vc10-20261205-1503.apk

$ shasum -a 256 ~/ispeech-artifacts/ispeech-sit-voca657-vc10-20261205-1503.apk
f9bf4f530382763707d3a4bd99c4ed8ecada43f4c2afe5eb46649eb2796f1dcc

$ aapt2 dump badging <包> | head -1
package: name='com.ispeech.ime' versionCode='10' versionName='1.5'
```

三个关键 dex 标记（`unzip -p <apk> 'classes*.dex' | strings | grep -c <符号>`）：

| 包 | versionCode | `shouldInterruptOnSelection` | `PhraseLearnGate` | `persisted=` |
|---|---|---|---|---|
| voca883-vc7-20261205-1131 | 7 | **1** | **0** | 1 |
| voca885-vc9-20261205-1307 | 9 | **0** | 5 | 1 |
| **voca657-vc10-20261205-1503** | **10** | **1** | **5** | 1 |

即：vc10 是第一个**同时**具备 883 修复（自因光标判定）与 885 学习闸标记的包。
vc7 有修复但无闸；vc9 有闸但修复缺席——这解释了 05:47Z 那次 ⑤ 的 pass 不能采信：
它跑在缺 `PhraseLearnGate` 的包上。

vc10 **不含** VOCA-884 的 `candidate_kind=` 日志（该符号计数 0），884 仍 `sit_accept` 未合入。
因此若 ① 在 vc10 上再次 fail，日志仍无法归因到 `WUBIPHRASE/PINYIN`，属已知取证盲区。

## 2. 设备自证（MStudio 实读，同一时刻）

```
$ adb kill-server && adb start-server && adb devices -l
List of devices attached
              ← 空

$ adb mdns services
List of discovered mdns services
              ← 空

$ ioreg -p IOUSB -l -w 0 | grep -ciE 'HUAWEI|ALN-AL00|FMR0224913042917|MRR-W29'
0

$ adb connect 192.168.111.204:5555
failed to connect to '192.168.111.204:5555': No route to host
```

USB 全树只有 `Studio Display` / `USB2.0 Hub` / `USB3.1 Hub` / `USB Receiver`(Logitech) / `B01`(bestechnic)，
**无手机类设备**。`system_profiler SPUSBDataType` 同样无 HUAWEI/Android 节点。

⇒ MStudio 侧既无 `emulator-*` 也无真机，`adb` 不可用于任何用例。

## 3. 两支口径谁对

督导 07:26Z 的「跨机取证平面错配」判断方向正确，但**不是「真机与包都在 MStudio」**，实际是：

| 物 | 所在平面 | 证据 |
|---|---|---|
| vc10 包 | **MStudio** | 上节 sha256 逐字一致，SRE 07:04Z 的包路径与 sha **成立** |
| 真机 `UDTGK22212000004` / MRR-W29 | **MBP** | 测试工程师(MBP) 07:06Z 读出 `device product:MRR-W29`；MStudio `ioreg` 手机计数 0 |
| 分支 `agent/sre/voca-657` @ `36aa657` | **两边都没有** | `git ls-remote` 217 refs，`agent/sre/voca-657` 0 命中、`36aa657` 0 命中 → SRE 这项说法**不成立** |

现有可用分支：`fix/voca-883-phrase-interrupt@01ae38c`、`agent/sre/voca-883@8b4ca61`、
`fix/voca-885-learning-gate@40127ee`。vc10 应由 885 与 883 两个修复合成而来。

## 4. 结论与下一步

- **本单 6 项复跑在 MStudio 无法起跑**：缺的是设备，不是包。不得用模拟器结果补位。
- **包已跨平面交付**：vc10 切成 3 片随评论附件交给能看见真机的平面，sha256 见该评论 manifest。
- MBP 侧装包后按判据复跑的**待验项**：③（切短语面板，弱判据）以及 ①⑤ 在 vc10 上的重新确认
  （① 需同会话不清库连跑 10 次；⑤ 需 `reason=disabled` 且设置页三态截图）。②④⑥ 已有 pass 记录。
- 装机判据不变：`shouldInterruptOnSelection` ≥1 且 `PhraseLearnGate` ≥1，两者缺一不得开跑。