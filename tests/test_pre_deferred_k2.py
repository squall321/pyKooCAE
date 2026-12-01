#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K2(KAM — PackageGenerator *Define 블록 경계·AIRMESH Phase 5) 항목을 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K2 — KooAutomatedModeller(KAM).

  [A98] PackageGenerator 의 *Define 블록 경계 — ① 점 곡선(Curve) 블록이 바로 뒤 블록의 머리 줄을 삼켜 뒤 블록이 빠졌다
        (「DEFINE option is not enough」만 찍고 rc 0). 식 곡선(CurveFunction) 블록도 식 줄 없이 다음 머리 줄을 만나면 그 블록의
        줄을 제 것으로 읽었다 ② 빠지는 CurveFunction 블록이 `*` 줄을 만나면 continue 로 breakMode 검사를 건너뛰어 다음 절
        (*Material·*Translation 등)을 삼켰다 → 머리 줄(첫 칸에 curve, 9칸 이상)은 다음 블록의 시작으로 *Define 루프가 다시 읽고,
        `*` 줄에서 끝난 블록은 커브를 만들든 못 만들든 *Define 를 끝낸다. 옛 입력이 바르게 쓴 경우(머리 줄 앞의 `$` 구분 줄,
        `*` 줄로 끝남, 식 줄로 끝남)는 커브·출력이 그대로다
  [A71a] KooElement 5절점 각뿔(PYRAMID5) — AddElementsfromMSH 에 5절점 갈래가 없어 gmsh 피라미드가 알림 없이 빠졌다(AIRMESH
        Phase 5 선행) → PYRAMID5 요소(면 다섯 바깥)·*ELEMENT_SOLID R16 꼴 N1 N2 N3 N4 N5 N5 N5 N5. KMM 리더는 덱 각뿔을 예전처럼
        퇴화 육면체로 읽는다(R3 결정 — 각뿔 덱 읽기·쓰기 바이트 그대로)

실행: venv312/bin/python tests/test_pre_deferred_k2.py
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
BASE = Path(tempfile.mkdtemp(prefix="k2_"))
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=300):
    """KAM 모듈을 자식 프로세스로 — PackageGenerator 는 OCC 를 import 해 무겁고, 옛 코드(KAM_GEN)로도 같은 시험을 돌린다."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=BASE, capture_output=True, text=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과"
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


# ---------------------------------------------------------------- A98
A98_CHILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PackageGenerator import PackageUserdefined
p = PackageUserdefined()
p.ImportPackage(sys.argv[2])
p.CreateDefine(None)
print("RESULT " + json.dumps({
    "curves": [[int(k), int(v.sidr), [float(a) for a in v.a1], [float(o) for o in v.o1]]
               for k, v in p.defineManager.defines.items()],
    "keyword": p.defineManager.WritetoDynaKeyword(0),
    "mids": sorted(int(m) for m in p.materialManager.materials),
    "origin": [p.xOrigin, p.yOrigin, p.zOrigin]}))
"""
A98_MAT = ("**Material,1\n*MAT_ELASTIC_TITLE\nSteel\n$$     MID        RO         E        PR\n"
           "         1    7800.02.10000E11      0.30\n**End\n")
HEAD = "0,1.0,1.0,0.0,0.0,0,0"          # 머리 줄 뒤 일곱 칸(SIDR SFA SFO OFFA OFFO DATTYP LCINT)


def a98_run(name, text, timeout=120):
    d = BASE / ("a98_" + name)
    d.mkdir()
    (d / "mat.txt").write_text(A98_MAT)
    (d / "pkg.txt").write_text(text)
    return child(A98_CHILD, d / "pkg.txt", timeout=timeout)


def a98_curves(got):
    return {c[0]: (c[2], c[3]) for c in (got or {}).get("curves", [])}


def a98():
    print("[A98] *Define 블록 경계 — 뒤 블록·다음 절이 살아남는다")
    fx = [0.0, 0.5, 1.0, 1.5, 2.0]

    # ① 점 곡선 블록 뒤에 바로 다음 블록 머리 줄 — 예전엔 그 머리 줄을 삼켜 뒤 블록이 빠졌다(rc 0)
    rc, got, log = a98_run("two_curves", f"*Define\nCurve,11,{HEAD}\n0.0,0.0\n1.0,2.0\nCurve,12,{HEAD}\n0.0,0.0\n"
                                         f"2.0,3.0\n*End\n")
    cv = a98_curves(got)
    check("① Curve 둘 잇달아: rc 0 · 커브 11·12 모두(예전엔 12 가 빠짐)", rc == 0 and sorted(cv) == [11, 12],
          f"rc={rc} {sorted(cv)} " + log[-800:])
    check("  커브 11 점 (0,0)(1,2) · 커브 12 점 (0,0)(2,3)",
          cv.get(11) == ([0.0, 1.0], [0.0, 2.0]) and cv.get(12) == ([0.0, 2.0], [0.0, 3.0]), str(cv))
    check("  「DEFINE option is not enough」 없음(뒤 블록 점을 머리 줄로 읽지 않음)",
          "DEFINE option is not enough" not in log, log[-800:])

    rc, got, log = a98_run("three_curves", f"*Define\nCurve,21,{HEAD}\n0,0\n1,1\nCurve,22,{HEAD}\n0,0\n1,2\n"
                                           f"Curve,23,{HEAD}\n0,0\n1,3\n*End\n")
    cv = a98_curves(got)
    check("① Curve 셋 잇달아: 커브 21·22·23 모두(예전엔 가운데 22 가 빠짐)",
          rc == 0 and sorted(cv) == [21, 22, 23] and cv[22] == ([0.0, 1.0], [0.0, 2.0]), f"rc={rc} {cv} " + log[-600:])

    rc, got, log = a98_run("curve_then_fn", f"*Define\nCurve,31,{HEAD}\n0,0\n1,1\nCurveFunction,32,{HEAD}\n"
                                            f"x,0,0.5,2\n{{x}}*2\n*End\n")
    cv = a98_curves(got)
    check("① Curve 뒤 CurveFunction: 커브 31·32 모두 · 32 값 2x(예전엔 32 가 빠짐)",
          rc == 0 and sorted(cv) == [31, 32] and cv[32] == (fx, [2 * x for x in fx]), f"rc={rc} {cv} " + log[-600:])

    # ① 식 줄 없는 CurveFunction 뒤에 다음 머리 줄 — 예전엔 뒤 블록의 머리 줄을 넘기고 그 점을 변수로 읽어 뒤 블록이 빠졌다
    rc, got, log = a98_run("fn_noexpr_then_curve", f"*Define\nCurveFunction,71,{HEAD}\nx,0,0.5,2\nCurve,72,{HEAD}\n"
                                                   f"0,0\n1,4\n*End\n")
    cv = a98_curves(got)
    check("① 식 줄 없는 CurveFunction 뒤 Curve: 71 은 ⚠️ 와 함께 빠지고 72 는 살아남음",
          rc == 0 and sorted(cv) == [72] and cv[72] == ([0.0, 1.0], [0.0, 4.0])
          and "Warning : DEFINE_CURVE_FUNCTION LCID 71" in log, f"rc={rc} {cv} " + log[-600:])
    rc, got, log = a98_run("fn_noexpr_then_fn", f"*Define\nCurveFunction,73,{HEAD}\nx,0,0.5,2\n"
                                                f"CurveFunction,74,{HEAD}\nk,3\nx,0,0.5,2\n{{k}}*{{x}}\n*End\n")
    cv = a98_curves(got)
    check("① 식 줄 없는 CurveFunction 뒤 CurveFunction: 74 가 제 번호·제 식(3x)으로(예전엔 73 이 74 의 식을 가져감)",
          rc == 0 and sorted(cv) == [74] and cv[74] == (fx, [3 * x for x in fx]), f"rc={rc} {cv} " + log[-600:])

    # ② 빠지는 CurveFunction 블록이 `*` 줄에서 끝남 — 예전엔 continue 로 그 줄(다음 절 머리)을 버려 다음 절을 삼켰다
    rc, got, log = a98_run("fn_drop_material", f"*Define\nCurveFunction,51,{HEAD}\nx,0,0.5,2\n*Material\nmat.txt\n*End\n")
    check("② 식 줄 없는 CurveFunction 뒤 *Material: rc 0 · 재료 MID 1 이 읽힘(예전엔 *Material 절을 삼킴)",
          rc == 0 and got is not None and got["mids"] == [1], f"rc={rc} {got and got['mids']} " + log[-600:])
    check("  커브 51 은 ⚠️ 와 함께 빠짐(동작 그대로)",
          got is not None and got["curves"] == [] and "Warning : DEFINE_CURVE_FUNCTION LCID 51" in log, log[-600:])
    rc, got, log = a98_run("fn_drop_translation", f"*Define\nCurveFunction,52,{HEAD}\nk,2\n*Translation,5.0,6.0,7.0\n"
                                                  f"*Define\nCurve,53,{HEAD}\n0,0\n1,5\n*End\n")
    check("② 기준 줄 없는 CurveFunction 뒤 *Translation: 원점 (5,6,7) · 그 뒤 *Define 의 커브 53 도 읽힘",
          rc == 0 and got is not None and got["origin"] == [5.0, 6.0, 7.0] and sorted(a98_curves(got)) == [53],
          f"rc={rc} {got} " + log[-600:])

    # 옛 입력이 바르게 쓴 경우 — 커브·출력 그대로(시험이 기대값을 직접 센다)
    good = (f"# 바르게 쓴 옛 입력\n*Define\nCurve,61,{HEAD}\n0.0,0.0\n0.5,1.0\n$\nCurve,62,{HEAD}\n0,0\n1,1\n"
            f"$ 다음은 식 곡선\nCurveFunction,63,{HEAD}\nE,2.5\nx,0,0.5,2\n{{E}}*{{x}}\nCurveFunction,64,{HEAD}\n"
            f"x,0,0.5,2\nmin({{x}},1.0)\nCurve,65,{HEAD}\n0,1\n2,3\n*Material\nmat.txt\n*End\n")
    rc, got, log = a98_run("good_old", good)
    want = [[61, 0, [0.0, 0.5], [0.0, 1.0]], [62, 0, [0.0, 1.0], [0.0, 1.0]], [63, 0, fx, [2.5 * x for x in fx]],
            [64, 0, fx, [min(x, 1.0) for x in fx]], [65, 0, [0.0, 2.0], [1.0, 3.0]]]
    check("옛 꼴(`$` 구분 줄·식 줄로 끝·`*` 줄로 끝): rc 0 · 커브 다섯이 차례·값 그대로 · 재료 MID 1",
          rc == 0 and got is not None and got["curves"] == want and got["mids"] == [1], f"rc={rc} {got} " + log[-800:])
    check("  경고·오류 줄 없음", rc == 0 and "Warning" not in log and "Error" not in log, log[-800:])
    head = "%10d%10d%10s%10s%10s%10s%10d%10d" % (61, 0, "1.000", "1.000", "0.000", "0.000", 0, 0)
    kw = (got or {}).get("keyword", "").splitlines()
    check("  *DEFINE_CURVE 출력: 커브 다섯·머리 줄 80칸·점 20칸 두 칸(커브 61 머리·점)",
          kw.count("*DEFINE_CURVE") == 5 and kw[1:4] == [head, "%20.13e%20.13e" % (0.0, 0.0),
                                                      "%20.13e%20.13e" % (0.5, 1.0)], str(kw[:6]))


# ---------------------------------------------------------------- A71 (a) KooElement PYRAMID5
# gmsh 가 쓴 MSH 4.1 — 육면체 하나(1~8)·그 위 각뿔 하나(밑면 5 6 7 8, 꼭짓점 9)·사면체 하나·면 사각형 둘(2차원, dim 3 읽기에선 뺀다)
A71A_MSH = """$MeshFormat
4.1 0 8
$EndMeshFormat
$Nodes
2 10 1 10
2 1 0 0
3 1 0 10
1
2
3
4
5
6
7
8
9
10
0 0 0
1 0 0
1 1 0
0 1 0
0 0 1
1 0 1
1 1 1
0 1 1
0.5 0.5 1.5
0.5 -0.3 1.6
$EndNodes
$Elements
4 5 1 5
2 1 3 2
4 1 4 3 2
5 1 2 6 5
3 1 4 1
3 5 6 9 10
3 1 5 1
1 1 2 3 4 5 6 7 8
3 1 7 1
2 5 6 7 8 9
$EndElements
"""
A71A_CHILD = r"""
import io, json, sys
sys.path.insert(0, sys.argv[1])
import numpy as np
from KooCAEManager.KooNode import NodeManager
from KooCAEManager.KooElement import ElementManager, penta_shape
from KooCAEManager.KooMeshImporter import KooMSHImporter
out = {}
nm = NodeManager()
em = ElementManager(nm)
imp = KooMSHImporter(nm, em)
imp.import_msh_file(sys.argv[2])
imp.UpdateManager(0, 0, 3)
out["types"] = {str(k): e.type for k, e in em.elements.items()}
out["conn"] = {str(k): [n.id for n in e.nodes] for k, e in em.elements.items()}
out["n_linear"] = em.GetNumberofLinearSolidElements()
out["kw"] = em.WritetoDynaKeywordSolid(7, 0, 0)
s = io.StringIO()
em.WriteStreamDynaKeywordSolid(s, 7, 0, 0)
out["kw_stream"] = s.getvalue()
# 각뿔 면 다섯이 모두 바깥을 보는가(뉴얼 법선 · (면 중심 - 요소 중심) > 0)
pyr = [e for e in em.elements.values() if e.type == "PYRAMID5"]
if pyr:
    P = {n.id: np.array([n.x, n.y, n.z]) for n in pyr[0].nodes}
    c = np.mean(list(P.values()), axis=0)
    signs = []
    for f in pyr[0].GetBoundaries():
        pts = [P[i] for i in f]
        nrm = sum(np.cross(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))
        signs.append(float(np.dot(nrm, np.mean(pts, axis=0) - c)))
    out["faces"] = [len(f) for f in pyr[0].GetBoundaries()]
    out["face_signs"] = signs
# 각뿔만 있는 매니저도 *ELEMENT_SOLID 머리를 쓴다(1차 솔리드 수에 든다)
nm2 = NodeManager()
for xyz in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0.5, 0.5, 0.5)):
    nm2.CreateNode(*xyz)
em2 = ElementManager(nm2)
try:
    em2.CreatePyramidLinearElement(*[nm2.FindNodefromID(i) for i in range(1, 6)])
    out["kw_only"] = em2.WritetoDynaKeywordSolid(3, 100, 1000)
except AttributeError as e:
    out["kw_only"] = repr(e)
# KMM 리더의 각뿔 판정은 그대로 — 덱 각뿔(N5 = N6 = N7 = N8)은 퇴화 육면체(R3 결정)
out["deck_pyramid"] = list(penta_shape([21, 22, 23, 24, 25, 25, 25, 25]) or [])
print("RESULT " + json.dumps(out))
"""


def a71a():
    print("[A71a] KooElement PYRAMID5 — gmsh 각뿔을 읽고 R16 꼴로 쓴다, KMM 덱 각뿔 읽기는 그대로")
    d = BASE / "a71a"
    d.mkdir()
    (d / "mixed.msh").write_text(A71A_MSH)
    rc, got, log = child(A71A_CHILD, d / "mixed.msh")
    check("자식 rc 0 · 결과 있음", rc == 0 and got is not None, log[-1500:])
    if not got:
        return
    check("MSH 3차원 요소 셋 모두 — 사면체 3·육면체 1·각뿔 2(예전엔 5절점 갈래가 없어 각뿔이 알림 없이 빠짐)",
          got["types"] == {"3": "TETRA4", "1": "HEXA8", "2": "PYRAMID5"}, str(got["types"]))
    check("  각뿔 절점 차례 그대로(밑면 5 6 7 8, 꼭짓점 9) · 1차 솔리드 수 3",
          got["conn"].get("2") == [5, 6, 7, 8, 9] and got["n_linear"] == 3, f"{got['conn']} {got['n_linear']}")
    check("  각뿔 면: 사각형 하나·삼각형 넷, 다섯 모두 바깥을 봄",
          got.get("faces") == [4, 3, 3, 3, 3] and all(s > 0 for s in got.get("face_signs", [0])), str(got.get("face_signs")))
    want = "*ELEMENT_SOLID\n" + "".join("".join("%8d" % v for v in row) + "\n" for row in (
        (3, 7, 5, 6, 9, 10, 10, 10, 10, 10), (1, 7, 1, 2, 3, 4, 5, 6, 7, 8), (2, 7, 5, 6, 7, 8, 9, 9, 9, 9)))
    check("  *ELEMENT_SOLID — 각뿔은 R16 꼴 N1 N2 N3 N4 N5 N5 N5 N5, 사면체·육면체 줄은 예전 꼴",
          got["kw"] == want, f"{got['kw']!r} != {want!r}")
    check("  흐름 기록기(WriteStream…)도 같은 글", got["kw_stream"] == want, repr(got["kw_stream"]))
    want_only = "*ELEMENT_SOLID\n" + "".join("%8d" % v for v in (1001, 3, 101, 102, 103, 104, 105, 105, 105, 105)) + "\n"
    check("  각뿔만 있는 매니저: *ELEMENT_SOLID 머리 + 각뿔 줄(번호 더하기 그대로)", got["kw_only"] == want_only,
          repr(got["kw_only"]))
    check("  KMM 덱 각뿔 판정 그대로 — 퇴화 육면체 8칸(R3 결정 유지)",
          got["deck_pyramid"] == ["HEXA8", [21, 22, 23, 24, 25, 25, 25, 25], None], str(got["deck_pyramid"]))


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    a98()
    a71a()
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
