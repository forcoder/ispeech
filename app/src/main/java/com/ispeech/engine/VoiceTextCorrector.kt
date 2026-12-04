package com.ispeech.engine

/**
 * 语音结果端侧同音纠错器：纯 Kotlin、不依赖 Context、不联网、不调用大模型。
 *
 * 规则：把识别文本按「连续汉字片段」切开，对其中 ≥[MIN_WORD_LEN] 字的窗口，
 * 用 `pinyin86.dict` 的音节与词频找出同音词条；**仅当**同音词条与原文等长、
 * 且词频严格高于原文（原文不在码表里按 0 计）时替换。标点 / 英文 / 数字 / emoji
 * 一个字符都不动，未命中逐字返回原文。
 *
 * 因此输出与输入**字符数恒等**：替换只发生在等长的汉字窗口内，其余原样拷贝。
 */
class VoiceTextCorrector(private val dict: PinyinDict) {

    private data class Word(val text: String, val weight: Int)

    /** 码表音节串 → 同音词条（纯汉字、2..[MAX_WORD_LEN] 字，词频降序）。 */
    private val wordsByCode: Map<String, List<Word>>

    /** 单字 → 读音（词频降序，去重后最多 [MAX_READINGS_PER_CHAR] 个）。 */
    private val readingsByChar: Map<Char, List<String>>

    init {
        val wordTable = HashMap<String, MutableList<Word>>(dict.size)
        val charTable = HashMap<Char, MutableList<Pair<String, Int>>>(4096)
        for (entry in dict.entries) {
            val text = entry.text
            if (text.isEmpty()) continue
            if (text.length == 1 && isHan(text[0]) && ' ' !in entry.code) {
                charTable.getOrPut(text[0]) { ArrayList(2) }.add(entry.code to entry.weight)
            }
            if (text.length in MIN_WORD_LEN..MAX_WORD_LEN && text.all(::isHan)) {
                wordTable.getOrPut(entry.code) { ArrayList(2) }.add(Word(text, entry.weight))
            }
        }

        val words = HashMap<String, List<Word>>(wordTable.size)
        for ((code, list) in wordTable) {
            list.sortWith(compareByDescending<Word> { it.weight }.thenBy { it.text })
            words[code] = list
        }
        val readings = HashMap<Char, List<String>>(charTable.size)
        for ((ch, list) in charTable) {
            readings[ch] = list
                .sortedWith(compareByDescending<Pair<String, Int>> { it.second }.thenBy { it.first })
                .map { it.first }
                .distinct()
                .take(MAX_READINGS_PER_CHAR)
        }
        wordsByCode = words
        readingsByChar = readings
    }

    /** 修正 [text]：只可能替换等长的连续汉字片段，其余字符原样保留。 */
    fun correct(text: String): String {
        if (text.isEmpty() || wordsByCode.isEmpty()) return text
        val out = StringBuilder(text.length)
        var i = 0
        while (i < text.length) {
            if (!isHan(text[i])) {
                out.append(text[i])
                i++
                continue
            }
            var end = i + 1
            while (end < text.length && isHan(text[end])) end++
            correctRun(text, i, end, out)
            i = end
        }
        return out.toString()
    }

    /** 逐位置取「最长可命中窗口」，未命中则原样输出当前字。 */
    private fun correctRun(text: String, start: Int, end: Int, out: StringBuilder) {
        var i = start
        while (i < end) {
            var len = minOf(MAX_WORD_LEN, end - i)
            var replaced = false
            while (len >= MIN_WORD_LEN) {
                val window = text.substring(i, i + len)
                val replacement = bestReplacement(window)
                if (replacement != null) {
                    out.append(replacement)
                    i += len
                    replaced = true
                    break
                }
                len--
            }
            if (!replaced) {
                out.append(text[i])
                i++
            }
        }
    }

    /** 同音替换：返回比原文词频更高、等长的同音词；不满足则返回 null。 */
    private fun bestReplacement(window: String): String? {
        val codes = codesOf(window) ?: return null
        var bestText: String? = null
        var bestWeight = 0
        var originalWeight = 0
        for (code in codes) {
            val bucket = wordsByCode[code] ?: continue
            for (word in bucket) {
                if (word.text.length != window.length) continue
                if (word.text == window) {
                    if (word.weight > originalWeight) originalWeight = word.weight
                } else if (word.weight > bestWeight) {
                    bestWeight = word.weight
                    bestText = word.text
                }
            }
        }
        return if (bestText != null && bestWeight > originalWeight) bestText else null
    }

    /**
     * 窗口 → 可能的音节串：逐字取读音并做笛卡尔积。
     *
     * 任一字符没有单字读音时不纠错（宁可不改，也不猜）；组合数超过
     * [MAX_COMBINATIONS] 时截断，保证长窗口的枚举有界。
     */
    private fun codesOf(window: String): List<String>? {
        val perChar = ArrayList<List<String>>(window.length)
        for (ch in window) {
            perChar.add(readingsByChar[ch] ?: return null)
        }
        var combos = listOf("")
        for (readings in perChar) {
            val next = ArrayList<String>(combos.size * readings.size)
            for (prefix in combos) {
                for (syllable in readings) {
                    next.add(if (prefix.isEmpty()) syllable else "$prefix $syllable")
                    if (next.size >= MAX_COMBINATIONS) break
                }
                if (next.size >= MAX_COMBINATIONS) break
            }
            combos = next
            if (combos.isEmpty()) return null
        }
        return combos
    }

    private companion object {
        /** 参与纠错的最短窗口（单字不做同音替换，避免整句被生僻同音字改写）。 */
        const val MIN_WORD_LEN = 2

        /** 参与纠错的最长窗口：与码表裁剪口径一致（4 字及以上仅收高频词）。 */
        const val MAX_WORD_LEN = 4

        /** 单字最多取几个读音，控制多音字的组合数。 */
        const val MAX_READINGS_PER_CHAR = 3

        /** 单个窗口最多枚举多少条音节串。 */
        const val MAX_COMBINATIONS = 48
    }
}

/** 只把 CJK 统一表意文字（含扩展 A）视为汉字；标点 / 英文 / 数字 / emoji 一律不动。 */
private fun isHan(ch: Char): Boolean =
    ch.code in 0x4E00..0x9FFF || ch.code in 0x3400..0x4DBF
