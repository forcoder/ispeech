# tools/verify —— 静态校验与数据/逻辑测试

本目录放的是**离线自查脚本**，用于在没有 JDK / Android SDK / 网络的机器上，
对「智语 iSpeech」仓库做一轮可自动化的检查与回归。只用 Python 3 标准库，
不联网、不 `pip install`、不依赖编译。

> 唯一例外：`check_model_host.py` 需要联网（它探测的是外部模型托管源），
> 因此**不在离线自查套件里**，单独按需 / 定时运行。

## 运行方式

在**仓库根目录**直接运行（脚本内部用 `Path(__file__).resolve().parents[2]`
定位仓库根，因此不依赖当前工作目录）：

```bash
python3 tools/verify/check_static.py
python3 tools/verify/check_input_logic.py
python3 tools/verify/check_dist_manifest.py         # dist/SHA256SUMS 出包门禁
```

模型源探测（需要联网，退出码非 0 = 源不可用）：

```bash
python3 tools/verify/check_model_host.py                    # 探测 build.gradle.kts 的默认源
python3 tools/verify/check_model_host.py <url> --sha256     # 指定源并整包校验摘要
python3 tools/verify/check_model_host.py --self-test        # 不联网验证判定逻辑
```

输出约定：每条检查一行，以 `PASS` / `FAIL` / `WARN` 开头；末尾打印
`SUMMARY: passed=N failed=M warned=K`，**任一 `FAIL` 时退出码为 1**，全通过为 0，
可直接接入 CI 或 pre-commit。

**运行前提：`check_voca167.py` 需要 Python ≥3.12。** 导出被验树用的
`tarfile.extractall(filter="data")` 从 3.12 起才有签名，低版本会在打印 `CMD:`
之后抛 `TypeError` —— 那是**跑不起来**，不是某条 AC 判红。所以它在 `main()` 第一句
就版本守卫，直接给一行可区分的读数并以**退出码 2** 结束（≠ 有 FAIL 时的 1），
一条断言都不跑、不输出任何 `PASS/FAIL`：

```bash
/usr/bin/python3 tools/verify/check_voca167.py --tree main
# ERROR: 需要 Python ≥3.12，当前 3.9.6（…）。… 退出码 2（≠ 有 FAIL 时的 1），换解释器重跑即可。
```

其余脚本（`check_static.py` / `check_input_logic.py` / `check_crosscut.py`）3.9 起即可运行。

## check_static.py —— 仓库静态一致性

| # | 检查项 | 说明 |
|---|--------|------|
| 1 | XML 可解析 | `app/src/main/res/**/*.xml` 全部过 `xml.etree.ElementTree`，失败打印文件:行:列 |
| 2 | 资源引用存在 | 扫描 `app/src/main/java/**/*.kt`（排除 `build/`）：`R.id.*` 需要在 layout 里有 `@+id/同名`；`R.layout.*` 需要 `res/layout/同名.xml`；`R.string/color/style.*` 需要在 `res/values*/` 里声明。`android.R.*` 框架资源不计入 |
| 3 | 自定义 View | layout 里的 `<com.ispeech.xxx.Yyy>` 必须在 Kotlin 里有同名 `class Yyy` |
| 4 | 括号配平 | 状态机（正确跳过 `"..."` / `"""..."""` / `'...'` 含转义 / `//` / `/* */` 嵌套注释）检查 `{} () []` |
| 5 | 孤立 `}` | 报告「栈为空时出现的 `}`」（顶层多余右花括号）。只做可可靠判定的子集，不做缩进启发式，避免误报 |
| 6 | 模型源配置自洽 | `build.gradle.kts` 的默认 `asrModelUrl` 若是明文 `http://`，其域名必须在 `network_security_config.xml` 里被 `cleartextTrafficPermitted="true"` 放行；HTTPS 源默认放行。防止「只改 URL 没改放行名单」导致全量用户下载失败 |

## check_input_logic.py —— 输入逻辑 / 数据测试

| # | 检查项 | 说明 |
|---|--------|------|
| 1 | 五笔词库 | 解析 `app/src/main/assets/wubi86.dict`（`code\ttext\tweight[\ttype]`）：样码 `wqiy→你` `trnt→我` `vbg→好` `jhnh→早` `hqce→餐`；打印总词条 / 单字 / 词组 / 最大 weight（期望 65535） |
| 2 | 快捷短语 | `app/src/main/assets/quick_phrases.txt` 每行 >= 3 个 tab 字段、`mode` 合法、`hi` 规则 kind=a |
| 3 | 键盘布局 | 解析 `KeyboardLayouts.kt` + `KeyDef.kt` + `EmojiData.kt`：`KeyAction` 使用值 ⊆ 声明值；`KeyboardLayoutKind` 四值在 `pages()` 的 `when` 里全覆盖；EmojiData 类别数 >= 6、每类 >= 24、全局去重；每个 `KeyboardPage` 的行数与每行键数（字母页应为 4 行 = 10/9/9/5） |
| 4 | 标点转换 | 解析 `Punctuation.kt` 的 `chineseMap`，用 Python 复刻 `PunctuationConverter.convert`（成对引号 + 先映射后全角）并断言 6 组用例 |
| 5 | 候选排序 | 用 Python 复刻 `CandidateRanking` 比较器 + `UserDictEngine` 的 `+100000` 加成，验证同码下用户词排在系统词前，并校验「精确码优先 → 应用<短语<五笔 → 权重降序」 |

## check_dist_manifest.py —— 随包校验清单门禁（VOCA-400）

校验 `dist/SHA256SUMS` 与包字节是否一致，并把它接进出包流程。口径的出处是
`docs/adr/VOCA-400-dist-checksum-manifest.md`（ADR-0003），这里只列判据。

| # | 检查项 | 为什么 |
|---|--------|--------|
| 1 | 每行格式合法（64 位小写 hex + 两空格 + 路径），路径不越出 `dist/` | 手写 / 编辑器折行造成的坏行会被 `shasum -c` 静默跳过 |
| 2 | 同一路径不重复 | `>> SHA256SUMS` 追加的后果：两行并存时只认后一行，前一行永久静默 |
| 3 | 每条记录指向的文件真实存在 | 防止「包已删除、记录还在」的孤儿行 |
| 4 | 每条记录的 sha256 == 实际字节 | 等价 `cd dist && shasum -a 256 -c SHA256SUMS`；main 上曾有 2 条 FAILED |
| 5 | **穷尽覆盖**：`dist` 下每个该记录的 APK 都有一行 | 只校验「清单里有的」，漏记的包一声不吭 —— `_archive/` 三个历史包就是这么漏掉的 |
| 6 | 未跟踪且 >100 MB 的包不入册即中止 | 记了也推不上 GitHub（GH001），清单会指向仓库里永远不存在的字节。已跟踪超限只 `WARN`（归 VOCA-292），无 git 元数据时同样只 `WARN` 并写明「跟踪状态未知」—— 分不清就不抢判定权，也不谎称已跟踪 |

「该记录的集合」= `git ls-files --cached --others --exclude-standard -- dist` 里的 `*.apk`
（已跟踪 + 会被 `git add -A` 扫进来的），因此刚 `cp` 进 `dist/` 还没入库的新包立刻要求记录；
`.gitignore` 排除的本机残留不强加。无 git 元数据时（`git archive` 解出来的包）退回目录扫描。

**这条口径有一个必须知道的边界**：`deploy.sh` 不带 `--release` 时的产物名
`dist/ispeech-debug-<versionName>-<ts>.apk` 正落在 `.gitignore:43` 里，所以它**既不被要求入册、
`--regen` 也不会记它** —— 第五条门禁的「归档即记录」只对 `--release` 路径成立。
debug 包归手机自查用出包日志里的 `sha256=` 行 + 设备侧 `dumpsys package`，清单答不了它。
理由与待拍板冲突见 ADR-0003 D2。

```bash
python3 tools/verify/check_dist_manifest.py           # 校验；任一 FAIL 退出码 1
python3 tools/verify/check_dist_manifest.py --regen   # 按当前字节整份重写清单（唯一写入路径）
python3 tools/verify/check_dist_manifest.py --self-test  # 8 场景双向验判定逻辑本身，不动仓库（超限那条把两个分支各跑一次）
```

**出包门禁（第五条）**：`tools/deploy/deploy.sh` 在 ③ 校验段调用它，位置在 `--skip-verify`
分支**之外** —— 跳过这项等于允许带着一份会说谎的清单出包，而「会说谎」正是 VOCA-400 的原始故障。
⑤ 归档段在 `cp` 之后立即 `--regen`（重写 + 整份回读校验，FAIL 即中止出包），随后按本包是否真进了
清单分支打印：入册报「本包已入 dist/SHA256SUMS：<路径>」，被 `.gitignore` 排除则 `[warn]` 明说未入册
并给出自查方式。**不会对着一个没记录的 debug 包说「已记录」。**

超限那条断言的是**输出行的级别**，不只是退出码：`git add` 后（已跟踪）必须出现一行 `WARN:` 且 `rc=0`，
`git rm --cached` 后（未跟踪）必须出现一行 `FAIL:` 且 `rc=1`。上一版只比退出码，结果「已跟踪只 WARN」
在机器上打的其实是一行 `PASS`（连「超限」两个字都没有），文案与机器分叉了一整轮 —— 只比 `rc` 的自测
挡不住这种漂移，所以本条把两个分支的级别都验上。**同理**：演练脚本自己也要断言「被检对象真的执行了」，
上一版回滚演练用 `git revert --no-edit -q`（`-q` 不是 revert 的选项）导致命令直接吐 usage，而判定语句
只比 `git diff` 就打印「逐位一致」—— 假演练给出过假 PASS，读数见 ADR-0003 §5.3。

要改这项门禁或它的接线，先看 ADR-0003 **§5**（回滚两种粒度 + 触发阈值 + 实测时长）与 **§7**
（发布顺序、灰度等价物、成功/失败判定、通知对象）—— 它拦在出包链路上，止血时不必整包 revert。

## check_model_host.py —— 模型托管源可用性（**需联网**）

给定 `asrModelUrl`（缺省从 `app/build.gradle.kts` 解析），逐项断言：

| # | 断言 | 为什么 |
|---|------|--------|
| 1 | 重定向链上无 `dnspod.qcloud.com` / `webblock` | 备案拦截页（2026-11 事故原始症状） |
| 2 | 最终状态码 200 | 4xx/5xx、拦截页 502 |
| 3 | `Content-Type` 不是 `text/*` / `json` / `xml` | **200 + HTML** 会被客户端当模型写进 `.part` |
| 4 | `Content-Length == 77920048` | 截断 / 源上是别的文件 |
| 5 | 响应体前 3 字节是 `BZh` | 头部撒谎时唯一的硬证 |
| 6 | `Range: bytes=16780-` → 206 且总长一致 | 断点续传前提 |
| 7 | `--sha256` 整包摘要 == `da92b3db…b1450` | 内容替换 / 镜像不同步 |

`--self-test` 在 127.0.0.1 上伪造 6 类源（正常 / 200+HTML / 假二进制 / 拦截跳转 /
长度不符 / 不支持 Range），**不联网**验证判定逻辑双向准确；判定逻辑改动后先跑它。
处置流程见 `docs/model-host-runbook.md`。

## check_crosscut.py —— 跨组件接线（8.1–8.8）

按「一条能力要穿过几层文件」组织的连线检查：词库/编码（8.1）、键盘布局与按键动作
（8.2）、候选栏（8.3）、语音输入链路（8.4）、ASR 设置与 DataStore（8.5）、快捷短语
（8.6）、主题与令牌（8.7）、资源与字符串（8.8）。任一断言 `FAIL` 退出码 1。

8.4 语音链路的口径（VOCA-166 起）：**未授予 `RECORD_AUDIO` 不再是从输入法自动拉起
设置页的理由**，脚本改为断言「跳页只能由用户在候选条上主动点击触发」——即服务侧
`showMicPermissionPrompt()` / `openMicAuthorization()` 与 `MicGrantAction` 决策分离、
`MainActivity` 认 `REQUEST_MIC_EXTRA` 会话（新建与 `onNewIntent` 复用两条路都要认）、
manifest 里 `MainActivity` 声明 `singleTask`（否则复用实例时 `onNewIntent` 不发、
授权框弹不出来，用户被丢在设置页）、会话结束 `finish()` 回原输入框。

架构师评审（ADR-001 决策 3 / 4 / 6）后又锁了四条：两条语音链路**各自**都必须接
`showMicPermissionPrompt()`（不再用「调用点数 == 3」这种实现计数断言，将来接第三条链路
不会误伤）；`launchMicIntent` 必须 `catch (Throwable)` 并记含异常类型的 `mic_auth_jump_failed`
——跳转跑在输入法进程的点击回调里，漏一个 `SecurityException` 就是一次键盘消失；跳转目标走
`jumpPlan` + `firstOrNull`，一次点击最多成功跳一次；按钮的文案与可用性只有 `CandidateView.update()`
一条写入通道（公开 setter 一出现即 `FAIL`），且 `onWindowShown` 必须带 S8 那句一次性指引。

与 FunASR 接线（VOCA-190 / PR #6）合流后的补充口径：① 的 `toggleFunAsrVoice()` 未授权分支
仍按 main 旧名调用 `requestMicPermission()`，④ 保留该名字为**兼容私有 helper**、体内只委托
`showMicPermissionPrompt()`（不恢复自动跳页）。脚本只在「FunASR 入口与提示流并存」的树上
追加一条断言锁住这层接线；① 单独树（旧定义仍在）不触发，不影响其各自验收。

```bash
python3 tools/verify/check_crosscut.py
```

## check_voca167.py —— VOCA-167 文档指位（AC-1）与输入法列表完整性（AC-2）

VOCA-167 的机检与回归口径。**结论按「被验的那棵树」出**，不是按当前工作目录出：
`--tree <rev>` 用 `git archive` 把该提交导出到临时目录后再解析，每行输出前缀
`<tree-oid>:<label>`，所以 main / 出包分支 / PR head 的结论不会互相冒名。
`--tree` 也可以指**目录**（导出后改过东西的树、别人的工作区），此时身份只从该目录自身字节算：
干净 checkout ⇒ 它自己的 `HEAD^{tree}`，有改动 ⇒ `workdir-<摘要>`，快照 ⇒ `dir-<摘要>`，
并且**必须同时给 `--label`** —— 不给就拒绝运行，绝不拿运行仓库的 HEAD 当对象 id 给别棵树背书。
不写 `check_crosscut.py` 是为了避开 9 个在跑的 PR 对同一文件的冲突（ADR VOCA-398 §4.3）。

判定分三层，编号不互相冒充：

| 层 | 编号 | 什么时候才有结论 |
|---|---|---|
| 静态前置 | `AC3-S` / `AC4-S` / `AC5-S1..S3` | 读源码就能判（入口在不在、文案在不在、兜底链齐不齐）。**只证明「有实现」，不等于验收判定** |
| 运行时判定 | `AC3-1` / `AC4-1` / `AC5-1..3` / `AC6-1..2` | 只有 `--device --exclusive-device` 才判；没设备一律 `SKIP`，写明**「运行时判定未取证」** |
| 署名链 | `PRE-0/1/2/3` | 只有传了 `--package` 才跑；没传每棵树显式 `SKIP`，免得读者以为跑过 |

```bash
python3 tools/verify/check_voca167.py --tree main                      # 主干
python3 tools/verify/check_voca167.py --tree fa57a07 --tree pr20       # 多棵树逐个出结论
python3 tools/verify/check_voca167.py --tree <目录> --label <名字>      # 目录输入必须署名
python3 tools/verify/check_voca167.py --tree <rev> \
    --package dist/ispeech-internal-v1.6.apk --package-sha256 <摘要>   # 带上被验安装包
python3 tools/verify/check_voca167.py --tree <rev> --device emulator-5554 --exclusive-device
python3 tools/verify/check_voca167.py --self-test                      # 不读仓库，验证断言本身
```

汇报读数时**连同参数一起报**（脚本会回显 `CMD:`）：没传 `--package` 就没有署名链，
没传 `--device` 就没有运行时判定 —— 少了参数的读数不能写成「全量跑过」。

要证明「运行时判定确实没取证」，用**按编号对账**的形式，期望值 `0`：

```bash
grep -Ec "^PASS: \[[^]]*\] (AC3-1|AC4-1|AC5-1|AC5-2|AC5-3|AC6-1|AC6-2)( |$)" 读数文件
```

别用 `grep -E "PASS: .*(AC3-1|AC4-1|AC5-[123]|AC6-[12])"` —— 静态前置的正文里就写着
「判定见 AC3-1」这类字样，同一份无设备读数它会数出 5 条「绿」，把未取证读成已取证。

| # | 断言 | 说明 |
|---|------|------|
| AC1-1 | 键数 | 文档写「工具栏（N 键）」必须等于该树 `toolbarKeys()` 解析出的键数 |
| AC1-2 | 「第 N 键」指位 | 按 `KeyAction.*` > `「」`内称呼 > 别名 > 键面 的顺序定指位对象，再比该树实际位置；解析不出/多义只 `WARN`，不猜 |
| AC1-3 | 键序 | 键名清单与反引号键序行逐位比对；个别称呼在该树解析不出时降级人工核对，但**错位就是红** |
| AC1-5 | 内嵌摘录 | `DOC_GLOBS` 里**任何** ``` 围栏块**与行内单反引号**中的 `KeyDef.fn(...)` 都逐字段比（键面 / `weight` / `iconRes`），不要求先写 `SoftKeyboardView.kt:起-止`；`SWITCH_IME` 无条件按工具栏比，其余按最近锚点定归属。**能解析出 `KeyAction.X` 且 X 在该树工具栏里存在的，字段不符一律 `FAIL`** —— 三条例外路径都咬人：① 摘录自称「数字页 / 符号页 / 候选条」，但该动作在该树只有工具栏这一处出处（`actions_outside_toolbar()` 现算）⇒ 回到工具栏逐字段比并 `FAIL`；② 整段没有锚点、归属判不出 ⇒ 不符 `FAIL`、巧合一致也只 `WARN`「不计绿」；③ `WARN` 只留给真歧义（X 不在该树工具栏 / 该动作源码里另有出处 / 解析不出 KeyAction），**不存在静默 `continue` 的通道**。没写行号标记的摘录额外 `WARN`：键面比过了，但「行号随主干腐烂」这一维本轮无判据 |
| AC1-6 | 权重 | 权重序列与「权重和」声明都按该树实际值算 |
| AC1-7 | 机检文案 | `tools/verify/check_*.py` 里硬编码的键面称呼必须与该树键面同源（注释不算声明；`def self_test(` 之后的反例夹具不算声明） |
| AC1-8 | 口径腐烂 | 文档承诺「不嵌源码摘录」的**那一节**里不许回潮摘录，回潮有两种形态**都计红**：① 内嵌 `KeyDef` 摘录；② 任何 ``` 围栏代码块 —— 只有信息串明显不是源码的（`bash`/`sh`/`shell`/`text`/`txt`/`console`/`mermaid`）放行，无语言标注的块计红（「这一段到底算不算源码摘录」不能留成可争辩的口子，只锚 `KeyDef` 时贴一段 `InputMethodPanel.kt` 就绕开了）。守卫**不绑文件名、也不绑措辞**：在比对范围（`DOC_GLOBS`）全部文档里用 `PROMISE_ANCHOR`（同义表述「不内嵌代码片段 / 不含源码摘录 / 只给符号引用…」都算）找出承诺，逐处检查其所在小节；**一处都定位不到 ⇒ `FAIL AC1-8 … 守卫失效`**（改词、整节删掉、搬去别的文档却没落地都算 —— 只锚五个字时这条编号会从读数里静默消失，等于没有守卫）。全绿时也留可见记录 `PASS … 守卫本次生效：<N> 处承诺（<文件>:<行>…）`，让人看得出守卫在跑还是没跑。承诺小节之外**不归本条**，谁来拦要认清楚：KeyDef 摘录由 AC1-5 逐字段比、`SoftKeyboardView.kt:起-止` 跨度由 AC1-5 比；其它文件的裸 `文件:行号` 引用与其它位置的围栏代码块**目前没有编号判据**（残留，别当整节有机检兜着） |
| AC2-1 | `<queries>` | `android.view.InputMethod` intent 必须在清单里 —— 缺陷 D（Android 11+ 包可见性裁掉 `enabledInputMethodList`）的根因门禁 |
| AC2-2/2-3 | 同源与截断 | 「共 N 个」与列表行同源；不允许 `take/drop/slice/filter` 截断 |
| AC2-4 | 滚动阈值 | 从面板源码符号链（`makeMeasureSpec` → 构造参数 → `dp(SYM)`）算出可视行数，据此把「≥6 条需滚动」标为**条件用例**。行距按取证设备实测（`DEVICE_DPI=440`、均值 `118.7px`）推得，换密度的设备报数必须写明「按 440dpi 取证设备」 |
| AC2-5/2-6 | 取列表 | `enabledInputMethodList` 存在且未被过滤 |
| AC2-8/2-9 | 分类计数 | 解析 `ImeListVisibility.kt` 的判据并移植到 Python 跑向量：被框架裁掉的项 ≠ 系统里就不存在 |
| AC2-D | 真机取证 | 行数 == `|ENABLED|`、「共 N 个」== `|ENABLED|`；行按 `InputMethodPanel.createRowView()` 写的 `contentDescription`（输入法名，当前项带「（当前）」）认，源码里没有 `ime-row:` / `ime_row` 这类标识。**「每个 id 都有行」只 `SKIP`** —— 面板行没有组件级 id 可对账，需产品侧加稳定标识后才能判。**仅在 `--exclusive-device` 时执行**，否则 `SKIP` |
| AC3-S / AC3-1 | 切走 | `S`：服务侧调了 `setInputMethod`。`1`：点行前后 `settings get secure default_input_method` 真的变了 —— 只有设备上取到才算 |
| AC4-S / AC4-1 | 失败兜底 | `S`：失败 → `showInputMethodPicker` → 「系统不允许切换输入法」链条齐备，并额外报出**归属基准**（`applicationId` 从被验树 `app/build.gradle.kts` 现取）。`1`：切换真失败时选择器或文案真出现了；两者都没有 = `FAIL`（静默失败）。选择器判据分两维，**不许互换**：**归属只做排除**（`_picker_up()` 先算本应用自己的包名集合 —— `applicationId` + 面板容器节点的包 + 挂着「打开系统输入法选择器」按钮 / 「共 N 个」计数的节点的包 —— 再只看非本应用节点），**命中只认选择器自己的内容特征**（`输入法选择` / `选择输入法` / `InputMethodMenu` / `Choose·Select input method`，落在 text / content-desc / resource-id / class 上）；`blob` 里不拼 `package=`，正则里也不许出现包名 —— `com.android.systemui` 的状态栏 / 导航栏、`com.android.settings` 的非选择器页在真机 dump 里常年在场，把包名当命中就是「点了没切走」洗成 `PASS AC4-1` + `PASS AC6-2`（第二次质检打回项 1）。包名缺失、归属不明的节点一律不算证据（宁可判不出兜底，也不给假绿）。**反向残留**：真机若由 `android` / IMLS 宿主渲染且标题文案不在上面这份清单里，会判不出兜底（假红，只拖门禁不放行错东西）；独占取证那一轮要现场记下 dump 里弹窗节点的**归属包名 + 标题文案原文**再决定是否补清单 |
| AC5-S1..3 / AC5-1..3 | 空态 | `S`：空态文案与「系统选择器」入口在源码里存在。`1`：`|ENABLED| = 1` 时显示「没有其他输入法」；`2`：读不到列表时的文案（无外部注入手段，常态 `SKIP`）；`3`：dump 里那颗选择器按钮 `clickable="true"` |
| AC6-1 / AC6-2 | E 类（EMUI·鸿蒙拦截） | `1`：`ro.build.hw_emui_api_level` / `ro.build.version.emui` / manufacturer·brand 命中；不命中只 `SKIP` 并写明需要 EMUI 真机。`2`：命中后看切换是否被拦截 + 兜底是否出现，被拦且无提示 = `FAIL`。非独占设备一律 `SKIP`；E 类真机栈归 VOCA-228 第 5 项 |
| PRE-0/1/2 | 被验对象署名 | 安装包字节的 sha256 与声称摘要、与该树 `dist/SHA256SUMS` 条目三者对齐；对不上就不许按这份清单谈结论 |
| PRE-3 | 目录输入署名 | `--tree` 指目录时，前缀里的 id 必须能追溯到该目录自身字节（或它自己的 checkout tree），不得是运行仓库 HEAD |

输出除 `PASS/FAIL/WARN` 外还有 `SKIP`：`SKIP` **不计入通过**，也不许在汇报里写成绿。
运行时判定在没有独占取证设备时**只能是 `SKIP`** —— 「代码里有这段字符串」不是验收判定。

## 局限（这些脚本覆盖不到的东西）

- **不能替代编译**：Kotlin 类型推断、泛型、签名匹配、import 缺失、Compose API
  兼容性等只有真实 `./gradlew :app:assembleDebug` 才能发现。本脚本只做文本级断言。
- **括号配平**：字符串模板 `${...}` 内部的嵌套引号/大括号未做专门处理；若出现
  `"${ '}' }"` 这类极端写法可能误判（当前代码库没有这种写法）。
- **`KeyboardLayouts` 结构测试是「表达式估算」**：通过识别 `rows(...)` /
  `letterKeys("...")` / `row(...)` / `digitKeys()` / `bottomRow()` 等构造式来推断键数，
  不是真正执行 Kotlin。若布局写法换成了脚本不认识的形式，会把该项标为 `FAIL`
  而非静默通过。
- **emoji 去重按字面字符串**比较（含变体选择符 VS16），不按 Unicode 码点归一化；
  即「同一个 emoji 用不同码点序列表示」这种情况检测不到，但本项目都是字面量。
- **资源引用检查只覆盖 `R.` 前缀的直接引用**，覆盖不到反射 / 字符串拼装的资源名。
- **`check_model_host.py` 只看到服务端响应**：它证明「源现在能交付正确的包」，
  不证明客户端能装、能用（那靠 VOCA-34 的单测与真机冒烟）；探测环境到源站的网络
  也可能与终端用户不同，因此定时探测需在构建机与办公网各跑一份对照。
- 脚本**不修改任何 Kotlin / XML 源码**，只读取与报告。

## 当前基线

最近一次运行（见上层汇报）：

- `check_static.py`：全绿（`SUMMARY: passed=6 failed=0 warned=0`，退出码 0）。
- `check_input_logic.py`：除 **EmojiData 跨分类重复 emoji** 外全绿
  （`😍` / `🥰` / `😘` 同时出现在「常用」与「情感」，见
  `app/src/main/java/com/ispeech/input/keyboard/EmojiData.kt:27-28` 与 `:50`），
  因此该项 `FAIL`、脚本退出码为 1，属**预期内的真实发现**（源码问题，交由开发修复）。

> 2026-11-09 复核：`check_input_logic.py` 实测 `SUMMARY: passed=38 failed=1`，失败项为
> 「只解析到 2 个静态页（期望 >= 4）」（脚本解析不了当前 `KeyboardLayouts.kt` 的写法）。
> 该失败在 VOCA-35 改动前就存在，与本 issue 无关，建议另开 issue 修解析或补用例。
