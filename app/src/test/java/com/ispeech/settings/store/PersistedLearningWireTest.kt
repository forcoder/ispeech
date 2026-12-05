package com.ispeech.settings.store

import androidx.datastore.preferences.PreferencesProto
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * 设置文件的**真实** protobuf 往返（VOCA-885 / AC-3.8）。
 *
 * 上一条 [PersistedLearningTest] 用假解码器锁语义；这一条用 DataStore 自己的
 * [PreferencesProto] 真编真解，证明生产路径（[readPersistedLearning] 的解码回调）不是靠 mock 过。
 *
 * 为什么必须单独锁：首版修复用的是 `keyboardSettingsFlow().first()`，它在 DataStore 1.0 上
 * 命中 `MutableStateFlow` 缓存、不碰磁盘，所以**任何不经过磁盘字节的测试都不可能发现缺陷**。
 * 这里直接把「磁盘上到底写了什么」当作输入。
 */
class PersistedLearningWireTest {

    private fun encode(vararg entries: Pair<String, Boolean>): ByteArray =
        PreferencesProto.PreferenceMap.newBuilder()
            .apply {
                entries.forEach { (key, value) ->
                    putPreferences(key, PreferencesProto.Value.newBuilder().setBoolean(value).build())
                }
            }
            .build()
            .toByteArray()

    private fun decode(bytes: ByteArray?): PersistedLearning =
        decodePersistedLearning(bytes = bytes) { raw ->
            PreferencesProto.PreferenceMap.parseFrom(raw).preferencesMap
        }

    @Test
    fun `真 protobuf：learning=false 读回关闭`() {
        assertEquals(PersistedLearning.Value(false), decode(encode(LEARNING_PREFERENCE_KEY to false)))
    }

    @Test
    fun `真 protobuf：learning=true 读回打开`() {
        assertEquals(PersistedLearning.Value(true), decode(encode(LEARNING_PREFERENCE_KEY to true)))
    }

    @Test
    fun `真 protobuf：只有别的键时是 NoKey，不是关闭`() {
        // 真实设置文件里通常还有 input_method_mode 等键；它们的存在不代表 learning 有值。
        val bytes = PreferencesProto.PreferenceMap.newBuilder()
            .putPreferences(
                "input_method_mode",
                PreferencesProto.Value.newBuilder().setString("WUBI").build(),
            )
            .build()
            .toByteArray()
        assertEquals(PersistedLearning.NoKey, decode(bytes))
    }

    @Test
    fun `真 protobuf：0 字节文件仍是 Corrupted`() {
        assertEquals(PersistedLearning.Corrupted, decode(ByteArray(0)))
    }

    @Test
    fun `真 protobuf：截断的字节解析失败按 Corrupted`() {
        val full = encode(LEARNING_PREFERENCE_KEY to false)
        val truncated = full.copyOf(full.size / 2)
        assertEquals(PersistedLearning.Corrupted, decode(truncated))
    }

    @Test
    fun `从磁盘字节到写库判定的端到端：磁盘写 false 就绝不 commit`() {
        // 这是 AC-3.8 的最小闭环：磁盘字节 → 解码 → 判定。缓存故意给 true（滞后现场）。
        val persisted = decode(encode(LEARNING_PREFERENCE_KEY to false))
        assertEquals(
            com.ispeech.engine.PhraseLearnGate.SKIP_DISABLED,
            com.ispeech.engine.phraseLearnGate(cachedLearning = true, persisted = persisted),
        )
    }
}