# VOCA-885 vc11 出包证据（2026-12-05T17:1xZ，MStudio）

## 包
- versionCode=11 / versionName=1.5 / applicationId=com.ispeech.ime
- sha256=e2fb7b5df48a3e10a2ee555b90d07ed62a08cb686f2ead34df86911273553ae3
- 大小 139,000,000 B 级（133 MiB），release 签名 CN=iSpeech Prototype
- **未装真机**：`adb devices -l` 0 条，`ioreg -p IOUSB -l -w 0` 无 HUAWEI/12d1（仅有 B01/Studio Display/Hub/Logitech）
  与 `192.168.111.204:5555` 离线残留（`nc` 通 5555、adb 报 offline）。

## 组成（合入两个修复，不用 main 的旧版）
- `4958387` VOCA-885 v2：写库前从磁盘重读 + 四态判定（`PhraseLearnGate` / `PersistedLearning` / `PersistedPreferenceReader`）
- `01ae38c1` VOCA-883：`shouldInterruptOnSelection` 自因判定（避免 883 回归把 ① 打回 fail）
- 合并冲突仅 1 处（`IspeechImeService.kt` import 段），两侧共存解决：`phraseLearnGate` / `phraseLearnGateLog` / `shouldInterruptOnSelection` 同时保留。

## 验证
- `:app:assembleRelease` BUILD SUCCESSFUL，`aapt2 dump badging` → versionCode='11'
- `:app:testDebugUnitTest` → **242 tests, 1 failed**，唯一失败 `AgentDispatcherTest`（main 基线既有，已豁免）
- dex 符号核对：`readPersistedLearning` / `PersistedLearning` / `PersistedPreferenceReader` / `PhraseLearnGate` / `shouldInterruptOnSelection` 均在 classes3.dex

## 未闭环（必须由人裁决）
`SettingsStore.kt:142` 未被本次修复改动，仍是 `learning = prefs[KEY_LEARNING] ?: true`。
v2 的四态把 **NoKey → 回退缓存**（单测 `文件在但没有 learning 键时回退缓存` 明确断言 NoKey+cached=true → WRITE），
而 VOCA-657 看守 `01a24560` 第 2 步要求「把 prefs 里 learning 键删掉 → 期望 reason=disabled」。
两者直接冲突：按看守步骤复跑，vc11 会打 `cached=true persisted=no_key gate=write` 并 commit，判 FAIL。
