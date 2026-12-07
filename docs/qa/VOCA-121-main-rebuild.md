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

- AC-1（`指导老师` + `师专` → `指导老师专`）、AC-2（`之` + `之一` → `之一`）：
  需真机/可驱动 IME 的环境。本轮 MStudio `adb devices -l` 无真机
  （只有 `emulator-5554`，`192.168.111.204:5555` 为 `offline`）。
- AC-4（`气` → `天气` 整词上屏）、AC-5（五笔联想、快捷短语联想）：同上，已在 VOCA-173 承接。
- AC-8 后半（合并后 main 包在真机复跑 AC-1/AC-2）：同上。
- 另有一条**前置门**未过：`fd1d686` 的 `pickCandidate` 在非联想态仍 `allowAssociation = false`，
  且 main 无 `CandidateCommitPolicy`；即「点选候选后不再出联想」，AC-1 的操作路径在
  main 产物上走不到。该前置由 PR #48（VOCA-650）承接，属人类合并闸门。