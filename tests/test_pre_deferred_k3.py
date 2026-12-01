#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K3(KAM 후속 — AIRMESH 방향 보정·PackageGenerator 빈 줄·gmsh 고르기·시험 산출물) 항목을 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K3 — KooAutomatedModeller(KAM) 후속.

  [A107] AIRMESH air.stl 방향 보정 — 셸의 중첩 깊이를 trimesh.contains 로 셌는데 venv312 에는 rtree 가 없어 늘
        ModuleNotFoundError → 「bbox 안이면 안」으로 근사했다. bbox 가 겹치기만 하는 공동 셸(L 자 솔리드의 홈에 든 상자, 틀 구멍 속
        상자 — ECAD 트레이스)은 깊이가 하나 더 세여 뒤집히지 않았다(air.stl signed volume 이 공기보다 큼, tetra·hex_core 같음)
        → 포함을 감김수(입체각)로 본다. 판정은 시험이 직접 — air.stl 부호 체적 = 박스 − 솔리드(평면 형상이라 해석값), 셸마다 부호,
        실제 ECAD CU.stp(공동 셸 75)는 .msh 사면체 체적 합과 같아야 한다. bbox 근사가 맞던 입력(구·속 빈 상자·안의 솔리드·두·세
        솔리드·꼭짓점 맞닿은 상자·판 구멍·골든 예제)은 옛 판정과 바이트 같다
  [A108] PackageGenerator 절 안 빈 줄 — *Layer(세 꼴)·*Define(블록·Curve 점·CurveFunction)·*Contact·*Boundary·*Load 루프가
        빈 줄의 svector[0][0] 에서 IndexError traceback, *Material 다음 빈 줄은 빈 파일 이름(폴더)을 열어 IsADirectoryError,
        **AddScript 는 line[0] IndexError, **EndScript 바로 뒤 빈 줄은 "" 로 떼어져 맨 위 루프가 파일 끝으로 알고 조용히 멈췄다(rc 0)
        → 빈 줄은 건너뛴다(스크립트 블록 안은 원문 그대로 싣는다). 공백만 있는 줄은 예전 그대로. 옛 꼴은 시험이 적은 기대값 그대로
  [A109] KooMeshManagerGMSH 의 gmsh 고르기 — 작업 폴더가 리포 밖이면 /opt·작업 폴더 위 Library 를 못 찾고 곧장 `which gmsh` 로
        떨어져 ~/.local/bin/gmsh(gmsh 모듈 없는 파이썬 래퍼)를 써 PKG 메시가 실패했고, 알림은 늘 「gmsh 가 PATH 에 없다」였다
        → PATH 앞에 번들(리포 occProject/Generators/Library, 설치본 <설치>/Library)을 본다. 리포 안 작업 폴더는 예전 경로 글자 그대로.
        PATH 로 떨어지면 한 번 알리고, 메시 파일이 안 나오면 쓴 gmsh·종료 상태·`-version` 진단(못 쓰는 래퍼/돌지만 메시 못 함)을 찍는다.
        시험은 PATH 맨 앞에 망가진 가짜 gmsh 를 둔다(호스트의 ~/.local/bin 에 기대지 않는다)
  [A110] test_airmesh_regression T1 이 골든 예제 폴더(Examples/automatedmodeller/airmesh_sphere)에 msh·STL 셋·리포트를 남겼다
        → T1 이 임시 폴더에 예제를 리포와 같은 모양으로 비춰(run.sh·설정·STEP 복사 + occProject·venv312 링크) 그 run.sh 를 돈다.
        판정 넷은 그대로, 이 시험은 T1 을 돌린 뒤 골든 폴더가 그대로인지 본다

실행: venv312/bin/python tests/test_pre_deferred_k3.py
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
BASE = Path(tempfile.mkdtemp(prefix="k3_"))
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=300, cwd=None, env=None):
    """KAM 모듈을 자식 프로세스로 — 옛 코드(KAM_GEN)로도 같은 시험을 돌린다."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=cwd or BASE, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과"
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


# ---------------------------------------------------------------- A107
A107_CHILD = r"""
import json, os, shutil, sys
sys.path.insert(0, sys.argv[1])
import gmsh
import numpy as np
import trimesh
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


def notch(o):        # L 자 솔리드(3000) + 그 홈에 든 상자(64) — 상자는 L 의 bbox 안, L 밖
    o.cut([(3, o.addBox(0, 0, 0, 20, 20, 10))], [(3, o.addBox(10, 10, -1, 11, 11, 12))])
    o.addBox(13, 13, 2, 4, 4, 4)


def frame(o):        # 틀(30²·6 − 18²·6) + 구멍 속 상자(64)
    o.cut([(3, o.addBox(0, 0, 0, 30, 30, 6))], [(3, o.addBox(6, 6, -1, 18, 18, 8))])
    o.addBox(13, 13, 1, 4, 4, 4)


def nested(o):       # 속 빈 상자 안의 솔리드(깊이 3 셸) — bbox 근사가 맞던 꼴
    o.cut([(3, o.addBox(0, 0, 0, 20, 20, 20))], [(3, o.addBox(4, 4, 4, 12, 12, 12))])
    o.addBox(8, 8, 8, 4, 4, 4)


def bodies(path):
    m = trimesh.load(path, force="mesh")
    return float(m.volume), sorted(float(b.volume) for b in m.split(only_watertight=False))


def bbox_reference(path):
    # 고치기 전 판정 — 깊이 = 탐침(첫 꼭짓점)이 bbox 안에 드는 다른 셸 수(rtree 없는 venv312 에서 늘 이렇게 돌았다)
    m = trimesh.load(path, force="mesh")
    bs = [b.copy() for b in m.split(only_watertight=False)]
    for b in bs:
        b.fix_normals()
    for i, b in enumerate(bs):
        p = bs[i].vertices[0]
        d = sum(1 for j, o in enumerate(bs) if j != i and np.all(p >= o.bounds[0] - 1e-12) and np.all(p <= o.bounds[1] + 1e-12))
        if d % 2 == 1:
            b.invert()
    trimesh.util.concatenate(bs).export(path, file_type="stl")


from KooAirMesh import AirMeshCore
out = {}
golden = sys.argv[3]
cases = {   # 이름: (빌더 또는 STEP, h, padding, 솔리드 체적(평면 — 해석값) 또는 None, 공동 셸 부호 [음수 셸 수, 양수 셸 수])
    "notch": (notch, 2.0, 6.0, 3064.0, [2, 1]),
    "frame": (frame, 2.0, 6.0, 30 * 30 * 6 - 18 * 18 * 6 + 64.0, [2, 1]),
    "nested": (nested, 2.0, 6.0, 8000.0 - 1728.0 + 64.0, [2, 2]),
    "hollow": (lambda o: o.cut([(3, o.addBox(0, 0, 0, 20, 20, 20))], [(3, o.addBox(5, 5, 5, 10, 10, 10))]), 2.0, 8.0, 7000.0, [1, 2]),
    "sphere": (lambda o: o.addSphere(0, 0, 0, 5), 1.0, 5.0, None, [1, 1]),
    "two": (lambda o: (o.addSphere(0, 0, 0, 8), o.addBox(30, -5, -5, 10, 10, 10)), 3.0, 12.0, None, [2, 1]),
    "three": (lambda o: (o.addBox(0, 0, 0, 6, 6, 6), o.addBox(12, 0, 0, 6, 6, 6), o.addBox(0, 12, 0, 6, 6, 6)), 2.0, 8.0, 648.0, [3, 1]),
    "corner_touch": (lambda o: (o.addBox(0, 0, 0, 10, 10, 10), o.addBox(10, 10, 10, 10, 10, 10)), 2.0, 8.0, 2000.0, [2, 1]),
    "plate_hole": (lambda o: o.cut([(3, o.addBox(0, 0, 0, 30, 30, 4))], [(3, o.addCylinder(15, 15, -1, 0, 0, 6, 6))]), 2.0, 8.0, None, [1, 1]),
    "golden": (golden, 4.0, 15.0, None, [1, 1]),
}
for name, (builder, h, pad, solid, signs) in cases.items():
    step = builder if isinstance(builder, str) else os.path.join(WD, name + ".step")
    if not isinstance(builder, str):
        make_step(step, builder)
    r = {}
    # (1) 방향 보정 함수만 — 보정 전 air.stl 에 새 판정·옛(bbox) 판정을 따로 써서 견준다
    d, rep = run(name + "_raw", {"airmesh_version": 1, "input_step": step, "mesh_size": h, "padding": pad,
                                 "mesh": {"algorithm3d": "delaunay"}, "outputs": {"fix_orientation": False, "split_stls": False}})
    raw = os.path.join(d, "airmesh_air.stl")
    # 보정 전 파일은 셸끼리 감김이 엇갈릴 수 있어 E_STL_INVALID 로 끝나도 된다(산출물은 남는다) — 파일만 쓴다
    r["raw_status"] = "ok" if rep and os.path.exists(raw) and "bbox" in rep else (rep and rep.get("error"))
    if r["raw_status"] == "ok":
        new, ref = raw + ".new.stl", raw + ".ref.stl"
        shutil.copy(raw, new)
        shutil.copy(raw, ref)
        w = []
        r["fixed"] = AirMeshCore._fix_air_stl_orientation(new, True, w)
        bbox_reference(ref)
        bmin, bmax = (np.array(v) for v in rep["bbox"]["padded"])
        box = float(np.prod(bmax - bmin))
        r.update({"same_as_bbox": open(new, "rb").read() == open(ref, "rb").read(), "warn": w,
                  "new": bodies(new), "ref": bodies(ref), "exact": box - solid if solid is not None else None, "signs": signs})
    out[name] = r

# (2) 끝까지(fix_orientation 기본) — tetra 둘 + hex_core 하나, 리포트의 이산 체적 대조와 경고까지
step_n = os.path.join(WD, "notch.step")
step_f = os.path.join(WD, "frame.step")
e2e = {}
for name, step, mesh, pad, solid in (("notch_tetra", step_n, {"algorithm3d": "delaunay"}, 6.0, 3064.0),
                                     ("frame_tetra", step_f, {"algorithm3d": "delaunay"}, 6.0, 30 * 30 * 6 - 18 * 18 * 6 + 64.0),
                                     ("notch_hex", step_n, {"mode": "hex_core", "fallback_to_tetra": False}, 10.0, 3064.0)):
    d, rep = run(name, {"airmesh_version": 1, "input_step": step, "mesh_size": 2.0, "padding": pad, "mesh": mesh})
    r = {"status": rep and rep["status"], "error": rep and rep.get("error")}
    if rep and rep["status"] == "ok":
        bmin, bmax = (np.array(v) for v in rep["bbox"]["padded"])
        r.update({"mode": rep["mesh"].get("mode", "tetra"), "air": bodies(os.path.join(d, "airmesh_air.stl")),
                  "exact": float(np.prod(bmax - bmin)) - solid, "vs_expected": rep["volumes"].get("air_discrete_vs_expected_pct"),
                  "watertight": rep["stl"]["air"]["watertight"], "orientation_fixed": rep["stl"]["air"]["orientation_fixed"],
                  "warnings": rep["warnings"]})
    e2e[name] = r
out["e2e"] = e2e
print("RESULT " + json.dumps(out, ensure_ascii=False))
"""


# 실제 ECAD STEP(구리 트레이스 273 → 공동 셸 75) — 참값은 .msh 사면체 체적 합(시험이 다시 셈)
A107_ECAD = r"""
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
    m = trimesh.load("airmesh_air.stl", force="mesh")
    vols = [float(b.volume) for b in m.split(only_watertight=False)]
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
    out.update({"signed": float(m.volume), "vols": vols, "msh_volume": v, "n_cavity_surfaces": rep["surfaces"]["n_cavity"]})
print("RESULT " + json.dumps(out, ensure_ascii=False))
"""


def a107_signs(vols):
    return [sum(1 for v in vols if v < 0), sum(1 for v in vols if v > 0)]


def a107_ecad():
    d = BASE / "a107_ecad"
    d.mkdir()
    step = ROOT / "Examples" / "ODB" / "ECADfilesforPBA_P3_Export_detail_pcb_multiscale_CU.stp"
    rc, got, log = child(A107_ECAD, d, step, timeout=900)
    ok = rc == 0 and got is not None and got["status"] == "ok"
    check("ECAD CU.stp(솔리드 273) tetra h 0.15·padding 0.7: status ok", ok, (log or "")[-1500:])
    if not ok:
        return
    v, ref = got["signed"], got["msh_volume"]
    check(f"  ECAD: air.stl 부호 체적 = .msh 사면체 체적 합 {ref:.6f}(상대 1e-6 — 예전엔 공동 셸 75 중 12 가 안 뒤집혀 +0.08%)",
          abs(v - ref) <= 1e-6 * ref, f"{v!r} vs {ref!r}")
    check("  ECAD: 셸 76 — 공동 75 모두 음수 · 박스 하나 양수", a107_signs(got["vols"]) == [75, 1], str(a107_signs(got["vols"])))


def a107():
    print("[A107] AIRMESH air.stl 방향 보정 — 셸 포함을 감김수로(bbox 근사였다)")
    d = BASE / "a107"
    d.mkdir()
    golden = ROOT / "Examples" / "automatedmodeller" / "airmesh_sphere" / "sphere_cyl.stp"
    rc, got, log = child(A107_CHILD, d, golden, timeout=1200)
    check("자식 rc 0 · 결과 있음", rc == 0 and got is not None, log[-1500:])
    if not got:
        return
    for name in ("notch", "frame"):
        r = got[name]
        if r.get("raw_status") != "ok":
            check(f"{name}: 보정 전 air.stl 산출", False, str(r))
            continue
        vol, parts = r["new"]
        check(f"{name}: 새 판정 air.stl 부호 체적 = 박스 − 솔리드 {r['exact']:.3f}(상대 1e-6 — 예전엔 홈·구멍 속 상자 2×64 만큼 컸다)",
              abs(vol - r["exact"]) <= 1e-6 * r["exact"], f"{vol!r} vs {r['exact']!r} {parts}")
        check(f"  {name}: 셸 부호 — 공동 둘 음수(공기 쪽 바깥), 박스 하나 양수", a107_signs(parts) == r["signs"], str(parts))
        rv, rparts = r["ref"]
        check(f"  {name}: 판정기가 아는 불량(옛 bbox 판정 — 상자 셸이 안 뒤집힘)을 체적·부호로 잡는다",
              abs(rv - r["exact"]) > 1e-6 * r["exact"] and a107_signs(rparts) != r["signs"], f"{rv!r} {rparts}")
    same = []
    for name in ("nested", "hollow", "sphere", "two", "three", "corner_touch", "plate_hole", "golden"):
        r = got[name]
        ok = r.get("raw_status") == "ok"
        if ok and r["exact"] is not None:
            ok = abs(r["new"][0] - r["exact"]) <= 1e-6 * r["exact"]
        ok = ok and a107_signs(r["new"][1]) == r["signs"] and r["same_as_bbox"] and r["fixed"] is True and r["warn"] == []
        same.append(ok)
        check(f"bbox 근사가 맞던 {name}: 옛 판정과 바이트 같음 · 셸 부호 {r.get('signs')}" + (" · 부호 체적 = 해석값" if r.get("exact") else ""),
              ok, str({k: r.get(k) for k in ("raw_status", "same_as_bbox", "new", "exact", "warn")}))
    e2e = got["e2e"]
    for name, mode in (("notch_tetra", "tetra"), ("frame_tetra", "tetra"), ("notch_hex", "hex_core")):
        r = e2e[name]
        ok = r["status"] == "ok" and r.get("mode") == mode
        check(f"끝까지 {name}: status ok · mode {mode}", ok, str(r))
        if not ok:
            continue
        vol, parts = r["air"]
        check(f"  {name}: air.stl 부호 체적 = 박스 − 솔리드(상대 1e-6) · 공동 음수 둘 · 박스 양수 하나 · 수밀 · 보정함",
              abs(vol - r["exact"]) <= 1e-6 * r["exact"] and a107_signs(parts) == [2, 1] and r["watertight"]
              and r["orientation_fixed"] is True, f"{vol!r} vs {r['exact']!r} {parts}")
        check(f"  {name}: 리포트 이산 체적 대조(박스 − 공동 STL) 0.01% 안 · 「이산 공기체적 불일치」 경고 없음(예전엔 0.3~0.7% — notch tetra 는 경고)",
              r["vs_expected"] is not None and abs(r["vs_expected"]) < 0.01 and not any("불일치" in w for w in r["warnings"]),
              f"{r['vs_expected']} {r['warnings']}")
    a107_ecad()


# ---------------------------------------------------------------- A108
A108_CHILD = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PackageGenerator import PackageUserdefined


def simple(o, depth):
    if isinstance(o, (bool, int, float, str)) or o is None:
        return o
    if isinstance(o, dict):
        return {str(k): simple(v, depth) for k, v in sorted(o.items(), key=lambda kv: str(kv[0]))}
    if isinstance(o, (list, tuple)):
        return [simple(v, depth) for v in o]
    name = type(o).__name__
    if depth <= 0 or "Manager" in name or not hasattr(o, "__dict__"):
        return "<" + name + ">"
    return {"<cls>": name, **{k: simple(v, depth - 1) for k, v in sorted(vars(o).items()) if not k.startswith("_")}}


out = {}
for path in sys.argv[2:]:
    p = PackageUserdefined()
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            p.ImportPackage(path)
            p.CreateDefine(None)
        r = {"defines": simple(p.defineOptions, 2), "kw": p.defineManager.WritetoDynaKeyword(0),
             "contacts": simple(p.contactOptions, 2), "boundaries": simple(p.boundaryOptions, 2), "loads": simple(p.loadOptions, 2),
             "mats": sorted(int(m) for m in p.materialManager.materials), "layers": [simple(l, 2) for l in p.layerList],
             "script": p.dynaAddScript, "frame": [p.xOrigin, p.yOrigin, p.zOrigin, p.rotation]}
    except BaseException as e:
        r = {"error": type(e).__name__ + ": " + str(e)}
    r["log"] = buf.getvalue()
    out[os.path.basename(path)] = r
print("RESULT " + json.dumps(out, ensure_ascii=False, default=str))
"""
A108_MAT = ("**Material,1\n*MAT_ELASTIC_TITLE\nSteel\n$$     MID        RO         E        PR\n"
            "         1    7800.02.10000E11      0.30\n**End\n")
A108_BASE = """# 빈 줄 시험 — 바르게 쓴 옛 꼴(빈 줄 없음)
*Translation,1.0,2.0,3.0
*Layer,Warp1,Warped
Location,0,0,0.0
Length,8.300e-01,4.500e-01
Thickness,1.000e-01
MaterialID,1
*Layer,Solder1,SolderJointWarped
Location,0,0,0.1
Thickness,3.000e-02
SurfaceTension,480.0
Gravity,9.81
*Layer,Package
Location,0,0
Thickness,5.000e-01
Length,8.300e-01,4.500e-01
MaterialID,2
*Material
mat.txt
*Define
Curve,11,0,1.0,1.0,0.0,0.0,0,0
0.0,0.0
1.0,2.0
CurveFunction,12,0,1.0,1.0,0.0,0.0,0,0
k,2
x,0,0.5,2
{k}*{x}
*Contact
Tied,Part,1,2
Tied,Part,3,4
*Boundary
SPCSET,1,0,1,1,1,0,0,0
SPCSET,2,0,1,1,1,1,1,1
*Load
SegmentSet,1,1,0,1.0,0.0
SegmentSet,2,2,0,1.0,0.0
**AddScript
*CONTROL_ENERGY
2,2,2,2
**EndScript
*Rotation,90
*End
"""


def a108():
    print("[A108] PackageGenerator 절 안 빈 줄 — 예전엔 IndexError traceback(*Material 은 IsADirectoryError, 스크립트 뒤는 조용히 멈춤)")
    d = BASE / "a108"
    d.mkdir()
    (d / "mat.txt").write_text(A108_MAT)
    lines = A108_BASE.splitlines(keepends=True)
    (d / "base.txt").write_text(A108_BASE)
    (d / "blank.txt").write_text("".join(ln + "\n" for ln in lines))            # 모든 줄 뒤에 빈 줄
    (d / "blank_crlf.txt").write_bytes("".join(ln + "\n" for ln in lines).replace("\n", "\r\n").encode())
    i = lines.index("**EndScript\n")
    (d / "after_script.txt").write_text("".join(lines[:i + 1] + ["\n"] + lines[i + 1:]))   # 스크립트 끝 바로 뒤 빈 줄 하나
    j = lines.index("0.0,0.0\n")
    (d / "ws.txt").write_text("".join(lines[:j + 1] + ["   \n"] + lines[j + 1:]))          # 공백만 있는 줄 — 예전 그대로
    names = ("base.txt", "blank.txt", "blank_crlf.txt", "after_script.txt", "ws.txt")
    rc, got, log = child(A108_CHILD, *(d / n for n in names))
    check("자식 rc 0 · 결과 있음", rc == 0 and got is not None, log[-1500:])
    if not got:
        return
    b = got["base.txt"]
    fx = [0.0, 0.5, 1.0, 1.5, 2.0]
    want = {
        "defines": [{"A1List": [0.0, 1.0], "DATTYP": 0, "DefineType": "DEFINE_CURVE", "LCID": 11, "LCINT": 0, "O1List": [0.0, 2.0],
                     "OFFA": 0.0, "OFFO": 0.0, "SFA": 1.0, "SFO": 1.0, "SIDR": 0},
                    {"BaseVars": ["x", 0.0, 0.5, 2.0], "DATTYP": 0, "DefineType": "DEFINE_CURVE_FUNCTION", "LCID": 12, "LCINT": 0,
                     "OFFA": 0.0, "OFFO": 0.0, "OutputFunction": "{k}*{x}", "SFA": 1.0, "SFO": 1.0, "SIDR": 0, "VariableMap": {"k": "2"}}],
        "contacts": [{"ContactType": "TIED_PART", "PartIDA": 1, "PartIDB": 2}, {"ContactType": "TIED_PART", "PartIDA": 3, "PartIDB": 4}],
        "boundaries": [{"BoundaryType": "BOUNDARY_SPC_SET", "CID": 0, "DOFRX": 0, "DOFRY": 0, "DOFRZ": 0, "DOFX": 1, "DOFY": 1, "DOFZ": 1,
                        "NSIDS": ["1"]},
                       {"BoundaryType": "BOUNDARY_SPC_SET", "CID": 0, "DOFRX": 1, "DOFRY": 1, "DOFRZ": 1, "DOFX": 1, "DOFY": 1, "DOFZ": 1,
                        "NSIDS": ["2"]}],
        "loads": [{"AT": 0.0, "LCID": 0, "LID": 1, "LoadType": "LOAD_SEGMENT_SET", "SF": 1.0, "SSID": ["1"]},
                  {"AT": 0.0, "LCID": 0, "LID": 2, "LoadType": "LOAD_SEGMENT_SET", "SF": 1.0, "SSID": ["2"]}],
        "mats": [1], "script": "*CONTROL_ENERGY\n2,2,2,2\n", "frame": [1.0, 2.0, 3.0, 90]}
    ok = "error" not in b and all(b.get(k) == v for k, v in want.items())
    check("옛 꼴(빈 줄 없음): 읽기 결과가 기대값 그대로(커브 둘·접촉·경계·하중·재료·스크립트·원점·회전 — 시험이 직접 적은 값)", ok,
          str({k: b.get(k) for k in list(want) + ["error"]})[:1500])
    kw = b.get("kw", "").splitlines()
    check("  옛 꼴: *DEFINE_CURVE 둘(11 점 둘, 12 식 2x 점 다섯) · 층 셋(Warped·SolderJointWarped·Defined)",
          kw.count("*DEFINE_CURVE") == 2 and len(kw) == 2 + 2 + 1 + 1 + 5
          and [l.get("<cls>") for l in b.get("layers", [])] == ["PackageWarpedLayer", "SolderJointsLayer", "PackageLayerDefined"]
          and kw[-1] == "%20.13e%20.13e" % (fx[-1], 2 * fx[-1]), str(kw))
    for name, why in (("blank.txt", "모든 줄 뒤 빈 줄(LF)"), ("blank_crlf.txt", "모든 줄 뒤 빈 줄(CRLF)")):
        r = got[name]
        check(f"{why}: traceback 없이 읽힌다(예전엔 IndexError — 첫 *Layer 에서)", "error" not in r, r.get("error", "")[:300])
        if "error" in r:
            continue
        same = {k: r[k] == b[k] for k in ("defines", "kw", "contacts", "boundaries", "loads", "mats", "layers", "frame")}
        check(f"  {why}: 빈 줄은 건너뛴다 — 커브·*DEFINE_CURVE·접촉·경계·하중·재료(*Material 다음 빈 줄)·층 셋·원점·회전이 옛 꼴과 같다",
              all(same.values()), str(same))
        check(f"  {why}: 스크립트(원문 통과)는 빈 줄을 그대로 싣는다 — 공백만 있는 줄을 예전부터 그대로 실었듯이",
              r["script"] == "\n*CONTROL_ENERGY\n\n2,2,2,2\n\n", repr(r["script"]))
        check(f"  {why}: 「DEFINE option is not enough」·「Error」 없음", "Error" not in r["log"], r["log"][-600:])
    r = got["after_script.txt"]
    check("**EndScript 바로 뒤 빈 줄: 뒤 절(*Rotation,90)까지 읽는다(예전엔 그 빈 줄을 파일 끝으로 알고 조용히 멈춤 — 회전 0, rc 0)",
          "error" not in r and r.get("frame") == b["frame"] and r.get("kw") == b["kw"], str({k: r.get(k) for k in ("frame", "error")}))
    r = got["ws.txt"]
    check("공백만 있는 줄은 예전 그대로 — 점 목록이 거기서 끝나고 뒤 점 줄은 「DEFINE option is not enough」(동작을 바꾸지 않음, 보고)",
          "error" not in r and r["defines"][0]["A1List"] == [0.0] and "DEFINE option is not enough" in r["log"],
          str({k: r.get(k) for k in ("defines", "error")})[:800])


# ---------------------------------------------------------------- A109
BUNDLED_GMSH = GEN / "Library" / "gmsh-4.14.1-Linux64" / "bin" / "gmsh"
FAKE_BROKEN = "#!/bin/sh\necho 'Traceback (most recent call last):' >&2\necho \"ModuleNotFoundError: No module named 'gmsh'\" >&2\nexit 1\n"
FAKE_MESHFAIL = "#!/bin/sh\nif [ \"$1\" = \"-version\" ]; then echo 4.14.1 >&2; exit 0; fi\necho 'Error   : 가짜 메시 실패' >&2\nexit 1\n"
A109_PICK = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
from KooCAEManager.KooMeshManagerGMSH import KooMeshManagerGMSH
print("RESULT " + json.dumps({"outside": KooMeshManagerGMSH._find_linux_gmsh(sys.argv[2]), "none": KooMeshManagerGMSH._find_linux_gmsh(),
                              "inside": KooMeshManagerGMSH._find_linux_gmsh(sys.argv[3])}))
"""
A109_FAIL = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import KooCAEManager.KooMeshManagerGMSH as M
M._bundled_gmsh_candidates = lambda: []        # 번들 gmsh 가 없는 호스트 흉내(옛 코드엔 없는 이름 — 붙여도 쓰이지 않는다)
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
mm = M.KooMeshManagerGMSH()
mm.SetPath(sys.argv[2])
mm.SetName("box")
code = None
try:
    mm.mesh_shape(BRepPrimAPI_MakeBox(1.0, 1.0, 1.0).Shape(), 0.5, 0.5, 3)
except SystemExit as e:
    code = e.code
print("RESULT " + json.dumps({"exit": code, "gmsh": mm.gmshPath}))
"""
A109_PKG = ("*Layer,Package\nLocation,0,0\nThickness,5.000e-01\nLength,8.300e-01,4.500e-01\nMeshGenerationType,Solid,Tetra\n"
            "MeshPath,PackageMesh\nMeshSizeInPlane,0.2\nMaterialID,1\n*Material\nmat.txt\n*End\n")


def a109_fake(d, name, text):
    b = d / name
    b.mkdir()
    (b / "gmsh").write_text(text)
    (b / "gmsh").chmod(0o755)
    return b


def a109():
    print("[A109] KooMeshManagerGMSH 가 고르는 gmsh — 리포 밖 작업 폴더도 번들 gmsh, 못 쓰면 무엇을 왜")
    if not BUNDLED_GMSH.exists():
        print(f"  (건너뜀) 이 호스트에 번들 gmsh 가 없다: {BUNDLED_GMSH}")
        return
    d = BASE / "a109"
    d.mkdir()
    broken = a109_fake(d, "broken_bin", FAKE_BROKEN)          # ~/.local/bin/gmsh 같은 래퍼(gmsh 모듈 없는 파이썬) 흉내
    meshfail = a109_fake(d, "meshfail_bin", FAKE_MESHFAIL)
    outside = d / "work"
    outside.mkdir()
    env = dict(os.environ, PATH=f"{broken}:{os.environ.get('PATH', '')}")
    inside = GEN / "KooODBCADManager"                          # 리포 안 작업 폴더 — 예전 길(위로 Library 찾기) 그대로
    rc, got, log = child(A109_PICK, outside, inside, cwd=outside, env=env)
    check("고르기 자식 rc 0 · 결과 있음", rc == 0 and got is not None, log[-1500:])
    if got:
        same = lambda p: p is not None and os.path.exists(p) and os.path.samefile(p, BUNDLED_GMSH)   # noqa: E731
        check(f"리포 밖 작업 폴더(SetPath)·경로 없음(생성자): PATH 앞의 망가진 gmsh 가 아니라 번들 gmsh({BUNDLED_GMSH.parent.parent.name})",
              same(got["outside"]) and same(got["none"]), f"{got} " + log[-600:])
        want_inside = os.path.join(str(inside), "..", "Library", "gmsh-4.14.1-Linux64", "bin", "gmsh")
        check("리포 안 작업 폴더: 예전과 같은 경로 글자(위로 Library 찾기 그대로)", got["inside"] == want_inside, f"{got['inside']} != {want_inside}")
    # 끝까지 — KAM PKG 를 리포 밖 작업 폴더에서(예전엔 PATH 의 래퍼로 떨어져 「gmsh 가 PATH 에 없다」 rc 1)
    w = d / "pkg"
    w.mkdir()
    (w / "pkg.txt").write_text(A109_PKG)
    (w / "mat.txt").write_text(A108_MAT)
    try:
        r = subprocess.run([PY, "KooAutomatedModeller.py", "PKG", "pkg.txt", str(w), "false"], cwd=GEN, capture_output=True,
                           text=True, timeout=900, env=env)
        out, prc = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        out, prc = "시간 초과", None
    k = w / "pkg.k"
    n_elem, on = 0, False
    for ln in (k.read_text(errors="replace") if k.exists() else "").splitlines():
        if ln.startswith("*"):
            on = ln.strip().upper() == "*ELEMENT_SOLID"
        elif on and ln.strip() and not ln.startswith("$"):
            n_elem += 1
    check("KAM PKG(리포 밖 작업 폴더, PATH 앞에 망가진 gmsh): rc 0 · 'Complete Exporting DynaMesh' · .k 에 *ELEMENT_SOLID 요소",
          prc == 0 and "Complete Exporting DynaMesh" in out and n_elem > 0, f"rc={prc} n_elem={n_elem} " + out[-1500:])
    check("  쓴 gmsh 명령이 번들 gmsh — PATH 의 망가진 래퍼가 아님 · 「PATH 에 없다」 없음",
          str(BUNDLED_GMSH.parent.parent.name) in out and str(broken) not in out and "PATH 에 없다" not in out, out[-1500:])
    # 번들 gmsh 가 없는 호스트 — PATH 의 gmsh 를 쓰되, 못 쓰면 무엇을 왜(예전엔 늘 「gmsh 가 PATH 에 없다」)
    if os.path.exists("/opt/gmsh-4.14.1-Linux64/bin/gmsh"):
        print("  (건너뜀) /opt/gmsh-4.14.1-Linux64 가 있어 PATH 로 떨어지는 경우를 만들 수 없다")
        return
    for b, why, want in ((broken, "망가진 래퍼", ["쓸 수 없다", "No module named 'gmsh'"]),
                         (meshfail, "돌지만 메시 못 함", ["gmsh 자체는 돈다", "4.14.1"])):
        wd = d / ("fail_" + b.name)
        wd.mkdir()
        rc, got, log = child(A109_FAIL, wd, cwd=wd, env=dict(os.environ, PATH=f"{b}:/usr/bin:/bin"))
        check(f"번들 없음 + PATH {why}: 종료 코드 1 · PATH 의 gmsh 를 쓴다고 알림",
              got is not None and got["exit"] == 1 and "PATH 의 gmsh 를 쓴다" in log, (log or "")[-1200:])
        check(f"  {why}: 「PATH 에 없다」 대신 어떤 gmsh 인지·메시 파일(없음)·까닭({want[0]})",
              "PATH 에 없다" not in log and str(b / "gmsh") in log and all(x in log for x in want) and "box.msh (없음)" in log,
              (log or "")[-1200:])


# ---------------------------------------------------------------- A110
A110_CHILD = r"""
import json, shutil, sys
sys.path.insert(0, sys.argv[2])
import test_airmesh_regression as R
try:
    R.t1_golden_runsh()
    err = None
except AssertionError as e:
    err = str(e)
finally:
    shutil.rmtree(R.WD, ignore_errors=True)
print("RESULT " + json.dumps({"err": err, "passed": R.PASS}, ensure_ascii=False))
"""


def a110():
    print("[A110] test_airmesh_regression T1 — 골든 예제 폴더에 산출을 남기지 않는다(판정은 그대로)")
    ex = ROOT / "Examples" / "automatedmodeller" / "airmesh_sphere"
    snap = lambda: {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in ex.iterdir()}   # noqa: E731
    before = snap()
    rc, got, log = child(A110_CHILD, ROOT / "tests", timeout=900)
    after = snap()
    new = sorted(set(after) - set(before))
    changed = sorted(k for k in before if k in after and after[k] != before[k])
    for name in new:                                    # 옛 시험이 남긴 것은 지워 둔다(골든 폴더를 되돌림)
        (ex / name).unlink()
    check("T1 자식 rc 0 · T1 판정 넷 그대로 통과(run.sh exit0·Complete·게이트·히스토그램)",
          rc == 0 and got is not None and got["err"] is None and len(got["passed"]) == 4, (log or "")[-1500:])
    check(f"골든 예제 폴더({ex.name})에 새 파일·바뀐 파일 없음(예전엔 airmesh_air.msh·STL 셋·리포트를 남겼다)",
          not new and not changed, f"새 파일 {new} · 바뀐 파일 {changed}")


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    a107()
    a108()
    a109()
    a110()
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
