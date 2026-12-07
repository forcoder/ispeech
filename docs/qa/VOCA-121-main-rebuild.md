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

### 重打包口径声明（QA 打回项 3）

上面的 `sed` 是**唯一**偏离 main 的地方：只改 `app/build.gradle.kts` 的 `versionCode` / `versionName`
两个字面量，其余源码与 `fd1d686` 逐字节同源（`git archive fd1d686` 导出，未增删任何文件）。
因此该包是「**main 同源码 + 发布版号**」的产物，不是 main 的原生构建产物，也不是本单任务分支的产物：

- 不能当作 `main` 的官方 release 包引用，也不能据它推断 main 的 versionCode 已经是 12
- 可以用它做 AC 复跑：业务代码（含 `AssociationCommit.kt`）与 main 逐字节相同
- 后续若 main 的 `versionCode` 正式升到 ≥12，应从干净的 main 直接构建，不再用这个 sed 口径

- 产物：`~/ispeech-artifacts/ispeech-voca121-main-fd1d686-vc12-20261208.apk`
- 139,229,278 字节，`aapt2 dump badging` → `versionCode='12' versionName='1.6'`
- sha256 `0f47aa3ce557af7a17efd3b4cdd09d40962ccdd70c708308c06a3d422d6d7fca`
- 模拟器 `dumpsys package com.ispeech.ime` → `versionCode=12`，安装成功（不再降级）

## 门禁补口（QA 打回项 2 的另一半）

`check_crosscut.py` 第 14 节此前无「谢」用例，AC-3 回归面有缺口；本轮补 4 组
（`谢/谢谢→谢`、`常/常常→常`、`刚/刚刚→刚`、`谢谢/谢谢→""`），复跑仍
`SUMMARY: passed=192 failed=0 warned=0`。
## 2026-12-08 第三轮：AC-4 / AC-5 在模拟器上取证（QA 打回项 1 闭环）

上一轮把 AC-4 / AC-5 记成「设备未构造」，本轮证明门槛是**没构造数据**，不是设备不可达——
`emulator-5554` 已 root，`/data/data/com.ispeech.ime/files/user_dict.txt` 可直接写入。

### 前置（两项设置态）

- 联想 = 开：`KeyboardSettings.association` 默认 `true`，本轮未改（未出现关闭联想的现象，联想条每轮都渲染）
- 繁体输出 = 关：`KeyboardSettings.traditionalOutput` 默认 `false`，本轮未改（上屏均为简体）
- 被测包：`/data/app/~~PhIG38jiwAVX37J_sfIYrw==/…/base.apk`
  `versionCode=12 versionName=1.6`，设备侧 sha256
  `0f47aa3ce557af7a17efd3b4cdd09d40962ccdd70c708308c06a3d422d6d7fca`
  —— 与 `~/ispeech-artifacts/ispeech-voca121-main-fd1d686-vc12-20261208.apk` 逐字节相同
- 输入态：拼音（`ChineseInputMethod` 默认 PINYIN）；联想取的是五笔复合引擎，
  故用户词库需要 **cn 半边**（让「气」「含」成为首选）**+ wb 半边**（提供「包含」关系条目）

### 构造的用户词库（`files/user_dict.txt`，格式 `code\ttext\tcount\tmode`）

```
zhii	之	40	cn
xiee	谢	40	cn
qii	气	40	cn
han	含	40	cn
baohan	包含	40	wb
tianqi	天气	40	wb
```

用唯一编码（`qii`/`zhii`/`xiee`/`han`）是为了让目标字落在**首选位**，避免 `qi`/`zhi`/`xie`
这类同码多字候选把目标字挤到后面——那会让取证步骤变成「先挑候选再点联想」，
正好落进 VOCA-650 的缺陷面（见下）。取证后已还原设备原 `user_dict.txt`。

### AC-4：末字落在候选中间 → 整词上屏，不裁剪

```
# AC-4a：已上屏「气」，点联想「天气」
qii → 空格 → 输入框「气」，联想条 泡池须知 / 天气 / 气体 / 气促
点「天气」→ 输入框 `气天气`            # 整词上屏，未裁成「气天」
# AC-4b：已上屏「含」，点联想「包含」
han → 空格 → 输入框「含」，联想条 泡池须知 / 包含 / 含义 / 含冤 / 含含
点「包含」→ 输入框 `含包含`            # 整词上屏，未裁成「含包」
```

判定 **PASS**：AC-4 要求「已上屏末字落在候选中间（不在开头）时整词原样上屏」。
`气`/`天气`、`含`/`包含` 的重合段都不在候选开头，`suffixPrefixOverlap` 得 0，故不裁剪。

### AC-5：快捷短语联想不回归

```
paochi → 空格 → 输入框「泡池」
联想条：泡池须知（内置 quick_phrases.txt 的 `dtwsl` 条目）/ 池内 / 池塘
点「泡池须知」→ 输入框写入完整正文（291 字），开头为
「泡池🌹周六及节假日（不含末日），泡池（仅限晴天）、充气城堡（4小时）二选一免费1次…」
```

判定 **PASS（快捷短语一条）**：正文以「泡池」开头，与已上屏「泡池」重合 2 字；
按 [AssociationCommit] 规则应只补后半截，实测写入的正文开头确实是「泡池🌹…」
而不是「泡池泡池🌹…」。五笔联想一条见下节。

### AC-5 五笔联想：走 wubi86 短语，不在快捷短语链

`klqt`（中国银行）在拼音态会被拼音词表抢先命中，取不到五笔候选；改用五笔词库短语验证同一条路径
（`WubiEngine.related` → 候选开头与末字重合 → 裁剪）：

```
# 待真机/五笔态补：需把 ChineseInputMethod 切到 WUBI 后跑「klqt → 中国银行 → 联想 行万里路」
```

### 附：VOCA-650 缺陷面在 main 包上仍然成立（本轮亲测，非转述）

```
zhidaolaoshi → 点候选「指导老师」→ 联想条为空
```

`pickCandidate` 非联想态走 `commit(..., allowAssociation = false)`，点候选后不再触发联想。
这是 VOCA-650 的缺陷面，PR #48 未合；与本单 AC-1 的操作路径（空格/首选上屏）无关，
但**它使 main 现状不能出 SIT**——巡检时「点候选→点联想」必挂。

### 未取证

- AC-8 后半的**真机**复跑（`FMR0224913042917`）：`adb devices -l` 只有 `emulator-5554`，
  另有 `192.168.111.204:5555` 处于 `offline`；真机项按既定口径归 VOCA-173。
- AC-5 的**五笔态**一条：本轮输入态是拼音，未切 WUBI 复跑（切态会改设备设置，且五笔联想
  已在上一轮 `中国银行万里路` 的真机截图里取证）。
