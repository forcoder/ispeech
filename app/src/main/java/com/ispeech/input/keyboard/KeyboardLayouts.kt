package com.ispeech.input.keyboard

import com.ispeech.R

/**
 * 内置键盘布局：字母 / 数字 / 符号 / 表情 / 九宫格（T9）。
 *
 * 这里只描述「键位长什么样」（键面文字、输出字符、宽度、长按候选），不含任何行为逻辑；
 * 按键语义由宿主按 [KeyDef.action] 分发。所有方法都是无状态纯函数，可反复调用、方便预览。
 *
 * 九宫格键位在 [T9Layouts]；符号页末尾追加「更多符号」、表情页末尾追加「颜文字」，
 * 追加位置必须保持在末尾，因为 [T9Layouts.moreSymbolFirstPage] / [T9Layouts.kaomojiFirstPage]
 * 靠「总页数 - 本组页数」反推首页下标。
 */
object KeyboardLayouts {

    /** 表情页每行表情个数 */
    private const val EMOJI_PER_ROW = 8

    // ── 构造辅助 ──

    private fun rows(vararg rows: List<KeyDef>): List<List<KeyDef>> = rows.toList()

    private fun row(vararg keys: KeyDef): List<KeyDef> = keys.toList()

    /** 字母键：output 为小写字母，键面用大写；[hints] 为键面顶部的数字 / 符号提示（搜狗风格）。 */
    private fun letterKeys(letters: String, hints: String = ""): List<KeyDef> =
        letters.mapIndexed { index, c ->
            KeyDef.char(
                output = c.toString(),
                label = c.uppercaseChar().toString(),
                hint = hints.getOrNull(index)?.toString().orEmpty(),
            )
        }

    /** 单个数字键：长按弹出全角 / 带圈 / 括号形式。 */
    private fun digitKey(digit: String): KeyDef =
        KeyDef.char(output = digit, label = digit, alt = digitAlt(digit))

    /** 切到数字页的 `123` 键。 */
    private fun numberSwitchKey(): KeyDef =
        KeyDef.fn(KeyAction.LAYOUT, "123", 1.5f, KeyStyle.SPECIAL, KeyboardLayoutKind.NUMBER)

    /** 切到字母页的 `ABC` 键。 */
    private fun letterSwitchKey(): KeyDef =
        KeyDef.fn(KeyAction.LAYOUT, "ABC", 1.5f, KeyStyle.SPECIAL, KeyboardLayoutKind.LETTER)

    /** 切到符号页的 `符` 键（搜狗五笔字母页底行最左）。 */
    private fun symbolSwitchKey(): KeyDef =
        KeyDef.fn(KeyAction.LAYOUT, "符", 1.6f, KeyStyle.SPECIAL, KeyboardLayoutKind.SYMBOL)

    /**
     * 切到九宫格（T9）的 `9键` 键。
     *
     * 单独放在数字页底行，和 `ABC` / 空格 / `↵` 并排 —— 这样不动数字页任何一个数字键，
     * 也不占工具栏（工具栏留给「输入法 / 符号 / 表情 / 短语 / 剪贴 / AI / 设置」7 键；
     * 中英切换由字母页左下角 Shift 键承担，见 `SoftKeyboardView.createKey`）。
     */
    private fun t9SwitchKey(): KeyDef =
        KeyDef.fn(KeyAction.LAYOUT, "9键", 1.5f, KeyStyle.SPECIAL, KeyboardLayoutKind.T9)

    /** 空格键。 */
    private fun spaceKey(weight: Float = 4f): KeyDef =
        KeyDef.fn(KeyAction.SPACE, "空格", weight, KeyStyle.SPACE)

    /** 回车 / 换行键（搜狗五笔底行最右，键面文案为「换行」）。 */
    private fun enterKey(weight: Float = 1.5f): KeyDef =
        KeyDef.fn(KeyAction.ENTER, "换行", weight, KeyStyle.PRIMARY)

    /** 退格键。 */
    private fun backspaceKey(weight: Float = 1.5f): KeyDef =
        KeyDef.fn(KeyAction.BACKSPACE, "⌫", weight, KeyStyle.SPECIAL)

    /** 数字 / 符号页共用的底行：123 | ABC | 中/英 | 空格 | ↵（切换入口对齐搜狗） */
    private fun bottomRow(): List<KeyDef> = row(
        numberSwitchKey(),
        letterSwitchKey(),
        KeyDef.fn(KeyAction.MODE_SWITCH, "中/英", 1.45f, KeyStyle.SPECIAL),
        spaceKey(),
        enterKey(),
    )

    // ── 字母页 ──

    /**
     * 中文态字母页：第 4 行标点为全角中文标点，
     * 实际上屏由标点设置决定（见 `com.ispeech.data.PunctuationConverter`）。
     *
     * `,` / `.` 长按候选为全角中文标点（搜狗五笔习惯），长按项直接上屏、不再转换。
     */
    fun letterZh(): KeyboardPage = letterPage(
        "字母", ",", ".", "，", "。",
        commaAlt = listOf("、", "；", "：", "？", "！"),
        periodAlt = listOf("…", "—", "《", "》", "【", "】"),
    )

    /**
     * 英文态字母页：第 4 行标点用半角逗号 / 句点。
     *
     * `,` / `.` 长按候选为半角符号，长按项直接上屏、不再转换。
     */
    fun letterEn(): KeyboardPage = letterPage(
        "英文", ",", ".", ",", ".",
        commaAlt = listOf(";", ":", "?", "!"),
        periodAlt = listOf("'", "\"", "…", "-"),
    )

    /**
     * 构造字母页。底行照搬搜狗五笔 26 键：`符` / `123` / `，` / 空格 / `。` / `中/英` / `换行`。
     *
     * 底行各键的宽度权重按同一台真机上搜狗底行的实测像素比例取值（实测 1260px 屏：
     * 符 169 / 123 134 / ，102 / 空格 309 / 。102 / 中英 134 / 换行 168）：
     * `符` 在搜狗侧是宽键（1.66 单位），旧版写成 1f 后比 `123` 还窄，底行看着一头重一头轻。
     *
     * @param commaAlt `,` 键长按候选（直接上屏，不经过中文标点转换）
     * @param periodAlt `.` 键长按候选（同上）
     */
    private fun letterPage(
        title: String,
        commaOutput: String,
        periodOutput: String,
        commaLabel: String,
        periodLabel: String,
        commaAlt: List<String>,
        periodAlt: List<String>,
    ): KeyboardPage = KeyboardPage(
        title = title,
        rows = rows(
            letterKeys("qwertyuiop", "1234567890"),
            letterKeys("asdfghjkl", "~!@#%“”*?"),
            row(KeyDef.fn(KeyAction.SHIFT, "⇧", 1.5f)) +
                letterKeys("zxcvbnm", "()-—:;") +
                row(backspaceKey()),
            listOf(
                symbolSwitchKey(),
                numberSwitchKey(),
                KeyDef.punct(commaOutput, commaLabel, commaAlt, 1f),
                spaceKey(3.3f),
                KeyDef.punct(periodOutput, periodLabel, periodAlt, 1f),
                KeyDef.fn(KeyAction.MODE_SWITCH, "中/英", 1.45f, KeyStyle.SPECIAL),
                enterKey(1.8f),
            ),
        ),
    )

    // ── 数字页 ──

    /**
     * 数字页（VOCA-1052：数字键单独成页、每键尽量大）。
     *
     * 第 1/2 行各 5 个数字键（键宽约 26 键字母键的 2 倍，不再挤 10 列），
     * 第 3/4 行放常用符号与退格，底行 `ABC / #+= / 9键 / 中/英 / 空格 / ↵`；
     * 标点 `, . ? ! '` 移入符号1 页（`#+=` 一键可达），数字页保持 5 行、键面更大。
     * 所有数字键保留长按全角 / 带圈 / 括号候选。
     */
    fun numbers(): KeyboardPage = KeyboardPage(
        title = "数字",
        rows = rows(
            row(
                digitKey("1"),
                digitKey("2"),
                digitKey("3"),
                digitKey("4"),
                digitKey("5"),
            ),
            row(
                digitKey("6"),
                digitKey("7"),
                digitKey("8"),
                digitKey("9"),
                digitKey("0"),
            ),
            row(
                KeyDef.punct("-"),
                KeyDef.punct("/"),
                KeyDef.punct(":"),
                KeyDef.punct(";"),
                KeyDef.punct("(", alt = listOf("[", "{", "<")),
            ),
            row(
                KeyDef.punct(")", alt = listOf("]", "}", ">")),
                KeyDef.punct("¥"),
                KeyDef.punct("@"),
                KeyDef.punct("\""),
                backspaceKey(),
            ),
            row(
                letterSwitchKey(),
                KeyDef.fn(KeyAction.LAYOUT, "#+=", 1.5f, KeyStyle.SPECIAL, KeyboardLayoutKind.SYMBOL),
                t9SwitchKey(),
                KeyDef.fn(KeyAction.MODE_SWITCH, "中/英", 1.45f, KeyStyle.SPECIAL),
                spaceKey(3f),
                enterKey(),
            ),
        ),
    )

    // ── 符号页 ──

    /**
     * 符号页：第 1 页中文标点与常用符号，第 2 页数学与单位，
     * 末尾追加 [T9Layouts.moreSymbolPages]（数学 / 箭头 / 货币 / 单位 / 希腊 / 线框）。
     * 每页底行固定为 `123` / `ABC` / 空格 / `↵`。
     */
    fun symbols(): List<KeyboardPage> = listOf(
        KeyboardPage(
            title = "符号1",
            rows = rows(
                row(
                    KeyDef.char("，"),
                    KeyDef.char("。"),
                    KeyDef.char("？"),
                    KeyDef.char("！"),
                    KeyDef.char("、"),
                    KeyDef.char("；"),
                    KeyDef.char("："),
                    KeyDef.char("“"),
                    KeyDef.char("”"),
                    KeyDef.char("‘"),
                ),
                row(
                    KeyDef.char("’"),
                    KeyDef.char("《"),
                    KeyDef.char("》"),
                    KeyDef.char("【"),
                    KeyDef.char("】"),
                    KeyDef.char("（"),
                    KeyDef.char("）"),
                    KeyDef.char("—"),
                    KeyDef.char("…"),
                    KeyDef.char("·"),
                ),
                row(
                    KeyDef.char("～"),
                    KeyDef.char("｜"),
                    KeyDef.char("〈"),
                    KeyDef.char("〉"),
                    // ⬅ ➡ 用矢量块箭头（复刻搜狗 ime_function_edit_left/right）：不同 ROM 的
                    // 箭头字形粗细不一，直接当文字画容易显得粗糙。label 保留给无障碍朗读。
                    KeyDef.fn(
                        KeyAction.MOVE_LEFT,
                        "⬅",
                        1.2f,
                        iconRes = R.drawable.ic_cursor_left,
                    ),
                    KeyDef.fn(
                        KeyAction.MOVE_RIGHT,
                        "➡",
                        1.2f,
                        iconRes = R.drawable.ic_cursor_right,
                    ),
                ),
                row(
                    // 半角标点从数字页移到这里（VOCA-1052），符号页一键可达
                    KeyDef.char(","),
                    KeyDef.char("."),
                    KeyDef.char("?"),
                    KeyDef.char("!"),
                    KeyDef.char("'"),
                ),
                bottomRow(),
            ),
        ),
        KeyboardPage(
            title = "符号2",
            rows = rows(
                row(
                    KeyDef.char("＋"),
                    KeyDef.char("－"),
                    KeyDef.char("×"),
                    KeyDef.char("÷"),
                    KeyDef.char("＝"),
                    KeyDef.char("≠"),
                    KeyDef.char("≈"),
                    KeyDef.char("≤"),
                    KeyDef.char("≥"),
                ),
                row(
                    KeyDef.char("±"),
                    KeyDef.char("√"),
                    KeyDef.char("∞"),
                    KeyDef.char("°"),
                    KeyDef.char("′"),
                    KeyDef.char("″"),
                    KeyDef.char("℃"),
                    KeyDef.char("㎡"),
                    KeyDef.char("$"),
                ),
                row(
                    KeyDef.char("€"),
                    KeyDef.char("£"),
                    KeyDef.char("‰"),
                    KeyDef.char("§"),
                    KeyDef.char("№"),
                    KeyDef.char("①"),
                    KeyDef.char("②"),
                    KeyDef.char("③"),
                    KeyDef.char("④"),
                    KeyDef.char("⑤"),
                ),
                bottomRow(),
            ),
        ),
    ) + T9Layouts.moreSymbolPages()

    // ── 表情页 ──

    /**
     * 每个分类一页，每行 [EMOJI_PER_ROW] 个表情，末尾追加一行功能区；
     * 颜文字分类（[T9Layouts.kaomojiPages]，标题形如「颜·开心」）追加在最后。
     */
    fun emoji(): List<KeyboardPage> = EmojiData.categories.map { category ->
        val pageRows = mutableListOf<List<KeyDef>>()
        category.symbols.chunked(EMOJI_PER_ROW).forEach { chunk ->
            pageRows += chunk.map { symbol -> KeyDef.char(symbol) }
        }
        pageRows += row(
            letterSwitchKey(),
            numberSwitchKey(),
            spaceKey(),
            backspaceKey(),
            enterKey(),
        )
        KeyboardPage(title = category.name, rows = pageRows)
    } + T9Layouts.kaomojiPages()

    // ── 分派 ──

    /** 按布局种类取页；字母页受中英文态影响。 */
    fun pages(kind: KeyboardLayoutKind, englishMode: Boolean): List<KeyboardPage> = when (kind) {
        KeyboardLayoutKind.LETTER -> if (englishMode) listOf(letterEn()) else listOf(letterZh())
        KeyboardLayoutKind.NUMBER -> listOf(numbers())
        KeyboardLayoutKind.SYMBOL -> symbols().map { it.punctStyled() }
        KeyboardLayoutKind.EMOJI -> emoji()
        KeyboardLayoutKind.T9 -> T9Layouts.pages()
    }

    // ── 数字长按候选 ──

    /** 带圈数字：①..⑨、⓪ */
    private val CIRCLED_DIGITS: Map<String, String> = mapOf(
        "1" to "①", "2" to "②", "3" to "③", "4" to "④", "5" to "⑤",
        "6" to "⑥", "7" to "⑦", "8" to "⑧", "9" to "⑨", "0" to "⓪",
    )

    /** 括号数字：⑴..⑼（0 无对应字符） */
    private val PAREN_DIGITS: Map<String, String> = mapOf(
        "1" to "⑴", "2" to "⑵", "3" to "⑶", "4" to "⑷", "5" to "⑸",
        "6" to "⑹", "7" to "⑺", "8" to "⑻", "9" to "⑼",
    )

    /** 半角数字 → 全角数字（码位偏移 0xFEE0）。 */
    private fun fullWidthDigit(digit: String): String {
        val code = digit[0].code
        return if (code in 0x21..0x7E) (code + 0xFEE0).toChar().toString() else digit
    }

    /** 长按候选：原字符 + 全角 + 带圈（+ 括号）。 */
    private fun digitAlt(digit: String): List<String> {
        val alts = mutableListOf(digit, fullWidthDigit(digit))
        CIRCLED_DIGITS[digit]?.let { alts += it }
        PAREN_DIGITS[digit]?.let { alts += it }
        return alts
    }
}

/**
 * 把一页里的「字符键」（[KeyAction.CHAR]）统一改成 [KeyStyle.PUNCT] 渲染。
 *
 * 符号页 / 标点页的字号因此比字母键小一号（搜狗习惯），全角标点不会显得过大；
 * 只改视觉样式，不动 [KeyDef.action] / [KeyDef.output]，上屏行为完全不变。
 */
internal fun KeyboardPage.punctStyled(): KeyboardPage = copy(
    rows = rows.map { line ->
        line.map { key ->
            if (key.action == KeyAction.CHAR) key.copy(style = KeyStyle.PUNCT) else key
        }
    },
)
