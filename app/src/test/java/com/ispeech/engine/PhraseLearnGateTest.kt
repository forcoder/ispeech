package com.ispeech.engine

import com.ispeech.settings.store.KeyboardSettings
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * 「用户词频学习」开关 → 写库判定（VOCA-885 / AC-3.8）。
 *
 * 修复前判定只看服务里缓存的 settings:开关已关、但订阅快照仍滞后成「开」时仍会写库。
 * 这里锁住新契约:写库那一刻读到的持久化值优先于缓存，缓存只作读取失败时的兜底。
 */
class PhraseLearnGateTest {

    @Test
    fun `开关关闭时不写库`() {
        assertEquals(
            PhraseLearnGate.SKIP_DISABLED,
            phraseLearnGate(
                cachedLearning = KeyboardSettings(learning = false).learning,
                persistedLearning = null,
            ),
        )
    }

    @Test
    fun `持久化开关已关时不写库——即使缓存仍滞后为开`() {
        assertEquals(
            PhraseLearnGate.SKIP_DISABLED,
            phraseLearnGate(
                cachedLearning = KeyboardSettings(learning = true).learning,
                persistedLearning = KeyboardSettings(learning = false).learning,
            ),
        )
    }

    @Test
    fun `开关打开时照常写库`() {
        assertEquals(
            PhraseLearnGate.WRITE,
            phraseLearnGate(cachedLearning = true, persistedLearning = true),
        )
        assertEquals(
            "缓存仍为关、持久化已是开:以持久化值为准，不能把功能锁死",
            PhraseLearnGate.WRITE,
            phraseLearnGate(cachedLearning = false, persistedLearning = true),
        )
    }

    @Test
    fun `读取持久化失败时回退缓存`() {
        assertEquals(
            PhraseLearnGate.WRITE,
            phraseLearnGate(cachedLearning = true, persistedLearning = null),
        )
        assertEquals(
            PhraseLearnGate.SKIP_DISABLED,
            phraseLearnGate(cachedLearning = false, persistedLearning = null),
        )
    }
}
