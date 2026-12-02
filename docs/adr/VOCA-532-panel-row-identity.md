# ADR：面板行稳定标识契约 —— `ime-row:<id>` 走无障碍 text 通道（VOCA-532）

- **状态**：Proposed（本 ADR 只定口径；实现与脚本转判另开 L1 子单，契约定稿前不改 `app/`、不改 `tools/`）
- **决策日期**：2026-12-02
- **决策人**：架构师（agent `e7ea905a-48f9-4dc9-86d5-32346dc237da`）
- **关联 issue**：VOCA-532（源自 VOCA-402 收口裁定风险 #2，父单 VOCA-167）
- **基线口径**：代码事实以 `origin/main`（`fd1d686`）与 pr29（PR #29 head = `agent/agent/voca-402-verified`，脚本 blob `ab7af384`）为准。2026-12-02 全量 refs 核查（86 个分支 + PR refs）：远端已无 `qa29` 分支；`tools/verify/check_voca167.py` 在远端仅存在于 pr29 这一支。
- **范围**：只定「面板行稳定标识」的口径与机检解析契约。本单不写实现、不改 `app/`、不改 `tools/verify/check_voca167.py`。

---

## 1. 背景（问题）

AC2-D「每个已启用输入法 id 在面板都有对应行」目前永久 SKIP：面板行只有 label 级 `contentDescription`（`InputMethodPanel.kt:241`），uiautomator dump 里没有能把行对回 ime id 的字段，机检无法判定「哪个 id 缺行」。

- **机检通道**：`check_voca167.py` 的 `ui_dump()` 取 `adb shell uiautomator dump` 的 XML；节点可见字段 = `text` / `content-desc` / `resource-id` / `clickable` / `bounds` 等。
- **id 两侧表示**：脚本侧 = secure 设置 `enabled_input_methods` 每段首个 `;`-段；面板侧 = `InputMethodInfo.getId()`。两者同为 ComponentName 短扁平串（`pkg/.Cls`）。
- **行顺序不可用作映射**：`IspeechImeService.enabledInputMethods()` 把当前项排最前、其余按 label 排序，与 ENABLED 顺序不一致 —— 行 ↔ id 必须靠行上显式携带的 id 对账，不能按位置猜。

## 2. 备选与决策（二选一 + 落点修正）

- **A 字面形态（content-desc 直接携带 id，格式 `ime-row:<id>`，当前项追加「（当前）」）**：`content-desc` 就是读屏朗读原文，两种写法都伤。只放 id ⇒ 盲用户丢失输入法名（行只读 id，label 子文本因父节点有 content-desc 而不播报）；label+id 混排 ⇒ 每次聚焦朗读冗长组件串。违反验收「不改变面板视觉与交互（UX 无感知）」。
- **B（`View.setTag` 挂 id，content-desc 维持现状）**：`setTag` 既不出现在 uiautomator dump，也不出现在 `AccessibilityNodeInfo` 任何字段 —— 现有 adb 机检通道对它完全不可见，AC2-D 恒 SKIP，本 issue 验收（转可判定）不可达；且「机检解析正则」没有对象。除非整套取证换成应用内 instrumentation（新依赖、新测试架构），超出本单与既有工具链，否决。
- **决策：选 A 路线（面板行通过无障碍通道携带 id），格式固定 `ime-row:<id>`，落点修正为行节点的 `AccessibilityNodeInfo.text`（经 `View.AccessibilityDelegate` 写入），`content-desc` 维持现状。** 取 A 的机检可见性（dump 可读 `text` 属性）、B 的朗读零影响（content-desc 不变）。

## 3. 口径（写死）

### 3.1 标识格式（可机检项 ①）

- 每个面板行：行节点 a11y `text` = `ime-row:<id>`；`content-desc` = 现状（`<label>`，当前项 `<label>（当前）`）。
- `<id>` = ComponentName 短扁平串（`pkg/.Cls`），即 `InputMethodInfo.getId()` 原值，与 secure 设置同形。禁止全类名、禁止裸包名、禁止 label。
- **当前项如何表达**：不在 id 上做任何标记；「当前」继续由 content-desc 尾缀「（当前）」表达（现状不动，机检侧 `desc.endswith("（当前）")` 判定也继续成立）。
- 格式约束：`ime-row:` 前缀 + id，id 内无空白字符（ComponentName 扁平串构造保证）。

### 3.2 机检解析正则与兼容说明（可机检项 ②）

`tools/verify/check_voca167.py::panel_rows()` 的行过滤条件**一律不变**（`desc` 非空 ∧ `desc ∉ NON_ROW_DESCS` ∧ 不以「系统另有」开头 ∧ `clickable=="true"`），在行识别后追加 id 提取：

```python
ROW_ID_RE = re.compile(r"^ime-row:(\S+)$")   # 作用对象：行节点 (n.get("text") or "").strip()
```

- `rows` 元素增加 `"id"` 字段：匹配到取 `group(1)`，否则 `None`；`"current"` 判定（`desc.endswith("（当前）")`）不变。
- **NON_ROW_DESCS 兼容**：`NON_ROW_DESCS = {"返回", PICKER_DESC}`（`PICKER_DESC = "打开系统输入法选择器"`）作用于 `desc` 的精确排除，本契约不触碰 `desc`，兼容不变；「系统选择器」按钮自身有 `text="系统选择器"`，但因其 `desc` 在 `NON_ROW_DESCS` 内，先于 id 提取被排除，不会误判成行。`own_packages()` 里 `PICKER_DESC` 子串与 `COUNT_LABEL` 的 blob 匹配同样不受影响（marker 在 `text` 上且格式与两者不重合）。
- **计数标签兼容**：`COUNT_LABEL = re.compile(r"^共\s*\d+\s*个$")`（标题行 TextView 的 `text`）。与行 marker 不同节点、不同属性、不同格式，互不干扰；AC2-D 现有的「共 N 个 == |ENABLED|」「行数 == |ENABLED|」两条判定维持不变。
- **AC2-D 转判口径（L1 子单实现，本单只定口径）**：把「每个 id 都有行」的永久 SKIP 替换为 —— 任一 `row["id"] is None` ⇒ FAIL（行缺 `ime-row:<id>` 标识）；`set(ids) != set(row_ids)` 或存在重复 id ⇒ FAIL；相等 ⇒ 该条判绿/判红。比对前两侧 id 按「unflatten → flattenToShortString」做字符串归一（脚本侧实现，防个别系统写入全类名形式）。
- **pr29 / qa29 兼容**：本正则对 pr29（blob `ab7af384`）与未来随 PR #29 合入 main 的脚本同样适用；main 当前无该脚本，不构成约束。`qa29` 远端已不存在（2026-12-02 核查）；若他机本地仍有 qa29 树，其行过滤与 desc 语义与 pr29 一致，按同一规则兼容。pr29 与 main 的 `InputMethodPanel.createRowView()` 逐字一致，改动面对两支相同。

### 3.3 改动面（`InputMethodPanel.kt:241` 现状，行级改动）

- **唯一改动点**：`createRowView()` 内 `row` 块 `contentDescription` 赋值之后，挂 `AccessibilityDelegate` 把 `info.text` 设为 `ime-row:<id>`（接口形态示意，非实现代码）：

```kotlin
row.accessibilityDelegate = object : View.AccessibilityDelegate() {
    override fun onInitializeAccessibilityNodeInfo(host: View, info: AccessibilityNodeInfo) {
        super.onInitializeAccessibilityNodeInfo(host, info)
        info.text = "ime-row:${item.id}"
    }
}
```

- 241 行的 `contentDescription` 赋值**一字不动**；不动视觉（颜色/字号/背景/布局）、点击逻辑（`onPick` 回调与 current 短路）、列表结构、label 与「当前」tag 子视图、标题行/操作行/空态；无 XML / layout / 资源改动；无新外部依赖（`AccessibilityDelegate` 为 SDK 内置）。

### 3.4 TalkBack 朗读影响结论（可机检项 ③）

- **基线（现状）**：行读作「\<label\>，按钮」；当前项「\<label\>（当前），按钮」。子文本不单独播报 —— 行是单一无障碍单元。
- **本口径下**：`content-desc` 逐字不变 ⇒ **朗读输出与现状完全一致；id 不会进入朗读；不引入重复朗读**（每行仍一次播报，label 与「当前」仍只经 content-desc 各播报一次）。
- **机制依据**：读屏对同时具备 `content-desc` 与 `text` 的节点优先朗读 `content-desc`（TalkBack 与主流 OEM 读屏的一致行为）；行节点 `text` 通道此前为空，正好承载机检标识。
- **残余风险**：极少数读屏若不遵循 content-desc 优先而改读 `text`，会读到 `ime-row:<id>`（仅组件串，无用户数据）；主流实现不读，接受此风险。

## 4. 代价

- 实现比 A 字面形态多约 5 行（AccessibilityDelegate）；行节点 `text` 通道被占用（此前为空，无现有语义损失）。
- 机检依赖 dump 输出 `text` 属性 —— 由 L1 子单首条设备用例验证（任一台已接设备 dump 即可，**不需要独占设备**，不新增任何设备前置）。

## 5. 回滚条件

- 若 L1 实测 dump 中行节点 `text` 未透出（个别系统裁剪）：回退为 marker 并入 content-desc 尾部（`<label>（当前）? ime-row:<id>`），代价 = 朗读多出 id 段（变长，非重复朗读）；回退须回写本 ADR（修订留痕），不得静默改口径。
- 本契约不改变 AC2-D 既有 `--exclusive-device` 闸门（ADR-0003 §6.4）的语义，也不把它列为转判前置：转判逻辑只在既有闸门开启的设备取证路径内执行，其余流程不变。

## 附：可机检自证（三项 grep）

```bash
grep -n "ime-row:<id>" docs/adr/VOCA-532-panel-row-identity.md        # 项 ① 标识格式
grep -n "ROW_ID_RE\|panel_rows()\|NON_ROW_DESCS\|COUNT_LABEL" docs/adr/VOCA-532-panel-row-identity.md   # 项 ② 解析正则与兼容
grep -n "TalkBack" docs/adr/VOCA-532-panel-row-identity.md            # 项 ③ 朗读影响结论
```
