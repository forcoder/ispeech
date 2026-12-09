package com.ispeech.engine

import com.ispeech.data.UserDictMode
import com.ispeech.data.UserDictStore
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File

/**
 * VOCA-657 ④ AC-3.7 / 3.12 的**归因判别**（不是功能用例）。
 *
 * 真机上 ④ 读到 `klqt` 候选序 `[中国银行, 喂猪, 喂猫]`。两种解释都能「自圆其说」：
 *  A. 功能缺陷：`UserDictEngine.USER_BOOST` 在词组同码场景没生效，用户词权重天花板 400
 *     压不过系统词库 62857；
 *  B. 取证残留：用户词库里 `klqt` 同时存着 `中国银行`/`喂猪` 两条测试残留，
 *     它们同样吃 `USER_BOOST`，按权重降序自然排在 `喂猫` 前。
 *
 * 用真实 `assets/wubi86.dict` + 真实 `UserDictStore` 落盘文件把两者分开：
 *  - 若 B 成立，则「词库里只剩 `喂猫`」时 index0 必为 `喂猫`；
 *  - 若 A 成立，则清库也压不过系统词 62857。
 *
 * 本类同时钉住 `USER_BOOST` 对**词组**同样生效（对照组 `klrq`：用户词 `喂的` ×5 必须
 * 压过系统词 `中国的` 62857）——这是 A 被证伪的直接反例。
 */
class Voca657Ac37AttributionTest {

    private lateinit var file: File
    private lateinit var store: UserDictStore

    @Before
    fun setUp() {
        val dir = File("build/tmp/voca657-attribution")
        dir.mkdirs()
        file = File(dir, "user_dict_${System.nanoTime()}.txt")
        store = UserDictStore.open(file)
    }

    @After
    fun tearDown() {
        file.delete()
    }

    private fun engine(): CompositeEngine {
        val dict = File("src/main/assets/wubi86.dict")
        assertTrue("找不到真实词库：${dict.absolutePath}", dict.exists())
        return CompositeEngine(
            listOf(WubiEngine(dict.readText(Charsets.UTF_8)), UserDictEngine(store, UserDictMode.WUBI)),
        )
    }

    private fun seq(code: String): List<String> = engine().lookup(code, 10).map { it.insertText }

    /** 前提：`klqt` 在系统词库里只有两条词组，没有单字候选。 */
    @Test
    fun `前提 klqt 只有系统词组两条`() {
        assertEquals(listOf("中国银行", "喂猪"), seq("klqt"))
    }

    /** 场景 B：词库里存着 中国银行/喂猪 残留（×13 / ×4），学到 喂猫 ×3。 */
    @Test
    fun `残留条目时 中国银行 排在喂猫前——这是权重规则的正确结果`() {
        repeat(13) { store.record("klqt", "中国银行", UserDictMode.WUBI) }
        repeat(4) { store.record("klqt", "喂猪", UserDictMode.WUBI) }
        repeat(3) { store.record("klqt", "喂猫", UserDictMode.WUBI) }

        val after = seq("klqt")
        assertEquals("真机 ④ 的读数", listOf("中国银行", "喂猪", "喂猫"), after.take(3))
        assertTrue("系统词条一条不少", after.containsAll(listOf("中国银行", "喂猪")))
    }

    /**
     * 场景 B 的**精确**形态：`dict-final.json` 实测的 `中国银行 ×4` / `喂猪 ×3` / `喂猫 ×3`。
     *
     * 这一条同时钉住并列时的 tie-break：`喂猪` 与 `喂猫` 权重相同（都 150），
     * `CandidateRanking.comparator` 最后按 `display` 升序，`猪`(U+732A) < `猫`(U+732B)
     * ⇒ `喂猪` 在 `喂猫` 之前。真机读数 `[中国银行, 喂猪, 喂猫]` 与这条推演逐位吻合，
     * 说明 ④ 的读数确实由残留条目的 count 决定，与「USER_BOOST 未生效」无关。
     */
    @Test
    fun `残留条目的精确形态 中国银行4 喂猪3 喂猫3 逐位复现真机读数`() {
        repeat(4) { store.record("klqt", "中国银行", UserDictMode.WUBI) }
        repeat(3) { store.record("klqt", "喂猪", UserDictMode.WUBI) }
        repeat(3) { store.record("klqt", "喂猫", UserDictMode.WUBI) }

        val after = seq("klqt")
        assertEquals("喂猪 与 喂猫 同权重 150，按 display 升序 猪(U+732A) < 猫(U+732B)",
            listOf("中国银行", "喂猪", "喂猫"), after.take(3))
    }

    /** 场景 A 被证伪：词库只剩学到的词时，用户词必须压过系统词 62857。 */
    @Test
    fun `只剩学到的词时 klqt index0 是喂猫——AC-3_7 的前提形态`() {
        repeat(3) { store.record("klqt", "喂猫", UserDictMode.WUBI) }
        val after = seq("klqt")
        assertEquals("USER_BOOST 对词组同样生效", "喂猫", after.first())
        assertTrue("同码系统词必须仍在候选里：$after", after.containsAll(listOf("中国银行", "喂猪")))
    }

    /** A 的直接反例：用户词 ×5（weight 170）压过系统词 62857。 */
    @Test
    fun `对照组 klrq 用户词喂的压过系统词中国的`() {
        val before = seq("klrq")
        assertEquals("系统词库 klrq index0", "中国的", before.first())

        repeat(5) { store.record("klrq", "喂的", UserDictMode.WUBI) }
        assertEquals("喂的 ×5 必须排第 1", "喂的", seq("klrq").first())
    }

    /** 权重上限 400 与 USER_BOOST 的叠加形态（解释残留条目为何按 count 排）。 */
    @Test
    fun `权重公式 min 400 叠加 USER_BOOST`() {
        val e3 = store.record("klqt", "喂猫", UserDictMode.WUBI)
        assertEquals(130, e3?.weight)
        val e40 = UserDictStore.weightOf(40)
        assertEquals("count 40 触顶 400", 400, e40)
        assertEquals("叠加后远大于系统词 65535", 100_000 + 400, e40 + 100_000)
    }
}
