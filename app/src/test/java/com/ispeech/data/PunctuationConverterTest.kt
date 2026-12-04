package com.ispeech.data

import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * VOCA-873：中文标点开启时 `@` 必须仍上屏半角 U+0040。
 *
 * 微信、钉钉的「选择提醒的人」只在输入框出现半角 `@` 时弹出，
 * 曾经 `@` 被 chineseMap 映射成全角 `＠`（U+FF20）导致选人框不出现。
 * 全角形态只允许由「全角」开关显式触发。
 */
class PunctuationConverterTest {

    private fun convert(text: String, chinese: Boolean, fullWidth: Boolean): String =
        PunctuationConverter().convert(text, chinese, fullWidth)

    @Test
    fun `atSign stays half-width when chinese punctuation is on`() {
        val out = convert("@", chinese = true, fullWidth = false)
        assertEquals("@", out)
        assertEquals(0x40, out.single().code)
    }

    @Test
    fun `atSign stays half-width when both switches are off`() {
        assertEquals("@", convert("@", chinese = false, fullWidth = false))
    }

    @Test
    fun `atSign becomes full width only when full width switch is on`() {
        assertEquals("＠", convert("@", chinese = true, fullWidth = true))
        assertEquals(0xFF20, convert("@", chinese = false, fullWidth = true).single().code)
    }

    @Test
    fun `atSign is absent from chineseMap but neighbours keep mapping`() {
        assertEquals(null, Punctuation.chineseMap['@'])
        assertEquals("，", Punctuation.chineseMap[','])
        assertEquals("＃", Punctuation.chineseMap['#'])
    }

    @Test
    fun `surrounding punctuation still converts while atSign passes through`() {
        assertEquals("，@。", convert(",@.", chinese = true, fullWidth = false))
    }

    @Test
    fun `quotes keep pairing after the atSign change`() {
        val conv = PunctuationConverter()
        assertEquals("“", conv.convert("\"", chinese = true, fullWidth = false))
        assertEquals("”", conv.convert("\"", chinese = true, fullWidth = false))
        conv.reset()
        assertEquals("‘", conv.convert("'", chinese = true, fullWidth = false))
        assertEquals("’", conv.convert("'", chinese = true, fullWidth = false))
    }
}
