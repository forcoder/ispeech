package com.ispeech.engine

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 自因光标过滤（AC-3.4 的 JVM 段 ③④）：裁决要求的是**表驱动**断言，判定列为
 * `(newSelStart, lastCommittedCursor, tolerance) -> 是否自因`，一条数据表覆盖
 * 「自因不误中断 / 他因必中断」两类 + ④ 的 `tolerance = 0` 降级分支。
 *
 * 判定纯逻辑放在这里而不是 [com.ispeech.input.IspeechImeService] 里，是为了让 AC-3.4 的两类行为
 * 能被 JVM 直接覆盖；真机只负责验 `onUpdateSelection` 的回调时序（见
 * `docs/voice-phrase-learning-verify.md` §1）。
 *
 * VOCA-883 追加：真机上宿主回调会迟于 300ms 宽限窗、且组合区（`klge`）折成一个汉字后光标
 * 相比基线是后退的，只比位置会把正常上屏判成「用户移动光标」。因此裁决升级为
 * [shouldInterruptOnSelection]：再加一条与时间无关的内容判据（光标前文本 == 最近一次自写上屏原文）。
 */
class SelectionSelfCausedTest {

    private data class Case(
        val newSelStart: Int,
        val lastCommittedCursor: Int,
        val tolerance: Int,
        val expectedSelfCaused: Boolean,
        val why: String,
    )

    @Test
    fun `自因判定表逐行成立`() {
        val cases = listOf(
            // ③ 自因不误中断
            Case(12, 12, 0, true, "位置与基线相同 = 本服务自己上屏造成的回调"),
            Case(12, 12, 3, true, "同一 commit 的重复回调：两次拿到同一个位置，仍是自因"),
            Case(15, 12, 3, true, "容差内前移（上屏让光标右移）"),
            Case(9, 12, 3, true, "容差内后移"),
            Case(7, -1, 0, true, "还没观测到光标基线（-1）时不判中断，否则首次正常上屏会被误判成移动光标"),

            // ③ 他因必中断
            Case(13, 12, 0, false, "前移 1 位、容差 0 = 用户动了光标"),
            Case(4, 12, 0, false, "后移 8 位、容差 0 = 用户点了输入框开头"),
            Case(16, 12, 3, false, "超出容差一位即他因"),
            Case(0, 12, 3, false, "大跨度跳到文本开头"),

            // ④ tolerance = 0 的降级列：只比 newSelStart，任何位移都是他因
            Case(15, 12, 0, false, "同一组输入在 tolerance=3 是自因、在 tolerance=0 必须是他因"),
            Case(5, 5, -2, true, "负容差按 0 处理：相等仍自因"),
            Case(6, 5, -2, false, "负容差按 0 处理：位移 1 位仍他因"),
        )

        for (c in cases) {
            assertEquals(
                "isSelfCausedSelectionChange(newSelStart=${c.newSelStart}, " +
                    "lastCommittedCursor=${c.lastCommittedCursor}, tolerance=${c.tolerance})：${c.why}",
                c.expectedSelfCaused,
                isSelfCausedSelectionChange(c.newSelStart, c.lastCommittedCursor, c.tolerance),
            )
        }
    }

    private data class SelectionCase(
        val composing: Boolean,
        val withinGrace: Boolean,
        val followsCommit: Boolean,
        val newSelStart: Int,
        val lastKnownCursor: Int,
        val expectedInterrupt: Boolean,
        val why: String,
    )

    @Test
    fun `selection 中断判定表逐行成立`() {
        val cases = listOf(
            SelectionCase(true, false, false, 9, 12, false, "带组合区 = 自己 setComposingText"),
            SelectionCase(false, true, false, 1, 4, false, "宽限窗内 = 上屏本身的光标移动"),
            SelectionCase(
                false, false, true, 1, 4, false,
                "VOCA-883 回归：回调迟于宽限窗、位置也不在容差内，但光标前正是刚上屏的「喂」",
            ),
            SelectionCase(false, false, false, 1, 4, true, "真他因：位置变了且光标前不是刚上屏的内容"),
            SelectionCase(false, false, false, 0, 1, true, "MOVE_HOME 到文本开头 = 他因"),
            SelectionCase(false, false, false, 12, 12, false, "位置与基线一致仍是自因"),
            SelectionCase(false, false, false, 7, -1, false, "尚未观测到基线（-1）不判中断"),
        )

        for (c in cases) {
            assertEquals(
                "shouldInterruptOnSelection(composing=${c.composing}, grace=${c.withinGrace}, " +
                    "followsCommit=${c.followsCommit}, newSelStart=${c.newSelStart}, " +
                    "lastKnownCursor=${c.lastKnownCursor})：${c.why}",
                c.expectedInterrupt,
                shouldInterruptOnSelection(
                    composing = c.composing,
                    withinSelfWriteGrace = c.withinGrace,
                    newSelStart = c.newSelStart,
                    lastKnownCursor = c.lastKnownCursor,
                    tolerance = 0,
                    cursorFollowsLastCommit = c.followsCommit,
                ),
            )
        }
    }

    /** 两跳之间的 selection 回调形态：按 selfCause 判定后决定要不要喂 [PhraseLearningTracker.onInterrupt]。 */
    private fun learnAcrossSelection(
        newSelStart: Int,
        lastKnownCursor: Int,
        withinGrace: Boolean,
        cursorFollowsLastCommit: Boolean,
    ): PhraseLearningDecision? {
        var now = 0L
        val tracker = PhraseLearningTracker(
            codeOf = { mapOf("喂" to "klge", "猫" to "qtal")[it] },
            systemHasWord = { false },
            clock = { now },
        )
        tracker.onCommit("喂", CommitSource.SINGLE_CHAR)
        // 宿主回调：两个单字上屏之间，组合区已清空（composing = false）
        if (shouldInterruptOnSelection(
                composing = false,
                withinSelfWriteGrace = withinGrace,
                newSelStart = newSelStart,
                lastKnownCursor = lastKnownCursor,
                tolerance = 0,
                cursorFollowsLastCommit = cursorFollowsLastCommit,
            )
        ) {
            tracker.onInterrupt()
        }
        now = 700
        return tracker.onCommit("猫", CommitSource.SINGLE_CHAR)
    }

    @Test
    fun `VOCA-883 两次单字上屏之间迟到的自因回调不得清掉上一跳`() {
        // 组合区 klge(4 字) 折成「喂」，光标 4 → 1；回调晚于 300ms 宽限窗。
        val decision = learnAcrossSelection(
            newSelStart = 1,
            lastKnownCursor = 4,
            withinGrace = false,
            cursorFollowsLastCommit = true,
        )
        assertNotNull("迟到但内容自证的回调之后，第二跳仍应成词", decision)
        assertEquals("klqt", decision!!.code)
        assertEquals("喂猫", decision.text)
    }

    @Test
    fun `VOCA-883 用户真的移动光标仍必须中断`() {
        val interrupted = learnAcrossSelection(
            newSelStart = 0,
            lastKnownCursor = 1,
            withinGrace = false,
            cursorFollowsLastCommit = false,
        )
        assertNull("移开光标后不得成词", interrupted)
    }

    @Test
    fun `VOCA-883 迟到的回调若带选区仍按他因处理`() {
        // 选区（newSelStart != newSelEnd）在服务侧使 cursorFollowsLastCommit 恒为 false，这里直接验判据。
        assertTrue(
            shouldInterruptOnSelection(
                composing = false,
                withinSelfWriteGrace = false,
                newSelStart = 0,
                lastKnownCursor = 1,
                tolerance = 0,
                cursorFollowsLastCommit = false,
            )
        )
        assertFalse(
            shouldInterruptOnSelection(
                composing = false,
                withinSelfWriteGrace = false,
                newSelStart = 1,
                lastKnownCursor = 4,
                tolerance = 0,
                cursorFollowsLastCommit = true,
            )
        )
    }
}
