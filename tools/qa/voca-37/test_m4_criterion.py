#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_m4_criterion.py —— M4 判据引擎（ppsum + band 档位）的离线回归。

设备不在线也能跑，而且**正因为它不碰设备**，它是这套工装里唯一能把「判据不达标」这条分支
真正跑一次的地方：过去三轮里 Δpp 一直达标（+0.92pp），`verdict=不达标` 与
`VERDICT verdict=NO_GO stage=criterion` 从来没被触发过 —— 没被触发过的分支等于没写。
这里用合成的同窗读数把它点亮，同时用**已入库的真实证据**把当前结论钉住：

  · A 真证据复算：`evidence/ev_r7_pp_target_geom.txt` → 档1/520dpi、Δpx=25、Δpp=+0.92、达标
  · B 边界：Δpx=25 的翻转点是可用高 2500px（<2500 就翻成不达标）；3200px 下 +0.78 仍达标
  · C 不达标分支：合成一份 Δpx=40 的证据 → verdict=不达标、退出码仍 0（判据出数不等于跑挂）
  · D 缺一侧：只有 iSpeech 段 → rc=40，不出 Δpp（不许拿半帧当结论）
  · E 档位：387.7dp→档1(need 4)、332.3dp→档2(need 3)，且档2 PASS 不得因签字布尔翻绿

跑法（需要 Pillow：band.py 在 import 期就用它）：
  python3 tools/qa/voca-37/test_m4_criterion.py          # rc=0 全绿
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import band  # noqa: E402

PPSUM = os.path.join(HERE, "ppsum.py")
REAL_EV = os.path.join(HERE, "evidence", "ev_r7_pp_target_geom.txt")

# 合成一档：两侧都在，同 dpi/fs。h 直接给，「Δpp = (h_i - h_s)/avail*100」。
TPL = """PANEL\tpanel=1260x2720\trequested=1260x2720\tdens_now=520\tlogic_w_dp=387.7\tts=T
FRAME\ttag=SOGOU_{dpi}_{fs}\time=x\ttop=0\th={hs}\tpp=1.0\tts=T\tdens={dpi}\tfs={fs}
RAW\ttag=SOGOU_{dpi}_{fs}\tline=InsetsSource id=3 type=ime frame=[0,{top}][1260,2720] visibleFrame=[0,{top}][1260,2720] visible=true\tts=T
FRAME\ttag=ISPEECH_{dpi}_{fs}\time=x\ttop=0\th={hi}\tpp=1.0\tts=T\tdens={dpi}\tfs={fs}
RAW\ttag=ISPEECH_{dpi}_{fs}\tline=InsetsSource id=3 type=ime frame=[0,{top}][1260,2720] visibleFrame=[0,{top}][1260,2720] visible=true\tts=T
"""


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def run_ppsum(text):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "ev.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    r = subprocess.run([sys.executable, PPSUM, p],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def case(hs, hi, dpi=520, fs="1.0", both=True, avail_bottom=2720):
    top = avail_bottom - hs
    t = TPL.format(dpi=dpi, fs=fs, hs=hs, hi=hi, top=top)
    if not both:
        t = "\n".join(ln for ln in t.splitlines() if "ISPEECH" not in ln)
    return t


class Criterion(unittest.TestCase):
    def test_A_real_evidence_recomputes_to_recorded_reading(self):
        """真实证据必须逐位复算出 +0.92pp —— 与第七/八轮报告同一口径。"""
        rc, out = run_ppsum(read(REAL_EV))
        self.assertEqual(rc, 0, out)
        self.assertIn("delta_px=25", out)
        self.assertIn("delta_pp=+0.92", out)
        self.assertIn("tier=档1", out)
        self.assertIn("logic_w_dp=387.7", out)
        self.assertEqual(out.count("verdict=达标"), 2, out)   # fs=1.0 与 1.15 两档

    def test_B_boundary_flip_is_declared(self):
        """Δpx=25 的 1pp 翻转点必须被声明成 2500px，不能只在正文里口算。"""
        rc, out = run_ppsum(read(REAL_EV))
        self.assertIn("flip_H_at_1pp=2500", out)
        self.assertIn("at_H_3200=+0.78", out)     # 更高的机器上更宽松

    def test_C_no_go_branch_actually_fires(self):
        """Δpx=40 → Δpp=+1.47 → 必须打「不达标」，且 ppsum 自己不是错误退出。"""
        rc, out = run_ppsum(case(hs=1143, hi=1183))
        self.assertEqual(rc, 0, out)
        self.assertIn("delta_px=40", out)
        self.assertIn("delta_pp=+1.47", out)
        self.assertIn("verdict=不达标", out)

    def test_D_one_side_missing_refuses_to_conclude(self):
        rc, out = run_ppsum(case(hs=1143, hi=1168, both=False))
        self.assertEqual(rc, 40, out)
        self.assertIn("reason=one_side_missing", out)
        self.assertNotIn("delta_pp=", out)

    def test_E_tier_need_follows_logic_width(self):
        self.assertEqual(band.tier_of(1260, 520), (1, 387.7))
        self.assertEqual(band.tier_of(1080, 520), (2, 332.3))
        self.assertEqual(band.TIER_NEED, {1: 4, 2: 3})

    def test_E2_tier2_pass_never_greens_on_unsigned_signature(self):
        """档2 达标后仍须挂未签/未取证 —— 只翻布尔不许把结论变 PASS。"""
        a = dict(full_count=4, full_count_screen=4, items=[], x_end=1080,
                 screen_w=1080, dpi=520, cand_count=4)
        before = band.ac10_rows(a, 3.25, need=4)[0]["tier_verdict"]
        saved = band.R21_SIGNED
        try:
            band.R21_SIGNED = True
            after = band.ac10_rows(a, 3.25, need=4)[0]["tier_verdict"]
        finally:
            band.R21_SIGNED = saved
        self.assertEqual(before, after)
        self.assertNotEqual(after, "PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)