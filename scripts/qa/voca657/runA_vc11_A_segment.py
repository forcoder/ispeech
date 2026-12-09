#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VOCA-657 A 段（vc11 eb747b79）：①③⑤⑥ —— logcat 被 ROM 抑制，判据=候选 index0 + 词库条目数。"""
import json, os, re, sys, time
sys.path.insert(0, "scripts/qa/voca657")
import dev_dict_oracle as o

S = "FMR0224913042917"
OUT = "qa-evidence/voca657-20261209-vc11A"
os.makedirs(OUT, exist_ok=True)
R = {"device": {}, "cases": {}}

def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True)
    with open(os.path.join(OUT, "run.log"), "a") as f: f.write(s + "\n")
    json.dump(R, open(os.path.join(OUT, "result.json"), "w"), ensure_ascii=False, indent=1)

def ident():
    d = {k: o.sh(S, "shell", "getprop", v).strip() for k, v in [
        ("serial", "ro.serialno"), ("model", "ro.product.model"), ("qemu", "ro.kernel.qemu"),
        ("release", "ro.build.version.release")]}
    d["wm"] = o.sh(S, "shell", "wm", "size").strip().replace("\n", " ")
    pkg = o.sh(S, "shell", "dumpsys", "package", o.PKG)
    d["versionCode"] = (re.search(r"versionCode=(\d+)", pkg) or ["", "?"])[1]
    d["versionName"] = (re.search(r"versionName=(\S+)", pkg) or ["", "?"])[1]
    apk = o.sh(S, "shell", "pm", "path", o.PKG).strip().replace("package:", "").split("\n")[0]
    d["apk_sha256"] = o.sh(S, "shell", "sha256sum", apk).strip().split()[0]
    d["host_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return d

def top(code, tries=2):
    got = None
    for k in range(tries):
        o.fresh_host(S); o.clear_field(S); o.type_code(S, code)
        o.sh(S, "shell", "input", "keyevent", "8"); time.sleep(0.8)
        got = o.field_text(S)
        if got and got != code: break
    return got

def pair(a, b, gap=0.9):
    o.fresh_host(S); o.clear_field(S)
    o.type_code(S, a); o.sh(S, "shell", "input", "keyevent", "8"); time.sleep(gap)
    c1 = o.field_text(S)
    o.type_code(S, b); o.sh(S, "shell", "input", "keyevent", "8"); time.sleep(0.9)
    return c1, o.field_text(S)

def N():
    e = o.dict_entries(S); return len(e), e

PAIRS = [("klge","pwtq"),("klge","lfqv"),("klge","dgtg"),("klge","fghy"),("klge","awxb")]

def case1():
    n0, _ = N(); log("[1] N_before=%d" % n0)
    o.shot(S, os.path.join(OUT, "c1-dict-before.png"))
    rows = []
    for i,(a,b) in enumerate(PAIRS,1):
        c1,c2,full = pair(a,b)
        code = a[:2]+b[:2]
        nbefore = len(o.dict_entries(S))
        got = top(code)
        nafter = len(o.dict_entries(S))
        ok = bool(c1 and c2 and got == c1+c2 and nafter == nbefore + 1)
        o.shot(S, os.path.join(OUT, "c1-r%d-%s.png" % (i,code)))
        rows.append(dict(i=i, chars=[c1,c2], code=code, cand0=got, N=[nbefore,nafter], learned=ok))
        log("[1] r%d chars=%s code=%s cand0=%r N %d->%d learned=%s" % (i,[c1,c2],code,got,nbefore,nafter,ok))
        json.dump(R, open(os.path.join(OUT,"result.json"),"w"), ensure_ascii=False, indent=1)
    n1, ents = N(); log("[1] N_after=%d delta=%+d" % (n1, n1-n0))
    o.shot(S, os.path.join(OUT, "c1-dict-after.png"))
    okall = all(r["learned"] for r in rows)
    return dict(N_before=n0, N_after=n1, rows=rows, verdict="pass" if okall else "fail")

def case3():
    n0,_ = N(); log("[3] N_before=%d" % n0)
    c1,c2,_ = pair("klge","imnn")
    # 切短语面板再切回（用 IME 设置入口离开再回宿主）
    o.sh(S,"shell","input","keyevent","3"); time.sleep(0.8)
    o.sh(S,"shell","am","start","-a","android.intent.action.INSERT","-t","vnd.android.cursor.dir/contact"); time.sleep(2.2)
    eds=[n for n in o.nodes(o.dump(S)) if n.get("class","").endswith("EditText") and n.get("_c")]
    if eds: o.tap(S,*eds[0]["_c"],wait=1.2)
    o.type_code(S,"imnn"); o.sh(S,"shell","input","keyevent","8"); time.sleep(0.9)
    o.shot(S, os.path.join(OUT,"c3-after-return.png"))
    got = top("klim")
    n1,_ = N(); log("[3] chars=%s klim_cand0=%r N %d->%d" % ([c1,c2],got,n0,n1))
    ok = (got != c1+c2) and (n1 == n0)
    return dict(chars=[c1,c2], code="klim", cand0=got, N_before=n0, N_after=n1,
                verdict="pass" if ok else "fail")

def toggle_learning():
    o.open_kb(S)
    for _ in range(6):
        ns=o.nodes(o.dump(S))
        lab=[n for n in ns if o.T(n)=="用户词频学习"]
        if lab and lab[0].get("_c"):
            y=lab[0]["_c"][1]; o.tap(S,1447,y,wait=1.8); return y
        o.sh(S,"shell","input","swipe","800","2000","800","1000","300"); time.sleep(1.2)
    return None

def case5():
    y = toggle_learning()
    if y is None: return dict(verdict="blocked", detail="设置页未找到「用户词频学习」")
    o.shot(S, os.path.join(OUT,"c5-learning-off.png"))
    n0,_ = N(); log("[5] learning=off N=%d" % n0)
    c1,c2,_ = pair("klge","jtgk"); got_off = top("kljt")
    o.shot(S, os.path.join(OUT,"c5-off-kljt.png"))
    n1,_ = N()
    toggle_learning(); o.shot(S, os.path.join(OUT,"c5-learning-on.png"))
    c3,c4,_ = pair("klge","ureu"); got_on = top("klur")
    o.shot(S, os.path.join(OUT,"c5-on-klur.png"))
    n2,_ = N()
    off_ok = (got_off != c1+c2) and (n1 == n0)
    on_ok  = (got_on == c3+c4)
    log("[5] off chars=%s cand0=%r N %d->%d | on chars=%s cand0=%r N %d" %
        ([c1,c2],got_off,n0,n1,[c3,c4],got_on,n2))
    return dict(toggle_y=y, off=dict(chars=[c1,c2],code="kljt",cand0=got_off,N=[n0,n1]),
                on=dict(chars=[c3,c4],code="klur",cand0=got_on,N=n2),
                verdict="pass" if (off_ok and on_ok) else "fail")

def case6():
    hits=0
    for i in range(10):
        a,b = PAIRS[i%len(PAIRS)]
        pair(a,b,gap=0.7)
        if i%3==2:
            d=o.sh(S,"shell","dumpsys","activity")
            hits+=len(re.findall(r"not responding",d,re.I))
    lg=o.sh(S,"shell","logcat","-d","-v","time")
    anr=len([l for l in lg.splitlines() if ("ANR in "+o.PKG) in l or "Input dispatching timed out" in l])
    o.shot(S, os.path.join(OUT,"c6-after10.png"))
    log("[6] dumpsys_not_responding=%d logcat_anr=%d" % (hits,anr))
    return dict(dumpsys=hits, logcat=anr, verdict="pass" if hits==0 and anr==0 else "fail")

if __name__ == "__main__":
    only = sys.argv[1] if len(sys.argv)>1 else "1,3,5,6"
    R["device"]=ident(); log("[identity] "+json.dumps(R["device"],ensure_ascii=False))
    for cid, fn in (("1",case1),("3",case3),("5",case5),("6",case6)):
        if cid not in only.split(","): continue
        log("=== case %s ===" % cid)
        try: R["cases"][cid]=fn()
        except SystemExit as e: R["cases"][cid]=dict(verdict="blocked",detail=str(e))
        log("  -> %s" % R["cases"][cid].get("verdict"))
    json.dump(R, open(os.path.join(OUT,"result.json"),"w"), ensure_ascii=False, indent=1)
    log("[done]")
