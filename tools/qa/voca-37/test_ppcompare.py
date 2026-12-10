#!/usr/bin/env python3
"""VOCA-37 · `ppcompare.py` 的离线单测（不需要设备，不需要网络）。

守的是三件「一旦被谁手改就悄悄变绿」的事：

1. **反漂移**：`--replay` 对已入库的证据必须复现出 `ppsum.py` 的 Δpp。
   M4 的最终数是要在真机上出的，若离线复算与主判据器不一致，
   真机上出的数就没有第二个人能复算 —— 所以这组数在这里被钉死。
2. **就绪门的四种拒答**：无真机 / 真机未授权 / 只有模拟器 / 缺搜狗对照物，
   各自必须是**不同的非 0 退出码**。全部 `return 1` 的话，
   「现在到底差哪一件」就又回到了靠人读日志判断。
3. **状态复原**：`restore()` 对本来没有 Override 的设备必须 `reset`、
   对 font_scale 从未写过的设备必须 `delete`（写 1.0 会把 null 变成有值，
   那是改了机主状态，不是复原）。

跑法：python3 tools/qa/voca-37/test_ppcompare.py
"""
import io
import os
import re
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ppcompare as P


def run_quiet(fn, *a, **kw):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = fn(*a, **kw)
    return rc, buf.getvalue()


# 这两份是 PR #25 里已入库的证据原文（字段与 ppsum.py 逐位一致过）。
# 只取该脚本要的 PANEL / FRAME / RAW 三类行，不引整份大文件。
TARGET_GEOM = """\
PANEL\tpanel=1260x2720\trequested=1260x2720\tdens_now=440\tlogic_w_dp=458.2
FRAME\ttag=SOGOU_520_1.0\th=1143\tpp=42.02\tdens=520\tfs=1.0\tpanel=1260x2720
RAW\ttag=SOGOU_520_1.0\tline=InsetsSource id=3 type=ime frame=[0,1577][1260,2720] visible=true
FRAME\ttag=SOGOU_520_1.15\th=1143\tpp=42.02\tdens=520\tfs=1.15\tpanel=1260x2720
RAW\ttag=SOGOU_520_1.15\tline=InsetsSource id=3 type=ime frame=[0,1577][1260,2720] visible=true
FRAME\ttag=ISPEECH_520_1.15\th=1168\tpp=42.94\tdens=520\tfs=1.15\tpanel=1260x2720
RAW\ttag=ISPEECH_520_1.15\tline=InsetsSource id=3 type=ime frame=[0,1552][1260,2720] visible=true
FRAME\ttag=ISPEECH_520_1.0\th=1168\tpp=42.94\tdens=520\tfs=1.0\tpanel=1260x2720
RAW\ttag=ISPEECH_520_1.0\tline=InsetsSource id=3 type=ime frame=[0,1552][1260,2720] visible=true
"""

# 1080x2340 上 520dpi = 332.3dp = 档2，Δ166px → +7.09pp（不达标）
TIER2_GEOM = """\
PANEL\tpanel=1080x2340\trequested=1080x2340\tdens_now=440\tlogic_w_dp=392.7
FRAME\ttag=SOGOU_520_1.15\th=1002\tpp=42.82\tdens=520\tfs=1.15\tpanel=1080x2340
RAW\ttag=SOGOU_520_1.15\tline=InsetsSource id=3 type=ime frame=[0,1338][1080,2340] visible=true
FRAME\ttag=ISPEECH_520_1.15\th=1168\tpp=49.91\tdens=520\tfs=1.15\tpanel=1080x2340
RAW\ttag=ISPEECH_520_1.15\tline=InsetsSource id=3 type=ime frame=[0,1172][1080,2340] visible=true
"""


class TestReplayAntiDrift(unittest.TestCase):
    """反漂移：复算必须与 ppsum.py 的既出结论同值，否则真机出的数没有第二个人能验。"""

    def _write(self, name, text):
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_t_" + name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        self.addCleanup(os.remove, p)
        return p

    def test_target_geom_matches_ppsum(self):
        rc, out = run_quiet(P.replay, self._write("target.txt", TARGET_GEOM))
        self.assertEqual(rc, 0, out)          # 两侧齐 + 达标
        # ppsum.py 对同一份原文出的是 +0.92（25px / 2720px）
        self.assertEqual(set(re.findall(r"delta_pp=([+-][\d.]+)", out)), {"+0.92"})
        self.assertEqual(set(re.findall(r"delta_px=(-?\d+)", out)), {"25"})
        self.assertEqual(set(re.findall(r"available_h=(\d+)", out)), {"2720"})
        self.assertIn("verdict=达标", out)
        # 档1（1260/520*160 = 387.7dp ≥ 371dp）
        self.assertIn("tier=档1", out)

    def test_tier2_matches_ppsum(self):
        rc, out = run_quiet(P.replay, self._write("tier2.txt", TIER2_GEOM))
        self.assertEqual(rc, 30, out)         # 有读数但不达标 → 30，不是「无结论」
        self.assertIn("delta_pp=+7.09", out)
        self.assertIn("tier=档2", out)        # 1080/520*160 = 332.3dp < 371dp
        self.assertIn("verdict=不达标", out)

    def test_denominator_is_ime_bottom_not_panel_h(self):
        """分母必须取 ime inset 帧底：两份原文的面板高正好等于帧底，改成别的值就会翻结论。"""
        rc, out = run_quiet(P.replay, self._write("denom.txt", TARGET_GEOM))
        self.assertIn("available_h_source=ime_inset_frame_bottom", out)
        # 用面板高的 2720 是对的（本帧无系统栏占位）；换 2340 应力刻翻成 +1.07
        self.assertNotIn("+1.07", out)

    def test_missing_side_refuses_to_report(self):
        rc, out = run_quiet(P.replay, self._write("oneside.txt", TIER2_GEOM.replace("ISPEECH", "OTHER")))
        self.assertEqual(rc, 40, "缺一侧必须 rc=40，不许半边当结论")
        self.assertIn("one_side_missing", out)

    def test_no_frames_is_41(self):
        rc, out = run_quiet(P.replay, self._write("noframe.txt", "PANEL\tpanel=1x2\n"))
        self.assertEqual(rc, 41, out)

    def test_unreadable_evidence_is_41_not_traceback(self):
        """12-10 打回项 2：证据文件不在树里必须是 rc=41，不许把回溯抛给调用方。"""
        rc, out = run_quiet(P.replay, "/nonexistent/ev_r7_pp_target_geom.txt")
        self.assertEqual(rc, 41, out)
        self.assertIn("evidence_unreadable", out)
        self.assertIn("FileNotFoundError", out)

    def test_documented_replay_command_works_from_repo_root(self):
        """README / docstring 里写的那条命令，在干净检出上照抄必须出数（打回项 2 的验法）。

        之前 README 写的是相对仓库根的 `evidence/ev_r7_...`，而交付树里既没有这份
        文件、也没有把路径挂到仓库根，照抄就 FileNotFoundError + rc=1。
        """
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        ev = os.path.join("tools", "qa", "voca-37", "evidence", "ev_r7_pp_target_geom.txt")
        self.assertTrue(os.path.exists(os.path.join(root, ev)), "复算证据必须随交付入库")
        rc, out = run_quiet(P.replay, os.path.join(root, ev))
        self.assertEqual(rc, 0, out)
        self.assertIn("delta_pp=+0.92", out)

    def test_replay_path_resolves_against_repo_root(self):
        """`evidence/xxx` 这种仓库根相对写法（老文档、CI 脚本里都在用）也要能解析。"""
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        os.chdir(root)   # 调用者 cwd 是仓库根时，文档里的写法必须可用
        self.addCleanup(os.chdir, os.path.dirname(os.path.abspath(__file__)))
        rel = os.path.join("evidence", "ev_r7_pp_target_geom.txt")
        rc, out = run_quiet(P.replay, rel)
        self.assertEqual(rc, 0, out)
        self.assertIn("delta_pp=+0.92", out)

    def test_supersession_of_branch_a_is_documented(self):
        """打回项 4：A（`test/voca-37-m4-harness`）与本工具不能各留一套就绪门。

        走的是「A 判 superseded」这条路，所以 README 必须写清**依据**与**A 独有的
        两条纪律去哪了**，否则下一个人只看到「A 没了」，会以为是漏合。
        """
        readme = os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.md")
        with open(readme, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("superseded", text)
        self.assertIn("test/voca-37-m4-harness", text)
        # 依据必须是可复跑的命令，不是结论性形容词
        self.assertIn("gh api", text)
        self.assertIn("behind_by", text)
        # A 独有的两条防腐纪律必须点名并入，不能静默丢弃
        self.assertIn("geometry_match", text)
        self.assertIn("rc=16", text)
        # 退役的旧码不得再作为本工具的契约出现
        self.assertNotIn("| 50 不达标 |", text)

    def test_criterion_anchor_is_in_repo(self):
        """判据必须在规格里真实存在**且句意一致**；改了措辞会在这里红，而不是在真机上红。

        判据锚按**内容**定位，不按行号：合并窗口里 PR #17 重写规格后 §6.1 从 :430 挪走，
        写死行号会让本测试要么假红、要么更糟——指到无关段落仍判绿。
        """
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        spec = os.path.join(root, "docs", "keyboard-ux-spec.md")
        self.assertTrue(os.path.exists(spec), spec)
        with open(spec, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn(P.SPEC_CRITERION, text)
        # 门限句式必须与 PP_LIMIT 同义：出现「相对搜狗 … 个百分点」，且结论是 ≤ 1
        self.assertIn("相对搜狗 ≤ 1 个百分点", text)


class TestReadinessGate(unittest.TestCase):
    """就绪门：四种缺口必须给出四个不同的退出码。"""

    def _check(self, devs, packages, allow_emulator=False):
        a = mock.Mock(allow_emulator=allow_emulator)
        with mock.patch.object(P, "devices", return_value=devs), \
             mock.patch.object(P, "sh", side_effect=lambda cmd, s: " ".join(packages) if "pm list packages" in cmd else ""), \
             mock.patch.object(P, "panel_size", return_value=(1080, 2340)), \
             mock.patch.object(P, "density", return_value=440), \
             mock.patch.object(P, "sogou_candidates", return_value=[]), \
             mock.patch.object(P, "SERIAL", ""):
            return run_quiet(P.check, a)

    def test_no_device_is_10(self):
        rc, out = self._check([], [])
        self.assertEqual(rc, 10, out)
        self.assertIn("no_real_device", out)

    def test_emulator_only_is_12(self):
        rc, out = self._check([("emulator-5554", "device", "sdk")], [P.PKG_ISPEECH])
        self.assertEqual(rc, 12, out)
        self.assertIn("emulator_only", out)

    def test_unauthorized_real_device_is_11(self):
        rc, out = self._check([("FMR0224913042917", "unauthorized", "ALN-AL00")], [P.PKG_ISPEECH, P.PKG_SOGOU])
        self.assertEqual(rc, 11, out)
        self.assertIn("device_not_authorized", out)

    def test_missing_sogou_is_13(self):
        rc, out = self._check([("FMR0224913042917", "device", "ALN-AL00")], [P.PKG_ISPEECH])
        self.assertEqual(rc, 13, out)
        self.assertIn("pkg_sogou", out)

    def test_missing_ispeech_is_14(self):
        rc, out = self._check([("FMR0224913042917", "device", "ALN-AL00")], [P.PKG_SOGOU])
        self.assertEqual(rc, 14, out)
        self.assertIn("pkg_ispeech", out)

    def test_all_present_is_ready(self):
        rc, out = self._check([("FMR0224913042917", "device", "ALN-AL00")], [P.PKG_ISPEECH, P.PKG_SOGOU])
        self.assertEqual(rc, 0, out)
        self.assertIn("verdict=READY", out)
        self.assertIn("tier=档1", out)   # 1080/440*160 = 392.7dp

    def test_emulator_opted_in_is_ready_but_warned(self):
        rc, out = self._check([("emulator-5554", "device", "sdk")],
                              [P.PKG_ISPEECH, P.PKG_SOGOU], allow_emulator=True)
        self.assertEqual(rc, 0, out)
        self.assertIn("WARN", out)       # 必须留痕：模拟器口径不作 M4 证据


class TestStateRestore(unittest.TestCase):
    """复原：没 Override 的必须 reset，font_scale 没设过的必须 delete。"""

    def _restore(self, orig):
        sent = []
        with mock.patch.object(P, "sh", side_effect=lambda cmd, s: sent.append(cmd) or ""):
            P.restore(orig, "S")
        return sent

    def test_physical_only_uses_reset(self):
        sent = self._restore(dict(size="Physical size: 1080x2340",
                                  density="Physical density: 440",
                                  font_scale="1.0"))
        self.assertIn("wm size reset", sent)
        self.assertIn("wm density reset", sent)
        self.assertIn("settings put system font_scale 1.0", sent)

    def test_existing_override_is_written_back_not_reset(self):
        sent = self._restore(dict(size="Physical size: 1080x2340\nOverride size: 1260x2720",
                                  density="Physical density: 440\nOverride density: 520",
                                  font_scale="1.15"))
        self.assertIn("wm size 1260x2720", sent)
        self.assertIn("wm density 520", sent)
        self.assertNotIn("wm size reset", sent)
        self.assertNotIn("wm density reset", sent)

    def test_unset_font_scale_is_deleted_not_written(self):
        for unset in ("", "null"):
            sent = self._restore(dict(size="Physical size: 1x1",
                                      density="Physical density: 440",
                                      font_scale=unset))
            self.assertIn("settings delete system font_scale", sent,
                          "font_scale 原本未设却写入值 = 改了机主状态，不是复原")
            self.assertNotIn("settings put system font_scale 1.0", sent)


class TestPureHelpers(unittest.TestCase):
    def test_pick_serial_prefers_real_device(self):
        with mock.patch.object(P, "devices", return_value=[("emulator-5554", "device", "sdk"),
                                                           ("FMR0224913042917", "device", "ALN")]):
            self.assertEqual(P.pick_serial(None, False), ("FMR0224913042917", 0))

    def test_pick_serial_explicit_offline(self):
        with mock.patch.object(P, "devices", return_value=[("FMR0224913042917", "offline", "ALN")]):
            self.assertEqual(P.pick_serial("FMR0224913042917", False), (None, 10))

    def test_pick_serial_emulator_needs_opt_in(self):
        with mock.patch.object(P, "devices", return_value=[("emulator-5554", "device", "sdk")]):
            self.assertEqual(P.pick_serial(None, False), (None, 12))
            self.assertEqual(P.pick_serial(None, True), ("emulator-5554", 0))


class TestInheritedGuards(unittest.TestCase):
    """A 支退役时并入的两条纪律：目标几何核对、被测包在手性。"""

    def _check(self, panel, dens, apk=None, packages=None):
        a = mock.Mock(allow_emulator=True, apk=apk)
        pkgs = packages or [P.PKG_ISPEECH, P.PKG_SOGOU]
        with mock.patch.object(P, "devices", return_value=[("emulator-5554", "device", "sdk")]), \
             mock.patch.object(P, "sh", side_effect=lambda cmd, s: " ".join(pkgs) if "pm list packages" in cmd else ""), \
             mock.patch.object(P, "panel_size", return_value=panel), \
             mock.patch.object(P, "density", return_value=dens), \
             mock.patch.object(P, "sogou_candidates", return_value=[]), \
             mock.patch.object(P, "SERIAL", ""):
            return run_quiet(P.check, a)

    def test_target_geometry_matches(self):
        rc, out = self._check((1260, 2720), 520)
        self.assertEqual(rc, 0, out)
        self.assertIn("geometry_match=True", out)
        self.assertNotIn("item=target_geometry", out)

    def test_off_target_geometry_warns_but_does_not_block(self):
        """不同形只 WARN：判据照样可用，但证据必须写实际读数，不许静默沿用旧参数。"""
        rc, out = self._check((1080, 2340), 440)
        self.assertEqual(rc, 0, out)                    # WARN 不是 FAIL
        self.assertIn("geometry_match=False", out)
        self.assertIn("item=target_geometry", out)
        self.assertIn("target=1260x2720@520", out)

    def test_missing_apk_is_16(self):
        rc, out = self._check((1260, 2720), 520, apk="/nonexistent/app-debug.apk")
        self.assertEqual(rc, 16, out)
        self.assertIn("apk_exists", out)

    def test_present_apk_stays_ready(self):
        here = os.path.abspath(__file__)
        rc, out = self._check((1260, 2720), 520, apk=here)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("apk_exists", out)

    def test_absent_apk_arg_not_checked(self):
        rc, out = self._check((1260, 2720), 520, apk=None)
        self.assertEqual(rc, 0, out)

    def test_missing_apk_wins_over_device_gate(self):
        """无真机时 --apk 缺失仍须是 16，不能被 real_device 的 12 先截走。

        12-10 质检打回项 1：`--check --apk /nope/x` 原样跑得到 rc=12，因为
        `real_device` 先 return；文档里写的 16 只有加 `--allow-emulator` 才出现。
        这条把「包在手性先判」钉住，防它被谁挪回设备闸门之后。
        """
        a = mock.Mock(allow_emulator=False, apk="/nonexistent/app-debug.apk")
        with mock.patch.object(P, "devices", return_value=[("emulator-5554", "device", "sdk")]), \
             mock.patch.object(P, "SERIAL", ""):
            rc, out = run_quiet(P.check, a)
        self.assertEqual(rc, 16, out)          # 不是 12
        self.assertIn("apk_exists", out)
        self.assertNotIn("item=real_device", out)   # 设备闸门根本没跑到


if __name__ == "__main__":
    unittest.main(verbosity=2)