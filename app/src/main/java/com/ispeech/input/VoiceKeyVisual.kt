package com.ispeech.input

/** 语音键键面两态：未录制 / 正在收音。 */
enum class VoiceKeyState { IDLE, RECORDING }

/**
 * 语音键录制态判定（纯函数，便于单测）。
 *
 * 只有「本次会话真的开始收音」才点亮键面：未授权、无可用识别器、模型未就绪、
 * 出错这几种「没开始收音」的路径都必须停在 [VoiceKeyState.IDLE]。
 */
object VoiceKeyVisual {
    fun state(started: Boolean, listening: Boolean, failed: Boolean): VoiceKeyState =
        if (started && listening && !failed) VoiceKeyState.RECORDING else VoiceKeyState.IDLE
}

/** 语音键点击语义：录制态再点即取消（丢弃本次结果），否则开始收音。 */
enum class VoiceTapAction { START, CANCEL }

object VoiceTapPolicy {
    fun onTap(listening: Boolean): VoiceTapAction =
        if (listening) VoiceTapAction.CANCEL else VoiceTapAction.START
}
