#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_crosscut.py —— 交叉复核：新增功能「接线是否闭环 / 声明与实现是否一致」

本脚本只读源码与资源，不编译、不联网；面向最近一轮新增功能做「断链体检」：

  1. LookupKind 新增 WUBIPHRASE / PINYIN 后：枚举 / order / when / 字符串资源 /
     设置页下拉过滤是否一致
  2. KeyAction.SWITCH_IME 全链路：KeyDef -> KeyboardLayouts(工具栏) -> SoftKeyboardView
     -> IspeechImeService -> InputMethodPanel -> layout xml -> 服务回调
  3. KeyboardLayoutKind.T9：枚举 / pages() / 数字页入口 / 追加页下标；并检查服务侧
     T9 缓冲（数字串 -> 字母串）是否接线
  4. 新增设置项（拼音混输 / 模糊音 / 繁体输出）：key -> 默认值 -> UI -> 持久化 ->
     引擎重建是否闭环（含「运行中的输入法服务是否会用上新引擎」）
  5. 输入统计：InputStats -> 服务埋点 -> StatsViewModel/StatsScreen -> 导航 STATS ->
     首页卡片
  6. 短语使用记录 PhraseUsageStore：是否只从 AppContainer 单例获取、面板是否零 IO
  7. 口径一致性：版本号唯一来源（build.gradle -> BuildConfig -> 两处展示）、注释 vs 枚举、
     校验脚本 vs 源码
  8. 语音输入（VOICE / ASR）全链路：KeyDef -> 工具栏 -> 服务状态机 -> VoiceInputController
     -> Manifest 权限 / queries -> AsrSettings -> 设置页 / 输入法内快捷面板 / 麦克风授权提示
     （VOCA-166：未授权跳转只由用户点候选条「去授权」触发，语音键路径不再自动跳页）
  8b. 语音「识别中」超时收敛（VOCA-231）：时限集中定义 -> 三段兜底 -> 超时必复位 + 可读文案
     -> 三种引擎（系统 / FunASR / Vosk）都接线 + 服务侧单一收尾出口
  8.2b「识别服务枚举」专项（VOCA-310）：枚举必须用服务方声明的
     `android.speech.RecognitionService`（不是调用方的 RECOGNIZE_SPEECH）、必须保留桩过滤
     （挡掉声明 BIND_VOICE_INTERACTION 的语音助手桩；真识别服务实测 permission=null，
     BIND_RECOGNITION_SERVICE 在系统里不存在、只能作记录不能作判据）、判定计数必须进 AsrTrace，
     拦下会话的 reason 必须走 RecognitionServices.REASON_*，且 ev=blocked 的两个打点出口
     （服务侧 traceVoiceBlocked / 控制器侧 traceBlocked）逐个钉住，少钉一个也 FAIL。
     拦下出口按**发射器**的调用点采集，不按 `AsrTrace.EV_BLOCKED` 这个 token 采集（打回项 4）：
     引用常量、把事件名写成裸串、把点号折下一行、ev 绕本地 `val`，这四种走
     `AsrTrace.w(` / `AsrTrace.i(` / `AsrTrace.line(` 的写法多一个没断言的出口都 FAIL；
     出口集合只统计**三词契约**（no_recognition_available / no_usable_service /
     service_bind_failed）的发射点，`already_listening` / `model_not_ready` / `no_mic_permission`
     属另一轴，不计入本集合。
     绕过封装直接 `Log.x(AsrTrace.TAG, …)` 也单独拦一条（条件项 C1），`AsrTrace.kt` 内部
     不带限定名的 `Log.w(TAG, line(…))` 是发射器本体，不在采集里。
     经 `import … as` 别名发射、把 TAG 存进变量、把 TAG 写成字面串 `"AsrTrace"` 三种写法实测走得出
     采集，**不在采集范围**（`tools/verify/check_voca310_gate.py` 的 N1 / N2 / N3），它们照样打出一行
     `ev=blocked`，破的是覆盖面被写成全称，不是「拦下必有归类」这条契约。
     上面这几句措辞与变异结果是否一致、条数是否漂了，由 `python3 tools/verify/check_voca310_gate.py`
     逐只复跑核对，不靠人肉对照；**覆盖的写法**：事件名裸串 / 绕本地 / 点号折下一行 / 绕过封装，
     **不在采集范围**：别名发射 / TAG 存变量 / TAG 写成字面串。
 9. 用户词库（模式维度 / 自造词 / 拼音态）：UserDictMode 声明 -> 文件格式兼容 -> 引擎按模式
     过滤 -> 服务长按记词 + 学习分流 -> 拼音态查询含用户词库 -> 短语不污染编码空间
10. 分类词库（细胞词库）：存储 / 索引解析 / 稳定 id / 分类头 / 引擎接线 / 设置页安装启停
11. 中文输入法（默认拼音 / 五笔 + 中英切换）：枚举 -> 持久化 -> 设置页 / 内置面板 -> 服务两态切换
12. 候选条字重（VOCA-56）：候选词常规字重、首选靠颜色 / 底色区分、类注释口径一致
13. 远端规则刷新链（VOCA-293）：拉取写盘 -> 变更信号 -> 快捷短语页重新读盘，顺序与文档口径锁定
14. 联想词上屏去重（VOCA-121）：AssociationCommit 规则 -> 服务 pickCandidate 联想分支接线 ->
    规则本身用 Python 复刻跑用例（「你」+「你好」不能变「你你好」；
    多字候选「指导老师」+「师专」不能变「指导老师师专」）
15. 词组自学习（VOCA-65 条目 3 / ADR-0001）：PhraseCodeDeriver / PhraseLearningTracker 纯函数
     -> WubiEngine 反向索引 -> 服务接线（onCommit / onInterrupt / reset / onUpdateSelection）
     -> 写盘线程与学习开关

输出：每条检查一行 `PASS` / `FAIL` / `WARN` 前缀；末尾 `SUMMARY: ...`。
任一 FAIL 时退出码为 1，否则为 0。

不依赖 cwd：仓库根用 Path(__file__).resolve().parents[2] 定位。
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JAVA = ROOT / "app" / "src" / "main" / "java" / "com" / "ispeech"
RES = ROOT / "app" / "src" / "main" / "res"

KEYDEF = JAVA / "input" / "keyboard" / "KeyDef.kt"
LAYOUTS = JAVA / "input" / "keyboard" / "KeyboardLayouts.kt"
T9 = JAVA / "input" / "keyboard" / "T9Layouts.kt"
VIEW = JAVA / "input" / "SoftKeyboardView.kt"
SERVICE = JAVA / "input" / "IspeechImeService.kt"
PANEL = JAVA / "input" / "InputMethodPanel.kt"
QUICK_PANEL = JAVA / "input" / "QuickPhrasePanel.kt"
CANDIDATE_VIEW = JAVA / "input" / "CandidateView.kt"
CANDIDATE_VIEW_XML = RES / "layout" / "candidate_view.xml"
LAYOUT_XML = RES / "layout" / "ime_input_view.xml"
STRINGS = RES / "values" / "strings.xml"
STRINGS_EN = RES / "values-en" / "strings.xml"

LOOKUP_CANDIDATE = JAVA / "engine" / "LookupCandidate.kt"
LOOKUP_ENGINE = JAVA / "engine" / "LookupEngine.kt"
COMPOSITE_ENGINE = JAVA / "engine" / "CompositeEngine.kt"
QUICK_LOCATOR = JAVA / "engine" / "QuickLocator.kt"
PYINYIN_ENGINE = JAVA / "engine" / "PinyinEngine.kt"

QUICK_SCREEN = JAVA / "settings" / "QuickPhrasesScreen.kt"
SETTINGS_STORE = JAVA / "settings" / "store" / "SettingsStore.kt"
KEYBOARD_SETTINGS = JAVA / "settings" / "store" / "KeyboardSettings.kt"
KEYBOARD_VM = JAVA / "settings" / "keyboard" / "KeyboardViewModel.kt"
KEYBOARD_SCREEN = JAVA / "settings" / "KeyboardScreen.kt"
DICTIONARY_SCREEN = JAVA / "settings" / "DictionaryScreen.kt"
DICTIONARY_VM = JAVA / "settings" / "dictionary" / "DictionaryViewModel.kt"

APP_CONTAINER = JAVA / "di" / "AppContainer.kt"
HAN_CONVERSION = JAVA / "data" / "HanConversion.kt"
INPUT_STATS = JAVA / "data" / "InputStats.kt"
PHRASE_USAGE = JAVA / "data" / "PhraseUsageStore.kt"
USER_DICT_STORE = JAVA / "data" / "UserDictStore.kt"
USER_DICT_ENGINE = JAVA / "engine" / "UserDictEngine.kt"

CELL_DICT_STORE = JAVA / "data" / "CellDictStore.kt"
CELL_DICT_ENGINE = JAVA / "engine" / "CellDictEngine.kt"
CHINESE_INPUT_METHOD = JAVA / "settings" / "store" / "ChineseInputMethod.kt"
INPUT_MODE = JAVA / "input" / "InputMode.kt"
INPUT_MODE_TEST = ROOT / "app" / "src" / "test" / "java" / "com" / "ispeech" / "input" / "InputModePolicyTest.kt"
ASSOCIATION_COMMIT = JAVA / "engine" / "AssociationCommit.kt"

VOICE_CONTROLLER = JAVA / "input" / "VoiceInputController.kt"
ASR_TIMING = JAVA / "input" / "AsrTiming.kt"
ASR_TRACE = JAVA / "input" / "AsrTrace.kt"
VOSK_ENGINE = JAVA / "input" / "VoskSpeechEngine.kt"
FUNASR_ENGINE = JAVA / "input" / "FunAsrSpeechEngine.kt"
ASR_TIMING_TEST = ROOT / "app" / "src" / "test" / "java" / "com" / "ispeech" / "input" / "AsrTimingTest.kt"
RECOGNITION_SERVICES_TEST = ROOT / "app" / "src" / "test" / "java" / "com" / "ispeech" / "input" / "RecognitionServicesTest.kt"
# 识别服务**自己**声明的 action（服务方），与调用方发起识别用的
# `android.speech.action.RECOGNIZE_SPEECH` 不是一回事 —— 拿后者枚举服务，命中永远是 0 条（VOCA-310）。
RECOGNITION_SERVICE_ACTION = "android.speech.RecognitionService"
SETTINGS_PANEL = JAVA / "input" / "SettingsPanel.kt"
ASR_SETTINGS = JAVA / "settings" / "store" / "AsrSettings.kt"
ASR_SCREEN = JAVA / "settings" / "asr" / "AsrSettingsScreen.kt"
ASR_VM = JAVA / "settings" / "asr" / "AsrSettingsViewModel.kt"
MANIFEST = ROOT / "app" / "src" / "main" / "AndroidManifest.xml"

STATS_SCREEN = JAVA / "settings" / "StatsScreen.kt"
STATS_VM = JAVA / "settings" / "stats" / "StatsViewModel.kt"
NAV_GRAPH = JAVA / "settings" / "nav" / "IspeechNavGraph.kt"
HOME_SCREEN = JAVA / "settings" / "HomeScreen.kt"
ABOUT_SCREEN = JAVA / "settings" / "AboutScreen.kt"
MAIN_ACTIVITY = JAVA / "settings" / "MainActivity.kt"
BUILD_GRADLE = ROOT / "app" / "build.gradle.kts"

# 13. 远端规则刷新链（VOCA-293）
SYNC_REPO = JAVA / "data" / "SyncRepository.kt"
REMOTE_CHANGES = JAVA / "data" / "RemoteRulesChanges.kt"
QUICK_VM = JAVA / "settings" / "quick" / "QuickPhrasesViewModel.kt"
SYNC_VM = JAVA / "settings" / "sync" / "SyncViewModel.kt"
QUICK_DOC = ROOT / "docs" / "quick-phrase-enhancement.md"

VERIFY_DIR = ROOT / "tools" / "verify"

_passed = 0
_failed = 0
_warned = 0


def report(level: str, message: str) -> None:
    global _passed, _failed, _warned
    print(f"{level}: {message}")
    if level == "PASS":
        _passed += 1
    elif level == "FAIL":
        _failed += 1
    elif level == "WARN":
        _warned += 1


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def read(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def check(cond: bool, ok: str, fail: str) -> None:
    """单一断言：cond 为真报 PASS，否则报 FAIL。"""
    report("PASS" if cond else "FAIL", ok if cond else fail)


# ─────────────────────────────────────────────────────────────
# 通用：括号匹配（尊重字符串 / 字符字面量）
# ─────────────────────────────────────────────────────────────

def find_matching_brace(text: str, open_idx: int) -> int:
    """返回 text[open_idx]（必须是 '{'）对应的 '}' 下标；找不到返回 -1。"""
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    i += 1
                i += 1
            i += 1
            continue
        if c == "'":
            i += 1
            while i < n and text[i] != "'":
                if text[i] == "\\":
                    i += 1
                i += 1
            i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def enum_members(text: str, enum_name: str):
    """解析 `enum class X { A, B(...), C; ... }` 的成员名；找不到返回 None。"""
    m = re.search(rf"enum\s+class\s+{re.escape(enum_name)}\s*(?:\([^)]*\))?\s*\{{", text)
    if not m:
        return None
    open_idx = text.index("{", m.start())
    end = find_matching_brace(text, open_idx)
    if end < 0:
        return None
    body = strip_comments(text[open_idx + 1:end])
    # 成员既可能一行一个（枚举体多行），也可能压在单行（`{ A, B, C }`），
    # 所以按「行首 / , / ; / {」作为边界统一抽取。
    return re.findall(r"(?:^|[\n,;{])\s*([A-Z][A-Z0-9_]*)", body)


def strip_comments(text: str) -> str:
    """去掉块注释与行注释（尊重字符串 / 字符字面量），避免注释里的词被当成代码。"""
    out = []
    i = 0
    n = len(text)
    while i < n:
        two = text[i:i + 2]
        if two == "/*":
            i = text.find("*/", i + 2)
            i = n if i < 0 else i + 2
            continue
        if two == "//":
            i = text.find("\n", i + 2)
            i = n if i < 0 else i
            continue
        c = text[i]
        if c in "\"'":
            quote = c
            out.append(c)
            i += 1
            while i < n and text[i] != quote:
                if text[i] == "\\":
                    out.append(text[i])
                    i += 1
                out.append(text[i])
                i += 1
            if i < n:
                out.append(text[i])
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def function_region(text: str, header_regex: str) -> str:
    """截取从 header_regex 匹配处到「下一个 4 空格缩进的 fun / 注释横幅」之间的源码。"""
    m = re.search(header_regex, text)
    if not m:
        return ""
    stop = re.search(r"\n    (?://|private fun |fun )", text[m.end():])
    end = m.end() + stop.start() if stop else len(text)
    return text[m.start():end]


def enclosing_fun(text: str, idx: int) -> str:
    """返回 text[idx] 落在哪个 `fun` 体内（顶层 / 匹配不到返回 ""）。

    用来把一次埋点调用归到它的**出口函数**上：这样「新增了没人断言的出口」和「把某个出口删了」
    都能被同一条断言抓到，不依赖调用点顺序或行号。
    """
    names = re.findall(r"\n[ \t]*(?:(?:private|internal|protected|suspend|override|open)\s+)*fun\s+(\w+)\s*[(<]", text[:idx])
    return names[-1] if names else ""


def when_subject_blocks(text: str):
    """产出 (subject, body) —— 所有 `when (subject) { ... }` 块。"""
    for m in re.finditer(r"\bwhen\s*\(([^()\n]*)\)\s*\{", text):
        open_idx = text.index("{", m.end() - 1)
        end = find_matching_brace(text, open_idx)
        if end < 0:
            continue
        yield m.group(1), text[open_idx:end]


def xml_ids(path: Path):
    try:
        text = read(path)
    except OSError:
        return set()
    return set(re.findall(r"@\+id/([A-Za-z_0-9]+)", text))


# ═════════════════════════════════════════════════════════════
# 1. LookupKind：WUBIPHRASE / PINYIN 全链路一致
# ═════════════════════════════════════════════════════════════

def check_lookup_kind() -> None:
    src = read(LOOKUP_CANDIDATE)
    if not src:
        report("FAIL", f"缺少 {rel(LOOKUP_CANDIDATE)}")
        return

    members = set(enum_members(src, "LookupKind") or [])
    expected = {"WUBI", "WUBIPHRASE", "PHRASE", "QUICKAPPLY", "PINYIN"}
    check(
        members == expected,
        f"LookupKind 枚举值 = {sorted(expected)}",
        f"LookupKind 枚举值应含 {sorted(expected)}，实际 {sorted(members)}",
    )

    # order getter：QUICKAPPLY(0) < PHRASE(1) < WUBI(2) < WUBIPHRASE(3) < PINYIN(4)
    order_map = dict(re.findall(r"(QUICKAPPLY|PHRASE|WUBI|WUBIPHRASE|PINYIN)\s*->\s*(\d+)", src))
    want = {"QUICKAPPLY": "0", "PHRASE": "1", "WUBI": "2", "WUBIPHRASE": "3", "PINYIN": "4"}
    check(
        order_map == want,
        f"LookupKind.order：{want}（应用<短语<单字<词组<拼音）",
        f"LookupKind.order 应为 {want}，实际 {order_map}",
    )

    # CandidateRanking 真的用 kind.order 排序（不是只声明不实现）
    ranking = read(LOOKUP_ENGINE)
    check(
        "a.kind.order" in ranking and "b.kind.order" in ranking,
        "CandidateRanking 用 kind.order 排序（声明有被使用）",
        f"未在 {rel(LOOKUP_ENGINE)} 找到 kind.order 排序（LookupKind.order 可能是死代码）",
    )
    check(
        "kind.order" in read(COMPOSITE_ENGINE) or "CandidateRanking.comparator" in read(COMPOSITE_ENGINE),
        "CompositeEngine.lookup 走 CandidateRanking 排序",
        f"{rel(COMPOSITE_ENGINE)} 未使用 CandidateRanking 排序",
    )

    # 每个 when(只看 LookupKind 主题) 必须覆盖 5 个分支或有 else
    when_bad = []
    for path in sorted(JAVA.rglob("*.kt")):
        text = read(path)
        if "LookupKind" not in text:
            continue
        for subject, body in when_subject_blocks(text):
            if "kind" not in subject.lower():
                continue
            branches = set(re.findall(r"LookupKind\.([A-Z][A-Z0-9_]*)\s*->", body))
            if branches and branches != expected and "else ->" not in body:
                when_bad.append(f"{rel(path)} when({subject}) 缺 {sorted(expected - branches)}")
    check(
        not when_bad,
        "所有 when(LookupKind) 均覆盖全部 5 个分支",
        "when(LookupKind) 分支不全：" + "；".join(when_bad),
    )

    # 设置页下拉必须排除由引擎产出、不应人工指定的两个 kind
    quick_screen = read(QUICK_SCREEN)
    check(
        "it != LookupKind.WUBIPHRASE" in quick_screen and "it != LookupKind.PINYIN" in quick_screen,
        "QuickPhrasesScreen 下拉过滤排除 WUBIPHRASE / PINYIN（引擎产出，不人工指定）",
        f"{rel(QUICK_SCREEN)} 下拉未同时排除 WUBIPHRASE 与 PINYIN",
    )

    # 5 个来源角标的字符串资源，中英都要有
    kind_res = {"lookup_kind_wubi", "lookup_kind_wubi_phrase",
                "lookup_kind_pinyin", "lookup_kind_phrase", "lookup_kind_quickapply"}
    for path in (STRINGS, STRINGS_EN):
        names = set(re.findall(r'<string\s+name="([^"]+)"', read(path)))
        missing = sorted(kind_res - names)
        check(
            not missing,
            f"{rel(path)} 含全部 5 个 lookup_kind_* 字符串",
            f"{rel(path)} 缺字符串：{missing}",
        )

    # 设置页 lookupKindRes 把两个新 kind 映射到对应资源（不是漏分支 / 错资源）
    check(
        "LookupKind.WUBIPHRASE -> R.string.lookup_kind_wubi_phrase" in quick_screen
        and "LookupKind.PINYIN -> R.string.lookup_kind_pinyin" in quick_screen,
        "lookupKindRes：WUBIPHRASE->lookup_kind_wubi_phrase、PINYIN->lookup_kind_pinyin",
        f"{rel(QUICK_SCREEN)} lookupKindRes 未正确映射 WUBIPHRASE / PINYIN",
    )


# ═════════════════════════════════════════════════════════════
# 2. KeyAction.SWITCH_IME 全链路
# ═════════════════════════════════════════════════════════════

def check_switch_ime_chain() -> None:
    keydef = read(KEYDEF)
    view = read(VIEW)
    service = read(SERVICE)
    panel = read(PANEL)
    xml = read(LAYOUT_XML)

    check(
        "SWITCH_IME" in (enum_members(keydef, "KeyAction") or []),
        "KeyAction 声明了 SWITCH_IME",
        f"{rel(KEYDEF)} 的 KeyAction 未声明 SWITCH_IME",
    )
    check(
        "KeyAction.SWITCH_IME" in view,
        "SoftKeyboardView 工具栏含 KeyAction.SWITCH_IME（「⌨输入法」）",
        f"{rel(VIEW)} 工具栏未出现 KeyAction.SWITCH_IME",
    )
    check(
        "KeyAction.SWITCH_IME -> openPanel(Panel.SWITCH_IME)" in service
        or ("KeyAction.SWITCH_IME ->" in service and "Panel.SWITCH_IME" in service),
        "IspeechImeService.handleSoftKey 处理 SWITCH_IME -> Panel.SWITCH_IME",
        f"{rel(SERVICE)} handleSoftKey 未把 SWITCH_IME 接到 Panel.SWITCH_IME",
    )
    check(
        "SWITCH_IME" in (enum_members(service, "Panel") or []),
        "Service Panel 枚举含 SWITCH_IME",
        f"{rel(SERVICE)} Panel 枚举缺 SWITCH_IME",
    )
    check(
        "Panel.SWITCH_IME" in service and "inputMethodPanel?.visibility" in service,
        "updatePanelVisibility 用 Panel.SWITCH_IME 控制 inputMethodPanel 显隐",
        f"{rel(SERVICE)} updatePanelVisibility 未绑定 Panel.SWITCH_IME",
    )
    check(
        "input_method_panel" in xml_ids(LAYOUT_XML) and "com.ispeech.input.InputMethodPanel" in xml,
        "layout ime_input_view.xml 声明 @+id/input_method_panel（InputMethodPanel）",
        f"{rel(LAYOUT_XML)} 缺 @+id/input_method_panel 或 InputMethodPanel 标签",
    )
    check(
        all(token in panel for token in ("onPick", "onClose", "onSystemPicker", "fun submit(")),
        "InputMethodPanel 暴露 onPick / onClose / onSystemPicker / submit",
        f"{rel(PANEL)} 缺 onPick/onClose/onSystemPicker/submit 之一",
    )
    bound = (
        "R.id.input_method_panel" in service
        and "imeSwitcher.onPick" in service
        and "imeSwitcher.onClose" in service
        and "imeSwitcher.onSystemPicker" in service
    )
    check(
        bound,
        "服务绑定 input_method_panel 并接上 onPick/onClose/onSystemPicker",
        f"{rel(SERVICE)} 未完整绑定输入法切换面板三个回调",
    )
    check(
        "setInputMethod(token, id)" in service and "showInputMethodPicker()" in service,
        "切换走 setInputMethod(window token)，失败兜底 showInputMethodPicker",
        f"{rel(SERVICE)} 未同时实现 setInputMethod 与 showInputMethodPicker 兜底",
    )
    guard_count = service.count("panel == Panel.QUICK_PHRASE &&")
    check(
        guard_count >= 4,
        f"面板键盘分支加 QUICK_PHRASE 守卫（{guard_count} 处），SWITCH_IME 面板下字母不会误进筛选",
        f"{rel(SERVICE)} 面板键盘分支守卫不足（仅 {guard_count} 处），SWITCH_IME 面板下按键可能误触发",
    )

    # KeyAction 声明 vs 服务分支：每个声明的 action 都必须在服务里有分支
    declared = set(enum_members(keydef, "KeyAction") or [])
    wired = set(re.findall(r"KeyAction\.([A-Z][A-Z0-9_]*)\s*->", service))
    missing = sorted(declared - wired)
    check(
        not missing,
        f"handleSoftKey 覆盖全部 {len(declared)} 个 KeyAction（无声明未接线的按键行为）",
        f"{rel(SERVICE)} handleSoftKey 未处理 KeyAction：{missing}",
    )


# ═════════════════════════════════════════════════════════════
# 3. KeyboardLayoutKind.T9
# ═════════════════════════════════════════════════════════════

def check_t9() -> None:
    keydef = read(KEYDEF)
    layouts = read(LAYOUTS)
    t9 = read(T9)
    view = read(VIEW)
    service = read(SERVICE)

    kinds = set(enum_members(keydef, "KeyboardLayoutKind") or [])
    check("T9" in kinds, "KeyboardLayoutKind 声明了 T9", f"{rel(KEYDEF)} 未声明 KeyboardLayoutKind.T9")

    # pages() 的 when 覆盖全部 kind（含 T9 -> T9Layouts.pages()）
    pages_body = ""
    for subject, body in when_subject_blocks(layouts):
        if subject.strip() == "kind":
            pages_body = body
            break
    covered = set(re.findall(r"KeyboardLayoutKind\.([A-Z][A-Z0-9_]*)\s*->", pages_body))
    check(
        covered and not (kinds - covered),
        f"KeyboardLayouts.pages() 的 when 覆盖 {sorted(kinds)}",
        f"pages() 未覆盖 KeyboardLayoutKind：{sorted(kinds - covered)}",
    )
    check(
        "KeyboardLayoutKind.T9 -> T9Layouts.pages()" in pages_body,
        "pages() 把 T9 分派给 T9Layouts.pages()",
        "pages() 的 T9 分支未指向 T9Layouts.pages()",
    )
    check(
        re.search(
            r"fun\s+pages\(\)\s*:\s*List<KeyboardPage>\s*=\s*"
            r"listOf\(digitPage\(\),\s*punctuationPage\(\)\)",
            t9,
        ) is not None,
        "T9Layouts.pages() = 数字页 + `1` 标点页两页",
        "T9Layouts.pages() 结构与「digitPage() + punctuationPage()」不一致",
    )

    # 九宫格入口在数字页底行（工具栏已满，入口让给数字页）
    numbers_body = function_region(layouts, r"fun\s+numbers\s*\(\s*\)\s*:\s*KeyboardPage\s*=")
    check(
        "t9SwitchKey()" in numbers_body and "KeyboardLayoutKind.T9" in layouts,
        "数字页（123）底行含 t9SwitchKey() -> KeyboardLayoutKind.T9 入口",
        f"{rel(LAYOUTS)} numbers() 底行未提供 T9 入口（t9SwitchKey）",
    )

    # 追加页下标是按「总页数 - 本组页数」反推，不是硬编码
    check(
        "KeyboardLayouts.symbols().size - moreSymbolPages().size" in t9
        and "KeyboardLayouts.emoji().size - kaomojiPages().size" in t9,
        "moreSymbolFirstPage / kaomojiFirstPage 按总页数反推（不硬编码）",
        f"{rel(T9)} 追加页下标疑似硬编码（与 KeyboardLayouts 追加位置可能漂移）",
    )
    check(
        "+ T9Layouts.moreSymbolPages()" in layouts and "+ T9Layouts.kaomojiPages()" in layouts,
        "KeyboardLayouts.symbols()/emoji() 末尾确实追加了更多符号 / 颜文字页",
        f"{rel(LAYOUTS)} 未在符号 / 表情页末尾追加 T9Layouts 页（入口页下标会指空）",
    )

    # 服务侧 T9 缓冲（数字串 -> 字母串）接线：布局能进，但按下 2-9 会怎样？
    service_uses_t9 = ("T9Layouts" in service) or ("isT9CodeKey" in service)
    view_uses_t9 = ("T9Layouts" in view)
    digits_are_char = "output = digit" in t9 and "KeyDef.char(" in t9
    if not (service_uses_t9 or view_uses_t9) and digits_are_char:
        report(
            "FAIL",
            "T9 九宫格可进入（数字页「9键」），但服务侧未接线 T9 缓冲："
            "T9Layouts 的 2-9 是 KeyAction.CHAR(output=\"2\"..\"9\")，"
            f"{rel(SERVICE)} / {rel(VIEW)} 既未引用 T9Layouts 也未判断 isT9CodeKey，"
            "按 2-9 会走 handleChar 的非字母分支直接上屏数字，数字串→字母展开不生效"
            "（见 docs/t9-and-symbols.md 第 4 节「T9 缓冲归主 Agent」）",
        )
    else:
        report("PASS", "T9 服务侧缓冲已接线（引用 T9Layouts 或 isT9CodeKey）")

    # 服务侧细节：数字串缓冲 / 上屏 / 查询源 / 与五笔缓冲互斥
    check(
        "t9Digits" in service and "handleT9Digit" in service
        and "refreshT9Candidates()" in service and "fun commitT9()" in service,
        "T9 缓冲链路完整：t9Digits -> handleT9Digit -> refreshT9Candidates -> commitT9",
        f"{rel(SERVICE)} 缺少 t9Digits / handleT9Digit / refreshT9Candidates / commitT9 之一",
    )
    container_src = read(APP_CONTAINER)
    check(
        "AppContainer.pinyinEngine(" in service and "fun pinyinEngine(" in container_src,
        "T9 查询源是九宫格专用拼音引擎（AppContainer.pinyinEngine），与「拼音混输」开关解耦",
        "T9 未接拼音引擎：数字展开出的字母串会去查五笔，候选语义不对",
    )
    check(
        "fun engineGeneration(" in container_src and "engineGeneration++" in container_src,
        "AppContainer 暴露引擎代次，供服务判断「设置变了要重建引擎」",
        "AppContainer 未暴露引擎代次，服务无法发现 invalidateEngine 后的设置变化",
    )
    check(
        "hasGlyph" in service and "fun List<LookupCandidate>.withoutTofu()" in service,
        "候选展示前按字形过滤（无字形生僻字不再显示成豆腐块）",
        f"{rel(SERVICE)} 未做 hasGlyph 过滤，非 BMP 生僻字候选会显示豆腐块",
    )


# ═════════════════════════════════════════════════════════════
# 4. 新增设置项：拼音混输 / 模糊音 / 繁体输出
# ═════════════════════════════════════════════════════════════

def check_new_settings() -> None:
    store = read(SETTINGS_STORE)
    settings = read(KEYBOARD_SETTINGS)
    vm = read(KEYBOARD_VM)
    screen = read(KEYBOARD_SCREEN)
    container = read(APP_CONTAINER)
    service = read(SERVICE)

    # 持久化 key
    keys = {"pinyin_mixed", "fuzzy_pinyin", "traditional_output"}
    missing_keys = sorted(k for k in keys if f'booleanPreferencesKey("{k}")' not in store)
    check(
        not missing_keys,
        f"SettingsStore 声明持久化 key：{sorted(keys)}",
        f"{rel(SETTINGS_STORE)} 缺持久化 key：{missing_keys}",
    )

    # 数据类字段
    fields = {"pinyinMixed", "fuzzyPinyin", "traditionalOutput"}
    missing_fields = sorted(f for f in fields if f not in settings)
    check(
        not missing_fields,
        f"KeyboardSettings 含字段 {sorted(fields)}",
        f"{rel(KEYBOARD_SETTINGS)} 缺字段：{missing_fields}",
    )

    # flow 读取（默认值兜底）
    missing_flow = sorted(
        f for f, key in (("pinyinMixed", "KEY_PINYIN_MIXED"),
                         ("fuzzyPinyin", "KEY_FUZZY_PINYIN"),
                         ("traditionalOutput", "KEY_TRADITIONAL_OUTPUT"))
        if not re.search(rf"{f}\s*=\s*prefs\[{key}\]", store)
    )
    check(
        not missing_flow,
        "keyboardSettingsFlow 读取三个新 key（带默认值兜底）",
        f"{rel(SETTINGS_STORE)} keyboardSettingsFlow 未读取：{missing_flow}",
    )

    # setter
    missing_setter = sorted(
        name for name in ("setPinyinMixed", "setFuzzyPinyin", "setTraditionalOutput")
        if f"suspend fun {name}(" not in store
    )
    check(
        not missing_setter,
        "SettingsStore 三个 setter 齐全",
        f"{rel(SETTINGS_STORE)} 缺 setter：{missing_setter}",
    )

    # ViewModel：三个开关 + 两个引擎相关开关触发 invalidateEngine
    vm_missing = sorted(
        n for n in ("setPinyinMixed", "setFuzzyPinyin", "setTraditionalOutput") if f"fun {n}(" not in vm
    )
    check(
        not vm_missing,
        "KeyboardViewModel 暴露三个 setter",
        f"{rel(KEYBOARD_VM)} 缺方法：{vm_missing}",
    )
    pinyin_block = re.search(r"fun setPinyinMixed.*?\n    \}", vm, re.S)
    fuzzy_block = re.search(r"fun setFuzzyPinyin.*?\n    \}", vm, re.S)
    check(
        bool(pinyin_block) and "AppContainer.invalidateEngine()" in pinyin_block.group(0)
        and bool(fuzzy_block) and "AppContainer.invalidateEngine()" in fuzzy_block.group(0),
        "拼音混输 / 模糊音 setter 均调用 AppContainer.invalidateEngine()",
        f"{rel(KEYBOARD_VM)} 拼音混输 / 模糊音 setter 未触发 invalidateEngine",
    )

    # UI 开关
    ui_missing = sorted(
        title for title, handler in (("拼音混输", "setPinyinMixed"),
                                     ("模糊音", "setFuzzyPinyin"),
                                     ("繁体输出", "setTraditionalOutput"))
        if f'title = "{title}"' not in screen or f"viewModel.{handler}(it)" not in screen
    )
    check(
        not ui_missing,
        "KeyboardScreen 三个开关均绑定 ViewModel",
        f"{rel(KEYBOARD_SCREEN)} 开关未绑定：{ui_missing}",
    )

    # 引擎构建把两个开关透传下去
    check(
        "pinyin = keyboard.pinyinMixed" in container and "fuzzyPinyin = keyboard.fuzzyPinyin" in container,
        "AppContainer.buildEngineFromSettings 把 pinyinMixed/fuzzyPinyin 透传给 buildComposite",
        f"{rel(APP_CONTAINER)} 未把两个拼音开关透传给 QuickLocator.buildComposite",
    )
    locator = read(QUICK_LOCATOR)
    check(
        "pinyin: Boolean = false" in locator and "fuzzyPinyin: Boolean = false" in locator
        and "kind = LookupKind.PINYIN" in locator,
        "QuickLocator.buildComposite 支持 pinyin/fuzzyPinyin 参数并挂 PINYIN 档位",
        f"{rel(QUICK_LOCATOR)} buildComposite 参数或 PINYIN 档位缺失",
    )

    # 繁体输出：服务侧读 settings.traditionalOutput + HanConversion 惰性装载
    check(
        "settings.traditionalOutput" in service and "HanConversion.toTraditional(text)" in service,
        "服务 convertHan 读 settings.traditionalOutput 并调用 HanConversion.toTraditional",
        f"{rel(SERVICE)} 未把繁体开关接到上屏转换",
    )
    han = read(HAN_CONVERSION)
    check(
        "AppContainer.applicationContext()" in han and "ensureInstalled" in han,
        "HanConversion 惰性装载（AppContainer 兜底），无需显式 install",
        f"{rel(HAN_CONVERSION)} 未实现惰性装载，繁体开关可能永远拿不到映射",
    )

    # 闭环缺口：运行中的服务是否会用上新引擎？
    # 机制：AppContainer 引擎代次自增 <- invalidateEngine()，服务比对代次重取引擎。
    generation_ok = (
        "fun engineGeneration()" in container
        and "engineGeneration++" in container
        and "refreshEngineIfStale()" in service
        and "refreshEngineIfStale" in service
        and "engine = latest" in service
    )
    check(
        generation_ok,
        "服务按引擎代次重取引擎（AppContainer.engineGeneration -> refreshEngineIfStale），"
        "改「拼音混输 / 模糊音」不必重启输入法进程",
        "服务只在 onCreate 取一次引擎：invalidateEngine() 只清缓存，"
        "运行中的输入法进程仍用旧引擎（新开/关「拼音混输 / 模糊音」需重启输入法进程才生效）",
    )


# ═════════════════════════════════════════════════════════════
# 5. 输入统计 + 导航
# ═════════════════════════════════════════════════════════════

def check_stats_chain() -> None:
    stats = read(INPUT_STATS)
    service = read(SERVICE)
    vm = read(STATS_VM)
    screen = read(STATS_SCREEN)
    nav = read(NAV_GRAPH)
    home = read(HOME_SCREEN)

    check(
        "fun get(context: Context)" in stats and "cached" in stats,
        "InputStats.get 进程内单例",
        f"{rel(INPUT_STATS)} 未提供带缓存的 InputStats.get",
    )
    check(
        "InputStats.get(this)" in service
        and "stats.recordCommit(" in service
        and "stats.recordQuery()" in service,
        "服务埋点：recordCommit / recordQuery 均落到 InputStats.get",
        f"{rel(SERVICE)} 统计埋点未接 InputStats",
    )
    check(
        "InputStats.get(" in vm,
        "StatsViewModel 读 InputStats.get",
        f"{rel(STATS_VM)} 未使用 InputStats.get",
    )
    check(
        "fun StatsScreen(onBack: () -> Unit)" in screen,
        "StatsScreen 签名与导航调用一致（onBack 参数）",
        f"{rel(STATS_SCREEN)} 签名与导航调用不一致",
    )
    check(
        'const val STATS = "stats"' in nav and "composable(IspeechRoutes.STATS)" in nav
        and "StatsScreen(onBack" in nav,
        "导航注册 STATS 路由 -> StatsScreen",
        f"{rel(NAV_GRAPH)} 缺 STATS 路由或未指向 StatsScreen",
    )
    check(
        "onOpenStats" in home and "onOpenStats" in nav and "输入统计" in home,
        "首页「输入统计」卡片 -> onOpenStats -> 导航 STATS",
        f"{rel(HOME_SCREEN)} / {rel(NAV_GRAPH)} 首页卡片与导航未接上",
    )


# ═════════════════════════════════════════════════════════════
# 6. PhraseUsageStore 单例 / 面板零 IO
# ═════════════════════════════════════════════════════════════

def check_phrase_usage_singleton() -> None:
    offenders = []
    for path in sorted(JAVA.rglob("*.kt")):
        if path == APP_CONTAINER:
            continue
        if "PhraseUsageStore.open(" in read(path):
            offenders.append(rel(path))
    check(
        not offenders,
        "PhraseUsageStore.open( 只在 AppContainer 出现（全局单例，避免整文件重写互相覆盖）",
        f"以下文件绕过 AppContainer 自行 open：{offenders}",
    )
    service = read(SERVICE)
    check(
        "AppContainer.phraseUsage(this)" in service,
        "服务通过 AppContainer.phraseUsage(this) 取单例",
        f"{rel(SERVICE)} 未通过 AppContainer.phraseUsage 取 store",
    )
    panel = read(QUICK_PANEL)
    check(
        "AppContainer" not in panel and "File(" not in panel
        and "readText" not in panel and "writeText" not in panel,
        "QuickPhrasePanel 零 IO / 零 AppContainer（暂停存与渲染分离）",
        f"{rel(QUICK_PANEL)} 出现 IO 或 AppContainer 依赖（应只回调服务）",
    )


# ═════════════════════════════════════════════════════════════
# 7. 口径一致性
# ═════════════════════════════════════════════════════════════

def check_consistency() -> None:
    # 7.1 版本号唯一来源：app/build.gradle.kts 的 versionName -> BuildConfig.VERSION_NAME
    #     （VOCA-233：原先 MainActivity 另存一份 ISPEECH_VERSION="1.5"，出 1.6 包后
    #      主页 / 关于页仍显示 1.5，用户可见面的「凭版本号分辨包」失效）
    gradle = read(BUILD_GRADLE)
    m = re.search(r'versionName\s*=\s*"([^"]+)"', gradle)
    gradle_ver = m.group(1) if m else "?"
    hardcoded = sorted(
        rel(p) for p in JAVA.rglob("*.kt")
        if re.search(r'const val\s+\w*VERSION\w*\s*=\s*"[0-9][^"]*"', read(p))
    )
    check(
        gradle_ver != "?",
        f"版本号来源存在：app/build.gradle.kts versionName={gradle_ver}",
        "app/build.gradle.kts 未解析出 versionName（BuildConfig.VERSION_NAME 会是空串）",
    )
    check(
        not hardcoded,
        "版本号无第二处硬编码常量（唯一来源 = build.gradle versionName）",
        f"以下文件又写了版本常量，会和包版本脱节：{hardcoded}",
    )
    display_offenders = []
    for name, path, marker in (
        ("HomeScreen", HOME_SCREEN, '"版本 v${BuildConfig.VERSION_NAME}"'),
        ("AboutScreen", ABOUT_SCREEN, "R.string.about_version, BuildConfig.VERSION_NAME"),
    ):
        text = read(path)
        if "import com.ispeech.BuildConfig" not in text or marker not in text:
            display_offenders.append(name)
    check(
        not display_offenders,
        "主页「版本 v*」与关于页「版本 *」都读 BuildConfig.VERSION_NAME",
        f"版本展示未改读 BuildConfig（会显示旧版本号）：{display_offenders}",
    )

    # 7.2 排序注释口径：CandidateRanking / CompositeEngine 的注释是否提到新档位
    for path in (LOOKUP_ENGINE, COMPOSITE_ENGINE):
        text = read(path)
        if "应用 < 短语" in text and "拼音" not in text.split("应用 < 短语", 1)[1][:40]:
            report(
                "WARN",
                f"{rel(path)} 排序注释仍写「应用 < 短语 < 词库单字 < 词库词组」，"
                "未包含新增的 PINYIN 档位（代码已含 5 档，注释少一档）",
            )
        else:
            report("PASS", f"{rel(path)} 排序注释包含 PINYIN 档位口径")

    # 7.3 源码里的 isFillViewport（HorizontalScrollView 的正确属性名）
    view = read(VIEW)
    check(
        "isFillViewport = true" in view and "fillViewport = true" not in view,
        "SoftKeyboardView 使用 HorizontalScrollView 的正确属性 isFillViewport",
        f"{rel(VIEW)} 出现编译不过的 `fillViewport`（应为 `isFillViewport`）",
    )
    t9_check = read(VERIFY_DIR / "check_t9.py")
    check(
        '"isFillViewport = true" in view' in t9_check,
        "check_t9.py 断言口径与源码一致（isFillViewport = true）",
        "check_t9.py 的断言字符串与源码不一致（断言会失败）",
    )

    # 7.4 校验脚本口径：check_input_logic expected_kinds 是否含 T9
    logic = read(VERIFY_DIR / "check_input_logic.py")
    m3 = re.search(r"expected_kinds\s*=\s*\{([^}]*)\}", logic)
    kinds = set(re.findall(r'"([A-Z0-9_]+)"', m3.group(1))) if m3 else set()
    declared = set(enum_members(read(KEYDEF), "KeyboardLayoutKind") or [])
    check(
        kinds == declared and "T9" in kinds,
        "check_input_logic.expected_kinds 与 KeyboardLayoutKind 声明一致（含 T9）",
        f"check_input_logic.expected_kinds={sorted(kinds)} 与声明 {sorted(declared)} 不一致",
    )
    if "四个值" in logic or "四个分支" in logic:
        report(
            "WARN",
            "check_input_logic.py 文案仍写「四个值 / 四个分支」，但断言已含 T9（文案滞后，仅措辞问题）",
        )

    # 7.5 layout xml 能解析（输入法根视图）
    try:
        ET.parse(LAYOUT_XML)
        report("PASS", f"{rel(LAYOUT_XML)} 可被 ElementTree 解析")
    except Exception as exc:  # noqa: BLE001
        report("FAIL", f"{rel(LAYOUT_XML)} XML 解析失败：{exc!r}")

    # 7.6 文档口径：t9-and-symbols.md 声明「T9 缓冲归主 Agent」是否已兑现
    doc = read(ROOT / "docs" / "t9-and-symbols.md")
    if doc and "T9 缓冲" in doc:
        service = read(SERVICE)
        if "T9Layouts" in service or "isT9CodeKey" in service:
            report("PASS", "docs/t9-and-symbols.md 声明的服务侧 T9 缓冲已兑现")
        else:
            report(
                "WARN",
                "docs/t9-and-symbols.md 第 4 节声明「服务侧 T9 缓冲归主 Agent」，"
                "但源码仍未实现（与本文档口径不符）",
            )


# ═════════════════════════════════════════════════════════════
# 8. 语音输入（VOICE / ASR）全链路
# ═════════════════════════════════════════════════════════════

def _named_strings(path: Path) -> set:
    """取 strings.xml 全部 <string name="..."> 的名字；解析失败返回空集。"""
    try:
        root = ET.parse(path).getroot()
    except Exception:  # noqa: BLE001
        return set()
    return {el.get("name") for el in root.findall("string") if el.get("name")}


def check_voice_chain() -> None:
    keydef = read(KEYDEF)
    view = read(VIEW)
    service = read(SERVICE)
    controller = read(VOICE_CONTROLLER)
    panel = read(SETTINGS_PANEL)
    ime_xml = read(LAYOUT_XML)
    manifest = read(MANIFEST)
    asr = read(ASR_SETTINGS)
    store = read(SETTINGS_STORE)
    nav = read(NAV_GRAPH)
    home = read(HOME_SCREEN)
    activity = read(MAIN_ACTIVITY)
    candidate_view = read(CANDIDATE_VIEW)

    # 8.1 语音键：声明 -> 工具栏 -> 服务分支
    check(
        "VOICE" in (enum_members(keydef, "KeyAction") or []),
        "KeyAction 声明了 VOICE",
        f"{rel(KEYDEF)} 的 KeyAction 未声明 VOICE",
    )
    check(
        "KeyAction.VOICE" in view and '"🎤"' in view,
        "SoftKeyboardView 工具栏含 KeyAction.VOICE（「🎤」）",
        f"{rel(VIEW)} 工具栏未出现 KeyAction.VOICE「🎤」",
    )
    check(
        "KeyAction.VOICE -> toggleVoiceInput()" in service,
        "handleSoftKey 把 VOICE 接到 toggleVoiceInput()",
        f"{rel(SERVICE)} handleSoftKey 未把 VOICE 接到 toggleVoiceInput()",
    )

    # 8.1b 按住说话：三种引擎都要接线（系统引擎曾因早退直接失效）。
    #       引擎由 FunASR 切换（临时切换到 VOSK/VOCA-190 前的断线）恢复为 FunASR 默认并保留
    #       VOSK：按下按 asr.engine 分派到 FunAsrSpeechEngine / VoskSpeechEngine /
    #       VoiceInputController，松手由各自 finish() 收尾。
    down = function_region(service, r"private fun onVoicePressDown\(")
    up = function_region(service, r"private fun onVoicePressUp\(")
    down_tokens = (
        "if (asr.engine == AsrEngine.FUNASR)",
        "toggleFunAsrVoice()",
        "if (asr.engine == AsrEngine.VOSK)",
        "toggleVoskVoice()",
        "toggleVoiceInput()",
    )
    up_tokens = (
        "if (asr.engine == AsrEngine.FUNASR)",
        "funasrVoice?.finish()",
        "if (asr.engine == AsrEngine.VOSK)",
        "voskVoice?.finish()",
        "voiceController?.finish()",
    )
    missing = [f"按下缺 {t}" for t in down_tokens if t not in down]
    missing += [f"松手缺 {t}" for t in up_tokens if t not in up]
    check(
        not missing,
        "按住说话对三种引擎都接线（FunASR / VOSK / 系统识别）：按下开始收音、抬起收尾上屏",
        f"{rel(SERVICE)} 按住说话接线缺项：{missing}",
    )
    check(
        "fun finish()" in controller and "stopListening()" in controller,
        "VoiceInputController 提供 finish()：松手收尾但保留回调（结果仍要上屏）",
        f"{rel(VOICE_CONTROLLER)} 缺少 finish()：系统引擎按松手无法收尾上屏",
    )

    # 8.2 VoiceInputController：系统识别器的关键约束
    controller_tokens = (
        "class VoiceInputController",
        ": RecognitionListener",
        "SpeechRecognizer.isRecognitionAvailable",
        "createSpeechRecognizer(context, component)",
        "EXTRA_CALLING_PACKAGE",
        "ERROR_RECOGNIZER_BUSY",
        "recognizer?.destroy()",
    )
    missing = [t for t in controller_tokens if t not in controller]
    check(
        not missing,
        "VoiceInputController 覆盖系统识别器 / 忙重试 / 释放麦克风 / 宿主包名 / 自定义组件",
        f"{rel(VOICE_CONTROLLER)} 缺少关键实现：{missing}",
    )

    # 8.2b 识别服务枚举：action 用对 + 桩过滤留住 + 判定结果有埋点（VOCA-310）
    #      这类错误的代价不对称：不崩、不报错，只是每次静默返回 0 条，语音键于是永远进不到
    #      「识别中」。所以正反两个方向都查——枚举处不许出现调用方 action，
    #      发起识别处也不许被「顺手改」成服务方 action。
    #      过滤判据按**实测**取（2026-12-02 API 34 镜像 + 华为 ALN-AL00 对照）：真识别服务
    #      （AiAi / GoogleTTS）均 `permission=null`，系统 92 个 BIND_* 里没有
    #      `BIND_RECOGNITION_SERVICE`（该字符串在系统里根本不存在），所以判据只能是
    #      「挡掉挂在 BIND_VOICE_INTERACTION 上的语音助手桩」，不能是「权限等于某个真服务权限」——
    #      后者恒假，1(a) 永远到不了（代码审查官 2026-12-02 裁决）。
    #      「点了语音键却没进识别中」不许存在查不到日志的路径：出口有两个（服务侧统一入口
    #      traceVoiceBlocked / 控制器侧 startListening 的绑定失败），两处各有一条断言，
    #      外加一条「main 里 ev=blocked 的出口集合就是这两个」的结构性断言——多一个没钉住的出口也 FAIL。
    #      出口集合按**发射器**（AsrTrace.w/i/line 的调用点）采集，不按 `AsrTrace.EV_BLOCKED` 这个
    #      token 采集——ev 形参是无类型 String，新出口写裸串 "blocked" 与引用常量在编译期、字节码、
    #      logcat 上一模一样，按 token 采集会从断言底下走过去（VOCA-310 打回项 4）。
    query_region = strip_comments(function_region(controller, r"private fun queryServices\("))
    probe_region = strip_comments(function_region(controller, r"private fun probeUsableServices\("))
    intent_region = strip_comments(function_region(controller, r"private fun buildIntent\("))
    usable_region = strip_comments(function_region(controller, r"private fun usableService\("))
    stub_judge = strip_comments(function_region(controller, r"internal fun isUsableRecognitionService\("))
    blocked_region = strip_comments(function_region(controller, r"fun blockedReason\("))
    reason_consts = strip_comments(controller)
    svc = strip_comments(service)
    toggle_region = strip_comments(function_region(svc, r"private fun toggleVoiceInput\("))
    blocked_trace = strip_comments(function_region(svc, r"private fun traceVoiceBlocked\("))
    bind_region = strip_comments(function_region(controller, r"private fun startListening\("))
    recognition_test = read(RECOGNITION_SERVICES_TEST)
    # ev=blocked 的打点出口，按 (文件, 所在函数) 归属；下面几条断言一一对着它。
    # 采的是**发射器**（AsrTrace.w / AsrTrace.i / AsrTrace.line 的调用点）：ev 传的是常量还是裸串，
    # 行为完全相同，所以两种写法都要算进出口集合（VOCA-310 打回项 4）。
    # 点号与实参之间允许换行（`AsrTrace` ↵ `.w(…)` 是同一条语句），`AsrTrace.line()` 也算发射
    # （它和 w/i 的形参同序，第二个实参就是事件名）。事件名取值从 AsrTrace.kt 现读，门禁不另抄一份。
    # 采集只到**带限定名**的调用点：`import … as` 别名、TAG 存进变量、TAG 写成字面串三种走得出
    # （check_voca310_gate.py 的 N1/N2/N3 实测），别把下面两条正则当成全称覆盖。
    m_ev_blocked = re.search(r'const val EV_BLOCKED\s*=\s*"([^"]+)"', strip_comments(read(ASR_TRACE)))
    ev_blocked_value = m_ev_blocked.group(1) if m_ev_blocked else ""

    def top_level_arg(body: str, i: int):
        """从下标 i 读到下一个顶层逗号 / 右括号，返回 (实参文本, 该逗号的下标)。

        按括号与引号配平，是为了让 `if (x) AsrTrace.EV_EMPTY else AsrTrace.EV_RESULT` 这种
        ev 写法（PR #12 里就有）不被切成半截 —— 只按 [^,] 截会误报成违规。
        """
        depth, quote, chars = 0, None, []
        while i < len(body):
            c = body[i]
            if quote is not None:
                if c == quote:
                    quote = None
            elif c in '"\'':
                quote = c
            elif c in "([{":
                depth += 1
            elif c in ")]}":
                if depth == 0 and c == ")":
                    break
                depth -= 1
            elif c == "," and depth == 0:
                break
            chars.append(c)
            i += 1
        return "".join(chars).strip(), i

    # 三个 reason 的契约取值（从源码现读，门禁不另抄一份字面量）
    contract_reasons = set(re.findall(r'REASON_[A-Z_]+\s*=\s*"([^"]+)"', strip_comments(controller)))

    blocked_sites = set()
    ev_sites = []
    raw_tag_sites = []
    for kt in sorted(JAVA.rglob("*.kt")):
        kt_body = strip_comments(read(kt))
        for m in re.finditer(r"AsrTrace\s*\.\s*(?:w|i|line)\s*\(", kt_body):
            _, comma = top_level_arg(kt_body, m.end())  # 第一实参 = sessionId
            ev, _ = top_level_arg(kt_body, comma + 1)   # 第二实参 = 事件名
            site = (kt.name, enclosing_fun(kt_body, m.start()), ev)
            ev_sites.append(site)
            literals = re.findall(r'"([^"]*)"', ev)
            if re.search(r"AsrTrace\.EV_BLOCKED\b", ev) or ev_blocked_value in literals:
                # 只把**三词契约**的出口算进集合：`already_listening` / `model_not_ready` /
                # `no_mic_permission` 属另一轴（PR #12 另有 9 处），它们不是「识别服务不可用」的归类。
                call = kt_body[m.start():m.start() + 400]
                # 出口两种写法：调用点直接引用 REASON_* 常量，或把 reason 作为形参转发到统一入口
                # （服务侧 traceVoiceBlocked 的 `"reason" to reason`）。其余 reason 属另一轴。
                if (
                    re.search(r'RecognitionServices\.REASON_[A-Z_]+', call)
                    or any(f'"{r}"' in call for r in contract_reasons)
                    or '"reason" to reason' in call
                ):
                    blocked_sites.add(site[:2])
        # 绕过封装、自己拿 AsrTrace.TAG 发日志：事件名不再经过任何形参，
        # 上面的 ev 常量断言与出口集合都读不到它。AsrTrace.kt 内部的
        # `Log.w(TAG, line(…))` 不带限定名，是发射器本体，不在采集范围。
        for m in re.finditer(r"Log\s*\.\s*\w+\s*\(\s*AsrTrace\s*\.\s*TAG\s*,", kt_body):
            raw_tag_sites.append((kt.name, enclosing_fun(kt_body, m.start())))
    off_ev = sorted(
        s for s in ev_sites
        if re.search(r'"[^"]*"', s[2]) or not re.search(r"AsrTrace\.EV_\w+", s[2])
    )
    check(
        bool(ev_sites) and not off_ev,
        "AsrTrace 打点的 ev 实参只由 AsrTrace.EV_* 常量给出（不写字面量、不绕本地常量）",
        f"app/src/main 下这些打点调用点的第二个实参不是 AsrTrace.EV_* 常量引用：{off_ev} —— "
        f"ev 形参是无类型 String，写成裸串 \"blocked\"（或绕一道本地常量）与引用常量编出来的字节码、"
        f"打进 logcat 的一模一样，上面的出口集合与 docs 里的 grep 口径都抓不到这种新出口"
        f"（VOCA-310 打回项 4）",
    )
    check(
        not raw_tag_sites,
        "事件名一律经 AsrTrace 封装发射（main 里没有直接 Log.x(AsrTrace.TAG, …) 的调用点）",
        f"app/src/main 下这些调用点绕过 AsrTrace.w / i / line 直接拿 AsrTrace.TAG 发日志：{raw_tag_sites} —— "
        f"这种写法的事件名不经过形参，ev 常量断言与下面的出口集合都读不到它，"
        f"拦下会话可以再加一个没断言的出口（VOCA-310 条件项 C1）",
    )

    m_action = re.search(r'const val SERVICE_INTERFACE\s*=\s*"([^"]+)"', strip_comments(controller))
    action_value = m_action.group(1) if m_action else ""
    check(
        action_value == RECOGNITION_SERVICE_ACTION,
        f"识别服务 action 常量取值正确（SERVICE_INTERFACE={action_value or '<缺失>'}）",
        f"{rel(VOICE_CONTROLLER)} 的 SERVICE_INTERFACE 取值是 {action_value!r}，应为 "
        f"{RECOGNITION_SERVICE_ACTION!r}（VOCA-310：写成调用方的 RECOGNIZE_SPEECH 就查不到任何服务）",
    )

    m_queries = re.search(r"<queries>.*?</queries>", manifest, re.S)
    declared = set(re.findall(r'<action\s+android:name="([^"]+)"', m_queries.group(0))) if m_queries else set()
    check(
        bool(action_value) and action_value in declared,
        "枚举用的 action 与 Manifest <queries> 声明同一个值（targetSdk 34 包可见性）",
        f"SERVICE_INTERFACE={action_value!r} 不在 {rel(MANIFEST)} 的 <queries> action 名单 {sorted(declared)} 里："
        f"包可见性没放行，查询照样拿不到服务",
    )
    check(
        "queryIntentServices" in query_region and "RecognitionServices.SERVICE_INTERFACE" in query_region,
        "枚举识别服务走服务方 action（RecognitionServices.SERVICE_INTERFACE）",
        f"{rel(VOICE_CONTROLLER)} 的 queryIntentServices 没用 RecognitionServices.SERVICE_INTERFACE "
        f"（VOCA-310 回归：命中集合恒为 0，前置判定把有服务的机器也判成「无可用服务」）",
    )
    check(
        bool(query_region) and "ACTION_RECOGNIZE_SPEECH" not in query_region,
        "枚举处没有再出现调用方 action",
        f"{rel(VOICE_CONTROLLER)} queryServices() 里仍拿 RecognizerIntent.ACTION_RECOGNIZE_SPEECH 枚举服务"
        f"（VOCA-310 原缺陷）",
    )
    check(
        "RecognizerIntent.ACTION_RECOGNIZE_SPEECH" in intent_region,
        "发起识别仍用调用方 action（buildIntent 没被顺手改掉）",
        f"{rel(VOICE_CONTROLLER)} buildIntent() 不再用 RecognizerIntent.ACTION_RECOGNIZE_SPEECH："
        f"两个 action 又被混为一谈",
    )
    check(
        bool(usable_region) and "isUsableRecognitionService(" in usable_region,
        "可用判据 = 挡掉声明 BIND_VOICE_INTERACTION 的语音助手桩（实测真服务均 permission=null）",
        f"{rel(VOICE_CONTROLLER)} usableService() 不再调用 isUsableRecognitionService："
        f"丢掉桩过滤，华为 FakeRecognitionService 会以「说完不出字」复发",
    )
    check(
        bool(stub_judge) and "STUB_RECOGNITION_PERMISSION" in stub_judge,
        "桩判据本体在纯函数里（isUsableRecognitionService），JVM 单测可直接钉住",
        f"{rel(VOICE_CONTROLLER)} 找不到 isUsableRecognitionService()：桩过滤判据被内联回调用点，"
        f"单测与门禁都抓不住「判据被删」",
    )
    check(
        "isUsableRecognitionService(" in strip_comments(controller)
        and re.search(r"permission\s*!=\s*STUB_RECOGNITION_PERMISSION", strip_comments(controller)),
        "桩过滤判据「不等于 STUB_RECOGNITION_PERMISSION 即放行」（纯函数，单测覆盖）",
        f"{rel(VOICE_CONTROLLER)} 的 isUsableRecognitionService 不再按 STUB_RECOGNITION_PERMISSION 放行："
        f"判据方向反了会把正常机器整机拦死（1(a) 永远到不了）",
    )
    check(
        "BIND_PERMISSION" in strip_comments(controller)
        and "permission == RecognitionServices.BIND_PERMISSION" not in strip_comments(controller)
        and not re.search(r"permission\s*==\s*(?:RecognitionServices\.)?BIND_PERMISSION",
                          strip_comments(controller)),
        "BIND_RECOGNITION_SERVICE 只作记录、不作判据（系统里没有这个权限，等它等于把自己判死）",
        f"{rel(VOICE_CONTROLLER)} 又有地方拿 BIND_PERMISSION 当过滤判据："
        f"2026-12-02 实测系统 `pm list permissions` 里没有该权限，真服务 permission=null，"
        f"按它过滤会恒判「无可用服务」（VOCA-310 代码审查官裁决）",
    )
    check(
        all(t in probe_region for t in ("AsrTrace.EV_BIND", '"services" to', '"usable" to', '"dropped" to',
                                        '"requested" to', '"first_usable" to')),
        "探测结果进 AsrTrace：五字段（services / usable / dropped / requested / first_usable）一行可见",
        f"{rel(VOICE_CONTROLLER)} probeUsableServices() 缺 ev=bind 五字段埋点（VOCA-310 验收口径 1(b)）",
    )
    check(
        "controller.probeBlockedReason(asr" in toggle_region,
        "语音键的前置判定走纯函数 probeBlockedReason（判定与埋点不脱节）",
        f"{rel(SERVICE)} toggleVoiceInput() 不再问 controller.probeBlockedReason(asr)："
        f"判定又散回调用点，单测与门禁都管不到（VOCA-310 打回项 2）",
    )
    check(
        "traceVoiceBlocked(RecognitionServices.REASON_NO_RECOGNITION_AVAILABLE)" in toggle_region,
        "拦下分支之一：控制器为空的会话走 traceVoiceBlocked 归类",
        f"{rel(SERVICE)} toggleVoiceInput() 的 controller == null 分支不再调用"
        f" traceVoiceBlocked(REASON_NO_RECOGNITION_AVAILABLE)：输入法销毁后的那一按又是静默出口"
        f"（VOCA-310 打回项 2）",
    )
    check(
        "traceVoiceBlocked(blocked)" in toggle_region,
        "拦下分支之二：探测判定拦下的会话走 traceVoiceBlocked（no_usable_service 的实际出口）",
        f"{rel(SERVICE)} toggleVoiceInput() 里 probeBlockedReason 返回非空后不再调用"
        f" traceVoiceBlocked(blocked)：桩服务机型「点了语音键却没进识别中」只剩文案、"
        f"logcat 里没有 ev=blocked（VOCA-310 打回项 2 的探测分支）",
    )
    check(
        "AsrTrace.EV_BLOCKED" in blocked_trace and '"reason" to reason' in blocked_trace,
        "服务侧统一入口 traceVoiceBlocked 把 reason 打进 AsrTrace",
        f"{rel(SERVICE)} traceVoiceBlocked() 不再打 AsrTrace ev=blocked + reason："
        f"拦下会话的三种原因（no_recognition_available / no_usable_service / service_bind_failed）在日志里消失",
    )
    check(
        "traceBlocked(RecognitionServices.REASON_SERVICE_BIND_FAILED" in bind_region,
        "拦下分支之三：绑定失败在 startListening 里归到 service_bind_failed（经控制器统一出口）",
        f"{rel(VOICE_CONTROLLER)} startListening() 不再把绑定失败归到"
        f" RecognitionServices.REASON_SERVICE_BIND_FAILED：探测放行、识别器却建不起来那条路"
        f"又回到只有文案没有归类（VOCA-310 验收口径 1(b)）",
    )
    blocked_exit = strip_comments(function_region(controller, r"private fun traceBlocked\("))
    check(
        "AsrTrace.EV_BLOCKED" in blocked_exit and '"reason" to reason' in blocked_exit,
        "控制器侧统一出口 traceBlocked 把 reason 打进 AsrTrace（两个 reason 共用一处发射点）",
        f"{rel(VOICE_CONTROLLER)} traceBlocked() 不再打 AsrTrace ev=blocked + reason："
        f"no_recognition_available / service_bind_failed 在日志里消失",
    )
    check(
        blocked_sites == {("IspeechImeService.kt", "traceVoiceBlocked"),
                          ("VoiceInputController.kt", "traceBlocked")},
        "ev=blocked 的打点出口有两个、逐个被上面钉住（采集范围内没有第三处未断言的出口：仅指写成 "
        "`AsrTrace.w/i/line(` 或 `Log.x(AsrTrace.TAG, …)` 这两种带限定名的调用点）",
        f"app/src/main 下 AsrTrace 打点里 ev=blocked 的实际出口（按发射器调用点采集：`AsrTrace.w/i/line`，"
        f"点号换行与写裸串都算；绕过封装的 `Log.x(AsrTrace.TAG, …)` 由上面一条单独拦）是 "
        f"{sorted(blocked_sites)}，应为 "
        f"[('IspeechImeService.kt', 'traceVoiceBlocked'), ('VoiceInputController.kt', 'traceBlocked')]："
        f"少一个说明拦下会话又出现查不到日志的路径，多一个说明新增了没配断言、也没进 docs 表格的出口"
        f"（VOCA-310 打回项 2）。采集范围只到带限定名的调用点为止：`import … as` 别名发射、TAG 存进变量、"
        f"TAG 写成字面串 `\"AsrTrace\"` 三种写法走得出这一条（见 check_voca310_gate.py 的 N1/N2/N3）",
    )
    check(
        not re.search(
            r'"(no_usable_service|no_recognition_available|service_bind_failed)"',
            toggle_region + bind_region,
        )
        and not re.search(
            r'"reason"\s+to\s*"(no_usable_service|no_recognition_available|service_bind_failed)"',
            toggle_region + bind_region,
        ),
        "服务侧与控制器侧都不写裸 reason 字面量（词汇单一来源 = RecognitionServices.REASON_*）",
        f"{rel(SERVICE)} toggleVoiceInput() 或 {rel(VOICE_CONTROLLER)} startListening() 里把 reason"
        f" 写成了内联字面量：绕过 RecognitionServices.REASON_* 会让改名时漏改一处，取证命令按不到（VOCA-310）",
    )
    check(
        all(
            m in reason_consts
            for m in (
                'REASON_NO_RECOGNITION_AVAILABLE = "no_recognition_available"',
                'REASON_NO_USABLE_SERVICE = "no_usable_service"',
                'REASON_SERVICE_BIND_FAILED = "service_bind_failed"',
            )
        ),
        "三个 reason 字面量稳定（docs/voice-input.md 的取证命令按它们 grep）",
        f"{rel(VOICE_CONTROLLER)} 的 REASON_* 常量取值变了：docs 里的 grep 关键字与历史日志都对不上",
    )
    check(
        "!recognitionAvailable -> REASON_NO_RECOGNITION_AVAILABLE" in blocked_region
        and "usableServices == 0 -> REASON_NO_USABLE_SERVICE" in blocked_region,
        "「服务可绑定 / 不可绑定」两态分别归到两个 reason（纯函数，单测覆盖）",
        f"{rel(VOICE_CONTROLLER)} RecognitionServices.blockedReason() 不再按 available / usable 两态分流："
        f"桩服务机型与无服务机型又在日志里混成一类",
    )
    check(
        RECOGNITION_SERVICES_TEST.exists()
        and "REASON_NO_RECOGNITION_AVAILABLE" in recognition_test
        and "REASON_NO_USABLE_SERVICE" in recognition_test,
        "单测覆盖前置判定两态（放行 / 拦下），不只守 action 取值",
        f"{rel(RECOGNITION_SERVICES_TEST)} 缺 blockedReason 两态断言：判定改回去没人拦",
    )
    # 口径 2 的第三向：拦下分支漏打点必须 FAIL（PR #12 / #38 合并后新增的 regressions 面）
    check(
        "isUsableRecognitionService(" in recognition_test and "STUB_RECOGNITION_PERMISSION" in recognition_test,
        "单测守住桩过滤判据（真服务 permission=null 必须放行、BIND_VOICE_INTERACTION 必须挡）",
        f"{rel(RECOGNITION_SERVICES_TEST)} 缺桩过滤判据的负向用例：判据删掉或方向写反没人拦",
    )

    # 8.3 服务接线：创建 / 销毁 / 语音态上屏与取消
    service_tokens = (
        "VoiceInputController(applicationContext)",
        "voiceController?.destroy()",
        "voiceActive",
        "private fun commitVoice()",
        "private fun cancelVoice(",
        'codeOverride = "语音"',
    )
    missing = [t for t in service_tokens if t not in service]
    check(
        not missing,
        "服务接线完整：创建 / 销毁 Controller + 语音候选上屏 / 取消 + 编码区「语音」",
        f"{rel(SERVICE)} 语音接线缺项：{missing}",
    )

    # 8.4 麦克风授权（VOCA-166）：Manifest 声明 + 包可见性 + 「点击才跳」桥
    check(
        "android.permission.RECORD_AUDIO" in manifest
        and "android.speech.RecognitionService" in manifest
        and "<queries>" in manifest,
        "Manifest 声明 RECORD_AUDIO 且 queries 暴露 RecognitionService（targetSdk 34 包可见性）",
        f"{rel(MANIFEST)} 缺 RECORD_AUDIO 或 queries/RecognitionService",
    )
    # 根因：语音键自己 startActivity 抢前台 -> 宿主退后台、mInputShown=false、整个键盘消失。
    # 现在未授权只挂候选条提示，跳转只由用户点按钮发起（两处语音入口都不许再直接跳页）。
    sys_entry = function_region(service, r"private fun toggleVoiceInput\(")
    vosk_entry = function_region(service, r"private fun toggleVoskVoice\(")
    auto_jump = [
        name
        for name, region in (("toggleVoiceInput", sys_entry), ("toggleVoskVoice", vosk_entry))
        if "requestMicPermission" in region or "startActivity" in region
        or "openMicAuthorization" in region
    ]
    check(
        bool(sys_entry) and bool(vosk_entry) and not auto_jump
        and "showMicPermissionPrompt()" in service,
        "语音键未授权只出候选条提示，不再自动跳页（toggleVoiceInput / toggleVoskVoice）",
        f"{rel(SERVICE)} 仍在语音键路径上自动跳页（键盘会随宿主退后台）：{auto_jump}",
    )
    # 语义断言而不是「调用点数 == N」：将来接第三条语音链路（E3 设置页入口）时，
    # 计数断言会以门禁失败的形式误伤，而按函数名逐条要求只会在真的漏改时红。
    wired = [name for name, region in (("toggleVoiceInput", sys_entry), ("toggleVoskVoice", vosk_entry))
             if "showMicPermissionPrompt()" in region]
    check(
        len(wired) == 2,
        "两条语音链路（系统识别 / VOSK）各自都接到同一个授权提示入口",
        f"{rel(SERVICE)} 有语音入口没走 showMicPermissionPrompt：漏 {sorted({'toggleVoiceInput', 'toggleVoskVoice'} - set(wired))}",
    )
    # 第三条语音链路（FunASR，VOCA-190 / PR #6）只在与 166 提示流并存时约束：
    # ① 单独树上旧 requestMicPermission 定义仍在、本节不触发；④ 合入后旧名必须是
    # 指向提示流的兼容 helper，FunASR 未授权分支同样不许自动跳页。
    funasr_entry = function_region(service, r"private fun toggleFunAsrVoice\(")
    if funasr_entry and "showMicPermissionPrompt()" in service:
        helper = function_region(service, r"private fun requestMicPermission\(")
        check(
            ("showMicPermissionPrompt()" in funasr_entry or "requestMicPermission()" in funasr_entry)
            and "startActivity" not in funasr_entry
            and "openMicAuthorization" not in funasr_entry
            and bool(helper)
            and "showMicPermissionPrompt()" in helper
            and "startActivity" not in helper,
            "FunASR 语音入口未授权分支同样只出候选条提示（旧名 requestMicPermission 为兼容 helper，不自动跳页）",
            f"{rel(SERVICE)} toggleFunAsrVoice / requestMicPermission 兼容层未接入 showMicPermissionPrompt 提示流",
        )
    jump_region = function_region(service, r"private fun launchMicIntent\(")
    check(
        "onMicActionClicked = { openMicAuthorization() }" in service
        and "micActionLabel()" in service
        and "MicGrantAction.jumpPlan(micPermanentlyDenied)" in service
        and "firstOrNull { launchMicIntent(it) }" in service
        and "Settings.ACTION_APPLICATION_DETAILS_SETTINGS" in service,
        "授权跳转只由候选条按钮点击发起：永久拒绝直达应用权限页、逐项尝试且首个成功即止（一次点击最多切一次前台）",
        f"{rel(SERVICE)} 缺「按钮 -> 跳转」闭环，或跳转不再受 jumpPlan 约束",
    )
    # 跳转目标是跨进程系统组件，EMUI 等 ROM 可抛 SecurityException / IllegalArgumentException；
    # 这些调用在输入法进程的点击回调里，未捕获 = IME 崩、键盘整个消失（就是本 issue 的 P1 症状）。
    check(
        bool(jump_region) and "catch (t: Throwable)" in jump_region
        and "mic_auth_jump_failed" in jump_region and "t.javaClass.name" in jump_region
        and ", t)" in jump_region,
        "跳转按 Throwable 兜底，并记一条含异常类型、带栈的 mic_auth_jump_failed（ADR-001 决策 3）",
        f"{rel(SERVICE)} launchMicIntent 的异常边界不合规，跳转失败会变成输入法崩溃",
    )
    failure_region = function_region(service, r"private fun showMicJumpFailure\(")
    check(
        "voice_permission_open_failed" in service
        and "micJumpInFlight = false" in failure_region
        and "renderCandidateView()" in failure_region,
        "跳转失败有可读兜底文案 + 复位在途状态并保留按钮可重试（不静默、不自动循环弹）",
        f"{rel(SERVICE)} 跳转失败兜底缺文案或未复位 micJumpInFlight（按钮会永久灰着）",
    )
    # 授权按钮必须是候选区的「兄弟控件」：做成候选项会被空格 / 数字键按上屏语义误触发，
    # 放进 itemContainer 会被每次刷新的 removeAllViews() 清掉（UX 硬约束）
    bar_xml = read(CANDIDATE_VIEW_XML)
    idx_items = bar_xml.find("@+id/candidate_items")
    idx_scroll_close = bar_xml.find("</HorizontalScrollView>")
    idx_mic = bar_xml.find("@+id/candidate_mic_action")
    check(
        -1 not in (idx_items, idx_scroll_close, idx_mic)
        and idx_items < idx_scroll_close < idx_mic
        and 'android:minHeight="44dp"' in bar_xml[idx_mic:]
        and "R.id.candidate_mic_action" in candidate_view,
        "候选条授权按钮在候选区之外（兄弟控件）且触摸目标 ≥44dp",
        f"{rel(CANDIDATE_VIEW_XML)} 授权按钮位置 / 尺寸不合规（不能是候选项）",
    )
    check(
        "actionLabel: String? = null" in candidate_view
        and "actionEnabled: Boolean = true" in candidate_view
        and "private fun renderMicAction(actionLabel: String?, enabled: Boolean)" in candidate_view
        and "onMicActionClicked" in candidate_view
        # 按钮状态若另开一条公开写入通道，任何一次 update() 都会把它恢复成可点，
        # 于是「点了没反应」的在途态在界面上仍显示可用（UX 硬约束①同源）
        and "fun setMicActionEnabled" not in candidate_view
        and "actionEnabled = !micJumpInFlight" in service,
        "候选条按钮的文案与可用性只从 update() 一个入口渲染（服务侧按实时状态传参）",
        f"{rel(CANDIDATE_VIEW)} 又开了一条按钮状态写入通道，或未把在途状态接进 update()",
    )
    # 设置页 finish() 后宿主不一定重显键盘（ADR-001 决策 4 不承诺平台行为），
    # 「回来该干什么」全靠 S8 这句一次性指引兜着，缺它就是「修完比现状更像故障」。
    shown_region = function_region(service, r"override fun onWindowShown\(")
    check(
        "R.string.voice_permission_granted" in shown_region
        and "micJumpInFlight = false" in shown_region,
        "授权成功回场补一次性指引（S8），同时复位在途状态让按钮重新可点",
        f"{rel(SERVICE)} onWindowShown 缺 S8 一次性提示（用户回到输入框却没有下一步）",
    )
    check(
        "micPermanentlyDeniedFlow" in service
        and "micPermanentlyDeniedFlow" in store
        and "setMicPermanentlyDenied" in store,
        "「永久拒绝」标志：设置页写、输入法订阅（跨组件同一 DataStore）",
        f"{rel(SERVICE)} / {rel(SETTINGS_STORE)} 永久拒绝标志链路断裂",
    )
    check(
        "REQUEST_MIC_EXTRA" in activity
        and "beginMicSession" in activity
        and "onNewIntent" in activity
        and "micPermissionLauncher.launch" in activity
        and "Manifest.permission.RECORD_AUDIO" in activity
        and "shouldShowRequestPermissionRationale" in activity
        and "setMicPermanentlyDenied" in activity
        and "finish()" in activity,
        "设置页代申请系统授权（新建 + 复用实例 onNewIntent 两条路都要认会话）+ 落「永久拒绝」标志 + 会话结束 finish() 回输入框（ADR-001 决策 2/4）",
        f"{rel(MAIN_ACTIVITY)} 代申请 / 标志落库 / finish 回场缺项",
    )
    main_activity_decl = re.search(
        r'<activity\s+android:name="com\.ispeech\.settings\.MainActivity"[^>]*>',
        manifest,
    )
    check(
        main_activity_decl is not None
        and 'android:launchMode="singleTask"' in main_activity_decl.group(0),
        "设置页 singleTask：输入法复用实例时才能收到 onNewIntent，否则授权框不弹、用户被丢在设置页",
        f"{rel(MANIFEST)} MainActivity 未声明 singleTask（ADR-001 决策 4 回场链路会断）",
    )

    # 8.5 ASR 设置模型 + DataStore 读写
    check(
        {"SYSTEM", "CUSTOM"} <= set(enum_members(asr, "AsrEngine") or []),
        "AsrEngine 含 SYSTEM / CUSTOM（系统识别器 / 指定服务组件）",
        f"{rel(ASR_SETTINGS)} 的 AsrEngine 缺 SYSTEM / CUSTOM",
    )
    check(
        {"FUNASR", "VOSK"} <= set(enum_members(asr, "AsrEngine") or []),
        "AsrEngine 含 FUNASR / VOSK（两种内置离线识别引擎都保留）",
        f"{rel(ASR_SETTINGS)} 的 AsrEngine 缺 FUNASR / VOSK",
    )
    check(
        "val engine: AsrEngine = AsrEngine.FUNASR" in asr
        and "?:" in asr
        and "FUNASR" in asr,
        "AsrSettings 默认引擎为 FUNASR（parse() 未存过 / 不识别时也回落 FUNASR）",
        f"{rel(ASR_SETTINGS)} 默认引擎未设为 FUNASR 或 parse() 未回落 FUNASR",
    )
    check(
        "ASR_MODEL_EXTRA" in asr and "ZH_CN" in asr and '"zh-CN"' in asr,
        "AsrSettings 含模型透传 extra 与 zh-CN 默认语言",
        f"{rel(ASR_SETTINGS)} 缺 ASR_MODEL_EXTRA / zh-CN 语言取值",
    )
    store_tokens = (
        "KEY_ASR_ENGINE",
        "KEY_ASR_LANGUAGE",
        "KEY_ASR_PARTIAL",
        "asrSettingsFlow(",
        "setAsrSettings(",
    )
    missing = [t for t in store_tokens if t not in store]
    check(
        not missing,
        "SettingsStore 提供 ASR 持久化键与 asrSettingsFlow / setAsrSettings 读写",
        f"{rel(SETTINGS_STORE)} 的 ASR 读写缺项：{missing}",
    )

    # 8.6 设置页闭环：导航路由 + 首页卡片 + 屏幕 / ViewModel
    check(
        'const val ASR = "asr"' in nav and "AsrSettingsScreen" in nav,
        "设置导航注册 ASR 路由并挂载 AsrSettingsScreen",
        f"{rel(NAV_GRAPH)} 未注册 ASR 路由",
    )
    check(
        "onOpenAsr" in home and "R.string.asr_title" in home and "R.string.asr_description" in home,
        "首页 ASR 卡片接 onOpenAsr 并显示 asr_title / asr_description",
        f"{rel(HOME_SCREEN)} 未接入 ASR 入口卡片",
    )
    check(
        "AsrSettingsViewModel" in read(ASR_SCREEN)
        and "setAsrSettings" in read(ASR_VM),
        "AsrSettingsScreen 经 ViewModel 保存（setAsrSettings）到 DataStore",
        f"{rel(ASR_SCREEN)} / {rel(ASR_VM)} 未闭环到 setAsrSettings",
    )

    # 8.7 输入法内快捷面板：ASR 分项 + 服务绑定
    panel_tokens = ("onAsrChange", "AsrEngine", "AsrLanguage", "AsrSettings")
    missing = [t for t in panel_tokens if t not in panel]
    check(
        not missing,
        "SettingsPanel 含 ASR 分项（引擎 / 语言 / 参数）并暴露 onAsrChange",
        f"{rel(SETTINGS_PANEL)} 的 ASR 分项缺项：{missing}",
    )
    check(
        "settings_panel" in xml_ids(LAYOUT_XML)
        and "com.ispeech.input.SettingsPanel" in ime_xml,
        "layout ime_input_view.xml 声明 @+id/settings_panel（SettingsPanel）",
        f"{rel(LAYOUT_XML)} 缺 @+id/settings_panel 或 SettingsPanel 标签",
    )
    check(
        "panelSettings.onAsrChange" in service and "applyAsrChange" in service,
        "服务绑定 settingsPanel.onAsrChange -> applyAsrChange（设置即时生效）",
        f"{rel(SERVICE)} 未把快捷面板 ASR 改动写回",
    )

    # 8.8 中英文案：语音 / ASR 键名齐全且一致
    zh = _named_strings(STRINGS)
    en = _named_strings(STRINGS_EN)
    required = {
        "voice_listening", "voice_need_permission", "voice_no_match",
        "voice_error", "voice_cancel", "voice_unavailable",
        "voice_action_grant", "voice_action_open_settings", "voice_permission_open_failed",
        "asr_title", "asr_description", "asr_engine_system", "asr_engine_custom",
        "asr_engine_funasr", "asr_engine_vosk",
        "asr_partial_desc", "asr_offline_desc", "asr_saved", "asr_save_failed",
    }
    missing = sorted(k for k in required if k not in zh or k not in en)
    check(
        not missing,
        f"语音 / ASR 文案中英各齐 {len(required)} 项",
        f"中英 strings.xml 缺语音 / ASR 文案：{missing}",
    )
    zh_pairs = {s for s in zh if s.startswith(("voice_", "asr_"))}
    en_pairs = {s for s in en if s.startswith(("voice_", "asr_"))}
    check(
        zh_pairs == en_pairs,
        f"语音 / ASR 文案中英键名一致（{len(zh_pairs)} 项）",
        f"中英键名不一致：仅中文 {sorted(zh_pairs - en_pairs)}，仅英文 {sorted(en_pairs - zh_pairs)}",
    )


# ═════════════════════════════════════════════════════════════
# 8b. 语音「识别中」超时收敛（VOCA-231）
# ═════════════════════════════════════════════════════════════


def check_voice_timeouts() -> None:  # noqa: C901 - 一节内做完全部断言，便于整段回滚
    """卡住的判据：每个阶段都有时限、时限只有一处定义、到点必须复位且给出可读文案。"""
    timing = read(ASR_TIMING)
    controller = read(VOICE_CONTROLLER)
    service = read(SERVICE)

    # 8b.1 集中定义：不允许再出现第二个写超时的地方（共享规程 §7 禁散落魔法值）
    consts = {"FIRST_CALLBACK_TIMEOUT_MS", "FINISH_TIMEOUT_MS", "SESSION_TIMEOUT_MS",
              "UI_SESSION_TIMEOUT_MS", "NO_AUDIO_TIMEOUT_MS"}
    missing = [c for c in sorted(consts) if not re.search(rf"\bconst val {c}\b", timing)]
    check(not missing, f"AsrTiming 集中声明 {len(consts)} 条时限常量", f"AsrTiming 缺常量：{missing}")

    # 时限只许在 AsrTiming 定义：范围是 ASR 链路这几个文件（网络客户端自己的连接超时不在此列）
    chain = [VOICE_CONTROLLER, VOSK_ENGINE, FUNASR_ENGINE, SERVICE, ASR_TRACE]
    strays = []
    for path in chain:
        body = strip_comments(read(path))
        hits = re.findall(r"\b[A-Z][A-Z0-9_]*TIMEOUT[A-Z0-9_]*\s*=\s*[0-9]", body)
        if hits:
            strays.append(f"{rel(path)} {sorted(set(hits))}")
    check(not strays, "ASR 链路时限只在 AsrTiming 定义（无第二处魔法值）",
          f"另有文件写死了超时数值，请并入 AsrTiming：{strays}")

    check("UI_SESSION_TIMEOUT_MS = SESSION_TIMEOUT_MS + FINISH_TIMEOUT_MS" in timing,
          "UI 侧兜底 = 会话上限 + 收尾窗口（引擎自动收尾先走完，UI 才掐）",
          f"{rel(ASR_TIMING)} 的 UI_SESSION_TIMEOUT_MS 不再是 SESSION+FINISH")

    # 8b.2 三个「识别中」来源都必须挂表，且到点必须复位 + 给文案
    sys_watchdogs = all(t in controller for t in (
        "postDelayed(startWatchdog, AsrTiming.FIRST_CALLBACK_TIMEOUT_MS)",
        "postDelayed(sessionWatchdog, AsrTiming.SESSION_TIMEOUT_MS)",
        "postDelayed(finishWatchdog, AsrTiming.FINISH_TIMEOUT_MS)",
        "private fun resetOnTimeout(stage: String)",
        "AsrTiming.messageFor(stage)",
    ))
    check(sys_watchdogs, "系统识别链路三段都有兜底时限，且超时统一走 resetOnTimeout（复位 + 文案）",
          f"{rel(VOICE_CONTROLLER)} 系统识别超时接线缺项")
    check('"watchdog" to "none"' not in controller + read(VOSK_ENGINE) + read(FUNASR_ENGINE),
          "没有任何一条 start 埋点再报告 watchdog=none（= 该阶段无时限）",
          "仍存在 watchdog=none 的开始收音打点")

    for name in ("VoskSpeechEngine", "FunAsrSpeechEngine"):
        body = read(JAVA / "input" / f"{name}.kt")
        offline_ok = all(t in body for t in (
            "postDelayed(startWatchdog, AsrTiming.FIRST_CALLBACK_TIMEOUT_MS)",
            "postDelayed(finishWatchdog, AsrTiming.FINISH_TIMEOUT_MS)",
            "AsrTiming.NO_AUDIO_TIMEOUT_MS",
            "private fun resetOnTimeout(stage: String)",
        ))
        check(offline_ok, f"{name} 离线引擎有开始 / 收尾 / 无音频三类兜底",
              f"{rel(JAVA / 'input' / (name + '.kt'))} 离线引擎超时接线缺项")
        # 工作线程可能永远不返回（卡在 read()），复位不能只等它自己收尾
        leaks = [fn for fn in ("cancel", "destroy")
                 if "isListening = false" not in function_region(body, rf"fun {fn}\(\)")]
        check(not leaks, f"{name} 的 cancel / destroy 就地复位 isListening（卡死也能再按响）",
              f"{name} 复位仍依赖工作线程收尾：{leaks}")

    # 8b.3 服务侧最后一道：每次开始都挂、每条收尾都走**同一个出口**
    # 判据按「结构 + 行为面」两头守：只数 disarm 出现几次，守不住「漏了停识别器」这种出口
    # （旧实现点候选条上屏走 commit()，只清 voiceActive，66 秒后兜底表照样打进已上屏的会话）。
    arm_calls = len(re.findall(r"\barmVoiceSessionGuard\(\)", service))
    check(arm_calls >= 2, "两条开始路径（系统 / 离线）都挂了 UI 侧会话兜底",
          f"{rel(SERVICE)} armVoiceSessionGuard 只出现 {arm_calls} 次，未覆盖两种引擎")

    exit_body = function_region(service, r"private fun endVoiceSession\(")
    check(bool(exit_body), "语音会话有单一出口 endVoiceSession（收尾状态只在一处定义）",
          f"{rel(SERVICE)} 缺 private fun endVoiceSession(...)")
    for step, why in (
        ("voiceController?.stop()", "出口停系统识别器（不停则 isListening 恒真，兜底表照样触发）"),
        ("voskVoice?.cancel()", "出口停离线引擎"),
        ("voiceActive = false", "出口清 UI 语音标志"),
        ("disarmVoiceSessionGuard()", "出口摘兜底表"),
        ("traceVoiceUiReset(reason", "出口打 ev=ui_reset（谁结束的会话必须能从日志判读）"),
    ):
        check(step in exit_body, why, f"{rel(SERVICE)} endVoiceSession 缺 {step}")

    # 单一出口的「单一」：语音状态不许在别处散落改写（去注释，免得注释里提到状态就误判）
    code = strip_comments(service)
    code_exit = strip_comments(exit_body)
    strays = re.findall(r"(?<!var )voiceActive = false\b", code.replace(code_exit, ""))
    check(not strays, "voiceActive 只在出口处复位（没有第二条没收尾的出口）",
          f"{rel(SERVICE)} 另有 {len(strays)} 处直接写 voiceActive = false，请改走 endVoiceSession")
    check(not re.findall(r"\bcancelVoice\(\)", code),
          "每条取消路径都带 reason（ev=ui_reset 能区分 超时 / 退格 / ESC / 再按一次语音键）",
          f"{rel(SERVICE)} 存在不带 reason 的 cancelVoice() 调用")

    # 回归钉：候选条点选上屏（commit）必须结束语音会话——这条漏掉就是架构复审 §一 的行为回归
    commit_body = function_region(service, r"private fun commit\(")
    check("endVoiceSession(" in commit_body,
          "点候选条上屏这条必经路会结束语音会话（已上屏的会话不再被兜底表清空）",
          f"{rel(SERVICE)} commit() 未调用 endVoiceSession")
    for fn in ("cancelVoice", "commitVoice", "commitVoiceText"):
        body = function_region(service, rf"private fun {fn}\(")
        check("endVoiceSession(" in body, f"{fn} 收尾走单一出口",
              f"{rel(SERVICE)} {fn}() 未调用 endVoiceSession")

    # 8b.4 文案：超时三类必须中英齐全，且不许复用「语音识别失败」这种无处置信息的兜底
    zh = _named_strings(STRINGS)
    en = _named_strings(STRINGS_EN)
    need = {"voice_timeout_service", "voice_timeout_result", "voice_timeout_session"}
    check(need <= zh and need <= en, "超时可读文案中英各齐 3 类（服务无响应 / 收尾超时 / 会话过长）",
          f"中英 strings.xml 缺超时文案：{sorted(need - zh)} / {sorted(need - en)}")

    # 8b.5 契约有单测守着（时限层级、文案不落到兜底）
    check(ASR_TIMING_TEST.exists() and "class AsrTimingTest" in read(ASR_TIMING_TEST),
          "AsrTimingTest 守着时限层级与超时文案（改坏会红）",
          f"缺 {rel(ASR_TIMING_TEST)}")
    check("AsrTrace" in read(ASR_TRACE) and "EV_TIMEOUT" in read(ASR_TRACE),
          "超时事件有统一埋点常量（ev=timeout + stage=），真机可一条命令判读",
          f"{rel(ASR_TRACE)} 缺 EV_TIMEOUT 事件")


# ═════════════════════════════════════════════════════════════
# 9. 用户词库（模式维度 / 自造词 / 拼音态）
# ═════════════════════════════════════════════════════════════


def _user_dict_unescape(text: str) -> str:
    """复刻 UserDictStore.unescapeLineText（\\n / \\r / \\t / \\\\）。"""
    if "\\" not in text:
        return text
    out: list = []
    i = 0
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else None
        if ch == "\\" and nxt is not None:
            if nxt == "n":
                out.append("\n")
                i += 2
                continue
            if nxt == "r":
                out.append("\r")
                i += 2
                continue
            if nxt == "t":
                out.append("\t")
                i += 2
                continue
            if nxt == "\\":
                out.append("\\")
                i += 2
                continue
            out.append(ch)
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _build_user_dict_entry(code: str, word: str, count: int, mode: str):
    """复刻 buildUserDictEntry：编码归一成小写 ASCII 字母 / 数字，空码空词丢弃。"""
    normalized = "".join(
        ch for ch in _user_dict_unescape(code).lower() if ch.isascii() and ch.isalnum()
    )
    text = _user_dict_unescape(word)
    if not normalized or not text:
        return None
    return mode, normalized, text, max(0, count)


def _parse_user_dict_line(line: str, default_mode: str = "wb"):
    """复刻 UserDictStore.parseUserDictLine → (mode, code, text, count) 或 None。"""
    trimmed = line.strip()
    if not trimmed or trimmed.startswith("#"):
        return None
    if "\t" not in trimmed:
        parts = trimmed.split()
        if len(parts) != 2:
            return None
        return _build_user_dict_entry(parts[0], parts[1], 1, default_mode)
    fields = trimmed.split("\t")
    if len(fields) < 2:
        return None
    mode_cell = fields[-1].strip().lower()
    has_mode = (
        len(fields) >= 4
        and mode_cell in ("wb", "cn")
        and fields[-2].strip().isdigit()
    )
    mode = mode_cell if has_mode else default_mode
    if has_mode:
        text_end = len(fields) - 2
        count = int(fields[text_end].strip())
    elif len(fields) == 2:
        text_end = 2
        count = 1
    elif fields[-1].strip().isdigit():
        text_end = len(fields) - 1
        count = int(fields[-1].strip())
    else:
        return None
    return _build_user_dict_entry(fields[0], "\t".join(fields[1:text_end]), count, mode)


def check_user_dict_chain() -> None:
    store = read(USER_DICT_STORE)
    engine = read(USER_DICT_ENGINE)
    service = read(SERVICE)
    view = read(CANDIDATE_VIEW)
    container = read(APP_CONTAINER)
    locator = read(QUICK_LOCATOR)
    keyboard_vm = read(KEYBOARD_VM)

    # 9.1 模式枚举：wb / cn，命名对齐搜狗 wb_dict_user / cn_dict_user
    check(
        "enum class UserDictMode" in store and 'WUBI("wb"' in store and 'PINYIN("cn"' in store,
        "UserDictMode 声明 WUBI(wb) / PINYIN(cn)（对齐搜狗 wb_dict_user / cn_dict_user）",
        f"{rel(USER_DICT_STORE)} 未声明 UserDictMode(wb/cn)",
    )
    check(
        "fun parse(raw: String?)" in store and "else -> WUBI" in store,
        "UserDictMode.parse 缺列 / 未知值兜底五笔",
        f"{rel(USER_DICT_STORE)} 缺少 UserDictMode.parse 兜底",
    )

    # 9.2 文件格式：写入 mode 列；历史 3 列仍按五笔读入（用真实解析复刻断言）
    check(
        ".append(entry.mode.id)" in store,
        "persist 写出第 4 列 mode",
        f"{rel(USER_DICT_STORE)} persist 未写出 mode 列",
    )
    legacy = _parse_user_dict_line("ggll\t你\t3")
    four = _parse_user_dict_line("jiudian\t酒店\t5\tcn")
    tabbed = _parse_user_dict_line("ggll\ta\tb\t3")
    bad = _parse_user_dict_line("ggll\t你\tabc\tcn")
    check(
        legacy == ("wb", "ggll", "你", 3),
        "历史 3 列行仍解析为 wb（不丢老数据）",
        f"3 列解析错误：{legacy}",
    )
    check(
        four == ("cn", "jiudian", "酒店", 5),
        "4 列行解析出 cn 模式",
        f"4 列解析错误：{four}",
    )
    check(
        tabbed is not None and tabbed[0] == "wb" and tabbed[2] == "a\tb",
        "文本含未转义制表符的老数据仍按 3 列解析（mode 列不会被误判）",
        f"含制表符老数据解析错误：{tabbed}",
    )
    check(
        bad is None,
        "计数非法时整行跳过（4 列亦然）",
        f"非法计数未被跳过：{bad}",
    )
    shorthand = _parse_user_dict_line("jiudian\t酒店")
    spaced = _parse_user_dict_line("ggll 你")
    normalized = _parse_user_dict_line("Jiu Dian\t酒店\t2\tcn")
    targeted = _parse_user_dict_line("nihao\t你好", "cn")
    check(
        shorthand == ("wb", "jiudian", "酒店", 1),
        "2 列简写按次数 1 导入（导入格式）",
        f"2 列简写解析错误：{shorthand}",
    )
    check(
        spaced == ("wb", "ggll", "你", 1),
        "「编码 词条」空白分隔两段式可导入",
        f"空白分隔解析错误：{spaced}",
    )
    check(
        normalized == ("cn", "jiudian", "酒店", 2),
        "编码归一：大小写 / 音节间空格被清成拼音串（jiudian）",
        f"编码归一错误：{normalized}",
    )
    check(
        targeted == ("cn", "nihao", "你好", 1),
        "无模式列的行落到导入时选的词库（cn）",
        f"默认模式未生效：{targeted}",
    )
    check(
        store.count("internal fun parseUserDictLine") == 1
        and "parseUserDictLine(rawLine, UserDictMode.WUBI)" in store
        and "parseUserDictLine(rawLine, defaultMode)" in store,
        "读盘与导入共用同一套行解析（只有一处实现）",
        f"{rel(USER_DICT_STORE)} 存在第二套解析规则（读盘 / 导入会漂移）",
    )

    # 9.3 引擎按模式过滤
    check(
        "private val mode: UserDictMode = UserDictMode.WUBI" in engine,
        "UserDictEngine 持有 mode（默认五笔）",
        f"{rel(USER_DICT_ENGINE)} 未按模式读用户词库",
    )
    check(
        "store.lookupCandidates(input, limit, mode)" in engine
        and "store.related(text, limit, mode)" in engine,
        "UserDictEngine 把 mode 透传给 store 的查询与联想",
        f"{rel(USER_DICT_ENGINE)} 查询 / 联想未透传 mode",
    )

    # 9.4 拼音态查询含用户词库 cn
    check(
        "fun pinyinLookupEngine(context: Context): CompositeEngine" in container
        and "UserDictEngine(userDict(appCtx), UserDictMode.PINYIN)" in container,
        "AppContainer.pinyinLookupEngine = 用户词库 cn + 拼音词表",
        f"{rel(APP_CONTAINER)} 未提供 pinyinLookupEngine（用户词库 cn）",
    )
    check(
        "AppContainer.pinyinLookupEngine(this)" in service,
        "拼音态 lookupSource 走 pinyinLookupEngine",
        f"{rel(SERVICE)} 拼音态未接入用户词库 cn",
    )
    check(
        "pinyinLookupCache = null" in container,
        "invalidateEngine 同时丢弃 pinyinLookupEngine 缓存",
        f"{rel(APP_CONTAINER)} invalidateEngine 未清 pinyinLookupCache",
    )

    # 9.5 自造词：长按 -> 服务记词（mode 由候选来源决定）
    check(
        "onCandidateLongPressed" in view and "setOnLongClickListener" in view,
        "CandidateView 暴露长按回调（自造词入口）",
        f"{rel(CANDIDATE_VIEW)} 缺少长按回调",
    )
    check(
        "bar.onCandidateLongPressed = { index -> rememberCandidate(index) }" in service,
        "服务把长按接到 rememberCandidate（自造词）",
        f"{rel(SERVICE)} 未接线 rememberCandidate",
    )
    check(
        "store.record(code, candidate.insertText, dictMode)" in service,
        "rememberCandidate 按 dictMode 写入用户词库",
        f"{rel(SERVICE)} rememberCandidate 未按模式写入",
    )

    # 9.6 学习分流：拼音不再整体禁用；短语 / 应用不写词库
    learn_region = function_region(service, r"private fun learn\(candidate: LookupCandidate\)")
    check(
        "mode == Mode.PINYIN) return" not in learn_region,
        "learn 不再整体禁用拼音态（改为按候选来源分流）",
        f"{rel(SERVICE)} learn 仍整体禁用拼音学习",
    )
    check(
        "dictModeOf(candidate.kind)" in learn_region,
        "learn 用 dictModeOf 分流模式",
        f"{rel(SERVICE)} learn 未用 dictModeOf",
    )
    mode_region = function_region(service, r"private fun dictModeOf\(kind: LookupKind\)")
    check(
        all(
            f"LookupKind.{name} ->" in mode_region
            for name in ("WUBI", "WUBIPHRASE", "PINYIN", "PHRASE", "QUICKAPPLY")
        ),
        "dictModeOf 覆盖全部 LookupKind（短语 / 应用 -> null）",
        f"{rel(SERVICE)} dictModeOf 分支不全",
    )
    check(
        mode_region.count("-> null") == 2,
        "dictModeOf 只让 PHRASE / QUICKAPPLY 落到 null（不写词库）",
        f"dictModeOf 返回 null 的分支数不是 2：{mode_region.count('-> null')}",
    )

    # 9.7 设置页删除带模式；快捷定位器可指定模式
    check(
        "store.remove(entry.code, entry.text, entry.mode)" in keyboard_vm,
        "设置页删除用户词条时带上模式",
        f"{rel(KEYBOARD_VM)} 删除未传 entry.mode（拼音词会删不掉）",
    )
    check(
        "userDictMode: UserDictMode = UserDictMode.WUBI" in locator,
        "QuickLocator.buildComposite 支持指定用户词库模式",
        f"{rel(QUICK_LOCATOR)} 未支持 userDictMode",
    )

    # 9.8 导入 / 导出（S2）：store -> ViewModel -> SAF 选择器 -> 文案
    dictionary_vm = read(DICTIONARY_VM)
    dictionary_screen = read(DICTIONARY_SCREEN)
    check(
        "fun exportText(): String" in store
        and "fun importText(text: String, defaultMode: UserDictMode = UserDictMode.WUBI)" in store,
        "UserDictStore 提供 exportText / importText",
        f"{rel(USER_DICT_STORE)} 缺少导入 / 导出接口",
    )
    check(
        "existing == null ->" in store and "parsed.count > existing.count ->" in store,
        "导入按 mode+code+text 合并，已存在取较大 count",
        f"{rel(USER_DICT_STORE)} 导入合并规则缺失",
    )
    check(
        "contentResolver.openInputStream(uri)" in dictionary_vm
        and "contentResolver.openOutputStream(uri)" in dictionary_vm
        and "importText(text, mode)" in dictionary_vm
        and "exportText()" in dictionary_vm,
        "DictionaryViewModel 走 contentResolver 读 / 写并调用 store",
        f"{rel(DICTIONARY_VM)} 未接线导入 / 导出",
    )
    check(
        "ActivityResultContracts.OpenDocument()" in dictionary_screen
        and 'CreateDocument("text/plain")' in dictionary_screen
        and "viewModel.importUserWords(it, importMode)" in dictionary_screen
        and "viewModel.exportUserWords(it)" in dictionary_screen,
        "词典页接上 SAF 文件选择器（导入 / 导出）",
        f"{rel(DICTIONARY_SCREEN)} 未接文件选择器",
    )
    check(
        "R.string.dict_import_hint" in dictionary_screen,
        "词典页把孤儿字符串 dict_import_hint 接上（不再悬空）",
        f"{rel(DICTIONARY_SCREEN)} 未使用 dict_import_hint",
    )
    zh = _named_strings(STRINGS)
    en = _named_strings(STRINGS_EN)
    dict_keys = (
        "dict_user_title",
        "dict_user_count",
        "dict_import_wubi",
        "dict_import_pinyin",
        "dict_export",
        "dict_import_result",
        "dict_import_failed",
        "dict_export_failed",
        "dict_import_hint",
    )
    missing_dict = sorted(k for k in dict_keys if k not in zh or k not in en)
    check(
        not missing_dict,
        f"用户词库导入 / 导出文案中英各齐 {len(dict_keys)} 项",
        f"中英 strings.xml 缺词库文案：{missing_dict}",
    )


# ═════════════════════════════════════════════════════════════
# 10. 分类词库（细胞词库）
# ═════════════════════════════════════════════════════════════


def _fnv1a64(text: str) -> str:
    """复刻 CellDictStore.fnv1a64（FNV-1a 64 位，UTF-8 字节序，16 位小写十六进制）。"""
    h = 0xCBF29CE484222325
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return format(h, "016x")


def _cell_dict_id(name: str, content: str) -> str:
    """复刻 CellDictStore.cellDictId：`c1-` + FNV-1a64(显示名 + \\u0001 + 正文)。"""
    return "c1-" + _fnv1a64(name + "\u0001" + content)


def _parse_cell_index_line(line: str):
    """复刻 CellDictStore.parseCellDictIndexLine → (id, name, category, enabled) 或 None。"""
    trimmed = line.strip()
    if not trimmed or trimmed.startswith("#"):
        return None
    fields = trimmed.split("\t")
    if len(fields) < 4:
        return None
    cid = fields[0].strip()
    if not cid:
        return None
    flag = fields[3].strip()
    if flag not in ("0", "1"):
        return None
    return (
        cid,
        _user_dict_unescape(fields[1]).strip(),
        _user_dict_unescape(fields[2]).strip(),
        flag == "1",
    )


def _parse_cell_category(text: str):
    """复刻 CellDictStore.parseCellDictCategory → 分类名或 None（认 `# category: X`）。"""
    for line in text.split("\n"):
        trimmed = line.strip()
        if not trimmed.startswith("#"):
            continue
        body = trimmed[1:].strip()
        if not body.lower().startswith("category"):
            continue
        rest = body[len("category"):].strip().lstrip(":：").strip()
        if not rest:
            continue
        return rest[:32]
    return None


def check_cell_dict_chain() -> None:
    cell_store = read(CELL_DICT_STORE)
    cell_engine = read(CELL_DICT_ENGINE)
    locator = read(QUICK_LOCATOR)
    container = read(APP_CONTAINER)
    dictionary_vm = read(DICTIONARY_VM)
    dictionary_screen = read(DICTIONARY_SCREEN)

    # 10.1 存储：目录 / 索引文件 / 正文解析复用用户词库（不做第二套解析）
    check(
        "class CellDictStore private constructor" in cell_store
        and 'INDEX_FILE_NAME = "index.txt"' in cell_store,
        "CellDictStore 以 cell_dicts/index.txt 为唯一索引",
        f"{rel(CELL_DICT_STORE)} 缺少索引文件声明",
    )
    check(
        "parseUserDictLine(rawLine, UserDictMode.WUBI)" in cell_store
        and "internal fun parseUserDictLine" not in cell_store,
        "分类词库正文复用用户词库行解析（无第二套规则）",
        f"{rel(CELL_DICT_STORE)} 未复用 parseUserDictLine（解析规则会漂移）",
    )
    check(
        all(
            marker in cell_store
            for marker in (
                "fun list(): List<CellDictInfo>",
                "fun entries(enabledOnly: Boolean = true)",
                "fun add(name: String, content: String)",
                "fun remove(id: String): Boolean",
                "fun setEnabled(id: String, enabled: Boolean): Boolean",
            )
        ),
        "CellDictStore 提供 列表 / 取词条 / 安装 / 删除 / 启停",
        f"{rel(CELL_DICT_STORE)} 缺少安装 / 启停 / 删除接口",
    )

    # 10.2 索引行解析：合法 4 列可读；注释 / 列数不足 / 启用位非法一律跳过（复刻断言）
    good = _parse_cell_index_line("c1-0123456789abcdef\t医学词库\t医学\t1")
    disabled = _parse_cell_index_line("c1-0123456789abcdef\t医学词库\t医学\t0")
    commented = _parse_cell_index_line("# 分类词库（细胞词库）索引")
    short = _parse_cell_index_line("c1-abcdef\t医学词库\t医学")
    bad_flag = _parse_cell_index_line("c1-abcdef\t医学词库\t医学\t2")
    blank_id = _parse_cell_index_line("\t医学词库\t医学\t1")
    check(
        good == ("c1-0123456789abcdef", "医学词库", "医学", True),
        "索引行解析出 id / 显示名 / 分类 / 启用",
        f"索引行解析错误：{good}",
    )
    check(
        disabled is not None and disabled[3] is False,
        "启用位 0 解析为停用",
        f"启用位 0 解析错误：{disabled}",
    )
    check(
        commented is None and short is None and bad_flag is None and blank_id is None,
        "注释 / 缺列 / 非法启用位 / 空 id 的索引行全部跳过（孤儿行不炸）",
        f"坏索引行未被跳过：{commented}, {short}, {bad_flag}, {blank_id}",
    )

    # 10.3 稳定 id：同名同正文重复安装命中同 id，正文不同则不同 id
    same_a = _cell_dict_id("医学词库", "xie\t血\twb\n")
    same_b = _cell_dict_id("医学词库", "xie\t血\twb\n")
    other = _cell_dict_id("医学词库", "xue\t血\tcn\n")
    check(
        same_a == same_b and same_a.startswith("c1-") and len(same_a) == 19 and same_a != other,
        "词库 id = c1- + FNV-1a64(名 + \\u0001 + 正文)（重复安装幂等，不同正文不撞号）",
        f"id 计算错误：{same_a} / {same_b} / {other}",
    )
    check(
        '"c1-" + fnv1a64(name + "\\u0001" + content)' in cell_store
        and "internal fun cellDictId(name: String, content: String)" in cell_store,
        "id 生成只有一处实现（cellDictId）",
        f"{rel(CELL_DICT_STORE)} 缺少 cellDictId 单一实现",
    )

    # 10.4 分类头：`# category: 医学` 可读，读不到回落界面文案
    check(
        _parse_cell_category("# category: 医学\nxie\t血") == "医学"
        and _parse_cell_category("xie\t血") is None
        and 'CATEGORY_KEY = "category"' in cell_store,
        "分类头 `# category: X` 解析一致（读不到返回 null）",
        "分类头解析与实现不一致",
    )
    check(
        "if (enabledOnly && !meta.enabled) continue" in cell_store,
        "entries(enabledOnly) 真的过滤掉停用词库",
        f"{rel(CELL_DICT_STORE)} 未按启用位过滤词条",
    )

    # 10.5 引擎：LookupEngine + AssociationSource，按模式过滤，权重固定 8 万
    check(
        "class CellDictEngine(" in cell_engine
        and ": LookupEngine, AssociationSource" in cell_engine,
        "CellDictEngine 实现 LookupEngine + AssociationSource",
        f"{rel(CELL_DICT_ENGINE)} 未实现查询 / 联想接口",
    )
    check(
        cell_engine.count("if (entry.mode != mode) continue") == 2,
        "CellDictEngine 查询与联想都按模式过滤（wb / cn 编码空间隔离）",
        f"{rel(CELL_DICT_ENGINE)} 未按模式过滤（查到 {cell_engine.count('if (entry.mode != mode) continue')} 处）",
    )
    check(
        "internal const val CELL_DICT_WEIGHT = 80_000" in cell_engine
        and "UserDictMode.WUBI -> entryKindOf(text)" in cell_engine
        and "UserDictMode.PINYIN -> LookupKind.PINYIN" in cell_engine,
        "权重 8 万（让位用户词 / 压过系统词），档位与用户词库共用 entryKindOf",
        f"{rel(CELL_DICT_ENGINE)} 权重或档位映射缺失",
    )
    # 共用判定的落点在 UserDictStore.entryKindOf：按码点判定，多字走 WUBIPHRASE。
    # 候选条按「快捷短语 → 单字 → 词组 / 句子」分组（CandidateRanking.tier），档位写错
    # 会让学到的词混进快捷短语组，所以这条必须与 VOCA-185 的分组口径一起守住。
    check(
        "if (codePointLength(text) == 1) LookupKind.WUBI else LookupKind.WUBIPHRASE"
        in read(USER_DICT_STORE),
        "entryKindOf 按码点把多字条目归 WUBIPHRASE（候选条分组前提）",
        f"{rel(USER_DICT_STORE)} entryKindOf 档位与候选条分组不一致",
    )
    check(
        100_000 > 80_000 > 65_535 > 9_999,
        "权重关系自洽：用户词(10万) > 分类词库(8万) > 系统五笔词(65535) > 拼音词(9999)",
        "权重关系不自洽",
    )

    # 10.6 接线：QuickLocator 组装 + AppContainer 单例与引擎重建
    check(
        "includeCellDicts: Boolean = true" in locator
        and "cellDict: CellDictStore? = null" in locator
        and "CellDictEngine(cells, userDictMode)" in locator,
        "QuickLocator.buildComposite 并入已启用的分类词库",
        f"{rel(QUICK_LOCATOR)} 未组装分类词库引擎",
    )
    check(
        'CELL_DICT_DIR_NAME = "cell_dicts"' in container
        and "fun cellDict(context: Context): CellDictStore" in container
        and "fun invalidateCellDict()" in container,
        "AppContainer 提供 cellDict 单例与 invalidateCellDict",
        f"{rel(APP_CONTAINER)} 缺少分类词库单例",
    )
    check(
        "cellDict = cellDict(ctx)" in container
        and "CellDictEngine(cells, UserDictMode.PINYIN)" in container,
        "五笔态（buildEngineFromSettings）与拼音态（pinyinLookupEngine）都接上分类词库",
        f"{rel(APP_CONTAINER)} 分类词库未接入引擎构建",
    )
    check(
        "invalidateEngine()" in function_region(container, r"fun invalidateCellDict\(\)"),
        "invalidateCellDict 同时让查询引擎重建（装了词库立刻生效）",
        f"{rel(APP_CONTAINER)} invalidateCellDict 未失效引擎缓存",
    )

    # 10.7 词典页：SAF 安装 + 启停 / 删除 + 引擎重建
    check(
        "fun addCellDict(uri: Uri)" in dictionary_vm
        and "fun removeCellDict(id: String)" in dictionary_vm
        and "fun setCellDictEnabled(id: String, enabled: Boolean)" in dictionary_vm,
        "DictionaryViewModel 提供 安装 / 删除 / 启停",
        f"{rel(DICTIONARY_VM)} 缺少分类词库操作",
    )
    check(
        "AppContainer.cellDict(app).add(cellDictName(uri), text)" in dictionary_vm
        and "contentResolver.openInputStream(uri)" in dictionary_vm
        and "AppContainer.invalidateCellDict()" in dictionary_vm,
        "词典页走 contentResolver 读文件并落库 + 失效缓存",
        f"{rel(DICTIONARY_VM)} 未接线分类词库安装",
    )
    check(
        "cellAddLauncher" in dictionary_screen
        and "viewModel.addCellDict(it)" in dictionary_screen
        and "viewModel.setCellDictEnabled(info.id, it)" in dictionary_screen
        and "viewModel.removeCellDict(info.id)" in dictionary_screen,
        "词典页接上 SAF 安装入口与每库开关 / 删除",
        f"{rel(DICTIONARY_SCREEN)} 未接分类词库 UI",
    )
    check(
        "private fun CellDictRow(" in dictionary_screen
        and "R.string.dict_cell_add" in dictionary_screen,
        "词典页新增分类词库行（名称 / 分类 / 词条数 + 开关）",
        f"{rel(DICTIONARY_SCREEN)} 缺少分类词库行",
    )
    zh = _named_strings(STRINGS)
    en = _named_strings(STRINGS_EN)
    cell_keys = (
        "dict_cell_title",
        "dict_cell_hint",
        "dict_cell_add",
        "dict_cell_empty",
        "dict_cell_entry_count",
        "dict_cell_category_unknown",
        "dict_cell_added",
        "dict_cell_updated",
        "dict_cell_add_failed",
        "dict_cell_remove",
    )
    missing_cell = sorted(k for k in cell_keys if k not in zh or k not in en)
    check(
        not missing_cell,
        f"分类词库文案中英各齐 {len(cell_keys)} 项",
        f"中英 strings.xml 缺分类词库文案：{missing_cell}",
    )
    unused_cell = sorted(k for k in cell_keys if f"R.string.{k}" not in dictionary_screen)
    check(
        not unused_cell,
        f"分类词库文案全部接线（{len(cell_keys)} 项无孤儿）",
        f"分类词库文案定义了但没人用：{unused_cell}",
    )


# ═════════════════════════════════════════════════════════════
# 11. 中文输入法（默认拼音 / 五笔 + 中英切换）
# ═════════════════════════════════════════════════════════════

def check_chinese_input_method() -> None:
    """新增中文输入法设置：设置项 -> 持久化 -> UI / 内置面板 -> 中英切换策略。"""
    enum_src = read(CHINESE_INPUT_METHOD)
    check(
        "enum class ChineseInputMethod" in enum_src
        and 'PINYIN("拼音")' in enum_src
        and 'WUBI("五笔")' in enum_src
        and "?: PINYIN" in enum_src,
        "ChineseInputMethod 枚举含拼音 / 五笔，未知值回落拼音",
        f"{rel(CHINESE_INPUT_METHOD)} 枚举或默认值缺失",
    )

    store = read(SETTINGS_STORE)
    check(
        'stringPreferencesKey("input_method_mode")' in store
        and "fun chineseInputMethodFlow(" in store
        and "ChineseInputMethod.parse(" in store
        and "fun setChineseInputMethod(" in store
        and "fun chineseInputMethod(" in store,
        "SettingsStore 提供中文输入法 flow / 阻塞读取 / 写入（沿用旧 key）",
        f"{rel(SETTINGS_STORE)} 中文输入法持久化未闭环",
    )

    vm = read(KEYBOARD_VM)
    check(
        "chineseInputMethodFlow(app)" in vm
        and "val chineseInputMethod" in vm
        and "fun setChineseInputMethod(" in vm,
        "KeyboardViewModel 订阅并暴露中文输入法设置",
        f"{rel(KEYBOARD_VM)} 未接中文输入法状态",
    )

    screen = read(KEYBOARD_SCREEN)
    check(
        'KeyboardCardTitle("中文输入法")' in screen
        and "ChineseInputMethod.entries" in screen
        and "viewModel.setChineseInputMethod(it)" in screen,
        "设置页新增「中文输入法」卡片并接单选",
        f"{rel(KEYBOARD_SCREEN)} 缺少中文输入法卡片",
    )

    panel = read(SETTINGS_PANEL)
    check(
        "onChineseInputMethodChange" in panel
        and "R.string.panel_chinese_input_method" in panel
        and "ChineseInputMethod.entries" in panel,
        "键盘内置设置面板新增中文输入法切换行",
        f"{rel(SETTINGS_PANEL)} 未接中文输入法行",
    )

    service = read(SERVICE)
    check(
        "InputModePolicy.toggle(mode, chineseInputMethod)" in service
        and "InputModePolicy.chineseMode(chineseInputMethod)" in service
        and "applyChineseInputMethodChange" in service,
        "输入法服务按设置做「中文 ⇄ 英文」两态切换",
        f"{rel(SERVICE)} 未接 InputModePolicy",
    )
    check(
        "InputMode.WUBI -> InputMode.PINYIN" not in service,
        "旧的三态循环（五笔 → 拼音 → 英文）已移除",
        f"{rel(SERVICE)} 仍保留三态循环",
    )

    policy = read(INPUT_MODE)
    check(
        "enum class InputMode" in policy
        and "object InputModePolicy" in policy
        and "if (current == InputMode.ENGLISH) chineseMode(method) else InputMode.ENGLISH" in policy,
        "InputModePolicy 只做中文态 / 英文态两态切换",
        f"{rel(INPUT_MODE)} 切换策略缺失",
    )

    test = read(INPUT_MODE_TEST)
    check(
        "InputModePolicy.toggle(InputMode.WUBI, ChineseInputMethod.WUBI)" in test
        and "InputModePolicy.toggle(InputMode.ENGLISH, ChineseInputMethod.WUBI)" in test
        and "ChineseInputMethod.PINYIN" in test,
        "回归测试覆盖默认五笔 / 默认拼音两条中英切换路径",
        f"{rel(INPUT_MODE_TEST)} 缺少中英切换回归用例",
    )

    zh = _named_strings(STRINGS)
    en = _named_strings(STRINGS_EN)
    keys = (
        "panel_chinese_input_method",
        "panel_chinese_input_pinyin",
        "panel_chinese_input_wubi",
    )
    missing = sorted(k for k in keys if k not in zh or k not in en)
    check(
        not missing,
        "中文输入法内置面板文案中英各齐",
        f"中英 strings.xml 缺中文输入法文案：{missing}",
    )


# ═════════════════════════════════════════════════════════════
# 12. 候选条字重（VOCA-56）：候选词不加粗
# ═════════════════════════════════════════════════════════════

def check_candidate_style() -> None:
    view = read(CANDIDATE_VIEW)
    item_region = function_region(view, r"private fun createItemView\(")

    # 11.1 候选文本用常规字重（Typeface.DEFAULT），不能再回到 DEFAULT_BOLD
    check(
        "typeface = Typeface.DEFAULT_BOLD" not in item_region
        and "typeface = Typeface.DEFAULT" in item_region,
        "候选词文本常规字重（createItemView 用 Typeface.DEFAULT）",
        f"{rel(CANDIDATE_VIEW)} createItemView 仍把候选词设为粗体"
        "（VOCA-56 要求候选词不加粗）",
    )

    # 11.2 首选 / 非首选只靠颜色 + 底色区分，字重保持一致。
    #      首选色跟随主题色（primaryColor 由 ispeech_primary 解析，非固定搜狗橙）——
    #      这是「主题外观（浅色 / 深色 / 跟随系统）」引入后的有意差异，见 docs/keyboard-ui.md。
    check(
        "setTextColor(if (highlighted) primaryColor else TEXT_PRIMARY)" in item_region
        and "primaryColor: Int = resolvePrimaryColor()" in view
        and 'COLOR_ISPEECH_PRIMARY = "ispeech_primary"' in view,
        "首选与非首选靠颜色 / 底色区分（字重一致，首选走主题色）",
        f"{rel(CANDIDATE_VIEW)} 候选高亮不再走颜色区分（首选识别会退化），"
        "或首选色未跟随主题解析",
    )

    # 11.3 KDoc 口径：注释里不能仍声明候选「加粗」，否则下一次改样式会被误导
    #（允许否定句「不加粗」——它记录的是这次的决定本身）
    kdoc = view.split("class CandidateView", 1)[0]
    bold_claims = [ln for ln in kdoc.splitlines() if "加粗" in ln and "不加粗" not in ln]
    check(
        not bold_claims,
        "CandidateView 类注释已去掉「加粗」口径",
        f"{rel(CANDIDATE_VIEW)} 类注释仍声明候选「加粗」，与实现不符：{bold_claims}",
    )


# ═════════════════════════════════════════════════════════════
# 13. 远端规则刷新链（VOCA-293）：写盘 → 信号 → 重新读盘
# ═════════════════════════════════════════════════════════════

def check_remote_rules_refresh() -> None:
    """VOCA-293：点「从远程同步」拉回的新规则与角标，必须不回退页面就出现在快捷短语列表里。

    缺陷形态是「链路上少一环」，而不是某个函数写错：写盘方不通知、读盘方只在构造时读盘，
    两边各自都「没毛病」。所以这里断言的是**三环齐全 + 顺序正确**，任何一环被删都判红。
    """
    changes = strip_comments(read(REMOTE_CHANGES))
    check(
        "object RemoteRulesChanges" in changes
        and "val version: StateFlow<Long>" in changes
        and "fun publish(" in changes,
        "远端规则变更信号源存在（RemoteRulesChanges：version + publish）",
        f"{rel(REMOTE_CHANGES)} 缺少 RemoteRulesChanges（version StateFlow + publish()）"
        "——同步写盘后没有任何人知道文件变了",
    )

    repo = read(SYNC_REPO)
    pull = strip_comments(function_region(repo, r"suspend fun pullAndWriteRemoteRules\("))
    write_at = pull.find("writeEntries(")
    publish_at = pull.find("RemoteRulesChanges.publish()")
    check(
        write_at >= 0 and publish_at > write_at,
        "pullAndWriteRemoteRules 先写盘、后 publish（顺序即契约）",
        f"{rel(SYNC_REPO)} pullAndWriteRemoteRules 里 publish 没有紧跟在 writeEntries 之后"
        "（先通知后写盘会让订阅方读到旧文件）",
    )

    publishers = [
        rel(p) for p in sorted(JAVA.rglob("*.kt"))
        if "RemoteRulesChanges.publish()" in strip_comments(read(p))
    ]
    check(
        publishers == [rel(SYNC_REPO)],
        "全仓库只有拉取写盘会发布远端变更信号（通知不会散成第二处）",
        f"RemoteRulesChanges.publish() 出现在 {publishers}，应只在 {rel(SYNC_REPO)}",
    )

    vm_raw = read(QUICK_VM)
    init_m = re.search(r"\n    init \{\n(.*?)\n    \}\n", vm_raw, re.S)
    init_block = strip_comments(init_m.group(1)) if init_m else ""
    check(
        "load()" in init_block and "remoteRulesReload.start(viewModelScope)" in init_block,
        "QuickPhrasesViewModel 构造时既首屏读盘、也启动远端变更订阅",
        f"{rel(QUICK_VM)} 的 init 块没有同时调用 load() 与 remoteRulesReload.start(viewModelScope)"
        "（VOCA-293 的原始症状：列表只在构造时读一次盘）",
    )
    check(
        re.search(
            r"RemoteRulesReload\(\s*RemoteRulesChanges\.version\s*,\s*::load\s*\)",
            strip_comments(vm_raw),
        )
        is not None,
        "订阅器接的是全局信号、重载指回 load()（新条目 / 来源角标 / 已覆盖 / 恢复默认一并重建）",
        f"{rel(QUICK_VM)} 未用 RemoteRulesReload(RemoteRulesChanges.version, ::load) 接线",
    )

    load_region = strip_comments(function_region(vm_raw, r"fun load\(\) \{"))
    mark_at = load_region.find("markReadStarted()")
    io_at = load_region.find("withContext(Dispatchers.IO)")
    check(
        mark_at >= 0 and io_at >= 0 and mark_at < io_at,
        "load() 在碰磁盘之前记录已观察版本（读盘期间的变更不会被漏掉）",
        f"{rel(QUICK_VM)} load() 里 markReadStarted() 缺失或晚于 withContext(Dispatchers.IO)",
    )
    check(
        "quickPhrasesRemoteFile" in load_region,
        "load() 整体重读远端规则文件（刷新的是磁盘真值，不是内存补丁）",
        f"{rel(QUICK_VM)} load() 不再读取 quickPhrasesRemoteFile，重载等于白跑",
    )

    sync_vm = strip_comments(function_region(read(SYNC_VM), r"fun syncNow\(\) \{"))
    check(
        "AppContainer.invalidateEngine()" in sync_vm,
        "同步成功仍重建输入法引擎（设置页与输入法同一批生效）",
        f"{rel(SYNC_VM)} syncNow 里 invalidateEngine() 被删，输入法侧要重启才生效",
    )

    doc = read(QUICK_DOC)
    check(
        "### 12.7" in doc and "RemoteRulesChanges" in doc,
        "docs/quick-phrase-enhancement.md 12.7 记录了刷新链口径",
        f"{rel(QUICK_DOC)} 缺 12.7 刷新链小节（代码与文档又一次各说一套）",
    )


# ═════════════════════════════════════════════════════════════
# 14. 联想词上屏去重（VOCA-121）
# ═════════════════════════════════════════════════════════════

def check_association_commit() -> None:
    """14. 联想词上屏去重（VOCA-121）：「你」上屏后点联想词「你好」不能得到「你你好」."""
    commit = read(ASSOCIATION_COMMIT)
    service = read(SERVICE)
    check(
        "object AssociationCommit" in commit,
        "AssociationCommit 规则存在",
        f"{rel(ASSOCIATION_COMMIT)} 缺失或没有 AssociationCommit",
    )
    check(
        "suffixPrefixOverlap" in commit and "regionMatches" in commit,
        "规则：按「已上屏后缀 / 候选前缀」最长重合裁剪",
        "AssociationCommit.textToCommit 未实现最长重合裁剪（多字候选会出现重复字）",
    )
    check(
        "candidate.startsWith(lastCommit)" not in commit,
        "规则不再只认「整段前缀」重合（多字候选漏裁剪的根因）",
        "AssociationCommit 仍只处理整段前缀，多字候选上屏后点联想词会重复末字",
    )
    pick = re.search(r"private fun pickCandidate\(.*?\n    \}", service, re.S)
    body = pick.group(0) if pick else ""
    check(
        "AssociationCommit.textToCommit" in body,
        "pickCandidate 的联想分支走 AssociationCommit",
        "pickCandidate 未调用 AssociationCommit.textToCommit（联想词仍会整词上屏）",
    )
    check(
        "getTextBeforeCursor" in body,
        "pickCandidate 用光标前实际文本兜底（lastCommit 被宿主清空时不重复）",
        "pickCandidate 未把光标前文本作为兜底锚点，宿主重启输入连接后仍可能重复",
    )
    check(
        "allowAssociation = false" in body and "CommitSource.ASSOCIATION" in body,
        "联想词上屏后不再接续联想，并标注 ASSOCIATION 来源（沿用原语义，只改上屏文本）",
        "pickCandidate 联想分支的上屏调用被改动，需人工确认",
    )

    def text_to_commit(last_commit: str, candidate: str, before_cursor: str = "") -> str:
        """Python 复刻 AssociationCommit.textToCommit（改 Kotlin 时同步改这里）."""
        if not candidate:
            return candidate
        anchor = last_commit or before_cursor
        if not anchor:
            return candidate
        if candidate == anchor:
            return ""
        window = anchor[-16:]
        for length in range(min(len(window), len(candidate)), 0, -1):
            if candidate.startswith(window[-length:]):
                return candidate[length:]
        return candidate

    cases = [
        # 末字单字上屏 -> 联想词只补后半截
        (("你", "你好"), "好"),
        (("你", "你们"), "们"),
        # 多字候选：联想按末字查，候选开头就是这个字 -> 裁掉重复的那个字
        (("指导老师", "师专"), "专"),
        (("指导老师", "师傅"), "傅"),
        (("知道", "道理"), "理"),
        (("指导老师", "老师好"), "好"),
        # 词组整词前缀重合 -> 只补多出来的部分
        (("你好", "你好吗"), "吗"),
        (("天气", "天气预报"), "预报"),
        # 无重合 -> 整词上屏（用户词库「包含」联想）
        (("气", "天气"), "天气"),
        (("知", "认知"), "认知"),
        # 与已上屏内容相同 -> 不重复写
        (("天气", "天气"), ""),
        (("指导老师", "指导老师"), ""),
        # 无已上屏文本 -> 原样
        (("", "你好"), "你好"),
        # lastCommit 被宿主清空 -> 退回光标前实际文本
        (("", "师专", "指导老师"), "专"),
        (("", "师专", "师专"), ""),
    ]
    bad = [(args, want, text_to_commit(*args)) for args, want in cases if text_to_commit(*args) != want]
    check(
        not bad,
        f"去重规则用例全过（{len(cases)} 组：单字接续 / 多字重复字 / 整词重合 / 无重合 / 完全相同）",
        f"去重规则用例不符：{bad}",
    )

    matrix = read(ROOT / "docs" / "sogou-feature-matrix.md")
    check(
        "联想" in matrix and "重复" in matrix,
        "功能矩阵同步「联想词上屏不重复已上屏文字」口径",
        "docs/sogou-feature-matrix.md 未写联想词去重口径",
    )



# ═════════════════════════════════════════════════════════════
# 15. 词组自学习（VOCA-65 条目 3 / ADR-0001）：纯函数 + 接线 + 写盘线程
# ═════════════════════════════════════════════════════════════

def check_phrase_learning() -> None:
    service = read(SERVICE)
    deriver = read(JAVA / "engine" / "PhraseCodeDeriver.kt")
    tracker = read(JAVA / "engine" / "PhraseLearningTracker.kt")
    wubi = read(JAVA / "engine" / "WubiEngine.kt")
    check(
        "internal object PhraseCodeDeriver" in deriver
        and "fun derive(first: String, second: String" in deriver
        and "fun isSingleCjk(text: String)" in deriver,
        "PhraseCodeDeriver 为纯函数对象（无 Android 依赖）",
        f"{rel(JAVA / 'engine' / 'PhraseCodeDeriver.kt')} 缺少纯函数判定入口",
    )
    check(
        "android." not in tracker and "import com.ispeech.data.codePointLength" in tracker,
        "PhraseLearningTracker 零 Android 依赖（可 JVM 单测）",
        f"{rel(JAVA / 'engine' / 'PhraseLearningTracker.kt')} 引入了 Android 依赖",
    )
    check(
        "const val LEARN_WINDOW_MILLIS = 5_000L" in tracker
        and "private val windowMillis: Long = LEARN_WINDOW_MILLIS" in tracker,
        "时间窗 W 是构造参数（默认 5 s），非写死",
        f"{rel(JAVA / 'engine' / 'PhraseLearningTracker.kt')} 时间窗未参数化",
    )
    check(
        "fun fullCodeOf(char: String): String?" in wubi and "fun hasWord(word: String): Boolean" in wubi,
        "WubiEngine 提供 fullCodeOf / hasWord（推导与「系统已有不学」）",
        f"{rel(JAVA / 'engine' / 'WubiEngine.kt')} 缺少反向索引接口",
    )
    check(
        "phraseTracker.onCommit(text, source)" in service
        and "phraseTracker.onInterrupt()" in service
        and "phraseTracker.reset()" in service,
        "服务侧三个 tracker 调用点（onCommit / onInterrupt / reset）齐全",
        f"{rel(SERVICE)} 词组学习接线不全",
    )
    check(
        "override fun onUpdateSelection(" in service
        and "isSelfCausedSelectionChange(newSelStart, lastKnownCursor, selectionTolerance)" in service,
        "AC-3.4 光标分支：新增 onUpdateSelection 并走自因过滤",
        f"{rel(SERVICE)} 缺少 onUpdateSelection 覆写或自因过滤",
    )
    phrase_region = function_region(service, r"private fun learnPhrase\(decision: PhraseLearningDecision\)")
    check(
        "serviceScope.launch(Dispatchers.IO)" in phrase_region,
        "AC-3.11 词组写盘走 Dispatchers.IO",
        f"{rel(SERVICE)} learnPhrase 未走 IO 线程（主线程会 ANR）",
    )
    check(
        "if (!settings.learning)" in phrase_region,
        "AC-3.8 复用「用户词频学习」开关，未新增设置项",
        f"{rel(SERVICE)} learnPhrase 未检查 settings.learning",
    )
    check(
        "store.record(decision.code, decision.text, UserDictMode.WUBI)" in phrase_region,
        "词组写入 wb 用户词库（复用 record，格式不变）",
        f"{rel(SERVICE)} 词组未写入 wb 库",
    )


def main() -> int:
    print(f"== check_crosscut.py == 仓库根：{ROOT}")
    print("-- 1. LookupKind（WUBIPHRASE / PINYIN）--")
    check_lookup_kind()
    print("-- 2. KeyAction.SWITCH_IME 全链路 --")
    check_switch_ime_chain()
    print("-- 3. KeyboardLayoutKind.T9 --")
    check_t9()
    print("-- 4. 新增设置项闭环 --")
    check_new_settings()
    print("-- 5. 输入统计 + 导航 --")
    check_stats_chain()
    print("-- 6. PhraseUsageStore 单例 --")
    check_phrase_usage_singleton()
    print("-- 7. 口径一致性 --")
    check_consistency()
    print("-- 8. 语音输入（VOICE / ASR）全链路 --")
    check_voice_chain()
    print("-- 8b. 语音「识别中」超时收敛（VOCA-231）--")
    check_voice_timeouts()
    print("-- 9. 用户词库（模式 / 自造词 / 拼音态）--")
    check_user_dict_chain()
    print("-- 10. 分类词库（细胞词库）--")
    check_cell_dict_chain()
    print("-- 11. 中文输入法（默认拼音 / 五笔 + 中英切换）--")
    check_chinese_input_method()
    print("-- 12. 候选条字重（VOCA-56）--")
    check_candidate_style()
    print("-- 13. 远端规则刷新链（VOCA-293）--")
    check_remote_rules_refresh()
    print("-- 14. 联想词上屏去重（VOCA-121）--")
    check_association_commit()
    print("-- 15. 词组自学习（VOCA-65 条目 3）--")
    check_phrase_learning()
    print(f"SUMMARY: passed={_passed} failed={_failed} warned={_warned}")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
