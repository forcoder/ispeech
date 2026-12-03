package com.ispeech.engine

import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * 回归测试：点候选词上屏后再点联想词，第一个字不能重复。
 *
 * 真实缺陷：「你」上屏后联想出「你好」，点它整词上屏得到「你你好」；
 * 多字候选更常见：「指导老师」上屏后联想出「师专」，整词上屏得到「指导老师师专」。
 * 联想词只补上不相重的部分，让已上屏的文字接续。
 */
class AssociationCommitTest {

    /** 恰 16 字：正好等于 ANCHOR_WINDOW 的上限 */
    private val w16 = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳"

    /** 恰 17 字：末 16 字与 [w16] 相同，窗口外多出首字「壬」 */
    private val l17 = "壬" + w16

    @Test
    fun `anchor window boundary at 16 chars still drops the overlap`() {
        // 锚点恰 16 字：候选以整个锚点开头，重合顶到窗口上限，仍按 16 字裁剪
        assertEquals("午", AssociationCommit.textToCommit(w16, w16 + "午"))
        // 锚点 17 字：窗口取末 16 字，候选与窗口整体重合 -> 裁 16 字，多出来的接在后面
        assertEquals("午未", AssociationCommit.textToCommit(l17, w16 + "午未"))
        // 恰 16 字与已上屏内容完全相同：整体判重，不能因窗口满长而残留半截
        assertEquals("", AssociationCommit.textToCommit(w16, w16))
        // 17 字完全相同：与窗口无关，仍整体判重
        assertEquals("", AssociationCommit.textToCommit(l17, l17))
    }

    @Test
    fun `overlap longer than the anchor window is not matched`() {
        // 候选以完整 17 字锚点开头：重合长度 17 > ANCHOR_WINDOW，窗口里只剩末 16 字，
        // 规则不做跨窗口比对，候选整词上屏 —— 这是 ANCHOR_WINDOW 的既定边界，不是缺陷
        assertEquals(l17 + "午", AssociationCommit.textToCommit(l17, l17 + "午"))
    }

    @Test
    fun `single char commit continues with association word`() {
        assertEquals("好", AssociationCommit.textToCommit("你", "你好"))
        assertEquals("们", AssociationCommit.textToCommit("你", "你们"))
    }

    @Test
    fun `multi char commit drops the last char repeated by the association word`() {
        // 联想按末字查（「师」），候选开头就是这个字
        assertEquals("专", AssociationCommit.textToCommit("指导老师", "师专"))
        assertEquals("傅", AssociationCommit.textToCommit("指导老师", "师傅"))
        assertEquals("理", AssociationCommit.textToCommit("知道", "道理"))
        // 重合不止一个字时按最长重合裁剪：「老师好」要保留「好」
        assertEquals("好", AssociationCommit.textToCommit("指导老师", "老师好"))
    }

    @Test
    fun `association word starting with whole committed word drops the overlap`() {
        assertEquals("吗", AssociationCommit.textToCommit("你好", "你好吗"))
        assertEquals("预报", AssociationCommit.textToCommit("天气", "天气预报"))
    }

    @Test
    fun `association word without overlap is committed whole`() {
        // 用户词库的「包含」联想：「气」→「天气」并不以「气」开头，整词上屏
        assertEquals("天气", AssociationCommit.textToCommit("气", "天气"))
        assertEquals("认知", AssociationCommit.textToCommit("知", "认知"))
    }

    @Test
    fun `candidate identical to committed text is not written twice`() {
        assertEquals("", AssociationCommit.textToCommit("天气", "天气"))
        assertEquals("", AssociationCommit.textToCommit("你", "你"))
        assertEquals("", AssociationCommit.textToCommit("指导老师", "指导老师"))
    }

    @Test
    fun `long committed text only looks back a short anchor window`() {
        // 19 字：完全相同必须整体判重，不能因窗口截断而残留半截
        val long = "中华人民共和国全国人民代表大会常务委员会"
        assertEquals("", AssociationCommit.textToCommit(long, long))
        // 窗口只管裁剪长度，不影响正常接续
        assertEquals("傅", AssociationCommit.textToCommit(long + "师", "师傅"))
    }

    @Test
    fun `no memory of last commit falls back to the text before the cursor`() {
        // 宿主重启输入连接会清掉 lastCommit，此时以输入框里的真实文字为锚点
        assertEquals("专", AssociationCommit.textToCommit("", "师专", "指导老师"))
        assertEquals("", AssociationCommit.textToCommit("", "师专", "师专"))
        // 输入框也是空的：原样上屏
        assertEquals("师专", AssociationCommit.textToCommit("", "师专", ""))
        // lastCommit 有值时优先信它
        assertEquals("好", AssociationCommit.textToCommit("师傅", "师傅好", "别的内容"))
    }

    @Test
    fun `no committed text keeps candidate untouched`() {
        assertEquals("你好", AssociationCommit.textToCommit("", "你好"))
        assertEquals("", AssociationCommit.textToCommit("你", ""))
    }
}
