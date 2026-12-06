package com.ispeech.engine

/**
 * 宿主光标回调的「是否中断词组学习」判定（AC-3.4 后半、ADR-0001 §1 的 `F1`）。
 *
 * 原本这三条判据（组合区 / 自因宽限窗 / 位置容差）内联在
 * `IspeechImeService.onUpdateSelection` 里，单测只能覆盖最后一条纯函数，接线顺序无法被锁住：
 * 谁把 `!composing` 写反、或把宽限窗去掉，单测都还是绿的。所以把整条接线抽到这里，
 * `IspeechImeService` 只保留「取参数 → 调它 → 按返回值打日志」三行。
 *
 * 判据（与 ADR-0001 §1 一致）：
 * 1. `composing`（`candidatesStart >= 0`）：用户正在打下一个字的编码，本服务自己
 *    `setComposingText` 触发的回调，**不中断**；
 * 2. `withinSelfWrite`：刚写完 InputConnection 的 300 ms 宽限窗内，光标前移是上屏本身造成的，
 *    **不中断**（`F1` 的保护，去掉它每次正常上屏都会被自己中断，词组永远学不到）；
 * 3. 位置判据 [isSelfCausedSelectionChange]：超出容差 = 用户移了光标，**中断**。
 *
 * **不可交换的是「支配关系」，不是「语句先后」**：两条前置判据（1、2）必须支配最终的「中断」
 * 返回——只要位置判据先返回 true、宽限窗再也走不到，就是真实缺陷（实测该改法红 2 条）。反过来，
 * 把 `withinSelfWrite` 与位置判据都算成布尔再合，只是语义等价的改写（实测仍全绿），黑盒用例
 * 结构上无法区分，也不该区分——所以本文件不承诺第 2、3 条之间的书写顺序。
 * 组合区必须排最前：它单独一项就足以短路（实测删掉即红）。
 *
 * **与 VOCA-883（`fe98748`）的关系**：883 在同一位置加了第 4 条与时间无关的内容判据
 * （光标前文本 == 最近一次自写上屏原文 ⇒ 自因）。本基线不含 883（`grep shouldInterruptOnSelection`
 * 为空、`fe98748` 不在 `origin/main`），所以这里只有 883 之前的三条。函数**不叫**
 * `shouldInterruptOnSelection` 就是为了不和 883 重复声明：合入顺序 883 → 930 时，把 883 那条
 * 作为第 4 个前置参数接进本函数即可，签名与用例都只需加一列。
 *
 * 覆盖口径：三条判据的结构与先后由 `SelectionInterruptWiringTest` 表驱动锁住；「命中后真的清掉
 * 上一跳」由同类行为用例锁住（只改判定、忘了调 [PhraseLearningTracker.onInterrupt] 时会红）。
 *
 * @return true 表示「这是他因光标移动，必须中断」
 */
internal fun selectionInterruptsLearning(
    composing: Boolean,
    withinSelfWrite: Boolean,
    newSelStart: Int,
    lastCommittedCursor: Int,
    tolerance: Int,
): Boolean {
    if (composing) return false
    if (withinSelfWrite) return false
    return !isSelfCausedSelectionChange(newSelStart, lastCommittedCursor, tolerance)
}

/**
 * 把一次 `onUpdateSelection` 落到 [tracker] 上。
 *
 * 命中中断时**必须**调 [PhraseLearningTracker.onInterrupt]，否则上一跳还留在状态机里，
 * 下一次单字上屏会被当成第二跳学出词——这正是 VOCA-883 的真机现象。
 * 返回值供调用方决定是否打 `phrase_learn skipped reason=interrupt`（日志留在服务层，
 * 这里保持零 Android 依赖、可 JVM 单测）。
 */
internal fun applySelectionChange(
    composing: Boolean,
    withinSelfWrite: Boolean,
    newSelStart: Int,
    lastCommittedCursor: Int,
    tolerance: Int,
    tracker: PhraseLearningTracker,
): Boolean {
    val interrupt = selectionInterruptsLearning(
        composing = composing,
        withinSelfWrite = withinSelfWrite,
        newSelStart = newSelStart,
        lastCommittedCursor = lastCommittedCursor,
        tolerance = tolerance,
    )
    if (interrupt) tracker.onInterrupt()
    return interrupt
}