#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 脚本段回归：用已记录的真实 dump / logcat 固定样本，证明 4 处加固有效。

不连设备、不起 AVD、不装包：`Dev` 被替换成回放固定样本的假设备，只跑纯函数与
`main()` 的异常分类路径。样本逐字取自 2026-12-02 那次 run 的工具输出
（dump 到『您的更改尚未保存 / 舍弃 / 保存』与 StrictMode(31203) 那两段）。

    python3 -m unittest discover -s tests/voca657 -v
"""
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts", "qa", "voca657"))

import device_6cases as m  # noqa: E402

# ── 固定样本：真实 dump（节选，保留 class/text/bounds/focused）────────────────
DIALOG_XML = """<?xml version='1.0' encoding='UTF-8'?>
<hierarchy rotation="0">
  <node class="android.widget.FrameLayout" text="" bounds="[0,0][1080,2340]"/>
  <node class="android.widget.TextView" text="您的更改尚未保存" bounds="[93,1084][987,1142]" focused="false"/>
  <node class="android.widget.Button" text="舍弃" bounds="[547,1205][723,1337]" clickable="true"/>
  <node class="android.widget.Button" text="保存" bounds="[745,1205][921,1337]" clickable="true"/>
</hierarchy>"""

EDITOR_XML = """<?xml version='1.0' encoding='UTF-8'?>
<hierarchy rotation="0">
  <node class="android.widget.EditText" text="" bounds="[100,600][980,700]" focused="false"/>
  <node class="android.widget.EditText" text="" bounds="[100,720][980,820]" focused="true"/>
</hierarchy>"""

# 别的进程打的 StrictMode —— 不应算进本产品的「主线程写盘告警」
LOG_OTHER_PROC = (
    "12-02 10:09:04.889 D/StrictMode(31203): StrictMode policy violation: "
    "android.os.strictmode.CustomViolation: gcore.dynamite"
)
LOG_OURS = "12-02 10:02:10.262 I/IspeechIme( 7519): phrase_learn commit code=klqt text=喂猫"

# 本产品自己的 ANR / 主线程写盘告警：tag 分别由 ActivityManager、StrictMode 打，
# **不含** IspeechIme —— 过滤器若按 tag 白名单就会把这两类丢掉，case6 恒真空过。
LOG_OWN_ANR = "12-02 10:04:11.001 E/ActivityManager( 1200): ANR in com.ispeech.ime"
LOG_OWN_STRICT = ("12-02 10:04:12.002 D/StrictMode( 7519): StrictMode policy violation: "
                  "Write to disk on main thread")
LOG_OTHER_ANR = "12-02 10:04:13.003 E/ActivityManager( 1200): ANR in gcore.dynamite"


class FakeDev:
    """按剧本回放 dump / logcat / run-as 的假设备。"""

    def __init__(self, dumps, log_lines=(), taps=None, pid="7519"):
        self.dumps = list(dumps)
        self.log_lines = list(log_lines)
        self.taps = taps if taps is not None else []
        self.calls = []
        self.pid = pid

    def __call__(self, *args, stdin=None, binary=False, check=False):
        self.calls.append([str(a) for a in args])
        if binary:
            return b""
        return ""

    def sh(self, *args, **kw):
        self.calls.append(["shell"] + [str(a) for a in args])
        a = [str(x) for x in args]
        if a and a[0] == "pidof":
            return self.pid
        if a and a[0] == "uiautomator":
            return ""
        if a and a[0] == "cat":
            tag = a[1]
            return self.dumps.pop(0) if self.dumps else EDITOR_XML
        if a and a[0] == "logcat":
            return "\n".join(self.log_lines)
        return ""


class TestFreshHost(unittest.TestCase):
    def test_dismisses_chinese_unsaved_dialog(self):
        """旧实现只认 Cancel/Discard，中文机上必抛 RuntimeError；现在应点『舍弃』后拉起。"""
        d = FakeDev([DIALOG_XML, EDITOR_XML])
        box = m.fresh_host(d)
        self.assertEqual(box, (100, 600, 980, 700))
        tapped = [c for c in d.calls if c[:3] == ["shell", "input", "tap"]]
        self.assertTrue(tapped, "应点掉『舍弃』并点输入框")
        # 第一次 tap 必须是『舍弃』按钮中心，绝不能是『保存』
        self.assertEqual(tapped[0][-2:], ["635", "1271"])

    def test_raises_harness_blocked_not_runtime_error(self):
        """拉不起来时判 blocked，不能判 fail（这是三条用例被冤枉成 red 的根因）。"""
        # 页面上一个 EditText 都没有，也不是未保存确认框（例如被别的弹窗挡住）
        blocked_xml = EDITOR_XML.replace("android.widget.EditText", "android.widget.TextView")
        d = FakeDev([blocked_xml] * 64)
        with self.assertRaises(m.HarnessBlocked) as cm:
            m.fresh_host(d, tries=1)
        self.assertNotIsInstance(cm.exception, RuntimeError)
        self.assertIn("无 EditText", str(cm.exception))


class TestLogsFiltering(unittest.TestCase):
    def test_other_process_strictmode_is_not_ours(self):
        d = FakeDev([], [LOG_OTHER_PROC, LOG_OURS])
        got = m.logs(d)
        self.assertNotIn("StrictMode", "\n".join(got))
        self.assertIn("phrase_learn commit", "\n".join(got))

    def test_raw_mode_keeps_everything(self):
        d = FakeDev([], [LOG_OTHER_PROC, LOG_OURS])
        self.assertEqual(len(m.logs(d, only_ours=False)), 2)

    def test_own_anr_is_kept(self):
        """ANR 由 ActivityManager 打、不含 IspeechIme tag —— 按 tag 过滤会把它丢掉，
        case6 的「无 ANR」就恒真空过。必须按 pid / 包名保留。"""
        d = FakeDev([], [LOG_OWN_ANR])
        got = m.logs(d)
        self.assertEqual(len(got), 1, "本产品自己的 ANR 行绝不能丢：" + repr(got))
        self.assertIn("ANR in com.ispeech.ime", got[0])

    def test_own_strictmode_is_kept(self):
        """本产品主线程写盘的 StrictMode 行 tag 是 StrictMode，同样必须保留。"""
        d = FakeDev([], [LOG_OWN_STRICT])
        got = m.logs(d)
        self.assertEqual(len(got), 1, "本产品自己的 StrictMode 绝不能丢：" + repr(got))
        self.assertIn("Write to disk on main thread", got[0])

    def test_foreign_anr_is_dropped(self):
        """别的包的 ANR（如 gcore.dynamite）不应算进本产品。"""
        d = FakeDev([], [LOG_OTHER_ANR])
        self.assertEqual(m.logs(d), [])


class TestFieldTextRetry(unittest.TestCase):
    def test_focused_blip_is_retried(self):
        """第一次 dump 没有 focused 节点（假 fail 源），重试后应读到文本。"""
        unfocused = EDITOR_XML.replace('focused="true"', 'focused="false"')
        focused = EDITOR_XML.replace('text="" bounds="[100,720][980,820]"',
                                     'text="喂猫" bounds="[100,720][980,820]"')
        d = FakeDev([unfocused, focused, focused])
        self.assertEqual(m.field_text(d), "喂猫")

    def test_still_none_after_retries(self):
        unfocused = EDITOR_XML.replace('focused="true"', 'focused="false"')
        d = FakeDev([unfocused] * 10)
        self.assertIsNone(m.field_text(d))


class TestCase2Detail(unittest.TestCase):
    """case2 的 detail 曾是写死的「5/5」，读数 0/5 时也照印 —— 报告会自相矛盾。"""

    def test_detail_reports_real_counts(self):
        """走真实的 case2 判定分支：0/5 中断时 detail 必须写 0/5，不能写 5/5。"""
        original = (m.reset, m.fresh_host, m.empty_field, m.hop, m.snap_dict,
                    m.field_text, m.logs)
        rows_log = []          # 每轮 hop 后 logs() 返回：全部无 interrupt、有 commit
        m.reset = lambda *a, **k: None
        m.fresh_host = lambda *a, **k: (0, 0, 1, 1)
        m.empty_field = lambda *a, **k: None
        m.hop = lambda *a, **k: None
        m.snap_dict = lambda *a, **k: []
        m.field_text = lambda *a, **k: ""
        # 5 轮都「没有 interrupt、且有 commit」= 产品真的没中断
        m.logs = lambda *a, **k: ["I/IspeechIme(1): phrase_learn commit code=kluy text=门喂"]
        try:
            with tempfile.TemporaryDirectory() as out:
                r = m.case2(FakeDev([]), out, _Args(prefs=True), None)
        finally:
            (m.reset, m.fresh_host, m.empty_field, m.hop, m.snap_dict,
             m.field_text, m.logs) = original
        self.assertEqual(r["verdict"], "fail")
        self.assertIn("0/5 出现 skipped reason=interrupt", r["detail"])
        # 只有第 1 轮的本组期望码 kl+uy 命中 commit，其余 4 轮不是 —— 计数必须如实
        self.assertIn("commit=1/5", r["detail"])
        self.assertNotIn("5/5 出现 skipped", r["detail"])


class _Args:
    def __init__(self, prefs=True):
        self.prefs = prefs


class TestPanelSelfProof(unittest.TestCase):
    """AC-3.4③ 判据必须可证伪：面板没被证明打开过就不许判 pass。

    这条锁住的是被两轮停工诊断打回项 ② 的修复。硬套比例坐标点空时，case3 只断
    「没有 commit」，于是「面板从未打开」也能判 pass —— 那是空过，不是测过。
    """

    def test_case3_wires_through_find_phrase_key(self):
        """接线断言：case3 必须走 find_phrase_key 的自证，不能退回盲点比例坐标。

        上面两条测的是 find_phrase_key 自身与 fail 分支；若 case3 改回调用不
        自证的 panel_point（旧实现），那两条仍会绿——所以这里把调用关系也钉住。
        """
        import inspect
        src = inspect.getsource(m.case3)
        self.assertIn("find_phrase_key", src,
                      "case3 必须调用 find_phrase_key 自证面板真的打开")

    def test_panel_point_delegates_to_self_proof(self):
        """panel_point 只能是 find_phrase_key 的别名，不得回到写死比例。"""
        import inspect
        src = inspect.getsource(m.panel_point)
        self.assertIn("find_phrase_key", src)
        self.assertNotIn("0.685", src, "panel_point 不得回到写死比例取点（空过）")

    def test_find_phrase_key_returns_none_when_height_never_changes(self):
        class NoHitDev:
            def sh(self, *a, **kw):
                a = [str(x) for x in a]
                if a[0] == "wm":
                    return "Physical size: 1080x2340"
                if a[0] == "dumpsys":
                    # IME 窗口存在但高度恒定 ⇒ 每次 tap 都没打开面板
                    return ("Window #1 Window{abc u0 ime}:\n"
                            "  mIsImWindow=true\n"
                            "  Requested w=1080 h=918\n"
                            "  frame=[0,1412][1080,2330]\n")
                return ""

        self.assertIsNone(m.find_phrase_key(NoHitDev()))

    def test_case3_returns_fail_when_panel_cannot_be_proven(self):
        """找不到「短语」键时 case3 必须 fail，绝不能因为「没有 commit」而 pass。"""
        orig = m.find_phrase_key
        try:
            m.find_phrase_key = lambda d: None
            r = m.case3(FakeDev([]), tempfile.mkdtemp(), _Args(), None)
        finally:
            m.find_phrase_key = orig
        self.assertEqual(r["verdict"], "fail")
        self.assertIn("不得判 pass", r["detail"])

    def test_case3_fails_when_panel_opens_only_first_round(self):
        """自证只在第一轮成立也不算过：每一轮都要证明面板真的打开。"""
        orig_find, orig_win = m.find_phrase_key, m._ime_win
        heights = [(1412, 918), (1412, 1811),    # 第 1 轮：点开后变高
                   (1412, 918), (1412, 918)]     # 第 2 轮：高度不动
        try:
            m.find_phrase_key = lambda d: (453, 1582)
            m._ime_win = lambda d: heights.pop(0) if heights else (1412, 918)
            m.snap_dict = lambda d, out, tag: []
            m.fresh_host = lambda d: None
            m.empty_field = lambda d: None
            m.hop = lambda d, code, idx=0, pause=0.9: None
            m.panel_open = lambda d, x, y: None
            m.panel_close = lambda d: None
            m.shot = lambda d, p: p
            r = m.case3(FakeDev([]), tempfile.mkdtemp(), _Args(), None)
        finally:
            m.find_phrase_key, m._ime_win = orig_find, orig_win
            import importlib
            importlib.reload(m)
        self.assertEqual(r["verdict"], "fail")
        self.assertIn("1/2", r["detail"])


class TestRunOneClassification(unittest.TestCase):
    def test_harness_blocked_becomes_blocked_verdict(self):
        def boom(d, out, args, dev):
            raise m.HarnessBlocked("宿主输入框没起来（无 EditText）")

        r = m.run_one(boom, "5", None, None, None, None)
        self.assertEqual(r["verdict"], "blocked")
        self.assertEqual(r["case_id"], "5")
        self.assertIn("无 EditText", r["detail"])

    def test_other_exception_stays_fail(self):
        def boom(d, out, args, dev):
            raise ValueError("真的产品问题")

        r = m.run_one(boom, "6", None, None, None, None)
        self.assertEqual(r["verdict"], "fail")

    def test_normal_return_passes_through(self):
        def ok(d, out, args, dev):
            return dict(name="x", verdict="pass", detail="fine", evidence="-")

        self.assertEqual(m.run_one(ok, "1", None, None, None, None)["verdict"], "pass")


if __name__ == "__main__":
    unittest.main(verbosity=2)