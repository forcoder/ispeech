package com.ispeech.input

import android.view.inputmethod.EditorInfo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 浏览器地址栏 / 搜索框的回车键语义回归测试（VOCA-1051）。
 *
 * 修复前 `onStartInputView` 不读 `info.imeOptions`，回车键永远是「换行」，
 * 浏览器地址栏输入网址后无法跳转；这里锁住「有 action 时切确认键 + 触发动作，
 * 普通文本框仍是换行」的判定。
 */
class EnterActionPolicyTest {

    @Test
    fun `普通文本框 imeOptions 为 NONE 或 UNSPECIFIED 时保持换行`() {
        for (options in listOf(
            EditorInfo.IME_ACTION_UNSPECIFIED,
            EditorInfo.IME_ACTION_NONE,
        )) {
            val spec = EnterActionPolicy.resolve(options)
            assertEquals(EnterActionPolicy.LABEL_NEWLINE, spec.label)
            assertFalse(spec.performEditorAction)
        }
    }

    @Test
    fun `浏览器地址栏 SEARCH 切为搜索并触发 editor action`() {
        val spec = EnterActionPolicy.resolve(EditorInfo.IME_ACTION_SEARCH)
        assertEquals("搜索", spec.label)
        assertEquals(EditorInfo.IME_ACTION_SEARCH, spec.editorAction)
        assertTrue(spec.performEditorAction)
    }

    @Test
    fun `GO DONE SEND NEXT PREVIOUS 各有对应文案与 action`() {
        assertEquals("前往", EnterActionPolicy.resolve(EditorInfo.IME_ACTION_GO).label)
        assertEquals("完成", EnterActionPolicy.resolve(EditorInfo.IME_ACTION_DONE).label)
        assertEquals("发送", EnterActionPolicy.resolve(EditorInfo.IME_ACTION_SEND).label)
        assertEquals("下一项", EnterActionPolicy.resolve(EditorInfo.IME_ACTION_NEXT).label)
        assertEquals("上一项", EnterActionPolicy.resolve(EditorInfo.IME_ACTION_PREVIOUS).label)
    }

    @Test
    fun `多行输入框显式声明 NO_ENTER_ACTION 时即使带 action 位也保持换行`() {
        val options = EditorInfo.IME_ACTION_SEARCH or EditorInfo.IME_FLAG_NO_ENTER_ACTION
        val spec = EnterActionPolicy.resolve(options)
        assertEquals(EnterActionPolicy.LABEL_NEWLINE, spec.label)
        assertFalse(spec.performEditorAction)
    }

    @Test
    fun `imeOptions 其它高位标志不影响 action 位解析`() {
        val options = EditorInfo.IME_ACTION_GO or EditorInfo.IME_FLAG_NO_EXTRACT_UI
        val spec = EnterActionPolicy.resolve(options)
        assertEquals(EditorInfo.IME_ACTION_GO, spec.editorAction)
        assertTrue(spec.performEditorAction)
    }
}
