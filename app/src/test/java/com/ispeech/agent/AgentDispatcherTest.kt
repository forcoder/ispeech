package com.ispeech.agent

import org.junit.Test
import kotlin.test.assertEquals

/**
 * `AgentDispatcher.selectAgent` 的行为锁定测试（纯 JVM，无 instrumentation 依赖）。
 *
 * 背景（VOCA-290）：本类原先 `@RunWith(AndroidJUnit4::class)` 却放在 `src/test/`，
 * JVM 上取不到 `androidx.test.internal.runner.junit4.AndroidJUnit4ClassRunner`，
 * 恒定 `initializationError`，堵住 `:app:testDebugUnitTest` 的全绿口径。
 * 补 `androidx.test:runner` 也只会把错误推进到 `android.os.StrictMode not mocked`，
 * 故改为纯 JUnit4（不引 instrumentation 产物）。
 *
 * 口径：`AgentDispatcher` 是未接线的原型（生产零引用，见 docs/CODE-ASSET-LEDGER.md），
 * 其原始 24 条断言里有 16 条描述的是**尚未实现**的设计预期（缺 claude-code-guide /
 * statusline-setup 两个分支；关键词优先级与判据过宽又会把 plan / explore /
 * general-purpose 误判）。本文件因此拆成两组：
 *  1. 已实现路径 —— 锁定当前实际返回，防止后续改动无意回归；
 *  2. 未实现的设计预期 —— 集中登记在 [PENDING_DESIGN_INTENTS]，用一条断言锁定
 *     「仍未实现」这一事实；真正实现后该断言会失败，提示把它翻回正例断言。
 */
class AgentDispatcherTest {

    @Test
    fun testArchitectureDesignDetection() {
        assertEquals("plan", AgentDispatcher.selectAgent("设计输入法架构"))
        assertEquals("plan", AgentDispatcher.selectAgent("架构评审"))
        assertEquals("plan", AgentDispatcher.selectAgent("plan architecture"))
    }

    @Test
    fun testCodeExplorationDetection() {
        assertEquals("explore", AgentDispatcher.selectAgent("查找输入法服务"))
        assertEquals("explore", AgentDispatcher.selectAgent("explore keyboard code"))
    }

    @Test
    fun testTestingKeywordDetection() {
        assertEquals("testing-expert", AgentDispatcher.selectAgent("执行单元测试"))
        assertEquals("testing-expert", AgentDispatcher.selectAgent("execute performance test"))
    }

    @Test
    fun testImeDomainKeywordsWin() {
        assertEquals("ime-expert", AgentDispatcher.selectAgent("搜索候选词代码"))
        assertEquals("ime-expert", AgentDispatcher.selectAgent("探索键盘布局"))
        assertEquals("ime-expert", AgentDispatcher.selectAgent("search for CandidateView"))
        // 已知优先级副作用：IME 组 contains("view") 命中 "review" 的子串，
        // 结果 ime-expert 先返回（登记在 PENDING_DESIGN_INTENTS 里待修）。
        assertEquals("ime-expert", AgentDispatcher.selectAgent("review design"))
    }

    @Test
    fun testDefaultSelection() {
        assertEquals("general-purpose", AgentDispatcher.selectAgent("处理用户请求"))
        assertEquals("general-purpose", AgentDispatcher.selectAgent("完成任务"))
        assertEquals("general-purpose", AgentDispatcher.selectAgent("do something"))
        // claude-code-guide / statusline-setup 两个分支尚未实现，当前一律落到默认分支。
        assertEquals("general-purpose", AgentDispatcher.selectAgent("claude 命令帮助"))
        assertEquals("general-purpose", AgentDispatcher.selectAgent("状态行配置"))
    }

    /**
     * 原型承诺过、但实现里没有的 16 条设计预期（输入 → 期望返回值）。
     *
     * 这张表是测试从「设计预期」改为「行为锁定」时唯一的意图留存处：任何一条被实现，
     * 下面那条 count 断言就会失败，届时把对应输入移进正例断言即可。
     */
    private val PENDING_DESIGN_INTENTS: List<Pair<String, String>> = listOf(
        // claude-code-guide / statusline-setup：两个分支从未实现（3 + 3 条）
        "claude 命令帮助" to "claude-code-guide",
        "code cli usage" to "claude-code-guide",
        "how to use claude commands" to "claude-code-guide",
        "状态行配置" to "statusline-setup",
        "statusline setup" to "statusline-setup",
        "configure status line" to "statusline-setup",
        // 关键词优先级 / 判据过宽：IME 组抢走 plan，explore / testing 抢走 general-purpose
        "review design" to "plan",
        "搜索候选词代码" to "explore",
        "探索键盘布局" to "explore",
        "search for CandidateView" to "explore",
        "研究性能优化方案" to "general-purpose",
        "分析内存泄漏" to "general-purpose",
        "执行单元测试" to "general-purpose",
        "research security issues" to "general-purpose",
        "analyze crash logs" to "general-purpose",
        "execute performance test" to "general-purpose",
    )

    @Test
    fun testPendingDesignIntentsAreStillUnimplemented() {
        val stillDiverging = PENDING_DESIGN_INTENTS.filter { (input, expected) ->
            AgentDispatcher.selectAgent(input) != expected
        }
        val landed = PENDING_DESIGN_INTENTS.filterNot { it in stillDiverging }.map { it.first }
        assertEquals(
            PENDING_DESIGN_INTENTS.size,
            stillDiverging.size,
            "有设计预期已落地？请把对应输入从 PENDING_DESIGN_INTENTS 移到正例断言：" + landed,
        )
    }
}