package com.ispeech.engine

import com.ispeech.settings.store.PersistedLearning
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * 「用户词频学习」开关 → 写库判定（VOCA-885 / AC-3.8）。
 *
 * 锁的是**四态**契约，而不是首版那两态 `Boolean?`。差别就在真机 vc10 的现场：
 * 设置文件被写成 0 字节，旧实现用 `?: cached` 回退，而 `cached` 又来自「缺键补默认 true」
 * 的 flow，于是「用户的关」被默认值覆盖成「开」，写库照样放行。
 *
 * 这些用例在修复前应红：首版 `phraseLearnGate(Boolean, Boolean?)` 无法表达
 * [PersistedLearning.Corrupted]，本文件引用的重载根本不存在。
 */
class PhraseLearnGateTest {

    @Test
    fun `磁盘明确写着关——即使缓存滞后为开也不写库`() {
        assertEquals(
            PhraseLearnGate.SKIP_DISABLED,
            phraseLearnGate(
                cachedLearning = true,
                persisted = PersistedLearning.Value(learning = false),
            ),
        )
    }

    @Test
    fun `磁盘明确写着开——即使缓存为关也照常写库，不得把功能锁死`() {
        assertEquals(
            "以磁盘为准：不能为了过 AC-3.8 把学习功能关死",
            PhraseLearnGate.WRITE,
            phraseLearnGate(
                cachedLearning = false,
                persisted = PersistedLearning.Value(learning = true),
            ),
        )
    }

    @Test
    fun `设置文件被写坏成 0 字节时 fail-closed，不写库`() {
        // 真机 vc10 现场：preferences_pb 变 0 字节，设置页显示 checked=false，
        // 旧实现却把缺键读成默认 true 并 commit。用户的选择已经丢了就不能冒充「开」。
        assertEquals(
            PhraseLearnGate.SKIP_DISABLED,
            phraseLearnGate(cachedLearning = true, persisted = PersistedLearning.Corrupted),
        )
        assertEquals(
            PhraseLearnGate.SKIP_DISABLED,
            phraseLearnGate(cachedLearning = false, persisted = PersistedLearning.Corrupted),
        )
    }

    @Test
    fun `全新安装没有设置文件时回退缓存默认值`() {
        assertEquals(
            "AbsentFile 是全新安装，默认值可信，不能因此禁掉学习",
            PhraseLearnGate.WRITE,
            phraseLearnGate(cachedLearning = true, persisted = PersistedLearning.AbsentFile),
        )
        assertEquals(
            PhraseLearnGate.SKIP_DISABLED,
            phraseLearnGate(cachedLearning = false, persisted = PersistedLearning.AbsentFile),
        )
    }

    @Test
    fun `文件在但没有 learning 键时回退缓存`() {
        assertEquals(
            PhraseLearnGate.WRITE,
            phraseLearnGate(cachedLearning = true, persisted = PersistedLearning.NoKey),
        )
        assertEquals(
            PhraseLearnGate.SKIP_DISABLED,
            phraseLearnGate(cachedLearning = false, persisted = PersistedLearning.NoKey),
        )
    }

    @Test
    fun `commit 与 skip 两条日志都带三值，缺一值就无法定位`() {
        val skip = phraseLearnGateLog(
            cachedLearning = true,
            persisted = PersistedLearning.Value(learning = false),
            gate = PhraseLearnGate.SKIP_DISABLED,
        )
        assertEquals("cached=true persisted=false gate=skip_disabled", skip)

        val write = phraseLearnGateLog(
            cachedLearning = true,
            persisted = PersistedLearning.Value(learning = true),
            gate = PhraseLearnGate.WRITE,
        )
        assertEquals("cached=true persisted=true gate=write", write)

        // 损坏态必须能一眼看出来，而不是伪装成 persisted=true/false
        val corrupted = phraseLearnGateLog(
            cachedLearning = true,
            persisted = PersistedLearning.Corrupted,
            gate = PhraseLearnGate.SKIP_DISABLED,
        )
        assertEquals("cached=true persisted=corrupted gate=skip_disabled", corrupted)
    }
}