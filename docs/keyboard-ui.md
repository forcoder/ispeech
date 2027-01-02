# 键盘界面规格（对齐搜狗五笔默认皮肤）

本文记录 26 键键盘的键面尺寸 / 配色 / 换行键设计，以及这些数值的来源。
所有数字都是**同一台真机上的像素实测**，不是估算：改键盘外观时先对着这张表量，别凭感觉调。

## 1. 取证环境

| 项 | 值 |
| --- | --- |
| 设备 | 华为 ALN-AL00（FMR0224913042917），1260 × 2720 px，density 520dpi（≈3.25x），fontScale 1.15 |
| 对照 | 搜狗输入法 Android 版（`com.sohu.inputmethod.sogou`，默认皮肤） |
| 取样 | `adb exec-out screencap -p` 截图 → PIL 逐像素找键位带 / 字形 bbox / 填充色 |
| 复现 | `scratch` 下的远程构建脚本装机后，在系统备忘录新建页截图（见 `docs/v1.5-verify-log.md`） |

`sp → px` 换算：`px = sp × 1.15 × 3.25`（本机）；`dp → px`：`px = dp × 3.25`。

## 2. 改前 / 改后 / 搜狗对照

| 项 | 搜狗实测 | 改前 | 改后 |
| --- | --- | --- | --- |
| 字母键字形高 | 48–53 px | 63–77 px | **49–50 px** |
| 字母字号 | ≈18 sp | 23 sp | **18 sp** |
| 键面右上角提示字号 | 21 px 高（≈8 sp） | 35 px（11 sp） | **22 px（8 sp）** |
| 功能键底色 | `#C6C9D2` | `#CDD1D8` | **`#C9CDD5`** |
| 键间距 | 6–7 px | 8 px（4 dp 边距） | **6 px（3 dp 边距）** |
| 键帽圆角 | ≈12 px | ≈30 px（10 dp） | **≈12 px（6 dp）** |
| 键盘底色 | 纵向渐变 `#F2F3F6` → `#D6D8E0` | 纯色 `#F2F3F5` | **纵向渐变 `#F4F5F8` → `#E3E6EC`** |
| 回车键 | 灰底 `#C6C9D2` + 99 × 48 px 箭头 | 纯蓝 `#4C7DF0` + 120 × 61 px 白字 | **浅蓝渐变胶囊 + 34 × 28 px 箭头 + 79 × 37 px 小字** |

字母页底行（`符 / 123 / ，/ 空格 / 。/ 中英 / 换行`）按搜狗实测宽度比例定权重，
改后实测 155 / 145 / 96 / 317 / 97 / 141 / 175 px，搜狗 169 / 134 / 102 / 309 / 102 / 134 / 168 px。

## 3. 字号（`SoftKeyboardView.keyTextSize`）

```
26 键布局（LETTER / NUMBER / SYMBOL 页）
  LETTER  18sp（weight > 1.4f 的长文案键 15sp）
  PUNCT   16sp
  SPECIAL / ACCENT / PRIMARY / DANGER  15sp
  SPACE   13sp
九宫格布局（T9）沿用旧字号，不跟着 26 键一起收：
  LETTER  23sp（weight > 1.4f 的颜文字 18sp）
  PUNCT   20sp / SPECIAL 18sp / SPACE 16sp
```

- **为什么是 18sp**：搜狗字母字形 48–53 px ≈ 18 sp；23 sp 在 98 px 宽的键里只剩 2.5 dp 侧边，
  字几乎顶满键面，这是「字母太大」的直接来源。
- **九宫格为什么不动**：T9 键宽是 26 键字母键的 2–3 倍，同样字号不会显得拥挤；一起收反而显空。
- 长按预览浮层（`showPreview`）与备选条字号同步降一档（22 → 20 / 20 → 18），否则预览比键面字还大。

## 4. 「换行」键

`SoftKeyboardView.buildEnterKey` 单独渲染，两种形态：

| 形态 | 用在 | 键面 |
| --- | --- | --- |
| 文案键 | 26 键字母页 / 数字页（`KeyDef` label = `换行`） | `↵` 图标 15 dp + 「换行」小字 11 sp |
| 字形键 | 九宫格 / 标点 / 颜文字底行（label = `↵`） | 只有 `↵` 图标 24 dp |

底色（`enterKeySelector`）：纵向渐变 `#EFF4FF → #E1EAFE`、1 dp 描边 `#C5D7F8`、按下 `#E4EDFF → #D3E1FA`；
主色 `#2E5FD8` 只用在图标 / 文字 / 描边上。

- 旧版是整块 `#4C7DF0` + 18 sp 粗体白字：134 px 宽的键里字面占 120 px（左右各 2.5 dp），
  且这是键盘上唯一的深色大色块，比字母键还抢眼。
- 搜狗的回车键其实是**灰键 + 大箭头**（无文字）。完全照搬会丢掉「换行」这两个字，
  所以保留小字标签、把主色收进描边和图标：既一眼能认出是主操作，又不压过字母键。
- 九宫格页如果也画「图标 + 文字」，会出现两个箭头（label 本身就是 `↵`），
  且 `↵` 当文字渲染在 300 px 宽的键里只有 26 px，比相邻的 `⌫`（66 × 46）`☺`（72 × 67）小一大截。

## 5. 其他一起调整的细节

- **字母页第 2 行居中**：`asdfghjkl` 只有 9 键，旧版每键比上下行宽 8 px、整行左对齐，行间错位；
  现在左右各补半个空位（`LETTER_ROW_UNITS = 10f`），三行按同一栅格对齐（搜狗同款）。
- **底行功能键底色**：旧版按 action 白名单猜「是不是工具栏键」，把底行的 `符`（LAYOUT→SYMBOL）
  和 `中/英`（MODE_SWITCH）误画成透明；现在由 `createKey(inToolbar)` 显式传参，只有真工具栏键才是透明底。
- **工具栏按下反馈**：工具栏键无实体键底，补了一层 `#E1E5EC` 的按下态（之前只有选中态）。
- **空格键文案**：搜狗空格键无文字；这里保留「空格」但用弱化灰 `#7C838D` + 13 sp。

## 6. 改动落点

| 文件 | 内容 |
| --- | --- |
| `app/src/main/java/com/ispeech/input/SoftKeyboardView.kt` | 调色板 / 尺寸常量、`keyTextSize`、`buildRow` 补位、`createKey(inToolbar)`、`buildEnterKey`、`enterKeySelector` |
| `app/src/main/java/com/ispeech/input/keyboard/KeyboardLayouts.kt` | 字母页底行权重（`符` / 空格 / `中/英` / `换行`） |
| `app/src/main/res/drawable/ic_enter.xml` | 回车箭头（矢量，运行时着色） |
| `tools/verify/check_keyboard_ui.py` | 把上面两行的取值写成静态断言（字号 / `keyMargin` / `keyRadius` / `LETTER_ROW_UNITS` / 底行权重 / 换行键图标接线） |

改完跑 `python3 tools/verify/check_*.py`（纯静态解析源码），再按 `README` 的远端构建流程装机目检。

断言为什么必须存在：本单的键面规格 11-10 合进 main（`0a53ab5`）后，11-14 被 `07214d6` 用一条陈旧分支的
`SoftKeyboardView.kt` 整体覆盖，字母回到 21sp、键间距回到 4dp、圆角回到 10dp、`LETTER_ROW_UNITS` 直接消失；
11-14 那轮挂着「UI 恢复」名字的提交只改了 `setMargins(dpInt(keyMargin))` 这类**引用点**，没动**取值**，
所以回退在 main 上又静默存在了一段时间。改取值的人不会顺手记得改文档，改文档的人也不会知道取值被动过 ——
只有断言能区分「规格」和「曾经是规格」。校验它有效：把 `keyTextSize` 非 T9 分支的 `else -> 18f` 改成 `21f`，
`check_keyboard_ui.py` 必须 FAIL。


---

## 7. VOCA-1052（2027-01-02，v5）：字母/数字独立页、大键位与切换入口

> 本文件 §1–§6 记录的是 VOCA-30 的 26 键观感；本节是 VOCA-1052 的交付约束，**实现前请以本节为准**。
> 完整用户流程、状态矩阵、可访问性清单与验证计划见 `docs/keyboard-layout-1052.md`（ux 交付件，v5）。
> 实现角色：前端工程师；视觉令牌：UI设计师。

### 7.1 布局硬约束

| 项 | 规格 | 验收判据 |
|---|---|---|
| 字母页 | 26 键 + 底行 7 键，固定 4 行；底行 `符 | 123 | ， | 空格 | 。 | 中/英 | 换行`，权重 **1.65 / 1.40 / 1.00 / 3.00 / 1.00 / 1.40 / 1.65**（合计 11.10）；字母键面**默认小写、Shift/Caps 时大写**（沿用现状 `keyLabel()`） | 截图 / 布局数据 |
| 数字页 | 独立页、固定 4 行、键数 `[5,5,5,6]`：`1–5` / `6–0` 两行大数字键（各 5 键等宽），第 3 行 `- / ( ) ⌫`，底行 `ABC | #+= | 9键 | 中/英 | 空格 | 换行`；原 `: ; ¥ @ " , . ? ! '` 10 个移入符号页第 2 页（常用符号），不删 | 布局数据 + 截图 |
| 符号页 | **8 列 × 3 行/页 = 24 格**，共 **13 页**；底行 `123 | ABC | 中/英 | 空格 | ↵`（5 键，权重 1.5/1.5/1.4/3.0/1.5）；按组分页、短页用透明禁用占位格补齐；可点键共 **214**（不删资产）；逐页见 `docs/keyboard-layout-1052.md` §3.2 表 | `check_t9.py` + 断言 |
| 表情页 | **8 列 × 3 行 = 24 格/页**；8 分类各 36 个 → 每类 2 页（24+12，短页 12 个占位格），共 **16 页**，标题 `分类名 1/2`、`分类名 2/2`；底行 `ABC|123|空格|⌫|↵` 权重 1.5/1.5/4.0/1.5/1.5；颜文字 **3 列 × 3 行 = 9 格/页**，7 类各 2 页（16/15/14/14/14/14/16 → 9+余），共 **14 页**，标题 `颜·X 1/2`…；符号 13 页与颜文字/表情页底行分别统一为 `123|ABC|中/英|空格|↵` 与 `ABC|123|空格|⌫|↵`；表情布局总 **30 页**，颜文字首页下标 16 | 布局数据 |
| T9 页 | `digitPage`/`punctuationPage`/`DIGIT_GRID` 不改（4 行结构与键位不扩范围；`T9Layouts` 仅改追加页 `moreSymbolPages`/`kaomojiPages` 的底行、分页与标题）；T9 两页 `pageCount=2>1`，候选条页码指示显示 `九宫格 1/2` / `标点 2/2`，点击与 `1` 键均循环切页；回字母页路径写死：点 `*` / `#` / `☺` 任一 → 底行 `ABC`（T9 无直达 ABC 键） | `check_t9.py` |
| 键盘总高 | 所有布局 3 内容行 + 底行 = 4 行键区，切换总高差 ≤2dp；手机 387.7×836.9dp 屏 64dp 档总高 364dp ≈ **43.5%**（56dp 档 39.7%、72dp 档 47.3%）；候选条恒高 44dp（根 padding 4+4+子控件内容高 36dp；页码显隐/候选/授权按钮不改变高度） | `dumpsys window displays` + 截图逐带量 |
| chrome | 候选条 44dp（基准字号，根 padding 4+4 + 内容 36dp）、工具栏 44dp、无额外间距 = **88dp**；键盘布局页页码并入候选条，不单独占 22dp 页条；候选列表为连续横向滚动，不设候选翻页器/齿轮 | 代码常量 + 截图 |

### 7.2 键面尺寸与热区

| 项 | 规格 |
|---|---|
| 键高档位 | **56 / 64 / 72dp，默认 64dp**（唯一出处 `KeyboardSize.DEFAULT_HEIGHT_DP = DEFAULT.heightDp`，`DEFAULT = STANDARD`） |
| 边距 | `keyMargin = 2dp`（四边），行左右 `ROW_PADDING_DP = 2dp`，行高 = 键高 + 4dp；`keyRadius = 6` 不变 |
| 26 键字母键 | 宽 = (屏宽 − 2×2dp − 10×2×2dp) / 10：387.7dp 屏 ≈ **34.4dp**、360dp ≈31.6dp、412dp ≈36.8dp；高 56/64/72dp |
| 数字/符号/表情大键 | 数字 5 列 387.7dp 屏 ≈ **72.7dp**；符号/表情 8 列 ≈ **44.0dp**（360dp 屏 40.5dp）；颜文字 3 列 ≈123.9dp；高 64dp |
| 底行 | 387.7dp 屏：`符`/`换行`≈52.9dp、`123`/`中/英`≈44.9dp、空格≈96.1dp、`，`/`。`≈32.0dp（明确例外，见 §7.4）；数字页底行 6 键 48.4–103.8dp；候选条页码指示热区 ≥44×44dp（View 36dp+上下 TouchDelegate 4+4） |
| 工具栏 | 8 键权重全 1.0、高 **44dp**、最小宽 **`TOOLBAR_KEY_MIN_WIDTH_DP = 44dp`**、外层左右 padding 2dp、键左右 margin 1dp 上下 0；387.7dp 屏 ≈46.0×44dp，放不下（<约 372dp）横滑不换行不压缩 |
| 字号 | 沿用 VOCA-30 档位（字母 18sp / 标点 16sp / 功能 15sp / 空格 13sp / T9 保持旧档），字放大后不裁切 |

### 7.2.1 候选条（`CandidateView.kt` + `candidate_view.xml`）

- **高度预算（硬约束）**：`candidate_view.xml` 根 `minHeight=44dp`、`paddingTop/Bottom=4dp`；**全部直接子控件默认字体下内容/布局高 ≤36dp（`layout_height=36dp`），不得设 `minHeight=44dp` 或 >36dp 的 minHeight**——**必改既有 `candidate_scroll` `minHeight=38dp`（改 `layout_height=36dp`/移除，否则 4+38+4=46dp）与 `candidate_mic_action` `minHeight=44dp`（改 36dp）**；候选条实际高恒 4+36+4=**44dp**（font_scale 放大按状态23允许增高）；页码/麦克风按钮热区 ≥44×44dp 由上下各 4dp `TouchDelegate` 外扩到候选条 padding，不占布局高。
- 组成：`candidate_code` 组合码 | `candidate_scroll` 候选连续横向滚动（weight=1，**无候选翻页器/箭头/齿轮**） | `candidate_page_indicator` 键盘布局页码（`pageCount>1` 全部显示：符号 `符号 1/13`、表情/颜文字 `表情 1/30`、**T9 `九宫格 1/2` / `标点 2/2`**；单页字母/数字 GONE；宽 ≥44dp、内容高 36dp、点击 `movePage(1)` 循环翻页，`contentDescription` 为「{标题}第 N 页，共 M 页，点按下一页」） | `candidate_mic_action` 麦克风授权按钮（仅未授权提示，保持兄弟控件，内容高/布局高 36dp、移除 minHeight=44dp，热区由上下各 4dp TouchDelegate 外扩到 ≥44dp）。
- 齿轮只在工具栏第 8 键 ⚙，候选条不出现齿轮；候选条右侧页码仅表示键盘布局页，不表示候选翻页。
- 接线：`SoftKeyboardView` 暴露 `pageInfo()`（title、1 起页码、总页数，含 T9 九宫格/标点 2 页）+ `onPageChanged` 回调（`setLayout`/`movePage`/`rebuild` 后触发）→ `IspeechImeService` 调 `CandidateView.showPageIndicator(title, index, total)`（或并入 `update` 入参）；`CandidateView.onPageIndicatorClicked` → `softKeyboard?.movePage(1)`。`candidate_scroll` 为 `layout_weight=1`、`layout_height=36dp`（移除 minHeight=38dp），页码/麦克风按钮为固定宽兄弟控件，不重叠不遮挡；TalkBack 下候选仍连续滚动、页码按钮可聚焦可点。

### 7.3 工具栏与切换入口（基线，只增不减）

工具栏 **8 键**：`⌨ 输入法 | 五笔/拼音（显示当前方案，点击切换并落盘）| ☺ 表情 | 短语 | 剪贴 | AI | 🎤 语音 | ⚙ 设置`。
移除 PR #81 中与字母页底行重复的工具栏「符」；字母页 `符` → 符号1页，数字页 `#+=` → 符号1页，数字页 `9键` → 九宫格，`ABC` → 字母页；底行「中/英」键切中英文（**术语**：代码/文档统称「中/英」键 `KeyAction.MODE_SWITCH`；键面五笔态显示「中/英」、拼音态显示「拼/英」，英文态沿用现有 `modeSwitchLabel()`，不另行改文案）。
英文态点方案键：回到已保存中文方案（`SchemeSwitchPolicy` 语义）；落盘失败回滚键面并提示。

### 7.4 无障碍（实现必带）

- 图标键补 `contentDescription`：`⌫`→「删除」、`⚙`→「设置」、`⇧`→「大写」三态（关闭/开启/锁定）、`⌨`→「切换输入法」、`☺`→「表情」、`🎤`→「语音输入」；方案键与「中/英」朗读「当前状态 + 点按动作」；占位格不进入无障碍树、不可点、不聚焦。
- 中/英、方案、Shift 的当前态不得只靠颜色：配文字/加粗/下划线或图标变化。
- TalkBack 开启时候选条仍为连续横向滚动（无候选翻页）；键盘布局翻页用候选条 `candidate_page_indicator` 按钮（可聚焦、可点击、可朗读）；字号 `font_scale=2.0` 下不裁切、不重叠（长文案键可缩到 ≥12sp）；仍保持 4 行。
- **触控**：WCAG 2.2 AA（2.5.8）下限 24×24dp，全部键面高于它；明确例外 `，`/`。` 权重 1.0 → 387.7dp 屏约 32.0dp 宽 × 64dp 高（360dp 屏约 29.6dp；搜狗同机实测 102px≈31.4dp，再宽会挤压空格），仍 >24dp 且整键高 64dp。
- **对比度（当前不达标，必交 UI 出令牌后前端接入；所有彩色字/首选/组合码必须按实际合成底色复算，透明叠底先合成再算）**：hint `#A2A8B2` on `#FFFFFF` **2.39:1**（`SoftKeyboardView.kt:132`）；空格弱化字 `#7C838D` on 白 **3.83:1**；ACCENT `#4C7DF0` 文字（工具栏 AI/短语/语音、T9 `中/英`，`SoftKeyboardView.kt:128/946`）on 白 **3.82:1**、on 键盘渐变 `#F4F5F8→#E3E6EC` **3.50–3.05:1**、按下底 `#DDE4EF` **2.99:1**；候选首选 `#5B6CFF` on 实际 20% 叠底 `#D5DAF9`（`ALPHA_ITEM_BG=51`，`CandidateView.kt:200/259`）**3.02:1**（不是 3.82）；候选组合码 `#5B6CFF` on 15% 叠底 `#DDE1F8`（`ALPHA_CODE_BG=38`，`:71/258`）**3.22:1**；候选数字角标白字 on `#5B6CFF` **4.17:1**（9sp）。已达标：键面正文 `#14171C` on 白 17.96:1 / on `#C9CDD5` 11.27:1；候选正文 `#222222` on `#F4F5F7` 14.58:1；授权按钮 `#1A1A1A` on 合成 `#DEDFE0`（26/255，浮点/量化 13.01–13.04，约 13.04:1）；换行主色 `#2E5FD8` on `#EFF4FF` 5.09:1。UI 令牌参考：hint/空格 `#6B7280`（on 白 4.83:1）或 `#5F6670`（5.80:1）；候选首选/组合码 `#3E4CC2`（on `#D5DAF9` 5.05:1、on `#DDE1F8` 5.37:1、白字 on `#3E4CC2` 6.96:1）或改不透明高亮底 `#E4E8FF` + `#4657D6`（4.81:1）；角标底 `#3E4CC2`（白字 6.96:1）；ACCENT 文字 `#2B55C7`（on 白 6.51:1、渐变 5.97–5.21:1、按下底 5.09:1）。
- **深色主题范围外**：键盘与候选条当前 Light-only（颜色硬编码浅色），设置页深色仅影响 Compose 界面；本单不要求深色键盘，另立 issue。

### 7.5 高度档位 schema 迁移与断言清单

- `KeyboardSize`：`COMPACT("紧凑", 56)`、`STANDARD("标准", 64)`、`TALL("加高", 72)`，`DEFAULT = STANDARD`，`DEFAULT_HEIGHT_DP = DEFAULT.heightDp`；`KeyboardSettings.keyHeightDp` 默认引用它；`SettingsStore.keyboardSettingsFlow` 读盘默认由 `52` 改 `KeyboardSize.DEFAULT_HEIGHT_DP`。
- **持久化旧值迁移（schema 版本）**：新增 DataStore int key `key_height_schema`（默认 0）。`raw==null` → 64 并写 schema=1；`schema=0` 按旧档位映射 `46→56`（main 紧凑）、`48→56`（PR #81 紧凑）、`52→64`（main 标准）、`56→64`（PR #81 标准，避免标准变紧凑）、`58→72`（main 加高）、`64→72`（PR #81 加高），写回 `key_height_dp=映射值` 且 `key_height_schema=1`；`schema≥1` 时 `56/64/72` 原样保留；其它数值按最近档位（≤55→56、57–68→64、≥69→72）写回；`normalizeKeyHeightDp` 写侧保持 clamp 40..72；设置页标签 紧凑/标准/加高 ↔ 56/64/72。PR #81 已装过 ALN-AL00 真机与 SIT（vc5/1.5），其 48/56/64 必须走此迁移。**写路径**：`setKeyHeightDp` 同一 `editSettings` 事务必须同时写 `KEY_KEY_HEIGHT_DP = normalizeKeyHeightDp(heightDp)` 与 `KEY_KEY_HEIGHT_SCHEMA = 1`（并补单测），否则用户选档后 schema 仍 0、下次启动会被再迁移。
- 同步断言：`check_keyboard_ui.py`（`EXPECTED_MARGIN_DP` 3→2、底行权重与 `符` 1.65/`123` 1.40、新增 `ROW_PADDING_DP=2`/工具栏 44、高度档位 56/64/72 默认 64 与 schema 迁移（`key_height_schema`、6 条旧值映射、schema≥1 保留、`setKeyHeightDp` 同步写 schema=1））；`check_t9.py`（`EXPECTED_KEY_ACTIONS` 加 `TOGGLE_CHINESE`、`EXPECTED_TOOLBAR_LABELS = ["⌨","五笔","☺","短语","剪贴","AI","🎤","⚙"]`、工具栏 8 键/最小宽 44/高 44、数字页 `[5,5,5,6]` 与两行 5 键、页数改为符号 13 / 表情总 30 / 颜文字首页 16 / 数学首页 4、颜文字 2 页标题、`T9Layouts` 追加页分页规则与统一底行）；`check_input_logic.py`（`bottomRow` 4→5、符号页解析按新实现、表情 24+12 与颜文字 9/页）；`check_crosscut.py`/`check_static.py` 复跑至全绿。详见 `docs/keyboard-layout-1052.md` §8.2。 **修改 `check_crosscut.py:1044` 既有 mic 断言**（`android:minHeight="44dp"` in mic → 改校验 mic 去 minHeight=44dp + `layout_height=36dp` + TouchDelegate 外扩热区 ≥44dp；保留兄弟/回调断言）；新增 `candidate_view.xml` 断言（`candidate_page_indicator` 位于 `candidate_scroll` 与 `candidate_mic_action` 之间、`layout_height=36dp`/`minWidth≥44dp`、**任意直接子控件 minHeight ≤36dp（含 candidate_scroll 无 38dp、candidate_mic_action 无 44dp）**、根 padding 4+4 候选条恒 44dp），`CandidateView.kt` 断言（页码回调/`pageCount>1` 显示含 T9 `九宫格 1/2`/`标点 2/2`、`pageCount<=1` GONE/无候选翻页器与齿轮、TouchDelegate 外扩 4dp），`SoftKeyboardView`/`IspeechImeService` 页码回调接线断言；字母 `keyLabel()` 默认小写断言；候选令牌换色按 §7.4 复算。

### 7.6 现状对照与交接

- 2027-01-02 真机 `MRR-W29`（serial `UDTGK22212000004`，1600×2560 @400dpi，font_scale 1.0）实采：已装 `com.ispeech.ime` 为 **vc13 / 1.6（2026-12-09 旧包）**，默认输入法为华为输入法。**历史装机更正**：据 issue 评论 `01a2cedf`/`01a2cc52`，PR #81（`c0b3542`，vc5/1.5）曾装到真机 ALN-AL00（`FMR0224913042917`）与 SIT 模拟器，今天这台 MRR-W29 未装；因此其 48/56/64 持久化值必须走 §7.5 schema 迁移。用户「键要大/参考搜狗五笔」的反馈针对今天 MRR-W29 旧包观感。
- 待前端：按 §7.1–§7.5 改 `KeyboardLayouts.kt` / `SoftKeyboardView.kt` / `CandidateView.kt` / `candidate_view.xml` / `KeyDef.kt` / `InputMode.kt` / `IspeechImeService.kt` / `KeyboardSettings.kt` / `SettingsStore.kt`，并同步 `check_keyboard_ui.py` / `check_t9.py` / `check_input_logic.py` / `check_crosscut.py` 与本文件（含 `T9Layouts.moreSymbolPages()`/`kaomojiPages()` 的底行、分页与标题变更）；改动后真机装机复测并把实测键宽/总高回填本文件与 `docs/keyboard-layout-1052.md` §7.4。
- 不在本单：VOCA-1051 浏览器回车「前往/搜索」；输入引擎/词库/云端接口；设置页数据结构（除高度档位与 schema 迁移）；T9 两页键位；字母键面大小写行为（沿用默认小写）；候选条翻页器/齿轮（保持现状不加）；深色键盘主题。
