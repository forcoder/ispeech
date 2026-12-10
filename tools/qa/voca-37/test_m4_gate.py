#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_m4_gate.py —— m4_gate.py 三个结论的离线自证（不需要设备、不需要 Pillow）。

为什么要有这份单测：M4 门禁的价值全在「结论不可辩解」——它说 READY 就必须真能开跑，它说
NOT_READY 就必须指出缺哪一项。没有设备时这三条分支谁都能写对；有问题的是**接上设备那一刻**
（真实 `adb` 输出的空行、`Override` vs `Physical`、`emulator-` 前缀）。所以这里用一个假的
adb 可执行文件喂三种真实形态的 stdout，把三条分支各钉一次：

  · 真机在线 + 两侧 IME 齐 + 目标几何  → READY   (rc=0)
  · 真机在线但搜狗未装                  → NOT_READY(rc=31)，且 FAIL 项点名 sogou_installed
  · 只有模拟器                          → NOT_READY(rc=32)，除非显式 --allow-emulator
  · 空 `adb devices`（今天这台机的形态）→ NOT_READY(rc=31) reason=no_device_online

跑法：python3 tools/qa/voca-37/test_m4_gate.py    （纯标准库，rc=0 全绿）
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(HERE, "m4_gate.py")

# 假 adb：按 FAKE_SCENARIO 返回不同形态的读数。真 adb 的 `shell wm size` 在 Override 态下是两行，
# 这里照样给两行，门禁的「Override 优先」才算被测到。
SHIM = r"""#!/usr/bin/env python3
import os, sys
sc = os.environ.get("FAKE_SCENARIO", "ready")
argv = sys.argv[1:]
if "devices" in argv:
    if sc == "none":
        print("List of devices attached\n")
    elif sc == "emulator":
        print("List of devices attached\nemulator-5554\tdevice product:sdk_gphone64_arm64 model:sdk_gphone64_arm64 transport_id:1\n")
    else:
        print("List of devices attached\nUDTGK22212000004\tdevice product:ALN-AL00 model:ALN-AL00 transport_id:3\n")
    sys.exit(0)
# shell <cmd...>
cmd = " ".join(argv[argv.index("shell") + 1:]) if "shell" in argv else ""
if cmd.startswith("wm size"):
    if sc == "emulator":
        print("Physical size: 1080x2340")
    else:
        print("Physical size: 1260x2720\nOverride size: 1260x2720")
elif cmd.startswith("wm density"):
    if sc == "emulator":
        print("Physical density: 440")
    else:
        print("Physical density: 520")
elif cmd.startswith("pm path"):
    pkg = cmd.split()[-1]
    if pkg == "com.ispeech.ime":
        print("package:/data/app/~~x/com.ispeech.ime-1/base.apk")
    elif pkg == "com.sohu.inputmethod.sogou" and sc in ("ready", "emulator"):
        print("package:/data/app/~~y/com.sohu.inputmethod.sogou-1/base.apk")
    else:
        print("")
elif cmd.startswith("getprop ro.product.model"):
    print("ALN-AL00" if sc != "emulator" else "sdk_gphone64_arm64")
elif cmd.startswith("getprop ro.build.version.release"):
    print("12" if sc != "emulator" else "14")
elif cmd.startswith("settings get secure default_input_method"):
    print("com.ispeech.ime/com.ispeech.input.IspeechImeService")
elif cmd.startswith("settings get system font_scale"):
    print("1.0")
"""


def run(scenario, extra=()):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "adb")
    with open(p, "w") as f:
        f.write(SHIM)
    os.chmod(p, 0o755)
    env = dict(os.environ, FAKE_SCENARIO=scenario, QA_ADB=p)
    r = subprocess.run([sys.executable, GATE] + list(extra), capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


class GateVerdicts(unittest.TestCase):
    def test_ready_when_both_imes_and_target_geometry(self):
        rc, out = run("ready")
        self.assertEqual(rc, 0, out)
        self.assertIn("verdict=READY", out)
        self.assertIn("logic_w_dp=387.7", out)
        self.assertIn("item=target_geometry\tverdict=PASS", out)

    def test_not_ready_when_sogou_missing(self):
        rc, out = run("nogo")
        self.assertEqual(rc, 31, out)
        self.assertIn("verdict=NOT_READY", out)
        self.assertIn("item=sogou_installed\tverdict=FAIL", out)
        self.assertIn("reason=sogou_installed", out)

    def test_emulator_refused_unless_flagged(self):
        rc, out = run("emulator")
        self.assertEqual(rc, 32, out)
        self.assertIn("reason=emulator_only", out)
        # 显式豁免后链路可跑：两侧 IME 都在 → READY，但必须留下两条 WARN（不许静默变成「定稿口径」）
        rc2, out2 = run("emulator", ["--allow-emulator"])
        self.assertEqual(rc2, 0, out2)
        self.assertIn("verdict=READY", out2)
        self.assertIn("item=physical_device\tverdict=WARN", out2)
        self.assertIn("item=target_geometry\tverdict=WARN", out2)
        self.assertIn("不可用于定稿", out2)

    def test_no_device_is_not_ready(self):
        rc, out = run("none")
        self.assertEqual(rc, 31, out)
        self.assertIn("reason=no_device_online", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)