#!/usr/bin/env python3
"""VOCA-37 · M4「真机 pp 定稿」的就绪门 + 同窗对照测量（单命令，平板接回即可跑）。

为什么要有它：M4（真机 pp 定稿）连续 3 轮（11-24 / 12-05 / 12-10）都停在
「设备不在线」与「搜狗对照物不在机上」这两条上，而每次停摆都要人重新判断
「现在到底差哪一件」。本脚本把这两条压成**机器可判的退出码**，并把测量与判定
串成一条命令，接到平板后一条命令出 Δpp。

口径（不许在这里另立一套）：
  · 判据 = 规格 §6.1「相对搜狗 ≤ 1 个百分点」（按内容锚定，见 SPEC_ANCHOR）；
  · 分母 = **该帧自己的 ime inset 帧底**（可用高），不是面板物理高；
  · 档界 = `band.TIER_SPLIT_DP = 371.0`（逻辑宽 ≥371dp = 档1，<371dp = 档2）；
  · `R21_SIGNED` 只做披露，不参与 pp 判定（两条轴互不嵌套，见 12-05 复核）。

**这条工具是薄子集，不是第二个实现**：完整测量链在
`tools/qa/voca-37/ppwin.py` + `ppsum.py`（PR #25 / #43，尚未合入 main）。
那两条分支落地后应删掉本文件的测量部分、只留就绪门。反漂移的证据是
`--replay`：对同一批已入库的记录必须复现出与 ppsum.py 逐位相同的 Δpp
（现场核过 ev_r7_pp_target_geom 的 +0.92 / ev_r8_pp_window 的 +7.09）。

用法（`--replay` 的路径先在 cwd 找，再按「本工具目录 / 仓库根」两个锚点解析；也可给绝对路径）：
  python3 ppcompare.py --check                     # 只判就绪，不动设备状态
  python3 ppcompare.py --check --allow-emulator    # 允许模拟器（只用于自检，不作 M4 证据）
  python3 ppcompare.py --run --tiers 520:1.15 --panel 1260x2720
  python3 ppcompare.py --check --apk dist/app-debug.apk   # 顺带核对被测包在手（缺失 → rc=16，先于设备闸门判）
  python3 ppcompare.py --replay tools/qa/voca-37/evidence/ev_r7_pp_target_geom.txt  # 离线复算，不碰设备

退出码：0 就绪/达标 · 10 无真机 · 11 真机不稳定 · 12 只有模拟器 ·
        13 缺搜狗对照物 · 14 缺 iSpeech · 15 键盘没起来 · 16 APK 路径不存在 ·
        30 有读数但 Δpp 不达标 · 40 replay 缺一侧 · 41 replay 读不出帧/文件不可读

**本工具是 M4 就绪门的唯一送检入口**（A 支 `test/voca-37-m4-harness` 的 `m4_gate.py`
已判定 superseded：不再送检、不重切、不建 PR。该支仍在远端，其 `31/32/50` 三码也仍在
该支文件里，但 `main` 侧不引用（`git grep m4_gate|m4_run main` 无命中），本工具不调用它。
换算与依据见 README「A 支退役」一节）。
"""
import argparse
import datetime
import glob
import os
import re
import subprocess
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
ADB = os.environ.get("QA_ADB", "/opt/homebrew/share/android-commandlinetools/platform-tools/adb")
SERIAL = os.environ.get("QA_SERIAL", "")
IME_ISPEECH = "com.ispeech.ime/com.ispeech.input.IspeechImeService"
PKG_ISPEECH = "com.ispeech.ime"
PKG_SOGOU = "com.sohu.inputmethod.sogou"
IME_SOGOU = "com.sohu.inputmethod.sogou/.SogouIME"
CODE = "shijian"          # 两侧都敲同一串：避免拿搜狗空闲态比 iSpeech 组合态
TIER_SPLIT_DP = 371.0     # band.TIER_SPLIT_DP
PP_LIMIT = 1.0            # 规格「相对搜狗 ≤ 1 个百分点」（docs/keyboard-ux-spec.md §6.1）
# 判据锚**按内容定位、不按行号**：PR #17 重写规格后 §6.1 从 :430 移到别处，
# 写死行号会让判据在合并窗口里静默指到无关段落。行号由 SPEC_ANCHOR 现算。
SPEC_CRITERION = "相对搜狗 ≤ 1 个百分点"
SPEC_ANCHOR = "docs/keyboard-ux-spec.md §6.1"
R21_SIGNED = False        # band.py 的同名布尔；PM 风险登记 R21，agent 不代批
KC = {c: 29 + i for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}
# 已登记验收机 ALN-AL00 的形状（规格 §0）。换机型时按**实读**重算并写进证据，
# 不许静默沿用这组参数（A 支 m4_gate.py 的同一条纪律，随 A 退役并入本工具）。
TARGET_GEOM = (1260, 2720, 520)

FRAME_RE = re.compile(r"FRAME\ttag=([A-Za-z]+)_(\d+)_([\d.]+)\t.*?h=(\d+)")
PANEL_RE = re.compile(r"PANEL\tpanel=(\d+)x(\d+)")
IME_BOTTOM_RE = re.compile(
    r"type=ime frame=\[\s*(-?\d+)\s*,\s*(-?\d+)\s*\]\s*\[\s*(-?\d+)\s*,\s*(-?\d+)\s*\]")


def ts():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def log(kind, **kw):
    kw.setdefault("ts", ts())
    print(kind + "\t" + "\t".join("%s=%s" % (k, v) for k, v in kw.items()), flush=True)


# ---------------------------------------------------------------- 设备底座
def adb(*args, serial=None, timeout=25):
    cmd = [ADB] + (["-s", serial] if serial else []) + list(args)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout or ""
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""


def sh(cmd, serial):
    return adb("shell", cmd, serial=serial)


def devices():
    """-> [(serial, state, model)]，只解析 `adb devices -l` 的真实行。"""
    out, res = adb("devices", "-l"), []
    for ln in out.splitlines()[1:]:
        f = ln.split()
        if len(f) < 2:
            continue
        if not re.match(r"^\S+$", f[0]):
            continue
        model = ""
        for tok in f[2:]:
            if tok.startswith("model:"):
                model = tok[6:]
        res.append((f[0], f[1], model))
    return res


def pick_serial(explicit, allow_emulator):
    """选设备：显式串号优先；否则只认真机；只有模拟器且未 allow_emulator → (None, 12)。"""
    devs = devices()
    if explicit:
        for s, st, _ in devs:
            if s == explicit:
                return (s, st) if st == "device" else (None, 10)
        return None, 10
    real = [(s, st) for s, st, _ in devs if not s.startswith("emulator-")]
    ok = [s for s, st in real if st == "device"]
    if ok:
        return ok[0], 0
    if real:
        return None, 11          # 枚举到但未授权/离线
    emu = [s for s, st, _ in devs if s.startswith("emulator-")]
    if emu and allow_emulator:
        live = [s for s, st, _ in devs if s.startswith("emulator-") and st == "device"]
        return (live[0], 0) if live else (None, 11)
    return None, (12 if emu else 10)


def panel_size(serial):
    out = sh("wm size", serial)
    m = re.search(r"Override size:\s*(\d+)x(\d+)", out) or re.search(r"Physical size:\s*(\d+)x(\d+)", out)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def density(serial):
    out = sh("wm density", serial)
    m = re.search(r"Override density:\s*(\d+)", out) or re.search(r"Physical density:\s*(\d+)", out)
    return int(m.group(1)) if m else None


def ime_frame(serial):
    """-> (top_px, h_px, bottom_px)。bottom 就是规格 §6.5 钉死的分母「可用高」。"""
    out = sh("dumpsys window displays", serial)
    m = re.search(r"InsetsSource id=\d+ type=ime frame=\[0,(\d+)\]\[(\d+),(\d+)\][^\n]*?visible=true", out)
    if not m:
        return None, None, None
    top, bottom = int(m.group(1)), int(m.group(3))
    return top, bottom - top, bottom


def snapshot(serial):
    """机主原值快照。共享设备上 density/size 可能是别的 run 留的 Override，
    只有「按原样写回」才算复原，硬编码回 440/1.0 会改掉别人的状态。"""
    return dict(size=sh("wm size", serial).strip(),
                density=sh("wm density", serial).strip(),
                font_scale=sh("settings get system font_scale", serial).strip())


def _restore_dim(kind, raw, serial):
    m = re.search(r"Override %s:\s*(\S+)" % kind, raw or "")
    if m:
        sh("wm %s %s" % (kind, m.group(1)), serial)
    else:
        sh("wm %s reset" % kind, serial)


def restore(orig, serial):
    _restore_dim("size", orig["size"], serial)
    _restore_dim("density", orig["density"], serial)
    fs = (orig.get("font_scale") or "").strip()
    # 没设过就删键：写 1.0 会让 settings get 从 null 变成有值，等于改了机主状态
    sh("settings delete system font_scale" if fs in ("", "null")
       else "settings put system font_scale %s" % fs, serial)


def sogou_candidates():
    """搜狗 APK 的候选位置（12-05 实测：机上与 dist/ 皆无 → 这一条才是对照物缺口）。"""
    pats = ["/sdcard/Download/*ogou*.apk", "/sdcard/*ogou*.apk"]
    hits = []
    for p in pats:
        hits += glob.glob(p)
    for d in (os.path.expanduser("~/Downloads"), "dist", "."):
        if os.path.isdir(d):
            hits += [f for f in glob.glob(os.path.join(d, "*.apk")) if "ogou" in f or "sohu" in f]
    return hits


# ---------------------------------------------------------------- 就绪门
def check(args):
    rc = 0
    log("HOST", hostname=os.uname().nodename, adb=ADB, adb_exists=os.path.exists(ADB))
    # 被测包在手性：给了 --apk 才查；路径不存在 = rc=16。
    # 放在设备闸门**之前**（也在 adb 闸门之前）：否则无真机时先 return 12，
    # `--check --apk /nope/x` 永远拿不到 16（12-10 质检打回项 1）。
    # 包缺失与设备、adb 都无关，先判它才可独立复现。
    apk = getattr(args, "apk", None)
    if isinstance(apk, str) and apk and not os.path.exists(apk):
        log("FAIL", item="apk_exists", value=apk, rc=16,
            note="被测包路径不存在：`--run` 会在身份闸门处空转，提前在这里拒答")
        log("GATE", verdict="NOT_READY", rc=16)
        return 16

    if not os.path.exists(ADB):
        log("FAIL", item="adb_binary", path=ADB)
        return 10

    serial, why = pick_serial(SERIAL or None, args.allow_emulator)
    log("DEVICES", list=" | ".join("%s:%s:%s" % d for d in devices()) or "<none>")
    if serial is None:
        reason = {10: "no_real_device", 11: "device_not_authorized", 12: "emulator_only"}[why]
        log("FAIL", item="real_device", reason=reason, rc=why,
            note="M4 真机 pp 定稿不接受 emulator 读数；--allow-emulator 只用于自检")
        return why
    if serial.startswith("emulator-"):
        log("WARN", item="device", value=serial, note="模拟器口径，仅自检，不作 M4 证据")
    log("PASS", item="real_device", serial=serial)

    for pkg, label in ((PKG_ISPEECH, "ispeech"), (PKG_SOGOU, "sogou")):
        present = pkg in sh("pm list packages", serial)
        log("PASS" if present else "FAIL", item="pkg_" + label, value=present)
        if not present:
            rc = rc or (14 if pkg == PKG_ISPEECH else 13)

    w, h = panel_size(serial)
    dens = density(serial)
    fs = sh("settings get system font_scale", serial).strip()
    lw = round(w * 160.0 / dens, 1) if (w and dens) else None
    tier = "档1" if (lw is not None and lw >= TIER_SPLIT_DP) else "档2"
    # 几何不是目标机时只 WARN 不 FAIL：判据照样可用，但证据必须写实际读数。
    # 这条从 A 支 m4_gate.py 并入（A 退役，纪律不退役）。
    same_geom = (w, h, dens) == TARGET_GEOM
    log("GEOMETRY", panel="%sx%s" % (w, h), density=dens, font_scale=fs,
        logic_w_dp=lw, tier=tier, tier_split_dp=TIER_SPLIT_DP,
        target="%dx%d@%d" % TARGET_GEOM,
        target_logic_w_dp=round(TARGET_GEOM[0] * 160.0 / TARGET_GEOM[2], 1),
        geometry_match=same_geom,
        r21_signed=R21_SIGNED, pp_limit=PP_LIMIT, criterion=SPEC_ANCHOR)
    if not same_geom:
        log("WARN", item="target_geometry",
            detail="与已登记验收机不同形：判据可用，但证据必须写实际 geometry，不许沿用 1260x2720@520")

    cand = sogou_candidates()
    if PKG_SOGOU not in sh("pm list packages", serial):
        log("FAIL", item="sogou_apk", value=cand or "<none>",
            note="对照物：机上无 com.sohu.inputmethod.sogou，候选路径逐个查过；"
                 "缺它就没有判据可出（不能只报 iSpeech 半帧）")

    # （被测包在手性已在设备闸门之前判过，见 check() 开头。）

    verdict = "READY" if rc == 0 else "NOT_READY"
    log("GATE", verdict=verdict, rc=rc)
    return rc


# ---------------------------------------------------------------- 测量
# 本机（Android 14 / sdk_gphone64_arm64）实测：com.android.settings 主页没有 EditText，
# 必须先在 home 点 `com.android.settings:id/search_bar`，才由
# com.google.android.settings.intelligence 拉起带 `open_search_view_edit_text` 的搜索页。
# 旧口径（直接找 edit_text）在本机永远找不到 → keyboard_not_shown。两级回退：
SEARCH_ENTRIES = ("com.android.settings:id/search_bar", "搜索设置", "Search settings")
EDIT_FIELDS = ("open_search_view_edit_text", "search_src_text", "search_field")


def bring_up(ime_id, serial, rounds=3):
    for _ in range(rounds):
        sh("settings put secure autofill_service null", serial)
        sh("am force-stop com.android.settings", serial)
        sh("am force-stop com.google.android.settings.intelligence", serial)
        sh("input keyevent KEYCODE_WAKEUP", serial)
        sh("wm dismiss-keyguard", serial)
        sh("ime enable %s" % ime_id, serial)
        sh("ime set %s" % ime_id, serial)
        sh("am start -W -n com.android.settings/.Settings", serial)
        time.sleep(2.4)
        for _ in range(5):
            b = first_bounds(EDIT_FIELDS, serial)
            if b is None:
                entry = first_bounds(SEARCH_ENTRIES, serial)
                if entry:
                    sh("input tap %d %d" % ((entry[0] + entry[2]) // 2, (entry[1] + entry[3]) // 2), serial)
                    time.sleep(1.6)
                    b = first_bounds(EDIT_FIELDS, serial)
            if b:
                sh("input tap %d %d" % ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2), serial)
            time.sleep(1.2)
            top, h, bottom = ime_frame(serial)
            cur = sh("settings get secure default_input_method", serial).strip()
            if h and cur.startswith(ime_id.split("/")[0]):
                return dict(ok=True, top=top, h=h, bottom=bottom, ime=cur)
    return dict(ok=False, ime=sh("settings get secure default_input_method", serial).strip())


def node_bounds(needle, serial):
    sh("uiautomator dump /sdcard/wd.xml", serial)
    x = sh("cat /sdcard/wd.xml", serial)
    for n in re.finditer(r"<node[^>]*>", x):
        s = n.group(0)
        if needle in s:
            b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', s)
            if b:
                return tuple(int(v) for v in b.groups())
    return None


def first_bounds(needles, serial):
    for n in needles:
        b = node_bounds(n, serial)
        if b:
            return b
    return None


def measure(side, dens, fs, serial, tag):
    ime_id = IME_ISPEECH if side == "ispeech" else IME_SOGOU
    sh("wm density %d" % dens, serial)
    sh("settings put system font_scale %s" % fs, serial)
    time.sleep(1.2)
    st = bring_up(ime_id, serial)
    if not st["ok"]:
        log("GATE", side=side, reason="keyboard_not_shown", dens=dens, fs=fs, current=st.get("ime"), rc=15)
        return None
    for ch in CODE:
        sh("input keyevent %d" % KC[ch], serial)
        time.sleep(0.12)
    time.sleep(1.0)
    top, h, bottom = ime_frame(serial)
    sh("input keyevent 111", serial)
    w, ph = panel_size(serial)
    log("FRAME", tag="%s_%d_%s" % (tag, dens, fs), side=side, ime=st["ime"], top=top, h=h,
        available_h=bottom, panel="%sx%s" % (w, ph), dens=dens, fs=fs)
    return dict(h=h, panel_h=ph, available_h=bottom)


def run(args):
    ready = check(args)
    if ready != 0:
        log("GATE", verdict="NOT_RUN", reason="readiness_failed", rc=ready)
        return ready
    serial, _ = pick_serial(SERIAL or None, args.allow_emulator)
    orig = snapshot(serial)
    log("ORIG", serial=serial, size=orig["size"].replace("\n", " | "),
        density=orig["density"].replace("\n", " | "), font_scale=orig["font_scale"])
    if args.panel:
        sh("wm size %s" % args.panel, serial)
        time.sleep(2.0)
    rc = 0
    try:
        for spec in args.tiers.split(","):
            dens, fs = spec.split(":")
            m = {s: measure(s, int(dens), fs, serial, s.upper()) for s in ("sogou", "ispeech")}
            if None in m.values():
                rc = rc or 15
                continue
            w, ph = panel_size(serial)
            lw = round(w * 160.0 / int(dens), 1) if w else None
            tier = "档1" if (lw is not None and lw >= TIER_SPLIT_DP) else "档2"
            # 分母 = 该帧自己的 ime inset 帧底（规格 §6.5 口径钉死）。两侧必须同值，
            # 不同就说明两帧不在同一几何下，不出判据。
            a_s, a_i = m["sogou"]["available_h"], m["ispeech"]["available_h"]
            if not a_s or a_s != a_i:
                log("GATE", reason="available_h_mismatch_across_sides", dens=int(dens), fs=fs,
                    sogou_available_h=a_s, ispeech_available_h=a_i, rc=15,
                    note="两侧帧底不同 → 不是同一几何下的对照，不出 Δpp")
                rc = rc or 15
                continue
            avail = a_s
            dpx = m["ispeech"]["h"] - m["sogou"]["h"]
            dpp = dpx * 100.0 / avail
            ok = dpp <= PP_LIMIT + 1e-9
            log("PPSUM", dens=int(dens), fs=fs, panel="%sx%s" % (w, ph), logic_w_dp=lw, tier=tier,
                available_h=avail, available_h_source="ime_inset_frame_bottom",
                available_equals_panel_h=(avail == ph),
                sogou_h=m["sogou"]["h"], ispeech_h=m["ispeech"]["h"], delta_px=dpx,
                delta_pp="%+.2f" % dpp, r21_signed=R21_SIGNED,
                criterion="%s ≤ +%.1fpp" % (SPEC_ANCHOR, PP_LIMIT),
                verdict="达标" if ok else "不达标")
            if not ok:
                rc = 30
    finally:
        restore(orig, serial)
        log("RESTORE", serial=serial, size=sh("wm size", serial).strip().replace("\n", " | "),
            density=sh("wm density", serial).strip().replace("\n", " | "),
            font_scale=sh("settings get system font_scale", serial).strip())
    log("GATE", verdict="DONE", rc=rc)
    return rc


# ---------------------------------------------------------------- 离线复算
def resolve_evidence(path):
    """`--replay` 的路径先在 cwd 找，再按两个稳定锚点解析。

    12-10 的打回项 2：README 照原文从任意 cwd 跑会直接 FileNotFoundError 崩掉。
    锚点二选一都合法：本工具目录（`evidence/xxx` 就住在这里）与仓库根
    （`tools/qa/voca-37/evidence/xxx`）。三处都没有就原样返回，
    由 replay() 落成 rc=41 —— 「证据文件读不到」必须是个退出码，不是回溯。
    """
    if os.path.isabs(path) or os.path.exists(path):
        return path
    for anchor in (TOOL_DIR, REPO_ROOT):
        cand = os.path.join(anchor, path)
        if os.path.exists(cand):
            return cand
    return path


def replay(path):
    path = resolve_evidence(path)
    frames, panel, bottoms = {}, None, []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()
    except OSError as e:
        log("GATE", reason="evidence_unreadable", file=path, error=e.__class__.__name__, rc=41,
            note="证据文件不在交付树里；这是文件问题，不是帧读不出。用仓库根相对路径重试")
        return 41
    for ln in lines:
        m = PANEL_RE.search(ln)
        if m and panel is None:
            panel = (int(m.group(1)), int(m.group(2)))
        if "type=ime" in ln and "frame=" in ln:
            f = IME_BOTTOM_RE.search(ln)
            if f:
                bottoms.append(int(f.group(4)))
        f = FRAME_RE.search(ln)
        if f:
            frames.setdefault((f.group(1).lower(), int(f.group(2)), f.group(3)), int(f.group(4)))
    if not frames:
        log("GATE", reason="no_frame_rows", file=path, rc=41)
        return 41
    sog = {k[1:]: v for k, v in frames.items() if k[0] == "sogou"}
    isp = {k[1:]: v for k, v in frames.items() if k[0] == "ispeech"}
    if not sog or not isp:
        log("GATE", reason="one_side_missing", sogou=len(sog), ispeech=len(isp), rc=40)
        return 40
    avail = max(bottoms) if bottoms else (panel[1] if panel else 0)
    rc = 0
    for key in sorted(set(sog) & set(isp), reverse=True):
        dens, fs = key
        dpx = isp[key] - sog[key]
        dpp = dpx * 100.0 / avail
        lw = round(panel[0] / (dens / 160.0), 1) if panel else None
        tier = "档1" if (lw is None or lw >= TIER_SPLIT_DP) else "档2"
        ok = dpp <= PP_LIMIT + 1e-9
        log("PPSUM", file=os.path.basename(path), dens=dens, fs=fs,
            panel="%sx%s" % panel if panel else "unknown", logic_w_dp=lw, tier=tier,
            available_h=avail, available_h_source="ime_inset_frame_bottom" if bottoms else "panel_h",
            sogou_h=sog[key], ispeech_h=isp[key], delta_px=dpx, delta_pp="%+.2f" % dpp,
            r21_signed=R21_SIGNED, verdict="达标" if ok else "不达标")
        if not ok:
            rc = 30
    return rc


def selftest(args):
    """只量 iSpeech 一侧，证明测量链路是活的（不产出 M4 判据，不写「达标」）。

    为什么单列一个模式：`--check` 只判包在不在，`--replay` 只做算术，
    两者都不碰 adb 取帧；没有这一档，「链路能跑」就只能靠读代码相信。
    """
    serial, why = pick_serial(SERIAL or None, True)
    if serial is None:
        log("FAIL", item="selftest_device", rc=why)
        return why
    orig = snapshot(serial)
    try:
        dens, fs = args.tiers.split(",")[0].split(":")
        got = measure("ispeech", int(dens), fs, serial, "SELFTEST_ISPEECH")
        if not got or not got.get("h"):
            log("GATE", verdict="SELFTEST_FAIL", reason="no_ime_frame", rc=15)
            return 15
        log("SELFTEST", serial=serial, h=got["h"], panel_h=got["panel_h"],
            available_h=got["available_h"],
            note="单侧取帧成功 = 测量链路可用；M4 判据仍需 sogou 对照物", verdict="PLUMBING_OK")
        return 0
    finally:
        restore(orig, serial)
        log("RESTORE", serial=serial, size=sh("wm size", serial).strip().replace("\n", " | "),
            density=sh("wm density", serial).strip().replace("\n", " | "),
            font_scale=sh("settings get system font_scale", serial).strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只判就绪，不动设备状态")
    ap.add_argument("--run", action="store_true", help="就绪则测量并出 Δpp")
    ap.add_argument("--selftest", action="store_true", help="只量 iSpeech 一侧，验测量链路")
    ap.add_argument("--replay", metavar="FILE", help="离线复算 ppwin 的 stdout（路径相对仓库根）")
    ap.add_argument("--tiers", default="520:1.15", help="density:font_scale，逗号分隔")
    ap.add_argument("--panel", default=None, help="覆盖面板（如 1260x2720）")
    ap.add_argument("--apk", default=os.environ.get("QA_APK"),
                    help="被测 iSpeech 包；给了就查在不在手（不存在 → rc=16）")
    ap.add_argument("--allow-emulator", action="store_true", help="允许模拟器（仅自检）")
    a = ap.parse_args()
    if a.replay:
        return replay(a.replay)
    if a.selftest:
        return selftest(a)
    if a.run:
        return run(a)
    return check(a)


if __name__ == "__main__":
    raise SystemExit(main())