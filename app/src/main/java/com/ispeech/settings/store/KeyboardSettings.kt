package com.ispeech.settings.store

/**
 * 键盘高度档位。
 *
 * VOCA-1052 按人类「每个键尽量弄大一点」要求，将档位由 46/52/58 提到 48/56/64，
 * 默认落 [DEFAULT]（标准 56dp）。[DEFAULT_HEIGHT_DP] 是默认键高的唯一字面量出处，
 * SettingsStore 的读盘兜底与 SoftKeyboardView.DEFAULT_KEY_HEIGHT_DP 都引用它。
 */
enum class KeyboardSize(val label: String, val heightDp: Int) {
    COMPACT("紧凑", 48),
    STANDARD("标准", 56),
    TALL("加高", 64);

    companion object {
        /** 默认档位（新装 / 从未设置过键盘高度的用户落到这一档）。 */
        val DEFAULT: KeyboardSize = STANDARD

        /** 默认键高（dp），全仓唯一出处。 */
        val DEFAULT_HEIGHT_DP: Int get() = DEFAULT.heightDp

        /** 按 dp 反查档位，未命中返回 [DEFAULT]。 */
        fun fromHeightDp(heightDp: Int): KeyboardSize =
            KeyboardSize.entries.firstOrNull { it.heightDp == heightDp } ?: DEFAULT
    }
}

/** 输入法软键盘相关设置（DataStore 持久化，默认值即此处默认值）。 */
data class KeyboardSettings(
    val keyHeightDp: Int = KeyboardSize.DEFAULT_HEIGHT_DP,
    val candidatePageSize: Int = 9,     // 每屏候选数：5 / 7 / 9（候选条横向滑动浏览更多）
    val vibrate: Boolean = true,
    val chinesePunctuation: Boolean = true,  // 中文标点
    val fullWidth: Boolean = false,          // 全角输出
    val association: Boolean = true,         // 词语联想
    val learning: Boolean = true,            // 用户词频学习
    val pinyinMixed: Boolean = true,         // 拼音混输（五笔查不到时用拼音兜底）
    val fuzzyPinyin: Boolean = false,        // 模糊音（z=zh / c=ch / s=sh / n=l / an=ang / en=eng / in=ing）
    val traditionalOutput: Boolean = false,  // 繁体输出（上屏前做简 → 繁转换）
) {
    val size: KeyboardSize get() = KeyboardSize.fromHeightDp(keyHeightDp)
}
