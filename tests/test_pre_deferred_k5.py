#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K5(KAM — RectangleFilletCut 무한 루프·RectangleTube 오타·다각형 블록 파일 끝·gmsh 메시 잠금) 항목을 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K5 — KooAutomatedModeller(KAM) gmsh 메시 잠금·PKG 블록 결함 셋.

  [A130] PKG RectangleFilletCut 블록 — 끝 줄 비교가 `svector2[0] == "EndRectangleFilletCut"` 라 줄바꿈이 붙은 끝 줄
        ("EndRectangleFilletCut\n")을 알아보지 못해, 바르게 쓴 블록도 끝나지 않았다(파일 끝의 "" 를 끝없이 읽음 — KAM 이 멈춤).
        → 다른 블록 끝(EndCrackBox·**EndScript)처럼 소문자 포함 비교. EndRectangleFilletCut 없이 파일이 끝나면 블록을 끝낸다 —
        블록 안이 RFCFillet·RFCChamfer·빈 줄·주석뿐이면 ⚠️ 와 함께 읽은 자름으로 만들고, 그 밖의 줄(뒤 도형·절을 삼킴)이 있었으면
        그 줄을 짚고 🔴 종료 코드 1(K4 A121 꼴). 마지막 줄 "EndRectangleFilletCut"(줄바꿈 없음)·"EndRectangleFilletCut," 옛 꼴은 그대로
        시험은 자식 프로세스 + 시간 제한으로 돈다

실행: venv312/bin/python tests/test_pre_deferred_k5.py [항목…]   (항목 없으면 모두 — 예: a130 a131)
수정 전 코드로 볼 때: KAM_GEN=<옛 occProject/Generators> …
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(os.environ.get("KAM_GEN", ROOT / "occProject" / "Generators"))
PY = str(ROOT / "venv312" / "bin" / "python")
BASE = Path(tempfile.mkdtemp(prefix="k5_"))
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=300, cwd=None, env=None):
    """KAM 모듈을 자식 프로세스로 — 옛 코드(KAM_GEN)로도 같은 시험을 돌린다. 멈추면(무한 루프) 시간 제한으로 끊는다."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=cwd or BASE, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과({t}초) — 멈췄다".format(t=timeout)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


def kam(args, cwd, timeout=300):
    """KAM 진입점(KooAutomatedModeller.py) — (종료 코드, 출력). 멈추면 (None, '시간 초과')."""
    try:
        r = subprocess.run([PY, "KooAutomatedModeller.py", *map(str, args)], cwd=GEN, capture_output=True, text=True,
                           timeout=timeout)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return None, "시간 초과({t}초) — 멈췄다".format(t=timeout)


MAT = ("**Material,1\n*MAT_ELASTIC_TITLE\nSteel\n$$     MID        RO         E        PR\n"
       "         1    7800.02.10000E11      0.30\n**End\n")

# PKG 옵션 파일을 읽어 층마다 도형 목록을 돌려준다(메시·형상은 만들지 않는다)
IMPORT_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PackageGenerator import PackageUserdefined
p = PackageUserdefined()
buf = io.StringIO()
code = None
try:
    with contextlib.redirect_stdout(buf):
        p.ImportPackage(sys.argv[2])
except SystemExit as e:
    code = e.code
keys = ("rectangleFilletCutList", "rectangleTubeList", "boxList", "polynomialPartList", "polynomialCutPartList",
        "polynomialSweepList", "shieldCanList")
layers = [dict({"cls": type(l).__name__, "geom": getattr(l, "geomGenerationType", None)},
               **{k: getattr(l, k, None) for k in keys}) for l in p.layerList]
print("RESULT " + json.dumps({"exit": code, "layers": layers, "mats": sorted(int(m) for m in p.materialManager.materials),
                              "log": buf.getvalue()}, ensure_ascii=False, default=str))
"""


def import_run(d, name, text, timeout=90):
    (d / name).write_text(text)
    return child(IMPORT_CHILD, d / name, timeout=timeout, cwd=d)


# STEP 의 솔리드마다 부피(작은 것부터) — 시험이 gmsh(OCC)로 직접 잰다
STEP_VOLUMES = r"""
import json, sys
import gmsh
gmsh.initialize(readConfigFiles=False)
gmsh.option.setNumber("General.Terminal", 0)
ents = gmsh.model.occ.importShapes(sys.argv[2])
gmsh.model.occ.synchronize()
print("RESULT " + json.dumps(sorted(gmsh.model.occ.getMass(3, t) for d, t in ents if d == 3)))
gmsh.finalize()
"""


# ---------------------------------------------------------------- A130
A130_HEAD = ("*Layer,Board\nLocation,0,0,0\nThickness,0.2\nRectangleFilletCut,0.0,0.0,2.0,1.0\n"
             "RFCFillet,-0.5,0.0,0.4,0.3,0.05\nRFCChamfer,0.5,0.0,0.4,0.3,0.05\n")
A130_TAIL = "Box,1.5,0.0,0.4,0.4\n*Material\nmat.txt\n*End\n"
A130_CUTS = [["RFCFillet", -0.5, 0.0, 0.4, 0.3, 0.05], ["RFCChamfer", 0.5, 0.0, 0.4, 0.3, 0.05]]
A130_RFC = [0.0, 0.0, 2.0, 1.0, A130_CUTS, -1, [], [], []]


def a130():
    print("[A130] PKG RectangleFilletCut 블록 — 끝 줄 비교에 줄바꿈이 붙어 바르게 쓴 블록도 끝나지 않았다(무한 루프)")
    d = BASE / "a130"
    d.mkdir()
    (d / "mat.txt").write_text(MAT)
    for name, text, want_box, why in (
            ("ok.txt", A130_HEAD + "EndRectangleFilletCut\n" + A130_TAIL, True, "EndRectangleFilletCut 줄 뒤에 도형·절(바른 꼴 — 예전엔 무한 루프)"),
            ("ok_crlf.txt", (A130_HEAD + "EndRectangleFilletCut\n" + A130_TAIL).replace("\n", "\r\n"), True,
             "같은 꼴 CRLF(Windows 에서 쓴 옵션 파일)"),
            ("ok_lower.txt", A130_HEAD + "endrectanglefilletcut\n" + A130_TAIL, True, "끝 줄 소문자(EndCrackBox 와 같은 비교)"),
            ("ok_last.txt", A130_HEAD + "EndRectangleFilletCut", False, "마지막 줄 EndRectangleFilletCut(줄바꿈 없음 — 옛 코드도 읽던 꼴)"),
            ("ok_comma.txt", A130_HEAD + "EndRectangleFilletCut,\n" + A130_TAIL, True, "끝 줄 뒤 쉼표(옛 코드도 읽던 꼴)")):
        rc, got, log = import_run(d, name, text)
        ok = rc == 0 and got is not None and got["exit"] is None and len(got["layers"]) == 1
        check(f"{why}: 멈추지 않고 읽힌다(rc 0)", ok, (log or "")[-800:])
        if not ok:
            continue
        lay = got["layers"][0]
        boxes = [b[:5] for b in lay["boxList"]]
        want = [[1.5, 0.0, 0.4, 0.4, -1]] if want_box else []
        check(f"  {why}: 자름 하나(RFCFillet·RFCChamfer) · 뒤 Box {len(want)} · 재료 {[1] if want_box else []} · 알림 없음",
              lay["rectangleFilletCutList"] == [A130_RFC] and boxes == want and got["mats"] == ([1] if want_box else [])
              and "EndRectangleFilletCut" not in got["log"],
              json.dumps({"rfc": lay["rectangleFilletCutList"], "box": boxes, "mats": got["mats"]})[:800])
    for name, text, why in (("eof.txt", A130_HEAD, "자름 줄 뒤 파일 끝"),
                            ("eof_nonl.txt", A130_HEAD.rstrip("\n"), "마지막 자름 줄에 줄바꿈 없음"),
                            ("eof_blank.txt", A130_HEAD + "\n# 주석\n$ 주석\n\n", "자름 줄 뒤 빈 줄·주석만")):
        rc, got, log = import_run(d, name, text)
        ok = rc == 0 and got is not None and got["exit"] is None and len(got["layers"]) == 1
        check(f"EndRectangleFilletCut 없음 — {why}: 멈추지 않고 끝난다(rc 0, 예전엔 무한 루프)", ok, (log or "")[-800:])
        if not ok:
            continue
        lay = got["layers"][0]
        check(f"  {why}: 읽은 자름 둘로 하나 · ⚠️ 「EndRectangleFilletCut 없이 파일 끝」 한 번",
              lay["rectangleFilletCutList"] == [A130_RFC] and got["log"].count("EndRectangleFilletCut 없이 파일 끝") == 1
              and "⚠️" in got["log"], json.dumps(lay["rectangleFilletCutList"]) + " " + got["log"][-600:])
    rc, got, log = import_run(d, "eof_lost.txt", A130_HEAD + A130_TAIL)
    ok = rc == 0 and got is not None and got["exit"] == 1
    check("EndRectangleFilletCut 를 빠뜨려 뒤 도형·절을 삼킨 채 파일 끝: 🔴 종료 코드 1(예전엔 무한 루프)", ok, (log or "")[-800:])
    if ok:
        check("  못 읽은 줄 수(넷)와 첫 줄(Box,…)을 짚는다 · 자름 판을 만들지 않는다",
              "🔴" in got["log"] and "줄 4개" in got["log"] and "Box,1.5,0.0,0.4,0.4" in got["log"]
              and all(not lay["rectangleFilletCutList"] for lay in got["layers"]), got["log"][-800:])
    # 실제 진입점 — KooAutomatedModeller.py PKG (메시 없는 층이라 STEP 을 쓴다)
    for name, want_rc, marks, why in (("ok.txt", 0, ["Complete Exporting Step File"], "바른 꼴"),
                                      ("eof.txt", 0, ["⚠️", "Complete Exporting Step File"], "자름 줄 뒤 파일 끝"),
                                      ("eof_lost.txt", 1, ["🔴", "종료 코드 1"], "뒤 도형·절을 삼킨 채 파일 끝")):
        step = d / name.replace(".txt", ".step")
        prc, out = kam(["PKG", name, d, "false"], d, timeout=180)
        ok = prc == want_rc and all(m in out for m in marks) and (step.exists() if want_rc == 0 else True)
        check(f"KAM PKG 진입점 — {why}: 종료 코드 {want_rc} · {' · '.join(marks)}" + (" · STEP 파일" if want_rc == 0 else ""),
              ok, f"rc={prc} " + out[-800:])
        if ok and want_rc == 0:
            # 판 0.2 × (2×1 − 모깎은 자름 0.4×0.3−(4−π)·0.05² − 모따낸 자름 0.4×0.3−2·0.05²) (+ ok.txt 의 Box 0.4×0.4×0.2)
            plate = 0.2 * (2.0 - (0.12 - (4.0 - 3.141592653589793) * 0.0025) - (0.12 - 2 * 0.0025))
            want = sorted([plate] + ([0.4 * 0.4 * 0.2] if name == "ok.txt" else []))
            _, vols, vlog = child(STEP_VOLUMES, step)
            check(f"  {why}: STEP 솔리드 부피 = 자름 둘을 뺀 판 {plate:.9g}" + (" · Box 0.032" if name == "ok.txt" else "") +
                  "(상대 1e-6 — 자름이 빠지면 판 0.4)",
                  vols is not None and len(vols) == len(want) and all(abs(a - b) <= 1e-6 * b for a, b in zip(vols, want)),
                  f"{vols} vs {want} " + (vlog or "")[-300:])


ITEMS = {"a130": a130}


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    want = [a.lower() for a in sys.argv[1:]] or list(ITEMS)
    for k in want:
        ITEMS[k]()
    print()
    if FAILS:
        print(f"FAILED {len(FAILS)}")
        for f in FAILS:
            print("  -", f[:1500])
        sys.exit(1)
    shutil.rmtree(BASE, ignore_errors=True)      # 실패하면 남겨 둔다(살펴보기)
    print("ALL OK")


if __name__ == "__main__":
    main()
