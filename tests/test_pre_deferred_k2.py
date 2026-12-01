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
  [A71b] AIRMESH Phase 5 mesh.mode = "hex_core" — 헥사 코어 + 피라미드 전이 + 사면체 버퍼(PLAN §8). 시험이 .msh 를 다시 읽어 면 해시
        정합·요소 체적 합(속 빈 상자는 해석값 39656 정확)·꼴·물리그룹을 직접 센다(판정기는 아는 불량 — 사면체·육면체 하나 뺀 것을 잡는다).
        패딩 미달·단계 실패는 fallback_to_tetra(기본)로 순수 tetra 와 바이트 같은 산출, false 면 E_HEX_CORE. 매니폴드 수리
        (꼭짓점 핀치·각뿔 모래시계·코어 섬)는 합성 코어로 — 수리 전엔 스킨 판정이 실패하고, 무작위 200 개는 수리 뒤 늘 닫힌 매니폴드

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


# ---------------------------------------------------------------- A71 (b) AIRMESH hex_core
A71B_COMMON = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import gmsh
import numpy as np
WD = sys.argv[2]


def make_step(path, builder):
    gmsh.initialize(readConfigFiles=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("gen")
        builder(gmsh.model.occ)
        gmsh.model.occ.synchronize()
        gmsh.write(path)
    finally:
        gmsh.finalize()


def run(name, cfg):
    from KooAirMesh.AirMeshGenerator import run_from_config
    d = os.path.join(WD, name)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "airmesh.json")
    json.dump(cfg, open(p, "w"))
    cwd = os.getcwd()
    os.chdir(d)
    try:
        run_from_config(p)
    finally:
        os.chdir(cwd)
    rp = os.path.join(d, "airmesh_report.json")
    return d, (json.load(open(rp)) if os.path.exists(rp) else None)
"""

# 시험이 직접 세는 판정 — 모듈의 게이트를 믿지 않고 .msh 를 읽어 면 해시·체적·꼴을 다시 센다
A71B_RUN = A71B_COMMON + r"""
HEX6 = ((0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6))


def tetvol(X, t):
    a, b, c, d = (X[t[:, k]] for k in range(4))
    return np.einsum("ij,ij->i", np.cross(b - a, c - a), d - a) / 6.0


def read_msh(path):
    gmsh.initialize(readConfigFiles=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.open(path)
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        pos = np.full(int(tags.max()) + 1, -1)
        pos[tags] = np.arange(len(tags))
        X = xyz.reshape(-1, 3)
        el = {}
        for et, _, en in zip(*gmsh.model.mesh.getElements(3)):
            nn = gmsh.model.mesh.getElementProperties(et)[3]
            el[int(et)] = pos[np.asarray(en, np.int64).reshape(-1, nn)]
        groups = {}
        for dim, ptag in gmsh.model.getPhysicalGroups():
            name = gmsh.model.getPhysicalName(dim, ptag)
            types = {}
            for ent in gmsh.model.getEntitiesForPhysicalGroup(dim, ptag):
                for et, _, en in zip(*gmsh.model.mesh.getElements(dim, ent)):
                    nn = gmsh.model.mesh.getElementProperties(et)[3]
                    types.setdefault(int(et), []).append(pos[np.asarray(en, np.int64).reshape(-1, nn)])
            groups[name] = {"dim": dim, "types": {k: np.vstack(v) for k, v in types.items()}}
        return X, el, groups
    finally:
        gmsh.finalize()


def faces(el):
    hexf = ((0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7))
    H, P, T = el.get(5, np.zeros((0, 8), int)), el.get(7, np.zeros((0, 5), int)), el.get(4, np.zeros((0, 4), int))
    q = np.vstack([H[:, list(f)] for f in hexf] + [P[:, [0, 1, 2, 3]]])
    t = np.vstack([P[:, [a, b, 4]] for a, b in ((0, 1), (1, 2), (2, 3), (3, 0))]
                  + [T[:, list(f)] for f in ((0, 1, 2), (0, 1, 3), (1, 2, 3), (0, 2, 3))])
    return np.sort(q, axis=1), np.sort(t, axis=1)


def conformal(el, bq, bt):
    # 면마다 요소 둘(내부) 또는 하나(경계), 경계 면 = 박스 사각형 + 공동 삼각형 정확히
    out = []
    for f, b in zip(faces(el), (bq, bt)):
        u, c = np.unique(f, axis=0, return_counts=True)
        want = np.unique(np.sort(b, axis=1), axis=0)
        out.append(bool(c.max() <= 2 and np.array_equal(u[c == 1], want)))
    return all(out)


def volume(X, el):
    v = 0.0
    neg = 0
    for et, conn in el.items():
        if et == 4:
            vv = tetvol(X, conn)
        elif et == 7:
            vv = tetvol(X, conn[:, [0, 1, 2, 4]]) + tetvol(X, conn[:, [0, 2, 3, 4]])
        else:
            vv = sum(tetvol(X, conn[:, list(t)]) for t in HEX6)
        neg += int((vv <= 0).sum())
        v += float(vv.sum())
    return v, neg


out = {}
step_h = os.path.join(WD, "hollow.step")
make_step(step_h, lambda o: o.cut([(3, o.addBox(0, 0, 0, 20, 20, 20))], [(3, o.addBox(5, 5, 5, 10, 10, 10))]))
step_s = os.path.join(WD, "sphere.step")
make_step(step_s, lambda o: o.addSphere(0, 0, 0, 5))
step_t = os.path.join(WD, "two.step")
make_step(step_t, lambda o: (o.addSphere(0, 0, 0, 8), o.addBox(30, -5, -5, 10, 10, 10)))
# 속 빈 상자: 솔리드 20³ − 10³ = 7000(평면이라 이산 = 해석). 박스는 리포트의 padded(OCC bbox 가 ~1e-7 부푼 값)로 센다
cases = {"hollow": (step_h, 2.0, 8.0, 7000.0), "sphere": (step_s, 1.0, 5.0, None), "two": (step_t, 3.0, 12.0, None)}
for name, (step, h, pad, solid) in cases.items():
    d, rep = run(name, {"airmesh_version": 1, "input_step": step, "mesh_size": h, "padding": pad,
                        "mesh": {"mode": "hex_core", "fallback_to_tetra": False}})
    r = {"status": rep and rep["status"], "error": rep and rep.get("error")}
    if rep and rep["status"] == "ok":
        X, el, groups = read_msh(os.path.join(d, "airmesh_air.msh"))
        bq = groups.get("outer_box", {}).get("types", {}).get(3, np.zeros((0, 4), int))
        bt = groups.get("cavity", {}).get("types", {}).get(2, np.zeros((0, 3), int))
        v, neg = volume(X, el)
        hc = rep["hex_core"]
        bmin, bmax = (np.array(p) for p in rep["bbox"]["padded"])
        exact = float(np.prod(bmax - bmin)) - solid if solid is not None else None
        bad = dict(el)
        bad[4] = el[4][:-1]                          # 아는 불량: 사면체 하나를 뺀다
        bad_hex = dict(el)
        bad_hex[5] = el[5][1:]                       # 아는 불량: 육면체 하나를 뺀다
        from KooCAEManager.KooNode import NodeManager
        from KooCAEManager.KooElement import ElementManager
        from KooCAEManager.KooMeshImporter import KooMSHImporter
        nm = NodeManager()
        em = ElementManager(nm)
        imp = KooMSHImporter(nm, em)
        imp.import_msh_file(os.path.join(d, "airmesh_air.msh"))
        imp.UpdateManager(0, 0, 3)
        kinds = {}
        for e in em.elements.values():
            kinds[e.type] = kinds.get(e.type, 0) + 1
        r.update({
            "mode": rep["mesh"].get("mode"), "hc_status": hc.get("status"),
            "n": [rep["mesh"].get("n_hexahedra"), rep["mesh"].get("n_pyramids"), rep["mesh"]["n_tets"]],
            "msh_n": [len(el.get(5, [])), len(el.get(7, [])), len(el.get(4, []))],
            "msh_types": sorted(el), "groups": {k: [g["dim"], sorted(g["types"])] for k, g in groups.items()},
            "conformal": conformal(el, bq, bt), "conformal_bad_tet": conformal(bad, bq, bt),
            "volume": v, "volume_bad_hex": volume(X, bad_hex)[0], "neg": neg, "exact": exact,
            "air_stl": rep["volumes"]["air_discrete"], "watertight": rep["stl"]["air"]["watertight"],
            "vs_expected": rep["volumes"].get("air_discrete_vs_expected_pct"),
            "inverted": rep["mesh"]["quality"]["minSICN"]["n_inverted"],
            "gamma_min": rep["mesh"]["quality"]["gamma"]["min"], "by_type": sorted(rep["mesh"]["quality"].get("by_type", {})),
            "gate_rel": hc["gates"]["volume"]["rel_error"], "regions": [hc["n_buffer_regions"], hc["n_void_regions"]],
            "kinds": kinds, "warnings": rep["warnings"]})
    out[name] = r
print("RESULT " + json.dumps(out))
"""


def a71b_cases():
    d = BASE / "a71b_run"
    d.mkdir()
    rc, got, log = child(A71B_RUN, d, timeout=900)
    check("[A71b] hex_core 실행 자식 rc 0 · 결과 있음(예전 코드는 mesh.mode 가 tetra 만이라 E_CONFIG)", rc == 0 and got is not None,
          log[-1500:])
    if not got:
        return
    for name, r in got.items():
        ok = r["status"] == "ok"
        check(f"[A71b] {name}: status ok · mesh.mode hex_core · hex_core.status ok(예전엔 E_CONFIG)",
              ok and r.get("mode") == "hex_core" and r.get("hc_status") == "ok", str({k: r.get(k) for k in ("status", "error")}))
        if not ok:
            continue
        check(f"  {name}: .msh 3차원 꼴 = 사면체·육면체·피라미드, 수 = 리포트 {r['n']}",
              r["msh_types"] == [4, 5, 7] and r["msh_n"] == r["n"] and min(r["n"]) > 0, f"{r['msh_types']} {r['msh_n']}")
        check(f"  {name}: 물리그룹 air_volume(3D)·cavity(삼각형만)·outer_box(사각형만)",
              r["groups"] == {"air_volume": [3, [4, 5, 7]], "cavity": [2, [2]], "outer_box": [2, [3]]}, str(r["groups"]))
        check(f"  {name}: 면 해시 정합(시험이 다시 셈) — 내부 면 둘, 경계 면 = 박스 사각형 + 공동 삼각형", r["conformal"])
        check(f"  {name}: 판정기가 아는 불량(사면체 하나 뺌)을 잡는다", r["conformal_bad_tet"] is False)
        exp = r["exact"] if r["exact"] is not None else r["air_stl"]
        tol = 1e-9 if r["exact"] is not None else 1e-6          # 해석값(박스 − 7000) 또는 STL 체적(float32)
        check(f"  {name}: 요소 체적 합(시험이 다시 셈) = 공기 체적 {exp:.6f}(상대 {tol:g}{', 해석값' if r['exact'] else ''}) "
              "· 부피 0 이하 요소 없음",
              abs(r["volume"] - exp) <= tol * exp and r["neg"] == 0, f"{r['volume']!r} vs {exp!r} neg={r['neg']}")
        check(f"  {name}: 판정기가 아는 불량(육면체 하나 뺌)을 체적으로 잡는다", abs(r["volume_bad_hex"] - exp) > tol * exp)
        check(f"  {name}: air.stl 수밀 · 이산 체적 오차 0.5% 안 · 역요소 0 · 모듈 게이트 체적 상대 1e-9 안",
              r["watertight"] and abs(r["vs_expected"]) < 0.5 and r["inverted"] == 0 and r["gate_rel"] <= 1e-9, str(r))
        check(f"  {name}: 품질 gamma 는 사면체만(0 아님) · 꼴별 minSICN", (r["gamma_min"] or 0) > 0
              and r["by_type"] == ["Hexahedron 8", "Pyramid 5", "Tetrahedron 4"], f"{r['gamma_min']} {r['by_type']}")
        check(f"  {name}: KooMSHImporter(A71a)가 HEXA8·PYRAMID5·TETRA4 를 리포트 수대로 읽는다",
              r["kinds"] == {"HEXA8": r["n"][0], "PYRAMID5": r["n"][1], "TETRA4": r["n"][2]}, str(r["kinds"]))
        check(f"  {name}: 경고 없음", r["warnings"] == [], str(r["warnings"]))
    if got.get("hollow", {}).get("status") == "ok":
        check("[A71b] hollow: 버퍼 영역 1 · 보이드 영역 1(속 빈 상자의 안 공기는 사면체만)", got["hollow"]["regions"] == [1, 1],
              str(got["hollow"]["regions"]))


# 폴백·설정 — 폴백 산출은 순수 tetra(delaunay — 실행마다 같다) 산출과 바이트 같다
A71B_FALLBACK = A71B_COMMON + r"""
import filecmp
from KooAirMesh import AirMeshHexCore as HC
step = sys.argv[3]
out = {}
base = {"airmesh_version": 1, "input_step": step, "mesh_size": 4.0, "padding": 15.0, "mesh": {"algorithm3d": "delaunay"}}
d0, r0 = run("tetra", base)


def same(d):
    return {f: filecmp.cmp(os.path.join(d0, f), os.path.join(d, f), shallow=False)
            for f in ("airmesh_air.msh", "airmesh_air.stl", "airmesh_cavity.stl", "airmesh_outer_box.stl")}


def hexcfg(**mesh):
    c = json.loads(json.dumps(base))
    c["mesh"].update({"mode": "hex_core"}, **mesh)
    return c


d1, r1 = run("fb_padding", hexcfg())
out["fb_padding"] = {"status": r1["status"], "mode": r1["mesh"].get("mode"), "hex_core": r1.get("hex_core"),
                     "warnings": r1["warnings"], "same": same(d1)}
d2, r2 = run("nofb", hexcfg(fallback_to_tetra=False))
out["nofb"] = {"status": r2["status"], "error": r2.get("error"), "hex_core": r2.get("hex_core"),
               "stl": os.path.exists(os.path.join(d2, "airmesh_air.stl"))}
orig = HC._mesh_buffer
HC._mesh_buffer = lambda *a, **k: (_ for _ in ()).throw(HC.HexCoreInfeasible("E_HEX_BUFFER", "주입한 실패"))
try:
    d3, r3 = run("fb_buffer", hexcfg(buffer_layers=1))
finally:
    HC._mesh_buffer = orig
out["fb_buffer"] = {"status": r3["status"], "mode": r3["mesh"].get("mode"), "hex_core": r3.get("hex_core"), "same": same(d3)}
from KooAirMesh.AirMeshGenerator import load_config
cfgs = {}
for key, mesh in (("typo", {"mode": "hexcore"}), ("bl0", {"mode": "hex_core", "buffer_layers": 0}),
                  ("blbool", {"mode": "hex_core", "buffer_layers": True}), ("fbstr", {"mode": "hex_core", "fallback_to_tetra": "yes"}),
                  ("ok", {"mode": "hex_core", "buffer_layers": 3, "fallback_to_tetra": False})):
    p = os.path.join(WD, key + ".json")
    json.dump({"airmesh_version": 1, "input_step": step, "mesh_size": 4.0, "mesh": mesh}, open(p, "w"))
    cfg, errors, warnings = load_config(p)
    cfgs[key] = {"errors": errors, "warnings": warnings, "mesh": cfg and cfg["mesh"]}
out["cfg"] = cfgs
print("RESULT " + json.dumps(out, ensure_ascii=False))
"""


def a71b_fallback():
    d = BASE / "a71b_fb"
    d.mkdir()
    golden = ROOT / "Examples" / "automatedmodeller" / "airmesh_sphere" / "sphere_cyl.stp"
    rc, got, log = child(A71B_FALLBACK, d, golden, timeout=900)
    check("[A71b] 폴백·설정 자식 rc 0 · 결과 있음", rc == 0 and got is not None, log[-1500:])
    if not got:
        return
    f = got["fb_padding"]
    check("[A71b] 패딩 미달(15 < (2+2)·4) + fallback_to_tetra 기본: status ok · mode tetra · hex_core fallback E_HEX_PADDING · ⚠️",
          f["status"] == "ok" and f["mode"] == "tetra" and (f["hex_core"] or {}).get("status") == "fallback"
          and (f["hex_core"] or {}).get("code") == "E_HEX_PADDING" and any("tetra 로 폴백" in w for w in f["warnings"]), str(f))
    check("  폴백 산출(msh·STL 셋)이 순수 tetra 와 바이트 같다", all(f["same"].values()), str(f["same"]))
    n = got["nofb"]
    check("[A71b] fallback_to_tetra false: status failed · E_HEX_CORE · 산출 없음",
          n["status"] == "failed" and (n["error"] or {}).get("code") == "E_HEX_CORE" and not n["stl"], str(n))
    b = got["fb_buffer"]
    check("[A71b] 2D 메시 뒤 버퍼 단계 실패(주입): 폴백 mode tetra · 산출이 순수 tetra 와 바이트 같다(2D 메시를 비우고 다시 한다)",
          b["status"] == "ok" and b["mode"] == "tetra" and (b["hex_core"] or {}).get("code") == "E_HEX_BUFFER"
          and all(b["same"].values()), str(b))
    c = got["cfg"]
    check("[A71b] 설정: mode 오타·buffer_layers 0·true·fallback_to_tetra 글자 → 오류, 바른 hex_core 설정은 오류 없음",
          all(c[k]["errors"] for k in ("typo", "bl0", "blbool", "fbstr")) and c["ok"]["errors"] == []
          and c["ok"]["mesh"]["buffer_layers"] == 3 and c["ok"]["mesh"]["fallback_to_tetra"] is False,
          json.dumps(c, ensure_ascii=False)[:1500])


# 수리·스킨 판정 단위 시험(합성 코어 — gmsh 없음)
A71B_UNIT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import numpy as np
from KooAirMesh import AirMeshHexCore as HC
out = {}


def skin_ok(core):
    g = [np.arange(k + 1, dtype=float) for k in core.shape]
    fm = HC._build_core_mesh(core, g)
    try:
        HC._assert_closed_manifold(fm["skin"], "스킨")
        return True
    except HC.HexCoreInfeasible as e:
        return e.code


# 꼭짓점으로만 맞닿는 코어 둘(C2) — 꼭짓점 (3,3,3) 둘레 여덟 칸 중 (2,2,2)·(3,3,3) 만 코어
c2 = np.ones((7, 7, 7), bool)
c2[2:4, 2:4, 2:4] = False
c2[2, 2, 2] = c2[3, 3, 3] = True
# 맞은편 두 면만 코어인 제거 칸(각뿔 모래시계) — 1×3×3 판을 빼고 가운데 칸은 ±x 만 코어
hg = np.ones((7, 7, 7), bool)
hg[3, 2:5, 2:5] = False
# 벽과 6-연결이 끊긴 코어 섬 — 속 빈 껍질 안의 코어 한 덩이
isl = np.ones((9, 9, 9), bool)
isl[2:7, 2:7, 2:7] = False
isl[4, 4, 4] = True
for name, core in (("c2", c2), ("hourglass", hg), ("island", isl)):
    fixed, rep = HC._repair(core)
    out[name] = {"before": skin_ok(core) if name != "island" else None, "after": skin_ok(fixed), "rep": rep,
                 "monotone": bool(not (fixed & ~core).any()), "removed": int((core & ~fixed).sum())}
# 무작위 코어 200 개 — 수리 뒤 스킨은 늘 닫힌 매니폴드(꼭짓점 부채꼴 하나), 덩어리마다 구멍(부호 음수), 벽 칸은 그대로
rng = np.random.default_rng(20261201)
fuzz = {"ok": 0, "bad": [], "repaired": 0}
for trial in range(200):
    n = rng.integers(6, 13, size=3)
    core = np.ones(n, bool)
    inner = np.zeros(n, bool)
    inner[1:-1, 1:-1, 1:-1] = True
    I, J, K = np.indices(n)
    for _ in range(rng.integers(1, 5)):
        c = [rng.integers(1, k - 1) for k in n]
        r = rng.uniform(0.5, 3.0)
        core &= ~((((I - c[0]) ** 2 + (J - c[1]) ** 2 + (K - c[2]) ** 2) <= r * r) & inner)
    core &= ~((rng.random(n) < rng.uniform(0.0, 0.25)) & inner)
    fixed, rep = HC._repair(core)
    fuzz["repaired"] += int(bool(rep["islands"] or rep["apex"] or rep["vertex"]))
    g = [np.arange(k + 1, dtype=float) for k in n]
    fm = HC._build_core_mesh(fixed, g)
    good = bool(fixed[~inner].all()) and not (fixed & ~core).any() and skin_ok(fixed) is True
    if good and len(fm["skin"]):
        lab, bad = HC._components(fm["skin"])
        good = bad == 0 and all(HC._signed_volume(fm["xyz"], fm["skin"][lab == k]) < 0 for k in range(lab.max() + 1))
    if good:
        fuzz["ok"] += 1
    else:
        fuzz["bad"].append(trial)
out["fuzz"] = fuzz
out["bad_vertex_configs"] = int(HC._BAD_VERTEX.sum())
print("RESULT " + json.dumps(out, ensure_ascii=False))
"""


def a71b_unit():
    rc, got, log = child(A71B_UNIT, timeout=600)
    check("[A71b] 수리 단위 자식 rc 0 · 결과 있음", rc == 0 and got is not None, log[-1500:])
    if not got:
        return
    check("[A71b] 격자 꼭짓점 핀치 표 — 나쁜 배치 10(꼭짓점으로만 맞닿는 둘 4 + 모서리로 엇갈린 쌍 6)", got["bad_vertex_configs"] == 10,
          str(got["bad_vertex_configs"]))
    for name, why in (("c2", "꼭짓점으로만 맞닿는 코어 둘"), ("hourglass", "맞은편 두 면만 코어인 제거 칸")):
        r = got[name]
        check(f"[A71b] {why}: 수리 전 스킨 판정이 핀치로 실패(E_HEX_SKIN) → 수리 뒤 닫힌 매니폴드 · 코어만 뺌",
              r["before"] == "E_HEX_SKIN" and r["after"] is True and r["monotone"] and r["removed"] >= 1, str(r))
    r = got["island"]
    check("[A71b] 벽과 끊긴 코어 섬: 수리가 섬을 뺀다(섬 1칸) · 뒤 스킨 닫힌 매니폴드",
          r["rep"]["islands"] == 1 and r["after"] is True and r["monotone"], str(r))
    f = got["fuzz"]
    check(f"[A71b] 무작위 코어 200 — 수리 뒤 스킨 모두 닫힌 매니폴드·구멍만·벽 칸 그대로(수리 {f['repaired']}건)",
          f["ok"] == 200 and f["repaired"] > 0, str(f))


def a71b_cli():
    """실제 진입점 — KooAutomatedModeller.py AIRMESH 로 hex_core 설정 하나."""
    d = BASE / "a71b_cli"
    d.mkdir()
    golden = ROOT / "Examples" / "automatedmodeller" / "airmesh_sphere" / "sphere_cyl.stp"
    shutil.copy(golden, d)
    (d / "hex.json").write_text(json.dumps({"airmesh_version": 1, "input_step": "sphere_cyl.stp", "mesh_size": 4.0,
                                            "padding": 20.0, "mesh": {"mode": "hex_core"}}))
    r = subprocess.run([PY, "KooAutomatedModeller.py", "AIRMESH", "hex.json", str(d)], cwd=GEN, capture_output=True,
                       text=True, timeout=600)
    rep = json.loads((d / "hex_report.json").read_text()) if (d / "hex_report.json").exists() else {}
    check("[A71b] KAM AIRMESH 진입점: rc 0 · 'Complete AIRMESH' · 헥사 코어 줄 · report mode hex_core",
          r.returncode == 0 and "Complete AIRMESH" in r.stdout and "[AIRMESH] 헥사 코어" in r.stdout
          and rep.get("mesh", {}).get("mode") == "hex_core", (r.stdout + r.stderr)[-1500:])


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    a98()
    a71a()
    print("[A71b] AIRMESH hex_core — 헥사 코어 + 피라미드 전이 + 사면체 버퍼, 폴백, 수리")
    a71b_unit()
    a71b_cases()
    a71b_fallback()
    a71b_cli()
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
