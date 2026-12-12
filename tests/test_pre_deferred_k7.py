#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K7(KAM 남은 작은 결함 A238~A241) 항목을 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K7 — KooAutomatedModeller(KAM) 남은 작은 결함.

  [a240_contours] ODBPPImporter.ImportEdgeFeature(*PCB FileName 피처)가 첫 OE·SE 에서 읽기를 멈춰 피처 파일 하나에서 윤곽 하나만
        읽었다 → 파일 끝까지 모든 윤곽(OB…OE)을 읽고, 윤곽마다 면(S…SE) 번호·구멍(OB … H) 여부를 남긴다(edgeContours).
        PCB.Generate 는 윤곽마다 점 목록을 새로 잡고(예전엔 앞 윤곽 점이 쌓였다), 구멍은 같은 면의 섬 솔리드에서 뺀다.
        점 둘 이하라 면이 안 되는 윤곽(L 줄 하나 등)은 ⚠️ 와 함께 건너뛴다(예전엔 segfault — OE 뒤 L 줄까지 읽게 되며 드러나는 길)
  [a240_real] 실제 ODB++ 피처(서버 dist 의 odb.zip — 있을 때만): 윤곽 수 = 파일의 OB 수(섬·구멍), L·A 줄 수 그대로.
        ArrayTestFeature(OE 없는 L·A 피처)는 예전과 같은 결과
  [a240_kam] KAM PCB 진입점 끝까지 — 합성 피처(면 둘·섬 둘·구멍 하나, 90° 회전·미러)와 실제 top 층(섬 6·구멍 15)의 STEP 솔리드 수·부피
  [a239_steprot] PKG STEP 출력에 배치 회전(*Rotation)이 안 들어갔다(메시 덱 절점에만) → STEP 형상에도 같은 회전. 판정은 같은 입력의
        메시 덱 절점 bbox·30.5° bbox·부피. 회전 0 은 예전 그대로(변환 없음). *Translation·*Mirror·*IsTop 은 STEP 에 넣지 않는다(예전 그대로)
        K7_BASE_GEN=<옛 occProject/Generators> 를 주면 회전 0 입력의 STEP 을 옛 코드와 바이트 대조한다(FILE_NAME 머리 줄 빼고)
  [a241_escape] PackageLayer.py·PackageGenerator.py(와 KAM 이 함께 가져오는 Capacitor.py)의 "occProject\Generators" 잘못된 이스케이프
        "\G" — Python 3.12 SyntaxWarning → 날 문자열·\\ 로(문자열 값은 그대로)
  [a238_keys] *PCB·*ArrayPCB 블록에서 PatternFeatures 밖 키(FileName·Location·Rotation·Mirror·Layup·Thickness·MaterialFileName·
        SymbolsFolder·Warpage)를 하나라도 빠뜨리면 형상 단계에서 IndexError traceback(FileName 이면 말없이 아무것도 안 만듦, 블록이
        여럿이면 뒤 블록 값이 앞 블록에 붙음) → 형상 전에 블록 차례·빠진 키를 짚는 🔴 한 줄과 종료 코드 1. 읽기 단계(PBA 등)는 그대로

실행: venv312/bin/python tests/test_pre_deferred_k7.py [항목…]   (항목 없으면 모두 — 예: a240_contours)
수정 전 코드로 볼 때: KAM_GEN=<옛 occProject/Generators> …
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import warnings
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(os.environ.get("KAM_GEN", ROOT / "occProject" / "Generators"))
BASE_GEN = os.environ.get("K7_BASE_GEN")
PY = str(ROOT / "venv312" / "bin" / "python")
BASE = Path(tempfile.mkdtemp(prefix="k7_"))
FAILS = []
# 실제 ODB++ 자료(리포 밖 — .gitignore 의 dist/). worktree 에는 없으니 본 작업 트리 쪽도 본다
DIST = [ROOT / "occProject" / "Generators" / "dist" / "KooAutomatedModeller2",
        Path("/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/occProject/Generators/dist/KooAutomatedModeller2")]


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=60, cwd=None, gen=None):
    """KAM 모듈을 자식 프로세스로 — 옛 코드(KAM_GEN)로도 같은 시험을 돌린다. 멈추면 시간 제한으로 끊는다."""
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    try:
        r = subprocess.run([PY, "-c", code, str(gen or GEN), *map(str, args)], cwd=cwd or BASE, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과({t}초) — 멈췄다".format(t=timeout)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


def kam(args, timeout=600, gen=None):
    """KAM 진입점(KooAutomatedModeller.py) — (종료 코드, 출력). 멈추면 (None, '시간 초과')."""
    try:
        r = subprocess.run([PY, "KooAutomatedModeller.py", *map(str, args)], cwd=gen or GEN, capture_output=True, text=True,
                           timeout=timeout)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return None, "시간 초과({t}초) — 멈췄다".format(t=timeout)


def write(d, name, text, crlf=False):
    p = d / name
    p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    return p


def dist_file(name):
    for d in DIST:
        if (d / name).exists():
            return d / name
    return None


STEPBOX_CHILD = r"""
import json, sys
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SOLID
rd = STEPControl_Reader()
rd.ReadFile(sys.argv[2])
rd.TransferRoots()
sh = rd.OneShape()
b = Bnd_Box()
b.SetGap(0.0)
brepbndlib.Add(sh, b, False)
x0, y0, z0, x1, y1, z1 = b.Get()
p = GProp_GProps()
brepgprop.VolumeProperties(sh, p)
vols = []
e = TopExp_Explorer(sh, TopAbs_SOLID)
while e.More():
    q = GProp_GProps()
    brepgprop.VolumeProperties(e.Current(), q)
    vols.append(round(q.Mass(), 6))
    e.Next()
print("RESULT " + json.dumps({"min": [round(x0, 6), round(y0, 6), round(z0, 6)], "max": [round(x1, 6), round(y1, 6), round(z1, 6)],
                              "volume": round(p.Mass(), 6), "solids": sorted(vols)}))
"""


def stepbox(path):
    rc, got, log = child(STEPBOX_CHILD, path, timeout=180)
    return got if rc == 0 else None


# ---------------------------------------------------------------- A240 피처 파일의 모든 윤곽
EDGE_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.ODBPPImporter import ODBPPImporter
imp = ODBPPImporter(1.0)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    with open(sys.argv[2]) as f:
        edges = imp.ImportEdgeFeature(f)
info = getattr(imp, "edgeContours", {})
cont = [k for k in edges if k in info]
out = {"keys": len(edges), "contours": len(cont), "holes": sum(1 for k in cont if info[k][1]),
       "surf": [info[k][0] for k in cont], "hole": [info[k][1] for k in cont], "lines": len(edges) - len(cont)}
if sys.argv[3] == "1":
    out["edges"] = {str(k): v for k, v in edges.items()}
print("RESULT " + json.dumps(out))
"""
PCBGEN_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PolygonManager import PolygonManager2D
from KooODBCADManager.PCBManager import PCBManager
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop
pm = PCBManager(PolygonManager2D())
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    with open(sys.argv[2]) as f:
        pcb = pm.ImportPCBfromOCBTwo(f)
    pcb.SetThickness([0.05])
    pcb.SetRotation(int(sys.argv[3]))
    pcb.SetMirror(sys.argv[4] == "True")
    shapes = pcb.Generate()
vols = []
for s in shapes:
    p = GProp_GProps()
    brepgprop.VolumeProperties(s, p)
    vols.append(round(p.Mass(), 6))
print("RESULT " + json.dumps({"islands": len(pcb.polygons), "holes": len(getattr(pcb, "holePolygons", [])), "vols": sorted(vols),
                              "log": buf.getvalue()}, ensure_ascii=False))
"""
# 면 1 = 섬 50×50 + 구멍 10×10, 면 2 = 섬 10×10 (ODB++ 처럼 섬은 시계, 구멍은 반시계)
MULTI = ("#\n#Units\n#\nU MM\n#\n#Layer features\n#\nS P 0\nOB 0 0 I\nOS 0 50\nOS 50 50\nOS 50 0\nOS 0 0\nOE\n"
         "OB 10 10 H\nOS 20 10\nOS 20 20\nOS 10 20\nOS 10 10\nOE\nSE\nS P 0\nOB 60 0 I\nOS 60 10\nOS 70 10\nOS 70 0\nOS 60 0\nOE\nSE\n")
SQUARE = "S P 0\nOB 0 0 I\nOS 50 0\nOS 50 50\nOS 0 50\nOS 0 0\nOE\nSE\n"


def edge_run(d, name, text, crlf=False, edges=False):
    p = write(d, name, text, crlf)
    rc, got, log = child(EDGE_CHILD, p, "1" if edges else "0", timeout=120, cwd=d)
    return (got if rc == 0 else None), log


def pcbgen_run(d, name, text, rot=0, mirror=False):
    p = write(d, name, text)
    rc, got, log = child(PCBGEN_CHILD, p, rot, mirror, timeout=180, cwd=d)
    return (got if rc == 0 else None), (log if rc != 0 else (got or {}).get("log", "")) + f" rc={rc}"


def a240_contours():
    print("[A240 a240_contours] ImportEdgeFeature 가 첫 OE·SE 에서 읽기를 멈춰 PCB 피처 파일 하나에서 윤곽 하나만 읽었다")
    d = BASE / "a240_contours"
    d.mkdir()
    for crlf in (False, True):
        got, log = edge_run(d, "multi.txt", MULTI, crlf)
        check(f"면 둘·윤곽 셋(섬·구멍·섬){' CRLF' if crlf else ''}: 윤곽 3 · 면 [1,1,2] · 구멍 [F,T,F] (예전엔 첫 윤곽 하나)",
              got is not None and got["contours"] == 3 and got["keys"] == 3 and got["surf"] == [1, 1, 2]
              and got["hole"] == [False, True, False], (json.dumps(got) if got else log)[-500:])
    # 옛 꼴 — 윤곽 하나(리포 예제 feature.txt)는 읽은 변이 그대로
    feat = (GEN / "KooODBCADManager" / "feature.txt").read_text()
    got, log = edge_run(d, "feature.txt", feat, edges=True)
    want = {"1": [[0.0, 0.0, 50.0, 0.0], [50.0, 0.0, 50.0, 50.0], [50.0, 50.0, 0.0, 50.0], [0.0, 50.0, 0.0, 0.0]]}
    check("리포 feature.txt(윤곽 하나 — 옛 꼴): 변 넷이 예전과 같은 키 1 에 · 윤곽 1", got is not None and got["edges"] == want
          and got["contours"] == 1, (json.dumps(got) if got else log)[-500:])
    # OE 뒤의 L 줄은 윤곽에 붙지 않고 따로(예전엔 OE 에서 멈춰 읽지 않음)
    got, log = edge_run(d, "tail_line.txt", SQUARE + "L 0 0 10 0 1 P 0\n", edges=True)
    check("윤곽 뒤 L 줄: 윤곽 변 넷 그대로 · L 줄은 따로 한 키(윤곽에 붙지 않는다)", got is not None and got["contours"] == 1
          and got["lines"] == 1 and sorted(len(v) for v in got["edges"].values()) == [1, 4], (json.dumps(got) if got else log)[-500:])
    # PCB.Generate — 섬마다 솔리드, 구멍은 같은 면의 섬에서 뺀다
    for rot, mir in ((0, False), (90, True), (270, False)):
        got, log = pcbgen_run(d, "multi_gen.txt", MULTI, rot, mir)
        check(f"PCB.Generate(Rotation {rot}, Mirror {mir}): 섬 둘·구멍 하나 → 솔리드 부피 [5, 120] (두께 0.05 — 구멍 10×10 을 뺀 50×50) "
              "(예전엔 [125] 하나)", got is not None and got["islands"] == 2 and got["holes"] == 1 and got["vols"] == [5.0, 120.0], log[-500:])
    got, log = pcbgen_run(d, "square.txt", SQUARE)
    check("윤곽 하나·구멍 없음(옛 꼴): 부피 [125] · 알림 없음", got is not None and got["vols"] == [125.0] and "⚠️" not in got["log"], log[-400:])
    # 점 둘 이하 윤곽(L 줄 하나) — 예전엔 윤곽 앞의 L 줄도 segfault
    for why, text in (("윤곽 앞 L 줄(옛 코드는 segfault)", "L 0 0 10 0 1 P 0\n" + SQUARE),
                      ("윤곽 뒤 L 줄(예전엔 OE 에서 멈춰 읽지 않던 줄)", SQUARE + "L 0 0 10 0 1 P 0\n")):
        got, log = pcbgen_run(d, "line.txt", text)
        check(f"{why}: 면이 안 되는 윤곽은 건너뛰고 [125] · ⚠️ 「면을 만들 수 없는 윤곽 1개」",
              got is not None and got["vols"] == [125.0]
              and "⚠️ PCB 피처에서 면을 만들 수 없는 윤곽 1개(점 둘 이하 — L 줄 하나 등)는 건너뛴다" in got["log"], log[-500:])


def zip_member(zp, member, out):
    with zipfile.ZipFile(zp) as z:
        out.write_bytes(z.read(member))
    return out


def shoelace(text):
    """피처 글에서 면마다 섬·구멍 윤곽 넓이(OB·OS 꼭짓점 — OC 없음)를 시험이 직접 잰다."""
    isl, hol, cur = [], [], None
    for ln in text.splitlines():
        v = ln.split(" ")
        if v[0] == "OB":
            cur = [v[3].strip(), [(float(v[1]), float(v[2]))]]
        elif v[0] == "OS" and cur:
            cur[1].append((float(v[1]), float(v[2])))
        elif v[0] == "OC":
            raise ValueError("OC 가 있다")
        elif v[0] == "OE" and cur:
            p = cur[1]
            a = abs(0.5 * sum(p[i][0] * p[i + 1][1] - p[i + 1][0] * p[i][1] for i in range(len(p) - 1)))
            (hol if cur[0] == "H" else isl).append(a)
            cur = None
    return isl, hol


def a240_real():
    print("[A240 a240_real] 실제 ODB++ 피처 — 윤곽 수 = 파일의 OB 수(섬·구멍)")
    d = BASE / "a240_real"
    d.mkdir()
    zp = dist_file("odb.zip")
    if zp is None:
        print("  (실제 ODB++ 자료 dist/KooAutomatedModeller2/odb.zip 가 없어 건너뜀)")
        return
    for member, cont, holes, lines in (("steps/pcb/profile", 1, 0, 0), ("steps/pcb/layers/top/features", 21, 15, 255),
                                       ("steps/pcb/layers/mechanical26/features", 4, 0, 4453 + 149)):
        p = zip_member(zp, member, d / "feat.txt")
        rc, got, log = child(EDGE_CHILD, p, "0", timeout=300, cwd=d)
        check(f"odb.zip {member}: 윤곽 {cont}(구멍 {holes}) · L·A 줄 {lines} "
              + ("(윤곽 하나뿐인 보드 외곽 — 옛 꼴)" if cont == 1 else "(예전엔 윤곽 1 — 첫 OE 에서 멈춤)"),
              rc == 0 and got is not None and got["contours"] == cont and got["holes"] == holes and got["lines"] == lines,
              (json.dumps(got) if got else log)[-400:])
    af = dist_file("ArrayTestFeature.txt")
    if af is not None:
        rc, got, log = child(EDGE_CHILD, af, "0", timeout=300, cwd=d)
        check("ArrayTestFeature.txt(OE 없는 L·A 피처 — 옛 코드도 끝까지 읽던 꼴): 윤곽 0 · L·A 줄 3028 그대로",
              rc == 0 and got is not None and got["contours"] == 0 and got["keys"] == 3028, (json.dumps(got) if got else log)[-400:])


PCB_TAIL = ("Mirror,{mir}\nLayup,A,B\nThickness,2.0E-05,3.0E-05\nMaterialFileName,mat.txt\nPatternFeatures,./l1/features,A\n"
            "SymbolsFolder,symbols\nWarpage,None\n*End\n")


def a240_kam():
    print("[A240 a240_kam] KAM PCB 진입점 끝까지 — 피처의 모든 섬이 솔리드로, 구멍은 빠진다")
    d = BASE / "a240_kam"
    d.mkdir()
    write(d, "multi.txt", MULTI)
    write(d, "pcb.txt", "*PCB\nFileName,multi.txt\nLocation,0.0,0.0,0.0\nRotation,90\n" + PCB_TAIL.format(mir="True"))
    prc, out = kam(["PCB", "pcb.txt", d, "false"], timeout=300)
    got = stepbox(d / "PCB_0.stp") if (d / "PCB_0.stp").exists() else None
    check("KAM PCB 합성 피처(면 둘·섬 둘·구멍 하나, Rotation 90·Mirror True, 두께 0.05): 종료 코드 0 · STEP 솔리드 둘 [5, 120] "
          "(예전엔 [125] 하나)", prc == 0 and got is not None and got["solids"] == [5.0, 120.0], f"rc={prc} {got} " + out[-500:])
    zp = dist_file("odb.zip")
    if zp is None:
        print("  (실제 ODB++ 자료가 없어 실제 top 층 시험은 건너뜀)")
        return
    text = zip_member(zp, "steps/pcb/layers/top/features", d / "top.txt").read_text()
    isl, hol = shoelace(text)
    want = (sum(isl) - sum(hol)) * 0.05
    write(d, "pcb_top.txt", "*PCB\nFileName,top.txt\nLocation,0.0,0.0,0.0\nRotation,0\n" + PCB_TAIL.format(mir="False"))
    for f in ("PCB_0.stp",):
        if (d / f).exists():
            (d / f).unlink()
    prc, out = kam(["PCB", "pcb_top.txt", d, "false"], timeout=600)
    got = stepbox(d / "PCB_0.stp") if (d / "PCB_0.stp").exists() else None
    check(f"KAM PCB 실제 odb.zip top 층(섬 {len(isl)}·구멍 {len(hol)}·L 줄 255): 종료 코드 0 · 솔리드 {len(isl)} · 부피 = (섬 − 구멍 넓이) × 0.05 "
          f"= {want:.6f} (상대 1e-6) · ⚠️ L 줄 255 건너뜀 (예전엔 L 줄에서 segfault)",
          prc == 0 and got is not None and len(got["solids"]) == len(isl) and abs(got["volume"] - want) <= 1e-6 * want
          and "면을 만들 수 없는 윤곽 255개" in out, f"rc={prc} {got} " + out[-500:])


# ---------------------------------------------------------------- A239 PKG STEP 배치 회전
MAT = ("**Material,1\n*MAT_ELASTIC_TITLE\nSteel\n$$     MID        RO         E        PR\n"
       "         1    7800.02.10000E11      0.30\n**End\n")
MESH_KEYS = "MeshGenerationType,Solid,Hexa\nMeshPath,PackageMesh\nMeshSizeInPlane,0.25\nNumberofElementinThickness,1\nMaterialID,1\n"


def pkg_text(rot, mesh=False, head=""):
    return (head + (f"*Rotation,{rot}\n" if rot is not None else "") + "*Layer,A\nLocation,1.0,0.5,0\nLength,2.0,1.0\nThickness,0.1\n"
            + (MESH_KEYS + "*Material\nmat.txt\n" if mesh else "") + "*End\n")


def deck_xy_box(path):
    """덱 *NODE 의 x·y 최소·최대(시험이 직접 읽는다)."""
    xs, ys, mode = [], [], False
    for ln in open(path):
        if ln.startswith("*"):
            mode = ln.strip().upper().startswith("*NODE")
            continue
        if mode and ln.strip() and not ln.startswith("$"):
            xs.append(float(ln[8:24]))
            ys.append(float(ln[24:40]))
    return [min(xs), min(ys)], [max(xs), max(ys)]


def step_body(path):
    """STEP 바이트에서 만든 시각이 든 FILE_NAME 머리 줄을 뺀다."""
    return b"".join(ln for ln in Path(path).read_bytes().splitlines(True) if not ln.startswith(b"FILE_NAME("))


def pkg_step(d, name, text, gen=None):
    write(d, name, text)
    out_step = d / name.replace(".txt", ".step")
    if out_step.exists():
        out_step.unlink()
    rc, out = kam(["PKG", name, d, "false"], timeout=300, gen=gen)
    return rc, (stepbox(out_step) if out_step.exists() else None), out


def close(a, b, tol=1e-6):
    return a is not None and b is not None and all(abs(x - y) <= tol for x, y in zip(a, b))


def a239_steprot():
    print("[A239 a239_steprot] PKG STEP 출력에 배치 회전(*Rotation)이 안 들어갔다 — 메시 덱 절점에만 먹었다")
    d = BASE / "a239_steprot"
    d.mkdir()
    (d / "mat.txt").write_text(MAT)
    # 같은 입력의 메시 덱 — 절점 bbox 가 기준(덱은 예전부터 회전이 먹는다)
    write(d, "mesh90.txt", pkg_text(90, mesh=True))
    mrc, mout = kam(["PKG", "mesh90.txt", d, "false"], timeout=600)
    dmin, dmax = deck_xy_box(d / "mesh90.k") if (d / "mesh90.k").exists() else (None, None)
    check("기준: 메시 덱 *Rotation,90 (Location 1,0.5 · 2×1) 절점 bbox = x 0..1 · y −2..0 (시계 90° — 옛 코드도 같음)",
          mrc == 0 and close(dmin, [0.0, -2.0]) and close(dmax, [1.0, 0.0]), f"rc={mrc} {dmin} {dmax} " + mout[-300:])
    rc, got, out = pkg_step(d, "step90.txt", pkg_text(90))
    check("PKG STEP *Rotation,90: bbox x·y = 메시 덱 절점 bbox · 부피 0.2 (예전엔 회전 없이 x 0..2 · y 0..1)",
          rc == 0 and got is not None and close(got["min"][:2], dmin) and close(got["max"][:2], dmax) and got["volume"] == 0.2,
          f"rc={rc} {got} " + out[-300:])
    t = math.radians(30.5)
    ew, eh = 2 * math.cos(t) + math.sin(t), 2 * math.sin(t) + math.cos(t)
    rc, got, out = pkg_step(d, "step305.txt", pkg_text(30.5))
    w = (got["max"][0] - got["min"][0], got["max"][1] - got["min"][1]) if got else None
    check(f"PKG STEP *Rotation,30.5: bbox 폭 = 30.5° 돈 판 2×1 ({ew:.6f} × {eh:.6f}) · 부피 0.2 (예전엔 2 × 1)",
          rc == 0 and close(w, (ew, eh)) and got["volume"] == 0.2, f"rc={rc} {got} " + out[-300:])
    rc, got, out = pkg_step(d, "step_tr.txt", pkg_text(90, head="*Translation,5.0,3.0,0.0\n*Mirror,False\n*IsTop,True\n"))
    check("*Translation,5,3,0 + *Rotation,90: STEP 은 회전만(원점 기준) — 이동은 예전처럼 STEP 에 안 넣는다(덱에만)",
          rc == 0 and got is not None and close(got["min"][:2], dmin) and close(got["max"][:2], dmax), f"rc={rc} {got} " + out[-300:])
    for why, rot in (("*Rotation,0", 0), ("*Rotation 없음", None)):
        name = "step0.txt" if rot == 0 else "stepnone.txt"
        rc, got, out = pkg_step(d, name, pkg_text(rot))
        check(f"{why}(옛 꼴): bbox x 0..2 · y 0..1 · 부피 0.2 (회전 0 은 변환하지 않는다)", rc == 0 and got is not None
              and close(got["min"][:2], [0.0, 0.0]) and close(got["max"][:2], [2.0, 1.0]) and got["volume"] == 0.2, f"rc={rc} {got} " + out[-300:])
        if BASE_GEN and rc == 0:
            o = d / "old"
            o.mkdir(exist_ok=True)
            orc, ogot, oout = pkg_step(o, name, pkg_text(rot), gen=BASE_GEN)
            check(f"  옛 코드(K7_BASE_GEN)와 STEP 바이트 같음(FILE_NAME 머리 줄 빼고)", orc == 0
                  and step_body(d / name.replace(".txt", ".step")) == step_body(o / name.replace(".txt", ".step")), oout[-300:])


# ---------------------------------------------------------------- A241 잘못된 이스케이프
def a241_escape():
    print("[A241 a241_escape] \"occProject\\Generators\" 의 잘못된 이스케이프 \\G — Python 3.12 SyntaxWarning")
    import ast
    for rel in ("KooODBCADManager/PackageLayer.py", "KooODBCADManager/PackageGenerator.py", "KooODBCADManager/Capacitor.py"):
        src = (GEN / rel).read_bytes()
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            compile(src, rel, "exec")
        bad = [str(x.message) for x in w if issubclass(x.category, SyntaxWarning)]
        consts = [n.value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        check(f"{rel}: SyntaxWarning 없음 · 문자열 값 'occProject\\Generators' 는 그대로", not bad
              and any("occProject\\Generators" in c for c in consts), "; ".join(bad))
    with open(GEN / "KooODBCADManager" / "PackageLayer.py", "rb") as f:
        crlf = f.read().count(b"\r\n")
    check("  PackageLayer.py 줄끝 CRLF 그대로", crlf > 3000, str(crlf))


# ---------------------------------------------------------------- A238 빠진 키
REQUIRED = ("FileName", "Location", "Rotation", "Mirror", "Layup", "Thickness", "MaterialFileName", "SymbolsFolder", "Warpage")
FULL = {"*PCB": "*PCB\nFileName,feature.txt\nLocation,0.0,0.0,0.0\nRotation,0\n" + PCB_TAIL.format(mir="False"),
        "*ArrayPCB": "*ArrayPCB\nFileName,array_feature.txt\nLocation,0.0,0.0,0.0\nRotation,0\n" + PCB_TAIL.format(mir="False")}
ARRAY_FEATURE = ("U MM\nL 0 0 10 0 1 P 0 1\nL 10 0 10 5 1 P 0 1\nL 10 5 0 5 1 P 0 1\nL 0 5 0 0 1 P 0 1\n"
                 "L 2 1 4 1 1 P 0 101\nL 4 1 4 3 1 P 0 101\nL 4 3 2 3 1 P 0 101\nL 2 3 2 1 1 P 0 101\n")
KEYS_CHILD = r"""
import contextlib, io, json, os, sys, traceback
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.ODBCADManager import ODBCADManager
res = []
for name, mode in json.loads(sys.argv[2]):
    m = ODBCADManager()
    buf = io.StringIO()
    code, err = None, None
    try:
        with contextlib.redirect_stdout(buf):
            m.ImportModellingOptions(os.getcwd(), name)
            if mode == "PCB":
                m.ImportPCBs()
            elif mode == "ArrayPCB":
                m.ImportArrayPCBs()
    except SystemExit as e:
        code = e.code
    except Exception as e:
        err = "%s: %s" % (type(e).__name__, e)
    res.append({"name": name, "exit": code, "err": err, "log": buf.getvalue()[-1500:]})
print("RESULT " + json.dumps(res, ensure_ascii=False))
"""


def drop(text, *keys):
    return "".join(ln for ln in text.splitlines(True) if ln.split(",")[0] not in keys)


def a238_keys():
    print("[A238 a238_keys] *PCB·*ArrayPCB 블록에서 PatternFeatures 밖 키를 빠뜨리면 IndexError traceback")
    d = BASE / "a238_keys"
    d.mkdir()
    (d / "feature.txt").write_text((GEN / "KooODBCADManager" / "feature.txt").read_text())
    write(d, "array_feature.txt", ARRAY_FEATURE)
    cases = []
    for blk, mode in (("*PCB", "PCB"), ("*ArrayPCB", "ArrayPCB")):
        for k in REQUIRED:
            name = f"{mode}_no_{k}.txt"
            write(d, name, drop(FULL[blk], k))
            cases.append([name, mode, blk, 1, [k]])
        name = f"{mode}_two_missing.txt"
        write(d, name, drop(FULL[blk], "Layup", "Warpage"))
        cases.append([name, mode, blk, 1, ["Layup", "Warpage"]])
        name = f"{mode}_second_ok.txt"   # 앞 블록에 Layup 이 없고 뒤 블록은 다 있음 — 예전엔 뒤 블록 Layup 이 앞 블록에 붙고 둘째에서 IndexError
        write(d, name, drop(FULL[blk], "Layup").replace("*End\n", "") + FULL[blk])
        cases.append([name, mode, blk, 1, ["Layup"]])
    rc, got, log = child(KEYS_CHILD, json.dumps([[c[0], c[1]] for c in cases]), timeout=600, cwd=d)
    res = {r["name"]: r for r in got} if got else {}
    for name, mode, blk, nth, keys in cases:
        r = res.get(name)
        line = f"🔴 {blk} 블록 {nth}번째에 키가 빠졌다: {'·'.join(keys)}"
        ok = r is not None and r["exit"] == 1 and r["err"] is None and r["log"].count(line) == 1 and r["log"].count("🔴") == 1
        check(f"{name}: 종료 코드 1 · 「{line}」 한 줄 (예전엔 " + ("말없이 아무것도 안 만듦" if keys == ["FileName"] else "IndexError traceback")
              + ")", ok, json.dumps(r, ensure_ascii=False)[-600:] if r else log[-600:])
    # 결함이 닿지 않는 입력 — PatternFeatures 만 빠짐·다 있음은 그대로 형상까지, 읽기만 하면(PBA 등) 빠진 키가 있어도 그대로
    names = []
    for blk, mode in (("*PCB", "PCB"), ("*ArrayPCB", "ArrayPCB")):
        write(d, f"{mode}_no_pattern.txt", drop(FULL[blk], "PatternFeatures"))
        names += [[f"{mode}_no_pattern.txt", mode]]
    write(d, "read_only.txt", drop(FULL["*PCB"], "Layup") + "*ODB\nODBFile,board.zip\nZLocation,0.5\n*End\n")
    names += [["read_only.txt", "read"]]
    rc, got, log = child(KEYS_CHILD, json.dumps(names), timeout=600, cwd=d)
    res = {r["name"]: r for r in got} if got else {}
    for name, mode in names[:2]:
        r = res.get(name)
        check(f"{name}(PatternFeatures 만 빠짐 — 블록마다 빈 사전): 형상까지 · 🔴 없음", r is not None and r["exit"] is None and r["err"] is None
              and "🔴" not in r["log"] and "Done." in r["log"], json.dumps(r, ensure_ascii=False)[-500:] if r else log[-500:])
    r = res.get("read_only.txt")
    check("read_only.txt(*PCB 에 Layup 없음 + *ODB — 읽기만, PBA 꼴): 멈추지 않는다(형상 단계에서만 본다)", r is not None and r["exit"] is None
          and r["err"] is None and "🔴" not in r["log"], json.dumps(r, ensure_ascii=False)[-500:] if r else log[-500:])
    # KAM 진입점(위 자식이 STEP 을 쓴 폴더와 떼어 둔다)
    k = d / "kam"
    k.mkdir()
    for f in ("feature.txt", "array_feature.txt", "PCB_no_Warpage.txt", "ArrayPCB_no_Thickness.txt"):
        shutil.copy(d / f, k / f)
    for mode, name, key in (("PCB", "PCB_no_Warpage.txt", "Warpage"), ("ArrayPCB", "ArrayPCB_no_Thickness.txt", "Thickness")):
        prc, out = kam([mode, name, k, "false"], timeout=300)
        blk = "*PCB" if mode == "PCB" else "*ArrayPCB"
        check(f"KAM {mode}({key} 빠짐): 종료 코드 1 · 🔴 「{blk} 블록 1번째에 키가 빠졌다: {key}」 · traceback 없음 · STEP 없음",
              prc == 1 and f"🔴 {blk} 블록 1번째에 키가 빠졌다: {key}" in out and "Traceback" not in out
              and not (k / f"{mode}_0.stp").exists(), f"rc={prc} " + out[-500:])


ITEMS = {"a240_contours": a240_contours, "a240_real": a240_real, "a240_kam": a240_kam, "a239_steprot": a239_steprot,
         "a241_escape": a241_escape, "a238_keys": a238_keys}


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
