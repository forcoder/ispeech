package com.ispeech.data

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File

/**
 * AC-3.4② 的「不写库」判据必须**可执行**（VOCA-930 质检打回项 1）。
 *
 * 背景：第一版判据写成「`user_dict.txt` 里不新增 `五笔｜` 开头、文本 2 字的条目」。这是一个
 * **恒真判据**——`五笔｜` 只出现在设置页的显示标签里（`KeyboardScreen.kt:301`），
 * 落盘格式是 `code<TAB>text<TAB>count<TAB>mode`，文件里根本没有 `｜` 这个字符。按它判，
 * 无论词组学没学进去都「不新增」，一个真回归会被放过。
 *
 * 本类把正确的判据钉成代码，同时把错误判据的恒真性也钉成断言：
 * 1. 词组学习写盘后，文件里确有 `klqt\t喂猫\t1\twb` 这一行（判据要判的就是它）；
 * 2. 同一份文件里 `五笔｜` / `拼音｜` / `｜` 一个都不存在（所以「以 `五笔｜` 开头」恒为假）；
 * 3. 拼音单字词频确实会另起一行（`er\t而\t1\tcn`）——这就是「条目数」不能当判据的原因。
 *
 * 这样任何一方漂移（落盘格式改了、或有人把判据写回 `五笔｜`）都会有一条红。
 */
class UserDictPersistedLineTest {

    private lateinit var file: File
    private lateinit var store: UserDictStore

    @Before
    fun setUp() {
        file = File.createTempFile("user_dict", ".txt").also { it.delete() }
        store = UserDictStore.open(file)
    }

    @After
    fun tearDown() {
        file.delete()
    }

    private fun lines(): List<String> =
        file.readText(Charsets.UTF_8).split('\n').map { it.trim() }.filter { it.isNotEmpty() }

    @Test
    fun `词组学习落盘是 klqt TAB 喂猫 TAB 1 TAB wb`() {
        store.record("klqt", "喂猫", UserDictMode.WUBI)

        val phraseLines = lines().filter { it.startsWith("klqt\t") }
        assertEquals("词组条目必须恰好一行", 1, phraseLines.size)
        assertEquals("klqt\t喂猫\t1\twb", phraseLines.single())
    }

    @Test
    fun `文件里不存在 五笔｜ 这类显示标签，按它判恒真`() {
        store.record("klqt", "喂猫", UserDictMode.WUBI)
        store.record("er", "而", UserDictMode.PINYIN)

        val text = file.readText(Charsets.UTF_8)
        assertFalse("落盘文件不得出现设置页的 `｜` 标签分隔符", text.contains("｜"))
        assertFalse(text.contains("五笔｜"))
        assertFalse(text.contains("拼音｜"))
        // 换个说法再钉一次：判据若写成「以 `五笔｜` 开头」，任何一行都不可能命中
        assertTrue("该判据在任何落盘内容上都恒为真", lines().none { it.startsWith("五笔｜") })
    }

    @Test
    fun `拼音单字词频会另起一行，所以条目数不能当判据`() {
        val before = lines().size
        store.record("er", "而", UserDictMode.PINYIN)

        assertEquals("拼音候选点选一次就多一行", before + 1, lines().size)
        assertTrue(lines().any { it == "er\t而\t1\tcn" })
        // 但词组条目一条都没有 —— 条目数变了，词组库其实是干净的
        assertTrue(lines().none { it.startsWith("klqt\t") })
    }
}