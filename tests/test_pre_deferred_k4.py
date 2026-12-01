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


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    a121()
    a124()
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
