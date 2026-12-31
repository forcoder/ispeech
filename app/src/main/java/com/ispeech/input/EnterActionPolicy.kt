package com.ispeech.input

import android.view.inputmethod.EditorInfo

/**
 * 回车键在当前输入框里的语义（VOCA-1051）。
 *
 * 浏览器地址栏 / 搜索框会把 `EditorInfo.imeOptions` 的 action 位设成 SEARCH / GO / SEND 等，
 * 此时回车键不是「换行」而是「搜索 / 前往」等确认跳转动作；普通文本框仍是换行。
 */
data class EnterKeySpec(
    /** 键面文案与无障碍朗读文案。 */
    val label: String,
    /** 要交给宿主的 editor action（`EditorInfo.IME_ACTION_*`）；0 表示不执行动作、输出换行。 */
    val editorAction: Int,
    /** true = 调 `InputConnection.performEditorAction`；false = 保持原有「换行」行为。 */
    val performEditorAction: Boolean,
)

/**
 * `EditorInfo.imeOptions` → 回车键语义（VOCA-1051）。
 *
 * 单独成纯函数而不是散在 [IspeechImeService] 的 if 里：本仓库 JVM 单测没有 Robolectric，
 * 服务本身跑不起来，抽出来后「浏览器地址栏回车变成搜索、普通文本框保持换行」可离线验证。
 */
object EnterActionPolicy {

    /** 普通文本输入框的回车键文案。 */
    const val LABEL_NEWLINE = "换行"

    /** 当前输入框不要求 editor action 时的默认语义。 */
    val NEWLINE = EnterKeySpec(LABEL_NEWLINE, EditorInfo.IME_ACTION_NONE, performEditorAction = false)

    /**
     * 从 `EditorInfo.imeOptions` 解析回车键语义。
     *
     * - 带 [EditorInfo.IME_FLAG_NO_ENTER_ACTION]（多行输入框显式声明「别执行动作」）：保持换行；
     * - action 位（[EditorInfo.IME_MASK_ACTION]）为 SEARCH / GO / DONE / SEND / NEXT / PREVIOUS 时切换为对应确认键；
     * - NONE / UNSPECIFIED / 其它未知值：保持换行。
     */
    fun resolve(imeOptions: Int): EnterKeySpec {
        if ((imeOptions and EditorInfo.IME_FLAG_NO_ENTER_ACTION) != 0) return NEWLINE
        return when (imeOptions and EditorInfo.IME_MASK_ACTION) {
            EditorInfo.IME_ACTION_SEARCH -> EnterKeySpec("搜索", EditorInfo.IME_ACTION_SEARCH, performEditorAction = true)
            EditorInfo.IME_ACTION_GO -> EnterKeySpec("前往", EditorInfo.IME_ACTION_GO, performEditorAction = true)
            EditorInfo.IME_ACTION_DONE -> EnterKeySpec("完成", EditorInfo.IME_ACTION_DONE, performEditorAction = true)
            EditorInfo.IME_ACTION_SEND -> EnterKeySpec("发送", EditorInfo.IME_ACTION_SEND, performEditorAction = true)
            EditorInfo.IME_ACTION_NEXT -> EnterKeySpec("下一项", EditorInfo.IME_ACTION_NEXT, performEditorAction = true)
            EditorInfo.IME_ACTION_PREVIOUS ->
                EnterKeySpec("上一项", EditorInfo.IME_ACTION_PREVIOUS, performEditorAction = true)
            else -> NEWLINE
        }
    }
}
