package com.ispeech.engine

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * `IspeechImeService.onUpdateSelection` 的接线用例（VOCA-930 打回项 3）。
 *
 * 背景：AC-3.4② 的真机 FAIL 是「移开光标后仍学词」。原先只有位置判据
 * [isSelfCausedSelectionChange] 被单测覆盖，组合区（`candidatesStart >= 0`）、
 * 300 ms 自因宽限窗、以及最关键的「命中后必须调 `phraseTracker.onInterrupt()`」
 * 三条接线一行用例都没有——把 `onInterrupt()` 删掉，`SelectionSelfCausedTest` 依旧全绿，
 * 而真机上词组会照学。本类用纯函数 [selectionInterruptsLearning] /
 * [applySelectionChange] 把整条接线（含顺序）表驱动锁住。
 *
 * 注意：VOCA-883（`fe98748`）有一个同职责的 `shouldInterruptOnSelection`（多一条内容判据），
 * 本基线不含它；本类只覆盖 883 之前的三条判据，合入 883 时在该表里补「内容判据」一列即可。
 *
 * 变异实验（2026-12-06 本机实测，每个变异单独跑本类，`./gradlew :app:testDebugUnitTest
 * --tests com.ispeech.engine.SelectionInterruptWiringTest`）：**3/4 变红，第 4 个是等价改写、全绿**。
 * - 删 `applySelectionChange` 里的 `tracker.onInterrupt()` → `移开光标后下一跳不得成词` 红
 *   （只红这一条：接线表的入参里没有 tracker，这正是要补行为用例的原因）；
 * - 去掉 `if (composing) return false` → `接线表逐行成立` 红；
 * - 去掉 `if (withinSelfWrite) return false` → `接线表逐行成立` + `宽限窗内连拼仍成词` 红；
 * - 把 `withinSelfWrite` 挪到位置判据之后、但保留它仍支配「中断」返回 → **全绿**。这不是漏网：
 *   该写法与原写法对任何输入都同真值（等价改写），黑盒用例按定义区分不了，也不该区分。
 *   真实顺序缺陷的形态是「位置判据先 return true、宽限窗被绕过」，实测红 2 条。
 * 因此本类锁的是判据的**支配关系**，不是语句书写顺序。
 */
class SelectionInterruptWiringTest {

    /** 单字 → 全码桩；与真机同一对字（喂 `klge` + 猫 `qtal` = `klqt`）。 */
    private val codes = mapOf("喂" to "klge", "猫" to "qtal")

    private fun tracker(): PhraseLearningTracker = PhraseLearningTracker(
        codeOf = { codes[it] },
        systemHasWord = { false },
        clock = { 1_000L },
    )

    private data class Case(
        val composing: Boolean,
        val withinSelfWrite: Boolean,
        val newSelStart: Int,
        val lastCommittedCursor: Int,
        val tolerance: Int,
        val expectedInterrupt: Boolean,
        val why: String,
    )

    private val cases = listOf(
        // ② 用户移开光标 → 必须中断
        Case(false, false, 0, 1, 0, true, "AC-3.4② 首字上屏后把光标移到输入框开头 = 他因"),
        Case(false, false, 5, 1, 0, true, "宽限窗外任何位移都判中断"),
        Case(false, false, 1, 1, 0, false, "位置没变（同位置的无组合区回调）= 自因，不中断"),

        // 组合区优先：正在打下一个字的编码，哪怕位置变了也不算移光标
        Case(true, false, 0, 1, 0, false, "candidatesStart >= 0 = 本服务 setComposingText 造成，不中断"),
        Case(true, true, 0, 1, 0, false, "组合区 + 宽限窗同时命中仍不中断"),

        // 宽限窗优先于位置判据（顺序不可交换：先判位置会把每次正常上屏都判成中断）
        Case(false, true, 0, 1, 0, false, "上屏后 300 ms 内的迟到回调是上屏本身的前移，不中断"),
        Case(false, true, 99, 1, 0, false, "宽限窗内即使位移很大也不中断"),

        // 容差列
        Case(false, false, 3, 1, 3, false, "容差内位移 = 自因"),
        Case(false, false, 5, 1, 3, true, "位移 4 > 容差 3：超出容差一位即他因"),
        Case(false, false, 7, -1, 0, false, "还没观测到光标基线（-1）时不中断"),
    )

    @Test
    fun `接线表逐行成立`() {
        for (c in cases) {
            assertEquals(
                "selectionInterruptsLearning(composing=${c.composing}, " +
                    "withinSelfWrite=${c.withinSelfWrite}, newSelStart=${c.newSelStart}, " +
                    "lastCommittedCursor=${c.lastCommittedCursor}, tolerance=${c.tolerance})：${c.why}",
                c.expectedInterrupt,
                selectionInterruptsLearning(
                    composing = c.composing,
                    withinSelfWrite = c.withinSelfWrite,
                    newSelStart = c.newSelStart,
                    lastCommittedCursor = c.lastCommittedCursor,
                    tolerance = c.tolerance,
                ),
            )
        }
    }

    @Test
    fun `移开光标后下一跳不得成词（AC-3_4② 行为判据）`() {
        val tracker = tracker()
        tracker.onCommit("喂", CommitSource.SINGLE_CHAR)

        // 首字上屏 ≥500 ms 后用户把光标移到开头：宽限窗外、无组合区、位置变
        val interrupted = applySelectionChange(
            composing = false,
            withinSelfWrite = false,
            newSelStart = 0,
            lastCommittedCursor = 1,
            tolerance = 0,
            tracker = tracker,
        )
        assertTrue("他因光标移动必须判中断", interrupted)

        // 中断若没落到 tracker 上，这一跳就会学出 klqt（这正是 VOCA-883 的真机现象）
        assertEquals(
            "onInterrupt 未生效时这里会返回 klqt → 喂猫",
            null,
            tracker.onCommit("猫", CommitSource.SINGLE_CHAR),
        )
    }

    @Test
    fun `不移光标正常连拼仍然成词（不得为过本单把学习关死）`() {
        val tracker = tracker()
        tracker.onCommit("喂", CommitSource.SINGLE_CHAR)

        val interrupted = applySelectionChange(
            composing = false,
            withinSelfWrite = false,
            newSelStart = 1,
            lastCommittedCursor = 1,
            tolerance = 0,
            tracker = tracker,
        )
        assertFalse("同位置回调是自因，不得中断", interrupted)

        val decision = tracker.onCommit("猫", CommitSource.SINGLE_CHAR)
        assertEquals("klqt", decision?.code)
        assertEquals("喂猫", decision?.text)
    }

    @Test
    fun `宽限窗内连拼仍成词（F1 保护不得被误删）`() {
        val tracker = tracker()
        tracker.onCommit("喂", CommitSource.SINGLE_CHAR)

        val interrupted = applySelectionChange(
            composing = false,
            withinSelfWrite = true,
            newSelStart = 0,
            lastCommittedCursor = 1,
            tolerance = 0,
            tracker = tracker,
        )
        assertFalse("宽限窗内的回调是上屏本身造成的", interrupted)
        assertEquals("klqt", tracker.onCommit("猫", CommitSource.SINGLE_CHAR)?.code)
    }
}