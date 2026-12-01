#!/usr/bin/env python3
# 전처리 미룬 일 묶음 Z2(남은 작은 결함 — PKG Composite 층 줄·진동 MAREA 숫자·옵션 파일 숫자·REMESH 절점 셋·거울 각)를 작은 입력으로 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 Z2.

  [A136] PKG(KAM PackageGenerator) Composite 층 줄 — Box·Cylinder·RectangleTube·RectangleCircleCut·RectangleFilletCut·Polynomial·
         PolynomialCut 의 Composite 꼴이 도형 줄 다음 줄(층마다 MID,두께,B)을 열 군데에서 같은 int()·float() 로 읽어, 파일 끝("")·빈 줄·
         칸 모자람·숫자 아님에서 int('')·IndexError·ValueError traceback 이었다 → 읽기 하나로(K5 _read_pkg_outline 꼴): 블록 이름·PSID·
         그 줄을 짚고 🔴 종료 코드 1. 바르게 쓴 층 줄은 예전과 같은 값(옛 나무에서도 통과하는 판정 — 실제 예제 대조는 커밋 기록)

실행: venv312/bin/python tests/test_pre_deferred_z2.py [항목…]   (항목 없으면 모두 — 예: a136)
수정 전 코드로 볼 때: KAM_GEN=<옛 occProject/Generators> KMM_GEN=<옛 occProject/Generators> …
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
BASE = Path(tempfile.mkdtemp(prefix="z2_"))
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=300, cwd=None):
    """KAM 모듈을 자식 프로세스로 — 옛 코드(KAM_GEN)로도 같은 시험을 돌린다."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=cwd or BASE, capture_output=True, text=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과({t}초) — 멈췄다".format(t=timeout)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


def kam(args, cwd, timeout=300):
    """KAM 진입점(KooAutomatedModeller.py) — (종료 코드, 출력)."""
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
keys = ("boxList", "cylinderList", "rectangleTubeList", "rectangleCircleCutList", "rectangleFilletCutList", "polynomialPartList",
        "polynomialCutPartList")
layers = [dict({"geom": getattr(l, "geomGenerationType", None)}, **{k: getattr(l, k, None) for k in keys}) for l in p.layerList]
print("RESULT " + json.dumps({"exit": code, "layers": layers, "log": buf.getvalue()}, ensure_ascii=False, default=str))
"""


def import_run(d, name, text, timeout=90):
    (d / name).write_text(text)
    return child(IMPORT_CHILD, d / name, timeout=timeout, cwd=d)


# ---------------------------------------------------------------- A136
A136_HEAD = "*Layer,Stack,Defined\nLocation,0,0,0\nThickness,0.3\n"
A136_TAIL = "*Material\nmat.txt\n*End\n"
A136_SQ = "OB 0 0 I\nOS 1 0\nOS 1 1\nOS 0 1\nOS 0 0\nOE\n"
A136_HOLE = "OB 0.25 0.25 H\nOS 0.75 0.25\nOS 0.75 0.75\nOS 0.25 0.75\nOS 0.25 0.25\nOE\n"
A136_LAYERS = "1,0.1,0.0,2,0.2,45.0"                      # 한 줄에 층 둘 — MID,두께,B 세 칸씩
A136_WANT = [[1, 2], [0.1, 0.2], [0.0, 45.0]]
# (이름, 도형 줄, 도형 줄과 층 줄 사이의 줄, 층 목록 키, 층 MID·두께·B 목록 자리, 알림에 짚을 블록 이름)
A136_SHAPES = (
    ("box_shell", "Box,0,0,2,1,CompositeShell\n", "", "boxList", 5, "Box(PSID 1, 원점 0.0,0.0)"),
    ("box_solid", "Box,0,0,2,1,CompositeSolid\n", "", "boxList", 5, "Box(PSID 1, 원점 0.0,0.0)"),
    ("cylinder", "Cylinder,0,0,0.5,CompositeShell\n", "", "cylinderList", 4, "Cylinder(PSID 1, 중심 0.0,0.0)"),
    ("tube", "RectangleTube,0,0,2,1,0.1,CompositeShell\n", "", "rectangleTubeList", 6, "RectangleTube(PSID 1, 원점 0.0,0.0)"),
    ("rcc", "RectangleCircleCut,0,0,2,1,0.5,0,0.2,CompositeShell\n", "", "rectangleCircleCutList", 8,
     "RectangleCircleCut(PSID 1, 원점 0.0,0.0)"),
    ("rfc", "RectangleFilletCut,0,0,2,1,CompositeShell\n", "RFCFillet,-0.5,0.0,0.4,0.3,0.05\nEndRectangleFilletCut\n",
     "rectangleFilletCutList", 6, "RectangleFilletCut(PSID 1, 원점 0.0,0.0)"),
    ("poly", "Part,Polynomial,CompositeShell\n", A136_SQ, "polynomialPartList", 3, "Part,Polynomial(PSID 1)"),
    ("pcut", "Part,PolynomialCut,CompositeShell,1\n", A136_SQ + A136_HOLE, "polynomialCutPartList", 7, "Part,PolynomialCut(PSID 1)"),
)


def a136_layers(got, key, at):
    lst = (got or {}).get("layers") and got["layers"][0].get(key)
    return [lst[0][at], lst[0][at + 1], lst[0][at + 2]] if lst else None


def a136_red(got, log, marks):
    """🔴 종료 코드 1 · traceback 없음 · 알림에 marks(블록 이름·까닭·줄 글) · 도형을 만들지 않았다."""
    log = log or ""
    ok = got is not None and got["exit"] == 1 and "Traceback" not in log
    red = next((ln for ln in (got or {}).get("log", "").splitlines() if "🔴" in ln), "")
    return ok and all(m in red for m in marks) and "(종료 코드 1)" in red, red


def a136():
    print("[A136] PKG Composite 층 줄 — 파일 끝·빈 줄·칸 모자람·숫자 아님이 int('')·IndexError·ValueError traceback 이었다")
    d = BASE / "a136"
    d.mkdir()
    (d / "mat.txt").write_text(MAT)
    for name, shape, mid, key, at, what in A136_SHAPES:
        # 바르게 쓴 층 줄 — 고치기 전에도 같아야 한다
        for tag, tail in (("ok", A136_LAYERS + "\n" + A136_TAIL), ("ok_last", A136_LAYERS)):
            rc, got, log = import_run(d, f"{name}_{tag}.txt", A136_HEAD + shape + mid + tail)
            lay = a136_layers(got, key, at)
            check(f"{name}: 층 줄 {'뒤에 절' if tag == 'ok' else '이 마지막 줄(줄바꿈 없음)'} — 층 MID·두께·B = {A136_WANT}",
                  rc == 0 and got is not None and got["exit"] is None and lay == A136_WANT, f"rc={rc} {lay} " + (log or "")[-600:])
        # 파일 끝 — 예전엔 int('') ValueError traceback
        rc, got, log = import_run(d, f"{name}_eof.txt", A136_HEAD + shape + mid)
        ok, red = a136_red(got, log, [what, "파일이 끝났다"])
        check(f"{name}: 층 줄 없이 파일 끝 → 🔴 종료 코드 1 · 블록 '{what}' · traceback 없음(예전 int('') ValueError)", ok,
              f"rc={rc} red={red!r} " + (log or "")[-700:])
    # 빈 줄·칸 모자람·숫자 아님(다음 도형 줄을 층 줄로 읽음)·끝 쉼표 — Box CompositeShell 로
    shape, what = "Box,0,0,2,1,CompositeShell\n", "Box(PSID 1, 원점 0.0,0.0)"
    for tag, line, marks, why in (
            ("blank", "\n" + A136_LAYERS + "\n", ["빈 줄"], "도형 줄 다음이 빈 줄(예전 ValueError '\\n')"),
            ("short", "1,0.1\n", ["칸이 모자란다", "'1,0.1'"], "칸 둘(예전 IndexError)"),
            ("short5", "1,0.1,0.0,2,0.2\n", ["칸이 모자란다", "5칸"], "층 둘째의 B 가 없음(예전 IndexError)"),
            ("comma", "1,0.1,0.0,\n", ["칸이 모자란다"], "끝 쉼표(예전 ValueError '\\n')"),
            ("next", "Box,1,1,1,1\n", ["MID", "'Box'", "정수가 아니다"], "층 줄을 빠뜨려 다음 도형 줄을 읽음(예전 ValueError)"),
            ("thick", "1,abc,0.0\n", ["두께", "'abc'"], "두께가 수가 아님(예전 ValueError)"),
            ("mid_real", "1.0,0.1,0.0\n", ["MID", "'1.0'", "정수가 아니다"], "MID 가 실수 꼴(예전 ValueError)")):
        rc, got, log = import_run(d, f"box_{tag}.txt", A136_HEAD + shape + line + A136_TAIL)
        ok, red = a136_red(got, log, [what] + marks)
        check(f"Box CompositeShell — {why}: 🔴 종료 코드 1 · {' · '.join(marks)}", ok, f"rc={rc} red={red!r} " + (log or "")[-700:])
    # 층 수를 준 꼴(한 줄 한 층) — Box CompositeShell,<층 수>·CompositeSolid,<층 요소 수>,<층 수>
    rc, got, log = import_run(d, "box_n_ok.txt", A136_HEAD + "Box,0,0,2,1,CompositeShell,2\n1,0.1,0.0\n2,0.2,45.0\n" + A136_TAIL)
    check("Box CompositeShell,2 — 한 줄 한 층 둘: 층 MID·두께·B 그대로(고치기 전에도)", rc == 0 and got and got["exit"] is None
          and a136_layers(got, "boxList", 5) == A136_WANT, f"rc={rc} " + (log or "")[-500:])
    rc, got, log = import_run(d, "box_n_eof.txt", A136_HEAD + "Box,0,0,2,1,CompositeShell,2\n1,0.1,0.0\n")
    ok, red = a136_red(got, log, [what, "층 2/2", "파일이 끝났다"])
    check("Box CompositeShell,2 — 둘째 층 줄 없이 파일 끝: 🔴 '층 2/2' (예전 int('') ValueError)", ok, f"rc={rc} red={red!r} " + (log or "")[-600:])
    solid = "Box,0,0,2,1,CompositeSolid,2,2\n14,0.1,0.0,0,0.05,0,0,PERI\n11,0.2,45.0\n"
    rc, got, log = import_run(d, "solid_n_ok.txt", A136_HEAD + solid + A136_TAIL)
    box = (got or {}).get("layers") and got["layers"][0]["boxList"][0]
    check("Box CompositeSolid,2,2 — 넷째 칸부터(EOS/ELFORM·세분 크기·위치·모드)까지 예전 값(고치기 전에도)",
          rc == 0 and got and got["exit"] is None and box and box[5:8] == [[14, 11], [0.1, 0.2], [0.0, 45.0]] and box[8] == 2
          and box[9] == [[0, -99], [0, -99]] and box[10] == [0.05, 0] and box[13] == ["PERI\n", "FEM"],
          f"rc={rc} {box} " + (log or "")[-500:])
    rc, got, log = import_run(d, "solid_n_eof.txt", A136_HEAD + solid.rsplit("11,", 1)[0])
    ok, red = a136_red(got, log, [what, "CompositeSolid", "층 2/2", "파일이 끝났다"])
    check("Box CompositeSolid,2,2 — 둘째 층 줄 없이 파일 끝: 🔴 '층 2/2'", ok, f"rc={rc} red={red!r} " + (log or "")[-600:])
    rc, got, log = import_run(d, "solid_n_eos.txt", A136_HEAD + "Box,0,0,2,1,CompositeSolid,2,1\n14,0.1,0.0,x/1\n" + A136_TAIL)
    ok, red = a136_red(got, log, [what, "층 1/1", "'x/1'"])
    check("Box CompositeSolid — 넷째 칸 EOS/ELFORM 'x/1' 이 수가 아님: 🔴 (예전 ValueError)", ok, f"rc={rc} red={red!r} " + (log or "")[-600:])
    # 실제 진입점 — KooAutomatedModeller.py PKG
    prc, out = kam(["PKG", "box_shell_eof.txt", d, "false"], d, timeout=180)
    check("KAM PKG 진입점 — 층 줄 없이 파일 끝: 종료 코드 1 · 🔴 · traceback 없음",
          prc == 1 and "🔴" in out and "파일이 끝났다" in out and "Traceback" not in out, f"rc={prc} " + out[-800:])


ITEMS = {"a136": a136}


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
