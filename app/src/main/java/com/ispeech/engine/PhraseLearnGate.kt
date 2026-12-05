package com.ispeech.engine

import com.ispeech.settings.store.PersistedLearning

/** 「用户词频学习」开关 → 是否写入用户词库。 */
internal enum class PhraseLearnGate { WRITE, SKIP_DISABLED }

/**
 * 词组学习写库判定（VOCA-885 / AC-3.8）。
 *
 * [cachedLearning] 是输入法服务里 DataStore 订阅的最新快照（可能是默认值，也可能滞后）。
 * [persisted] 是写库那一刻**从磁盘真实读回**的状态。
 *
 * 判定规则按「证据强度」排序：
 *  1. 磁盘明确写着关 → SKIP。这是 AC-3.8 的硬要求，任何缓存都不能推翻它。
 *  2. 磁盘明确写着开 → WRITE。AC-3.8 的反向要求：不能为了过 AC-3.8 把功能关死。
 *  3. 文件不存在 / 没有这个键 → 回退缓存。全新安装或用户从没改过，默认值是可信的。
 *  4. 文件存在却读不出来（真机 vc10 的 0 字节现场）→ SKIP。用户的选择已经丢了，
 *     此时拿默认值 `true` 冒充用户意图，正是「设置页显示关、日志却 commit」的由来；
 *     读不到证据就不写库（fail closed），把静默收集用户输入的风险降到零。
 */
internal fun phraseLearnGate(cachedLearning: Boolean, persisted: PersistedLearning): PhraseLearnGate {
    val enabled = when (persisted) {
        is PersistedLearning.Value -> persisted.learning
        PersistedLearning.AbsentFile, PersistedLearning.NoKey -> cachedLearning
        PersistedLearning.Corrupted -> false
    }
    return if (enabled) PhraseLearnGate.WRITE else PhraseLearnGate.SKIP_DISABLED
}

/**
 * 判定要打的三值诊断串：`cached` / `persisted` / `gate`。
 *
 * 真机复跑最需要分清的是「值没刷到」（persisted 与 cached 不一致）还是「分支被绕过」
 * （三值都对却仍 commit），所以 commit 与 skip 两条路径都要带上它 ——
 * vc10 恰恰走的是 commit，而当时的日志里一个 `persisted=` 都没有，无法定位。
 */
internal fun phraseLearnGateLog(
    cachedLearning: Boolean,
    persisted: PersistedLearning,
    gate: PhraseLearnGate,
): String {
    val persistedText = when (persisted) {
        is PersistedLearning.Value -> persisted.learning.toString()
        PersistedLearning.AbsentFile -> "absent_file"
        PersistedLearning.NoKey -> "no_key"
        PersistedLearning.Corrupted -> "corrupted"
    }
    return "cached=$cachedLearning persisted=$persistedText gate=${gate.name.lowercase()}"
}