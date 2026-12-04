package com.ispeech.engine

import org.junit.Assert.assertEquals
import org.junit.Test

/** AC-4 语音结果端侧同音纠错（[VoiceTextCorrector]）：只换等长同音词，其余原样。 */
class VoiceTextCorrectorTest {

    private fun entry(code: String, text: String, weight: Int) = PinyinEntry(code, text, weight)

    private val fixture = PinyinDict(
        listOf(
            // 单字读音
            entry("wo", "我", 9999),
            entry("men", "们", 9999),
            entry("kai", "开", 9999),
            entry("wan", "完", 500),
            entry("wan", "玩", 9000),
            entry("wan", "顽", 10),
            entry("xiao", "笑", 9000),
            entry("ni", "你", 9999),
            entry("hao", "好", 9999),
            entry("jin", "今", 9999),
            entry("tian", "天", 9999),
            // 词条
            entry("wo men", "我们", 9999),
            entry("ni hao", "你好", 9999),
            entry("kai wan xiao", "开完笑", 10),
            entry("kai wan xiao", "开玩笑", 9999),
            entry("wan xiao", "玩笑", 8000),
            entry("wan xiao", "顽笑", 7000),
            entry("jin tian", "今天", 9999),
            // 故意与 3 音节同码但 4 字：长度保护必须把它排除
            entry("kai wan xiao", "开玩笑啊", 9999),
        ),
    )

    private val corrector = VoiceTextCorrector(fixture)

    @Test
    fun `命中同音错字时替换为更高词频的等长词`() {
        assertEquals("我们开玩笑", corrector.correct("我们开完笑"))
    }

    @Test
    fun `词频不更高时不替换`() {
        assertEquals("玩笑", corrector.correct("玩笑"))
    }

    @Test
    fun `未命中逐字返回原文`() {
        assertEquals("你好", corrector.correct("你好"))
        // 单字不在读音表里：整段不纠错
        assertEquals("龘龘", corrector.correct("龘龘"))
    }

    @Test
    fun `标点英文数字与 emoji 一个字符都不动`() {
        val input = "开完笑，ok 123 😀 hello!"
        val output = corrector.correct(input)
        assertEquals("开玩笑，ok 123 😀 hello!", output)
        assertEquals(input.length, output.length)
        input.forEachIndexed { index, ch ->
            if (ch !in '一'..'鿿') assertEquals("非汉字片段被改动：index=$index", ch, output[index])
        }
    }

    @Test
    fun `不吞字也不增删字符数`() {
        val samples = listOf(
            "我们开完笑",
            "今天开完笑吗",
            "你好，世界",
            "",
            "纯english",
            "开完笑",
        )
        for (sample in samples) {
            val output = corrector.correct(sample)
            assertEquals("字符数变化：$sample -> $output", sample.length, output.length)
        }
    }

    @Test
    fun `只替换连续汉字片段里的窗口`() {
        assertEquals("a我b们c", corrector.correct("a我b们c"))
    }
}
