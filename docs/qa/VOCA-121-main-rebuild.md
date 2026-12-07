# VOCA-121 · main 重打包与门禁复跑记录

被测对象：`origin/main` head `fd1d686`（VOCA-121 修复已随 squash `0f51e65` 进入 main）。

本文件记录「从干净 main 重打包 + AC-6 / AC-7 复跑」的可复现命令与结果，
供质检独立复现。**AC-1 / AC-2 / AC-4 / AC-5 的真机复跑不在本记录范围**，见文末「未取证」。

## 环境

| 项 | 值 |
|---|---|
| 构建主机 | MStudio（macOS，`hostname` = `MStudio`） |
| JDK | `/opt/homebrew/opt/openjdk@17`，`openjdk 17.0.20.1` |
| Android SDK | `/opt/homebrew/share/android-commandlinetools`（platform android-34 / build-tools 34.0.0） |
| Gradle | 8.4（wrapper，`--offline`） |
| 源码树 | `git worktree add --detach <dir> fd1d686`，`git status --porcelain` 为空 |

## 可复现命令

```bash
# 1) 干净 main 树
git worktree add --detach /tmp/v121-clean fd1d686
cd /tmp/v121-clean && git status --porcelain      # 空

# 2) AC-7 门禁断言
python3 tools/verify/check_crosscut.py            # → SUMMARY: passed=192 failed=0 warned=0

# 3) AC-6 规则单测（9 例，含本轮新增叠字例）
export JAVA_HOME=/opt/homebrew/opt/openjdk@17
export ANDROID_HOME=/opt/homebrew/share/android-commandlinetools
export PATH=$JAVA_HOME/bin:$ANDROID_HOME/platform-tools:/usr/bin:/bin
./gradlew --offline :app:testDebugUnitTest --tests '*AssociationCommitTest*'
grep -o 'tests="[0-9]*" skipped="[0-9]*" failures="[0-9]*" errors="[0-9]*"' \
  app/build/test-results/testDebugUnitTest/TEST-com.ispeech.engine.AssociationCommitTest.xml

# 4) release 包
./gradlew --offline :app:assembleRelease
shasum -a 256 app/build/outputs/apk/release/app-release.apk
```

## 实测结果（2026-12-08 05:30 CST）

- AC-7：`SUMMARY: passed=192 failed=0 warned=0`
- AC-6：`tests="9" skipped="0" failures="0" errors="0"`
- AC-8 前半：`app-release.apk`，139,229,278 字节，vC5 / v1.5，
  `output-metadata.json` → `"versionCode": 5, "versionName": "1.5"`，
  `aapt2 dump badging` → `versionCode='5' versionName='1.5'`
- 签名：`apksigner verify --print-certs` → `CN=iSpeech Prototype`
  （SHA-256 `70b4f4a2be35ccd9a673d31d33a1e4bfc16a208e43bdd5d8bf5d1cab10cf2ac7`）
- dex 符号：`classes3.dex` → `AssociationCommit` ×2、`CandidateCommitPolicy` ×0

### 关于包 sha256 为何每次不同

同一份源码连续打包两次，APK 整体 sha256 **不同**（`be6e05cf…` vs `5a6ec461…`），
但把两个包解压后逐条目比对，**938/938 个条目 sha256 完全一致**，唯一差异在
v2 签名块：APK Signature Scheme v2 用的 ECDSA 签名带随机数，同一输入每次签名结果不同。
因此「按包 sha256 检索不到上一次报的值」不能判定为「包不对」，判定应看
`versionCode + 条目级比对 + 签名证书指纹`。

## 未取证（本记录不作结论）

- AC-4（`气` → `天气` 整词上屏）：依赖用户词库「包含」关系条目，须先有 `天气` 这条用户词；
  本轮设备未构造该数据，仍归 VOCA-173。
- AC-5 快捷短语联想：未取证，归 VOCA-173。五笔联想的关联分区已在设备上观察可用（见下节），
  但「五笔 `中国银行` + 联想 `行万里路`」整链未跑通（`klqt` 在该应用内未出候选）。
- AC-8 后半的**真机**复跑（`FMR0224913042917`）：本轮设备未回线，只在模拟器 `emulator-5554`
  完成等价的 AC-1/AC-2/AC-3 取证，真机项仍归 VOCA-173。

## 2026-12-08 第二轮：main 包上 AC-1 可测，vC 升级到 12

上一轮记的「AC-1 在 main 产物上走不到」**不成立**，本轮实测推翻：

- `fd1d686` 的 `pickCandidate` 在**非联想态**确实 `allowAssociation = false`，但 **`handleSpace()`
  走的是 `commitTop()` → `commit(top.insertText, source = ...)`，`allowAssociation` 默认 true**。
  即「打码 → 空格上屏」这条日常路径照常出联想，AC-1 走得到。
- 模拟器实测（包 = 干净 main 重打包，vC12）：

```
zhidaolaoshi → 空格 → 联想条 师专/师从/师伯/师傅/师兄/师兄！
点「师专」→ 输入框 text="指导老师专"            # AC-1 PASS，不是「指导老师师专」
zhi → 空格(之) → 联想条 泡池须知/之三/之上/之下 → 点「之上」→ text="之上"   # AC-2 PASS
xiexie → 空格(谢谢) → 联想条 感谢语/谢丽尔/谢了 → text="谢谢"              # AC-3 叠字不劣化
```

- 仍成立的那一条：**点候选（tap）**之后再联想不出来 —— 这是 VOCA-650 的缺陷面，不是 AC-1 的
  操作路径；`zhidaolaoshi` 点「指导老师」后联想条确实为空。AC-1 的复跑步骤应写「空格/首选上屏」，
  不要写成「点候选」，否则永远走不到。

### 版本坎：vC5 < 设备 vC12

`fd1d686` 的 `versionCode = 5`，设备已装 vC12 → `INSTALL_FAILED_VERSION_DOWNGRADE`。
重打包口径：**不改源码 versionCode**，在干净 main 上按发布版号重打（本次 vC12 / v1.6）：

```bash
git archive fd1d686 | tar -x -C /tmp/v121-src        # 干净 main 树
sed -i '' 's/versionCode = 5/versionCode = 12/; s/versionName = "1.5"/versionName = "1.6"/' \
  /tmp/v121-src/app/build.gradle.kts
./gradlew --offline :app:assembleRelease
```

- 产物：`~/ispeech-artifacts/ispeech-voca121-main-fd1d686-vc12-20261208.apk`
- 139,229,278 字节，`aapt2 dump badging` → `versionCode='12' versionName='1.6'`
- sha256 `0f47aa3ce557af7a17efd3b4cdd09d40962ccdd70c708308c06a3d422d6d7fca`
- 模拟器 `dumpsys package com.ispeech.ime` → `versionCode=12`，安装成功（不再降级）

## 门禁补口（QA 打回项 2 的另一半）

`check_crosscut.py` 第 14 节此前无「谢」用例，AC-3 回归面有缺口；本轮补 4 组
（`谢/谢谢→谢`、`常/常常→常`、`刚/刚刚→刚`、`谢谢/谢谢→""`），复跑仍
`SUMMARY: passed=192 failed=0 warned=0`。