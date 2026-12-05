package com.ispeech.engine

/** 「用户词频学习」开关 → 是否写入用户词库。 */
internal enum class PhraseLearnGate { WRITE, SKIP_DISABLED }

/**
 * 词组学习写库判定（VOCA-885 / AC-3.8）。
 *
 * [cachedLearning] 是输入法服务里 DataStore 订阅的最新快照，可能滞后于用户刚关掉的开关；
 * [persistedLearning] 是真正写库那一刻重读到的持久化值（读取失败为 null）。
 * 只要读到持久化值就以它为准，避免「开关已关、缓存仍开」时把已关闭的学习照写进词库；
 * 读不到时才回退缓存，保持原有行为。
 */
internal fun phraseLearnGate(cachedLearning: Boolean, persistedLearning: Boolean?): PhraseLearnGate {
    val enabled = persistedLearning ?: cachedLearning
    return if (enabled) PhraseLearnGate.WRITE else PhraseLearnGate.SKIP_DISABLED
}
