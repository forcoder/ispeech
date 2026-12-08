#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 真机取证基元：以「设置 → 用户词库」条目全量枚举作为第一判据。

该 ROM 抑制 uid 级 logcat（IspeechIme / phrase_learn 恒 0 条，2026-12-08 实测），
release 包 run-as 不可用，故词库读写只能走设置页 UI。本模块提供：
  dict_entries()  全量枚举词库（滚动去重，返回 "码｜词 → 次数" 列表，N=条目总数）
  open_kb() / set_wubi() / learning_state() / set_learning()
  fresh_host() / type_code() / field_text()
"""
import os, re, subprocess, time

ADB = os.environ.get("ADB", "/opt/homebrew/share/android-commandlinetools/platform-tools/adb")
PKG = "com.ispeech.ime"
IME = PKG + "/com.ispeech.input.IspeechImeService"
CODE = {c: 29 + i for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}


def sh(serial, *args, timeout=40):
    r = subprocess.run([ADB, "-s", serial] + [str(a) for a in args],
                       capture_output=True, timeout=timeout)
    return (r.stdout or b"").decode("utf-8", "replace")


def dump(serial):
    sh(serial, "shell", "uiautomator", "dump", "/sdcard/_o.xml")
    return sh(serial, "shell", "cat", "/sdcard/_o.xml")


def nodes(xml):
    out = []
    for m in re.finditer(r"<node\b([^>]*?)/?>", xml):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', m.group(1)))
        mm = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", a.get("bounds", ""))
        if mm:
            x1, y1, x2, y2 = map(int, mm.groups())
            a.update(_c=((x1 + x2) // 2, (y1 + y2) // 2))
        out.append(a)
    return out


def T(n):
    return (n.get("text") or "").strip()


def tap(serial, x, y, wait=0.8):
    sh(serial, "shell", "input", "tap", str(int(x)), str(int(y)))
    time.sleep(wait)


def shot(serial, path):
    r = subprocess.run([ADB, "-s", serial, "exec-out", "screencap", "-p"],
                       capture_output=True, timeout=60)
    with open(path, "wb") as f:
        f.write(r.stdout or b"")
    return path


def open_settings(serial):
    sh(serial, "shell", "am", "start", "-n", PKG + "/com.ispeech.settings.MainActivity")
    time.sleep(2.2)


def open_kb(serial):
    open_settings(serial)
    for _ in range(3):
        ns = nodes(dump(serial))
        hit = [n for n in ns if T(n) == "键盘与输入"]
        if hit and hit[0].get("_c"):
            tap(serial, *hit[0]["_c"], wait=2.2)
            break
        time.sleep(1.2)
    ns = nodes(dump(serial))
    return any(T(n) == "中文输入法" for n in ns)


ENTRY = re.compile(r"^(拼音|五笔)｜(\S+) → (\S+) ×(\d+)$")


def _parse(xml):
    got = []
    for n in nodes(xml):
        m = ENTRY.match(T(n))
        if m:
            got.append("%s｜%s → %s ×%s" % m.groups())
    return got


def dict_entries(serial, max_swipes=14):
    """滚到顶部后逐屏下滚，全量去重枚举词库条目。"""
    open_kb(serial)
    for _ in range(8):
        sh(serial, "shell", "input", "swipe", "800", "600", "800", "2100", "250")
        time.sleep(0.7)
    seen, order = set(), []
    for i in range(max_swipes):
        for e in _parse(dump(serial)):
            if e not in seen:
                seen.add(e)
                order.append(e)
        before = len(seen)
        sh(serial, "shell", "input", "swipe", "800", "2200", "800", "900", "300")
        time.sleep(1.0)
        x = dump(serial)
        new = [e for e in _parse(x) if e not in seen]
        for e in new:
            seen.add(e)
            order.append(e)
        if not new and i >= 2:
            # 到底：末屏仍是同一批条目
            if len(_parse(x)) == 0 or len(new) == 0:
                break
    return order


def entry_names(serial):
    return [re.sub(r"^(拼音|五笔)｜", "", e) for e in dict_entries(serial)]


def has_entry(entries, code, text):
    for e in entries:
        m = ENTRY.match(e)
        if m and m.group(2) == code and m.group(3) == text:
            return int(m.group(4))
    return 0


def fresh_host(serial, tries=4):
    for _ in range(tries):
        for p in ("com.android.mms", "com.huawei.contacts", "com.android.contacts"):
            sh(serial, "shell", "am", "force-stop", p)
        time.sleep(0.8)
        sh(serial, "shell", "am", "start", "-a", "android.intent.action.INSERT",
           "-t", "vnd.android.cursor.dir/contact")
        time.sleep(2.6)
        for _ in range(6):
            ns = nodes(dump(serial))
            for lab in ("舍弃", "Discard", "不保存"):
                hit = [n for n in ns if T(n) == lab]
                if hit:
                    tap(serial, *hit[0]["_c"], wait=1.2)
                    ns = nodes(dump(serial))
                    break
            eds = [n for n in ns if n.get("class", "").endswith("EditText") and n.get("_c")]
            if eds:
                tap(serial, *eds[0]["_c"], wait=1.4)
                return eds[0]
            time.sleep(1.2)
    raise SystemExit("BLOCKED: 宿主输入框没起来")


def clear_field(serial):
    sh(serial, "shell", "input", "keyevent", " ".join(["67"] * 60))
    time.sleep(0.5)


def type_code(serial, s, gap=0.09):
    for ch in s:
        sh(serial, "shell", "input", "keyevent", str(CODE[ch]))
        time.sleep(gap)
    time.sleep(0.5)


def field_text(serial, tries=3):
    for _ in range(tries):
        for n in nodes(dump(serial)):
            if n.get("class", "").endswith("EditText") and T(n):
                return T(n)
        time.sleep(0.6)
    return ""


def ime_shown(serial):
    d = sh(serial, "shell", "dumpsys", "input_method")
    m = re.search(r"mInputShown=(true|false)", d)
    return m.group(1) if m else "?"
