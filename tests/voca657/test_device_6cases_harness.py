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


class FakeDev:
    """按剧本回放 dump / logcat / run-as 的假设备。"""

    def __init__(self, dumps, log_lines=(), taps=None):
        self.dumps = list(dumps)
        self.log_lines = list(log_lines)
        self.taps = taps if taps is not None else []
        self.calls = []

    def __call__(self, *args, stdin=None, binary=False, check=False):
        self.calls.append([str(a) for a in args])
        if binary:
            return b""
        return ""

    def sh(self, *args, **kw):
        self.calls.append(["shell"] + [str(a) for a in args])
        a = [str(x) for x in args]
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