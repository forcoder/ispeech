#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""m4_gate.py —— M4（真机 pp 定稿）的**开跑前置门**：设备在不在、够不够格跑定稿。

为什么需要它：M4 卡了三周，每一次「设备接回来了」都在下一轮被推翻（11-19 10:5x 在线 →
12:42 掉线；11-24 03:15 在线 → 04:40 空；11-26 未回线 → 12-05 又在线）。原因是**每次都是人肉
回忆上一次的读数**，没有一份可复算的判据说「现在到底能不能开跑」。本脚本把这句话变成命令：

    python3 tools/qa/voca-37/m4_gate.py

退出码即结论，stdout 逐条带 ts=，别处不许再手抄「设备状态」：

    0   READY      —— 可以立刻 `bash tools/qa/voca-37/m4_run.sh`
    31  NOT_READY  —— 逐条列出 FAIL 项（缺哪一项写哪一项），M4 不开跑
    32  EMULATOR_ONLY —— 只有模拟器在线；定稿口径不允许拿它顶替真机（须显式 --allow-emulator）

判据来源（不是自定）：
  · 目标几何 1260x2720 @ density 520 → 逻辑宽 387.7dp（规格 `docs/keyboard-ux-spec.md` §0
    与 `band.TIER_SPLIT_DP=371.0`，档1）。真机换机型则几何这一档按**实读**重算，但必须显式
    写进证据，不许静默沿用旧参数。
  · 两侧都必须在机：pp 是**同窗对照**，缺一侧没有判据可出（`ppwin.py` 的 `--ime` 只有
    sogou / ispeech 两档，单侧读数不构成 Δpp）。
  · iSpeech 侧必须过身份闸门：装的包要和 `--apk` 逐条目（classes*.dex + resources.arsc）相同，
    否则「量的是谁」不可知（`ppwin.ident()` 同一判据）。

本脚本**只用标准库**：门禁要在任何一台接设备的机器上跑得起来，不该因为缺 Pillow 而 FAIL
（Pillow 是 ppwin.py 的依赖，属下一段，不属门禁）。不碰设备状态，只读。
"""
import argparse
import os
import re
import subprocess
import sys
import time

ADB_DEFAULTS = [
    os.environ.get("QA_ADB", ""),
    "/opt/homebrew/share/android-commandlinetools/platform-tools/adb",
    "/usr/local/share/android-commandlinetools/platform-tools/adb",
    os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"),
    "adb",
]
TARGET_GEOM = (1260, 2720, 520)      # 已登记验收机 ALN-AL00 的形状（规格 §0）
IME_ISPEECH = "com.ispeech.ime"
IME_SOGOU = "com.sohu.inputmethod.sogou"
LOGIC_W_MIN, LOGIC_W_MAX = 371.0, 420.0   # 档1 下界 / 「不是另一台机器」的粗上界


def ts():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def log(kind, **kw):
    kw.setdefault("ts", ts())
    print(kind + "\t" + "\t".join("%s=%s" % (k, v) for k, v in kw.items()), flush=True)


def find_adb():
    for c in ADB_DEFAULTS:
        if not c:
            continue
        p = c if os.path.sep in c else None
        if p:
            if os.access(p, os.X_OK):
                return p
        else:
            from shutil import which
            w = which(c)
            if w:
                return w
    return None


class Dev(object):
    def __init__(self, adb, serial):
        self.adb, self.serial = adb, serial

    def sh(self, cmd):
        r = subprocess.run([self.adb, "-s", self.serial, "shell"] + cmd.split(),
                           capture_output=True, text=True, timeout=120)
        return (r.stdout or "") + (r.stderr or "")


def devices(adb):
    out = subprocess.run([adb, "devices", "-l"], capture_output=True, text=True).stdout
    got = []
    for ln in out.splitlines()[1:]:
        f = ln.split()
        if len(f) >= 2 and f[1] == "device":
            kv = dict(x.split(":", 1) for x in f[2:] if ":" in x)
            got.append(dict(serial=f[0], **kv))
    return got


def parse_panel(d):
    """wm size 的生效值：Override 优先，没有才 Physical。"""
    out = d.sh("wm size")
    m = re.search(r"Override size:\s*(\d+)x(\d+)", out) or re.search(r"Physical size:\s*(\d+)x(\d+)", out)
    if not m:
        return None
    ov = "Override" in (m.group(0) or "")
    return int(m.group(1)), int(m.group(2)), ("override" if ov else "physical")


def parse_density(d):
    out = d.sh("wm density")
    m = re.search(r"Override density:\s*(\d+)", out) or re.search(r"Physical density:\s*(\d+)", out)
    return int(m.group(1)) if m else None


def installed(d, pkg):
    out = d.sh("pm path %s" % pkg)
    return "package:" in out


def default_ime(d):
    return (d.sh("settings get secure default_input_method") or "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default=os.environ.get("QA_SERIAL"))
    ap.add_argument("--apk", default=os.environ.get("QA_APK"), help="iSpeech 被测包；给了就做身份闸门")
    ap.add_argument("--allow-emulator", action="store_true",
                    help="仅用于工装自检：允许拿模拟器跑通链路，但那不是 M4 定稿")
    ap.add_argument("--geom", default=None, help="覆盖目标几何 WxH@dpi（默认 1260x2720@520）")
    a = ap.parse_args()

    target = TARGET_GEOM
    if a.geom:
        m = re.match(r"(\d+)x(\d+)@(\d+)$", a.geom.strip())
        if not m:
            raise SystemExit("--geom 要 WxH@dpi，例如 1260x2720@520")
        target = (int(m.group(1)), int(m.group(2)), int(m.group(3)))

    fails, reads = [], []

    adb = find_adb()
    log("ADB", path=adb or "NOT_FOUND")
    if not adb:
        log("VERDICT", verdict="NOT_READY", reason="adb_not_found", rc=31)
        return 31

    got = devices(adb)
    log("DEVICES", n=len(got),
        list=";".join("%s(%s)" % (g["serial"], g.get("product") or g.get("model") or "?") for g in got) or "NONE")
    if not got:
        log("CHECK", item="device_online", verdict="FAIL",
            detail="adb devices 无 device 态设备；USB 枚举见 ioreg -p IOUSB")
        log("VERDICT", verdict="NOT_READY", reason="no_device_online", rc=31)
        return 31

    phys = [g for g in got if not g["serial"].startswith("emulator-")]
    pool = phys
    if not pool:
        if not a.allow_emulator:
            log("CHECK", item="physical_device", verdict="FAIL",
                detail="只有模拟器在线；M4 定稿不接受模拟器顶替（要自检链路请加 --allow-emulator）")
            log("VERDICT", verdict="NOT_READY", reason="emulator_only", rc=32)
            return 32
        pool = got
        log("CHECK", item="physical_device", verdict="WARN", detail="--allow-emulator：以下读数不可用于定稿")

    if a.serial:
        sel = [g for g in pool if g["serial"] == a.serial]
        if not sel:
            log("CHECK", item="serial_match", verdict="FAIL",
                detail="QA_SERIAL=%s 不在在线设备里" % a.serial)
            fails.append("serial_match")
        pool = sel or pool
    d = Dev(adb, pool[0]["serial"])
    log("SELECTED", serial=d.serial, product=pool[0].get("product"), model=pool[0].get("model"),
        transport=pool[0].get("transport_id"))

    model = (d.sh("getprop ro.product.model") or "").strip()
    rel = (d.sh("getprop ro.build.version.release") or "").strip()
    log("BUILD", model=model, android=rel)

    popen = parse_panel(d)
    dens = parse_density(d)
    if not popen or not dens:
        log("CHECK", item="panel_readable", verdict="FAIL", detail="wm size/density 读不出")
        fails.append("panel_readable")
        panel = None
    else:
        panel = popen[0], popen[1]
    lw = round(panel[0] * 160.0 / dens, 1) if panel and dens else None
    log("GEOMETRY", panel="%dx%d" % panel if panel else "unknown", dens=dens, logic_w_dp=lw,
        panel_source=popen[2] if popen else None,
        target="%dx%d@%d" % target, target_logic_w_dp=round(target[0] * 160.0 / target[2], 1))
    if lw is None:
        fails.append("geometry")
    else:
        exact = panel == (target[0], target[1]) and dens == target[2]
        log("CHECK", item="target_geometry", verdict="PASS" if exact else "WARN",
            detail=("与已登记验收机同形" if exact else
                    "与登记形状不同：判据可用，但证据必须写实际 geometry，不许沿用 1260x2720@520"))
        if not (LOGIC_W_MIN <= lw <= LOGIC_W_MAX):
            log("CHECK", item="tier_is_1", verdict="WARN",
                detail="逻辑宽 %.1fdp 不在档1区间，AC-10a 会走档2 判据" % lw)

    fs = (d.sh("settings get system font_scale") or "").strip()
    log("FONT_SCALE", value=fs or "null")

    for pkg, label in ((IME_ISPEECH, "ispeech_installed"), (IME_SOGOU, "sogou_installed")):
        ok = installed(d, pkg)
        log("CHECK", item=label, verdict="PASS" if ok else "FAIL",
            detail="" if ok else ("`pm path %s` 为空 —— pp 是同窗对照，缺一侧没有 Δpp 可出" % pkg))
        if not ok:
            fails.append(label)

    cur = default_ime(d)
    log("DEFAULT_IME", current=cur)
    if not cur.startswith(IME_ISPEECH):
        log("CHECK", item="ispeech_is_default", verdict="WARN",
            detail="ppwin 会自己切 IME；这一条只说明当前态，不拦")

    if a.apk:
        if not os.path.exists(a.apk):
            log("CHECK", item="apk_exists", verdict="FAIL", detail=a.apk)
            fails.append("apk_exists")
        else:
            log("CHECK", item="apk_exists", verdict="PASS", detail=a.apk)
            # 身份闸门在 ppwin 里（要 zipfile 逐条目比 dex/arsc），这里只核对包名可解析
            log("NOTE", item="identity_gate", detail="装包后由 ppwin.py 的 IDENT 行逐条目比对，本门只确认文件在手")
    else:
        log("CHECK", item="apk_given", verdict="WARN",
            detail="未给 --apk/QA_APK：ispeech 段会因缺身份闸门拒绝出数（ppwin 要求 --apk）")

    if fails:
        log("VERDICT", verdict="NOT_READY", reason=",".join(fails), fails=len(fails), rc=31)
        return 31
    log("VERDICT", verdict="READY", next="bash tools/qa/voca-37/m4_run.sh", rc=0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())