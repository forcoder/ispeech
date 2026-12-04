package com.ispeech.input

import org.junit.Assert.assertEquals
import org.junit.Test

/** AC-2 语音键录制态判定（[VoiceKeyVisual]）。 */
class VoiceKeyVisualTest {

    @Test
    fun `未开始收音时不点亮`() {
        assertEquals(
            VoiceKeyState.IDLE,
            VoiceKeyVisual.state(started = false, listening = false, failed = false),
        )
    }

    @Test
    fun `引擎标了收音但会话没开始——未授权、无识别器、模型未就绪——不点亮`() {
        assertEquals(
            VoiceKeyState.IDLE,
            VoiceKeyVisual.state(started = false, listening = true, failed = false),
        )
    }

    @Test
    fun `真正开始收音才点亮`() {
        assertEquals(
            VoiceKeyState.RECORDING,
            VoiceKeyVisual.state(started = true, listening = true, failed = false),
        )
    }

    @Test
    fun `结果到达或已停止后复位`() {
        assertEquals(
            VoiceKeyState.IDLE,
            VoiceKeyVisual.state(started = true, listening = false, failed = false),
        )
    }

    @Test
    fun `出错即复位`() {
        assertEquals(
            VoiceKeyState.IDLE,
            VoiceKeyVisual.state(started = true, listening = true, failed = true),
        )
    }
}

/** AC-3 录制态再点 = 取消（调用方据此 stop + 丢弃，不上屏）。 */
class VoiceTapPolicyTest {

    @Test
    fun `空闲时点击开始收音`() {
        assertEquals(VoiceTapAction.START, VoiceTapPolicy.onTap(listening = false))
    }

    @Test
    fun `录制态再点返回取消`() {
        assertEquals(VoiceTapAction.CANCEL, VoiceTapPolicy.onTap(listening = true))
    }
}
