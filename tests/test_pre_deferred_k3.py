#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K3(KAM 후속 — AIRMESH 방향 보정·PackageGenerator 빈 줄·gmsh 고르기·시험 산출물) 항목을 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K3 — KooAutomatedModeller(KAM) 후속.

  [A107] AIRMESH air.stl 방향 보정 — 셸의 중첩 깊이를 trimesh.contains 로 셌는데 venv312 에는 rtree 가 없어 늘
        ModuleNotFoundError → 「bbox 안이면 안」으로 근사했다. bbox 가 겹치기만 하는 공동 셸(L 자 솔리드의 홈에 든 상자, 틀 구멍 속
        상자 — ECAD 트레이스)은 깊이가 하나 더 세여 뒤집히지 않았다(air.stl signed volume 이 공기보다 큼, tetra·hex_core 같음)
        → 포함을 감김수(입체각)로 본다. 판정은 시험이 직접 — air.stl 부호 체적 = 박스 − 솔리드(평면 형상이라 해석값), 셸마다 부호,
        실제 ECAD CU.stp(공동 셸 75)는 .msh 사면체 체적 합과 같아야 한다. bbox 근사가 맞던 입력(구·속 빈 상자·안의 솔리드·두·세
        솔리드·꼭짓점 맞닿은 상자·판 구멍·골든 예제)은 옛 판정과 바이트 같다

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


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    a107()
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
