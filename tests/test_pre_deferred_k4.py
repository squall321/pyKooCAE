#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K4(KAM 남은 결함 — crackbox 무한 루프·Tetra 원통 경로·AIRMESH 거짓 경고·delaunay segfault) 항목을 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K4 — KooAutomatedModeller(KAM) 남은 결함.

  [A121] PKG CrackBox 블록 — EndCrackBox 를 찾을 때까지 f.readline() 을 돌아, EndCrackBox 없이 파일이 끝나면 "" 를 끝없이 읽었다
        (무한 루프 — KAM 이 멈춤). → 파일 끝이면 블록을 끝낸다. 블록 안이 균열 줄(VCrack)·빈 줄·주석뿐이면 ⚠️ 와 함께 읽은 균열로
        만들고, 그 밖의 줄(뒤 도형·절 — EndCrackBox 를 빠뜨려 블록이 삼킨 것)이 있었으면 그 줄을 짚고 🔴 종료 코드 1.
        EndCrackBox 로 끝나는 옛 꼴(마지막 줄에 줄바꿈이 없는 꼴 포함)은 예전 그대로. 시험은 자식 프로세스 + 시간 제한으로 돈다
  [A124] PKG Defined 층 Tetra 원통 — PackageLayer.GenerateCylinderShapes 의 Tetra 갈래가 메시 관리자에 SetPath·SetName 을 주지 않아
        Windows 기본 경로 `.\` 를 썼다: 작업 폴더에 `.\` 폴더가 생기고 gmsh 가 .geo 옆에서 `.\/.\/temp.brep` 을 찾다 실패(종료 코드 1).
        내보낸 `_mesh` PKG(SolderJoint 층 Tetra + 솔더볼 원통)가 모두 이 꼴이다 → 다른 꼴처럼 메시 폴더·`<층>_CylinderMesh<번호>`.
        판정은 시험이 덱을 직접 읽어 — 원통 파트 수·사면체·MID, 층 본체 + 원통 부피 = 층 상자(상대 1e-9), 실제 내보낸 파일(원통 103)도
  [A122] AIRMESH 이산 기대값(P2) — `air_expected_discrete = |outer_box| − |cavity 부호 체적|` 이 gmsh 가 쓴 그대로의 cavity.stl 을 써,
        셸 부호·셸 안 감김이 엇갈린 실제 ECAD 에서 −1.9% 「이산 공기체적 불일치」 거짓 경고(air.stl·.msh 는 맞다) → 셸마다 바깥 법선
        |부피| 를 air.stl 방향 보정과 같은 깊이 홀짝(감김수)으로. 판정은 시험이 만든 cavity.stl(해석값 6584 — 보이드·보이드 안 솔리드
        포함)과 실제 ECAD(.msh 사면체 합), 예전 셈을 아는 불량으로 잡는지. 고르게 쓴 cavity 는 예전 값 그대로
  [A123] hex_core + algorithm3d delaunay — 꼭짓점으로만 맞닿은 솔리드 둘이면 두 공동 셸이 절점 하나를 함께 써 버퍼 사면체화(gmsh
        이산 면)에서 gmsh 가 죽었다(segfault — 리포트·폴백 없음, 기본 hxt 는 PLC 오류 뒤 폴백 tetra 가 3D 요소 0 이라 E_INTERNAL)
        → gmsh 를 부르기 전에 함께 쓰는 절점을 알아보고 E_HEX_SURFACE 로 폴백 규칙(fallback_to_tetra)에. 실행은 설정마다 자식 프로세스

실행: venv312/bin/python tests/test_pre_deferred_k4.py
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
BASE = Path(tempfile.mkdtemp(prefix="k4_"))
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


A108_MAT = ("**Material,1\n*MAT_ELASTIC_TITLE\nSteel\n$$     MID        RO         E        PR\n"
            "         1    7800.02.10000E11      0.30\n**End\n")


# ---------------------------------------------------------------- A121
A121_CHILD = r"""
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
layers = [{"cls": type(l).__name__, "crack": getattr(l, "boxCrackList", None), "crack_psid": getattr(l, "boxCrackpsidList", None),
           "box": getattr(l, "boxList", None)} for l in p.layerList]
print("RESULT " + json.dumps({"exit": code, "layers": layers, "mats": sorted(int(m) for m in p.materialManager.materials),
                              "log": buf.getvalue()}, ensure_ascii=False, default=str))
"""
A121_HEAD = ("*Layer,Board\nLocation,0,0,0\nThickness,0.15\nCrackBox,0.0,0.0,1.0,0.8\n"
             "VCrack,0.0,0.0,30.0,0.01,0.01,10\nVCrack,0.3,0.0,90.0,0.01,0.01,10\n")
A121_TAIL = "Box,0.5,0.5,0.2,0.2\n*Material\nmat.txt\n*End\n"
A121_CRACKS = [["VCrack", 0.0, 0.0, 30.0, 0.01, 0.01, 10.0], ["VCrack", 0.3, 0.0, 90.0, 0.01, 0.01, 10.0]]
A121_CRACKBOX = [0.0, 0.0, 1.0, 0.8, A121_CRACKS, -1]


def a121_run(d, name, text):
    (d / name).write_text(text)
    return child(A121_CHILD, d / name, timeout=90, cwd=d)


def a121():
    print("[A121] PKG CrackBox 블록 — EndCrackBox 없이 파일이 끝나면 무한 루프였다")
    d = BASE / "a121"
    d.mkdir()
    (d / "mat.txt").write_text(A108_MAT)
    # 옛 꼴(EndCrackBox 로 끝남) — 고치기 전에도 같아야 한다
    for name, text, why in (("ok.txt", A121_HEAD + "EndCrackBox\n" + A121_TAIL, "EndCrackBox 뒤에 도형·절"),
                            ("ok_last.txt", A121_HEAD + "EndCrackBox", "마지막 줄 EndCrackBox(줄바꿈 없음 — 예제 꼴)")):
        rc, got, log = a121_run(d, name, text)
        ok = rc == 0 and got is not None and got["exit"] is None and len(got["layers"]) == 1
        check(f"옛 꼴 — {why}: 읽힌다(rc 0)", ok, (log or "")[-800:])
        if not ok:
            continue
        lay = got["layers"][0]
        want_box = [[0.5, 0.5, 0.2, 0.2, -1]] if name == "ok.txt" else []
        boxes = [b[:5] for b in lay["box"]]
        check(f"  {why}: 균열 상자 하나(균열 둘) · 상자 {len(want_box)} · 재료 {[1] if name == 'ok.txt' else []} · 알림 없음",
              lay["crack"] == [A121_CRACKBOX] and boxes == want_box and got["mats"] == ([1] if name == "ok.txt" else [])
              and "EndCrackBox" not in got["log"], json.dumps({"crack": lay["crack"], "box": boxes, "mats": got["mats"]})[:800])
    # 파일 끝 — 예전엔 끝없이 돌았다
    for name, text, why in (("eof.txt", A121_HEAD, "균열 줄 뒤 파일 끝"),
                            ("eof_nonl.txt", A121_HEAD.rstrip("\n"), "마지막 균열 줄에 줄바꿈 없음"),
                            ("eof_blank.txt", A121_HEAD + "\n# 주석\n$ 주석\n\n", "균열 줄 뒤 빈 줄·주석만")):
        rc, got, log = a121_run(d, name, text)
        ok = rc == 0 and got is not None and got["exit"] is None and len(got["layers"]) == 1
        check(f"EndCrackBox 없음 — {why}: 멈추지 않고 끝난다(rc 0, 예전엔 무한 루프)", ok, (log or "")[-800:])
        if not ok:
            continue
        lay = got["layers"][0]
        check(f"  {why}: 읽은 균열 둘로 균열 상자 하나 · ⚠️ 「EndCrackBox 없이 파일 끝」 한 번",
              lay["crack"] == [A121_CRACKBOX] and got["log"].count("EndCrackBox 없이 파일 끝") == 1 and "⚠️" in got["log"],
              json.dumps(lay["crack"]) + " " + got["log"][-600:])
    rc, got, log = a121_run(d, "eof_lost.txt", A121_HEAD + A121_TAIL)
    ok = rc == 0 and got is not None and got["exit"] == 1
    check("EndCrackBox 를 빠뜨려 뒤 도형·절을 삼킨 채 파일 끝: 🔴 종료 코드 1(예전엔 무한 루프)", ok, (log or "")[-800:])
    if ok:
        check("  못 읽은 줄 수(넷)와 첫 줄(Box,…)을 짚는다 · 균열 상자를 만들지 않는다",
              "🔴" in got["log"] and "줄 4개" in got["log"] and "Box,0.5,0.5,0.2,0.2" in got["log"]
              and all(not lay["crack"] for lay in got["layers"]), got["log"][-800:])
    # 실제 진입점 — KooAutomatedModeller.py PKG (메시 없는 층이라 STEP 을 쓴다)
    for name, want_rc, marks, why in (("eof.txt", 0, ["⚠️", "Complete Exporting Step File"], "균열 줄 뒤 파일 끝"),
                                      ("eof_lost.txt", 1, ["🔴", "종료 코드 1"], "뒤 도형·절을 삼킨 채 파일 끝")):
        try:
            r = subprocess.run([PY, "KooAutomatedModeller.py", "PKG", name, str(d), "false"], cwd=GEN, capture_output=True,
                               text=True, timeout=180)
            out, prc = r.stdout + r.stderr, r.returncode
        except subprocess.TimeoutExpired:
            out, prc = "시간 초과(180초) — 멈췄다", None
        step_ok = (d / "eof.step").exists() if name == "eof.txt" else True
        check(f"KAM PKG 진입점 — {why}: 종료 코드 {want_rc} · {' · '.join(marks)}" + (" · eof.step" if name == "eof.txt" else ""),
              prc == want_rc and all(m in out for m in marks) and step_ok, f"rc={prc} " + out[-800:])


# ---------------------------------------------------------------- A124
A124_PKG = ("*Layer,Solder\nLocation,0,0,0.0\nLength,1.0,1.0\nThickness,0.1\nMeshGenerationType,Solid,Tetra\nMeshPath,PackageMesh\n"
            "MeshSizeInPlane,0.05\nMaterialID,1\nCylinder,-0.2,0.0,0.1\nCylinder,0.2,0.0,0.1\n*Material\nmat.txt\n*End\n")
A124_MAT2 = A108_MAT + A108_MAT.replace("**Material,1", "**Material,2").replace("Steel", "Mold").replace("         1    7800.0",
                                                                                                         "         2    2000.0")
# 실제 내보낸 PKG(SolderJoint 층 Tetra + 원통 103, Package 층) — 리포 추적 파일
A124_REAL = ROOT / "Examples" / "ODB" / "PackageExported" / "bga103f_W640L500_DSM_MU_KOZ_LT_1_288_mesh.txt"


def a124_deck(path):
    """덱의 파트별 (제목, MID, 요소 수, 4절점 아닌 요소 수, 사면체 부피 합, 부피 0 이하 수) — 시험이 직접 센다."""
    import numpy as np
    nodes, parts, elems, key, pend = {}, {}, [], None, []
    for ln in open(path, errors="replace"):
        if ln.startswith("*"):
            key, pend = ln.strip().upper(), []
            continue
        if ln.startswith("$") or not ln.strip():
            continue
        if key == "*NODE":
            nodes[int(ln[:8])] = (float(ln[8:24]), float(ln[24:40]), float(ln[40:56]))
        elif key == "*PART":
            pend.append(ln.rstrip("\n"))
            if len(pend) == 2:
                f = pend[1].split()
                parts[int(f[0])] = [pend[0].strip(), int(f[2])]
        elif key == "*ELEMENT_SOLID":
            elems.append([int(v) for v in ln.split()])
    out = {}
    for pid, (title, mid) in parts.items():
        vol, neg, other, n = 0.0, 0, 0, 0
        for e in elems:
            if e[1] != pid:
                continue
            n += 1
            u = list(dict.fromkeys(e[2:10]))
            if len(u) != 4:
                other += 1
                continue
            a, b, c, d = (np.array(nodes[v]) for v in u)
            v = float(np.dot(np.cross(b - a, c - a), d - a) / 6.0)
            vol += v
            neg += v <= 0
        out[title] = {"mid": mid, "n": n, "other": other, "vol": vol, "neg": neg}
    return out


def a124_case(d, name, text, mat, layer, n_cyl, box_vol, timeout=600):
    w = d / name
    w.mkdir()
    (w / "pkg.txt").write_text(text)
    for fn, body in mat.items():
        (w / fn).write_text(body)
    try:
        r = subprocess.run([PY, "KooAutomatedModeller.py", "PKG", "pkg.txt", str(w), "false"], cwd=GEN, capture_output=True,
                           text=True, timeout=timeout)
        out, prc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        out, prc = "시간 초과", None
    ok = prc == 0 and "Complete Exporting DynaMesh" in out and (w / "pkg.k").exists()
    check(f"{name}: KAM PKG rc 0 · 'Complete Exporting DynaMesh'(예전엔 gmsh 가 '.\\/.\\/temp.brep' 를 못 찾아 종료 코드 1)",
          ok, f"rc={prc} " + out[-1200:])
    check(f"  {name}: 작업 폴더에 Windows 기본 경로 폴더 '.\\' 가 생기지 않는다", not (w / ".\\").exists(),
          str(sorted(p.name for p in w.iterdir())))
    if not ok:
        return
    parts = a124_deck(w / "pkg.k")
    cyl = {k: v for k, v in parts.items() if k.startswith(layer + "_CylinderMesh")}
    body = parts.get(layer + "_PackageMesh")
    names = sorted(p.name for p in (w / "PackageMesh").iterdir())
    check(f"  {name}: 원통 파트 {n_cyl} 개(제목 {layer}_CylinderMesh<번호>) · 메시 파일이 PackageMesh/ 에 그 이름으로",
          len(cyl) == n_cyl and all(k + ".msh" in names for k in cyl), f"{len(cyl)} {sorted(cyl)[:4]} {names[:6]}")
    check(f"  {name}: 원통 요소는 모두 사면체 · 부피 양수 · MID = 층 MaterialID 1",
          cyl and all(v["n"] > 0 and v["other"] == 0 and v["neg"] == 0 and v["mid"] == 1 for v in cyl.values()),
          json.dumps(dict(list(cyl.items())[:3]))[:800])
    total = (body or {}).get("vol", 0.0) + sum(v["vol"] for v in cyl.values())
    check(f"  {name}: 층 본체 + 원통 부피 = 층 상자 {box_vol:.6g}(상대 1e-9 — 원통 자리를 뺀 본체와 원통이 꼭 맞는다)",
          body is not None and abs(total - box_vol) <= 1e-9 * box_vol, f"{total!r} vs {box_vol!r}")
    one_less = total - next(iter(cyl.values()))["vol"]
    check(f"  {name}: 판정기가 아는 불량(원통 하나 빠짐)을 부피로 잡는다", abs(one_less - box_vol) > 1e-9 * box_vol)


def a124():
    print("[A124] PKG Defined 층 Tetra 원통 — 메시 관리자에 경로·이름이 없어 Windows 기본 경로 '.\\' 로 gmsh 가 실패했다")
    d = BASE / "a124"
    d.mkdir()
    a124_case(d, "synthetic", A124_PKG, {"mat.txt": A108_MAT}, "Solder", 2, 1.0 * 1.0 * 0.1)
    if A124_REAL.exists():
        a124_case(d, "exported_bga103f", A124_REAL.read_text(), {"Material.txt": A124_MAT2}, "SolderJoint", 103,
                  6.655 * 5.255 * 0.08)


# ---------------------------------------------------------------- A122
# 단위 판정 — 셸 부호·감김이 고르지 않은 cavity.stl(gmsh 가 쓴 그대로의 꼴)을 시험이 만들어 _validate_outputs 에 준다.
# 박스 [0,20]³ 안: A [1,3]³(바깥 법선) · B 4³(안쪽 법선) · C 4³(삼각형 셋 뒤집힘 — 셸 안 감김 엇갈림) · 속 빈 솔리드 D 12³ − 보이드 E 8³
# + 보이드 안 솔리드 F 4³. 공기 = 8000 − (8 + 64 + 64 + 1728 − 512 + 64) = 6584(평면이라 해석값 = 이산값)
A122_UNIT = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import numpy as np
import trimesh
from KooAirMesh import AirMeshCore as C
WD = sys.argv[2]


def cube(lo, hi):
    lo, hi = np.array(lo, float), np.array(hi, float)
    m = trimesh.creation.box(extents=hi - lo)
    m.apply_translation((lo + hi) / 2.0)
    return trimesh.Trimesh(vertices=m.vertices.copy(), faces=m.faces.copy(), process=False)


def inv(m):
    return trimesh.Trimesh(vertices=m.vertices.copy(), faces=m.faces[:, ::-1].copy(), process=False)


def flip_some(m, idx):
    f = m.faces.copy()
    f[idx] = f[idx][:, ::-1]
    return trimesh.Trimesh(vertices=m.vertices.copy(), faces=f, process=False)


def write(name, shells):
    p = os.path.join(WD, name)
    trimesh.util.concatenate(shells).export(p, file_type="stl")
    return p


box = cube([0, 0, 0], [20, 20, 20])
A, B, Cc = cube([1, 1, 1], [3, 3, 3]), cube([5, 1, 1], [9, 5, 5]), cube([11, 1, 1], [15, 5, 5])
D, E, F = cube([1, 7, 7], [13, 19, 19]), cube([3, 9, 9], [11, 17, 17]), cube([5, 11, 11], [9, 15, 15])
AIR = 8000.0 - (8 + 64 + 64 + 1728 - 512 + 64)
# 공기 기준 바깥 법선(air.stl 방향 보정이 내야 하는 꼴) — 박스 +, 깊이 홀수(A·B·C·D·F) −, 보이드 E +
air = write("air.stl", [box, inv(A), inv(B), inv(Cc), inv(D), E, inv(F)])
outer = write("outer_box.stl", [box])
cases = {
    # gmsh 가 고르게 쓴 꼴(모든 셸이 공기 쪽을 봄) — 예전 셈(부호 체적 절댓값)도 맞던 꼴
    "consistent": [inv(A), inv(B), inv(Cc), inv(D), E, inv(F)],
    # 셸마다 부호가 엇갈리고(B·E 안쪽) C 는 셸 안 감김이 엇갈린 꼴 — 실제 ECAD cavity.stl 이 이렇다(K3 실측)
    "mixed": [A, inv(B), flip_some(Cc, [0, 5, 9]), D, inv(E), F],
}
out = {"air_exact": AIR}
for name, shells in cases.items():
    cav = write(name + "_cavity.stl", shells)
    stl = {"air": {"path": air}, "cavity": {"path": cav}, "outer_box": {"path": outer}}
    w, deferred = [], []
    v = C._validate_outputs({"validation": {"volume_error_warn": 0.05}}, stl, {"air_cad_volume": AIR}, w, deferred)
    out[name] = {"vol": v, "warnings": w, "deferred": deferred, "cavity_signed": stl["cavity"]["signed_volume"],
                 "cavity_winding": stl["cavity"]["winding_consistent"], "air_signed": stl["air"]["signed_volume"]}
print("RESULT " + json.dumps(out, ensure_ascii=False))
"""

# 실제 ECAD STEP(구리 트레이스 273 → 공동 셸 75) — K3 A107 과 같은 설정. 참값은 .msh 사면체 체적 합(시험이 다시 셈)
A122_ECAD = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import gmsh
import numpy as np
import trimesh
from KooAirMesh.AirMeshGenerator import run_from_config
os.chdir(sys.argv[2])
json.dump({"airmesh_version": 1, "input_step": sys.argv[3], "mesh_size": 0.15, "padding": 0.7,
           "mesh": {"size_guard": False, "algorithm3d": "delaunay"}}, open("airmesh.json", "w"))
run_from_config(os.path.abspath("airmesh.json"))
rep = json.load(open("airmesh_report.json"))
out = {"status": rep["status"], "error": rep.get("error")}
if rep["status"] == "ok":
    gmsh.initialize(readConfigFiles=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.open("airmesh_air.msh")
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        pos = np.full(int(tags.max()) + 1, -1)
        pos[tags] = np.arange(len(tags))
        X = xyz.reshape(-1, 3)
        v = 0.0
        for et, _, en in zip(*gmsh.model.mesh.getElements(3)):
            t = pos[np.asarray(en, np.int64).reshape(-1, 4)]
            a, b, c, d = (X[t[:, k]] for k in range(4))
            v += float((np.einsum("ij,ij->i", np.cross(b - a, c - a), d - a) / 6.0).sum())
    finally:
        gmsh.finalize()
    out.update({"volumes": rep["volumes"], "warnings": rep["warnings"], "msh_volume": v,
                "cavity_signed": rep["stl"]["cavity"]["signed_volume"], "outer_signed": rep["stl"]["outer_box"]["signed_volume"]})
print("RESULT " + json.dumps(out, ensure_ascii=False))
"""


def a122():
    print("[A122] AIRMESH P2 이산 기대값 — cavity.stl 셸 방향을 air.stl 방향 보정과 같은 판정으로(예전엔 부호 체적 그대로 → 거짓 경고)")
    d = BASE / "a122"
    d.mkdir()
    rc, got, log = child(A122_UNIT, d)
    check("단위 자식 rc 0 · 결과 있음", rc == 0 and got is not None, (log or "")[-1500:])
    if got:
        exact = got["air_exact"]
        for name, why in (("consistent", "gmsh 가 셸을 고르게 쓴 꼴(예전 셈도 맞던 꼴)"),
                          ("mixed", "셸 부호 엇갈림 + 셸 안 감김 엇갈림(실제 ECAD cavity.stl 꼴)")):
            r = got[name]
            v = r["vol"]
            exp = v.get("air_expected_discrete")
            check(f"{why}: 이산 기대값 = 박스 − 솔리드 {exact:g}(상대 1e-9 — 보이드 E 는 더하고 그 안 F 는 뺀다)",
                  exp is not None and abs(exp - exact) <= 1e-9 * exact, f"{exp!r} vs {exact!r} (cavity 부호 체적 {r['cavity_signed']!r})")
            check(f"  {why}: air_discrete_vs_expected_pct ≈ 0 · 「이산 공기체적 불일치」 경고 없음",
                  v.get("air_discrete_vs_expected_pct") is not None and abs(v["air_discrete_vs_expected_pct"]) < 1e-6
                  and not any("불일치" in w for w in r["warnings"]), json.dumps(v) + " " + str(r["warnings"]))
        r = got["mixed"]
        old = 8000.0 - abs(r["cavity_signed"])
        check("  판정기가 아는 불량(예전 셈 = |박스| − |cavity 부호 체적|)을 잡는다 — 그 값은 해석값과 0.5% 넘게 다르다",
              abs(old - exact) > 0.005 * exact and r["cavity_winding"] is False, f"예전 셈 {old!r}")
    # 실제 ECAD — 예전엔 −1.9% 「이산 공기체적 불일치」 거짓 경고(air.stl·.msh 는 일치)
    e = BASE / "a122_ecad"
    e.mkdir()
    step = ROOT / "Examples" / "ODB" / "ECADfilesforPBA_P3_Export_detail_pcb_multiscale_CU.stp"
    if not step.exists():
        print(f"  (건너뜀) ECAD STEP 이 없다: {step}")
        return
    rc, got, log = child(A122_ECAD, e, step, timeout=900)
    ok = rc == 0 and got is not None and got["status"] == "ok"
    check("ECAD CU.stp(솔리드 273) tetra h 0.15·padding 0.7: status ok", ok, (log or "")[-1500:])
    if not ok:
        return
    v = got["volumes"]
    pct = v.get("air_discrete_vs_expected_pct")
    check(f"  ECAD: air_discrete_vs_expected_pct {pct} — 0.01% 안(예전 −1.9%) · 「이산 공기체적 불일치」 경고 없음",
          pct is not None and abs(pct) < 0.01 and not any("불일치" in w for w in got["warnings"]), json.dumps(v) + str(got["warnings"]))
    ref = got["msh_volume"]
    check(f"  ECAD: 이산 기대값(박스 − 공동 셸) = .msh 사면체 체적 합 {ref:.6f}(상대 1e-5)",
          abs(v["air_expected_discrete"] - ref) <= 1e-5 * ref, f"{v['air_expected_discrete']!r} vs {ref!r}")
    old = abs(got["outer_signed"]) - abs(got["cavity_signed"])
    check("  ECAD: 판정기가 아는 불량(예전 셈)을 잡는다 — 그 값은 .msh 와 1% 넘게 다르다", abs(old - ref) > 0.01 * ref, f"예전 셈 {old!r}")


# ---------------------------------------------------------------- A123
# 꼭짓점으로만 맞닿은 상자 둘 — 두 공동 셸이 꼭짓점 절점 하나를 함께 쓴다. 자식마다 설정 하나(죽어도 다음 설정은 돈다)
A123_RUN = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import gmsh
WD, step, mesh = sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
if not os.path.exists(step):
    gmsh.initialize(readConfigFiles=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("gen")
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.addBox(10, 10, 10, 10, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(step)
    finally:
        gmsh.finalize()
from KooAirMesh.AirMeshGenerator import run_from_config
os.makedirs(WD, exist_ok=True)
json.dump({"airmesh_version": 1, "input_step": step, "mesh_size": 2.0, "padding": 10.0, "mesh": mesh},
          open(os.path.join(WD, "airmesh.json"), "w"))
os.chdir(WD)
run_from_config(os.path.join(WD, "airmesh.json"))
rep = json.load(open("airmesh_report.json"))
print("RESULT " + json.dumps({"status": rep["status"], "error": rep.get("error"), "hex_core": rep.get("hex_core"),
                              "mode": rep.get("mesh", {}).get("mode"), "warnings": rep["warnings"]}, ensure_ascii=False))
"""
# 단위 — 버퍼 사면체화 앞에서 알아보는지(gmsh 를 부르기 전에 HexCoreInfeasible — gmsh 를 초기화하지 않았다)
A123_UNIT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import numpy as np
from KooAirMesh import AirMeshHexCore as HC
xyz = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [-1, 0, 0], [0, -1, 0], [0, 0, -1], [-1, -1, -1]], float)


def tet(a, b, c, d):        # 사면체 겉 삼각형 넷
    return np.array([[a, c, b], [a, b, d], [b, c, d], [c, a, d]])


shared = {("cav", 0): tet(0, 1, 2, 3), ("cav", 1): tet(0, 4, 5, 6)}      # 꼭짓점 절점 0 을 함께 쓴다
apart = {("cav", 0): tet(0, 1, 2, 3), ("cav", 1): tet(7, 4, 5, 6)}       # 떨어진 두 셸
out = {}
try:
    HC._mesh_buffer({"mesh": {"optimize": True, "algorithm3d": "delaunay", "fallback": True}}, 1.0, xyz, shared,
                    [("buffer", ("cav", 0), [])])
    out["shared"] = "통과(알아보지 못함)"
except HC.HexCoreInfeasible as e:
    out["shared"] = [e.code, e.message]
except Exception as e:
    out["shared"] = "다른 예외 " + type(e).__name__ + ": " + str(e)
out["shared_nodes"] = [int(v) for v in HC._shared_shell_nodes(shared)]
out["apart_nodes"] = [int(v) for v in HC._shared_shell_nodes(apart)]
print("RESULT " + json.dumps(out, ensure_ascii=False))
"""


def a123():
    print("[A123] hex_core + delaunay — 꼭짓점 맞닿은 상자 둘에서 버퍼 사면체화 gmsh 가 죽었다(리포트·폴백 없음)")
    d = BASE / "a123"
    d.mkdir()
    rc, got, log = child(A123_UNIT, d)
    check("단위 자식 rc 0 · 결과 있음", rc == 0 and got is not None, (log or "")[-1200:])
    if got:
        s = got["shared"]
        check("함께 쓰는 절점이 있는 셸: _mesh_buffer 가 gmsh 를 부르기 전에 E_HEX_SURFACE(까닭에 「꼭짓점」)",
              isinstance(s, list) and s[0] == "E_HEX_SURFACE" and "꼭짓점" in s[1] and got["shared_nodes"] == [0], str(s))
        check("  떨어진 셸은 함께 쓰는 절점 없음(알림이 서지 않는다)", got["apart_nodes"] == [], str(got["apart_nodes"]))
    step = d / "corner.step"
    runs = {}
    for name, mesh in (("tetra_delaunay", {"algorithm3d": "delaunay"}),
                       ("hex_delaunay", {"algorithm3d": "delaunay", "mode": "hex_core"}),
                       ("hex_delaunay_nofb", {"algorithm3d": "delaunay", "mode": "hex_core", "fallback_to_tetra": False}),
                       ("hex_hxt", {"mode": "hex_core"})):
        rc, got, log = child(A123_RUN, d / name, step, json.dumps(mesh), timeout=600)
        runs[name] = (rc, got, log)
    rc, got, log = runs["tetra_delaunay"]
    check("바탕: 같은 상자 tetra(delaunay) status ok", rc == 0 and got is not None and got["status"] == "ok", (log or "")[-800:])
    rc, got, log = runs["hex_delaunay"]
    ok = rc == 0 and got is not None
    check("hex_core + delaunay: 프로세스가 죽지 않고 리포트를 남긴다(예전엔 버퍼 사면체화에서 segfault — 종료 신호 11)", ok,
          f"rc={rc} " + (log or "")[-600:])
    if ok:
        hc = got["hex_core"] or {}
        check("  status ok · mode tetra · hex_core fallback E_HEX_SURFACE · 까닭에 「꼭짓점」 · ⚠️ 「tetra 로 폴백」",
              got["status"] == "ok" and got["mode"] == "tetra" and hc.get("status") == "fallback" and hc.get("code") == "E_HEX_SURFACE"
              and "꼭짓점" in hc.get("reason", "") and any("tetra 로 폴백" in w for w in got["warnings"]), json.dumps(got, ensure_ascii=False)[:900])
        import filecmp
        same = {f: (d / "tetra_delaunay" / f).exists() and filecmp.cmp(d / "tetra_delaunay" / f, d / "hex_delaunay" / f, shallow=False)
                for f in ("airmesh_air.msh", "airmesh_air.stl", "airmesh_cavity.stl", "airmesh_outer_box.stl")}
        check("  폴백 산출(msh·STL 셋)이 같은 설정의 tetra(delaunay) 와 바이트 같다(폴백 규칙)", all(same.values()), str(same))
    rc, got, log = runs["hex_delaunay_nofb"]
    ok = rc == 0 and got is not None
    check("hex_core + delaunay + fallback_to_tetra false: 죽지 않고 status failed · E_HEX_CORE · 까닭(E_HEX_SURFACE)",
          ok and got["status"] == "failed" and (got["error"] or {}).get("code") == "E_HEX_CORE"
          and "E_HEX_SURFACE" in (got["error"] or {}).get("message", ""), f"rc={rc} " + (json.dumps(got, ensure_ascii=False) if got else (log or "")[-600:]))
    rc, got, log = runs["hex_hxt"]
    ok = rc == 0 and got is not None
    check("hex_core 기본(hxt): status ok · mode tetra · E_HEX_SURFACE 폴백(예전엔 hxt PLC 오류 뒤 폴백 tetra 가 3D 요소 0 — E_INTERNAL)",
          ok and got["status"] == "ok" and got["mode"] == "tetra" and (got["hex_core"] or {}).get("code") == "E_HEX_SURFACE",
          f"rc={rc} " + (json.dumps(got, ensure_ascii=False)[:900] if got else (log or "")[-600:]))


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    a121()
    a124()
    a122()
    a123()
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
