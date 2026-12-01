#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K5(KAM — RectangleFilletCut 무한 루프·RectangleTube 오타·다각형 블록 파일 끝·gmsh 메시 잠금) 항목을 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K5 — KooAutomatedModeller(KAM) gmsh 메시 잠금·PKG 블록 결함 셋.

  [A130] PKG RectangleFilletCut 블록 — 끝 줄 비교가 `svector2[0] == "EndRectangleFilletCut"` 라 줄바꿈이 붙은 끝 줄
        ("EndRectangleFilletCut\n")을 알아보지 못해, 바르게 쓴 블록도 끝나지 않았다(파일 끝의 "" 를 끝없이 읽음 — KAM 이 멈춤).
        → 다른 블록 끝(EndCrackBox·**EndScript)처럼 소문자 포함 비교. EndRectangleFilletCut 없이 파일이 끝나면 블록을 끝낸다 —
        블록 안이 RFCFillet·RFCChamfer·빈 줄·주석뿐이면 ⚠️ 와 함께 읽은 자름으로 만들고, 그 밖의 줄(뒤 도형·절을 삼킴)이 있었으면
        그 줄을 짚고 🔴 종료 코드 1(K4 A121 꼴). 마지막 줄 "EndRectangleFilletCut"(줄바꿈 없음)·"EndRectangleFilletCut," 옛 꼴은 그대로
        시험은 자식 프로세스 + 시간 제한으로 돈다
        (이어서 — a130m) 그렇게 닿게 된 RectangleFilletCut 솔리드 Hexa 메시가 판 면(z)을 z−0.5 의 자름 면으로 잘라(겹치지 않음) 자름
        없는 판을 밀었다 → 셸 갈래처럼 자름 면을 프리즘으로 세워 자른다. 판정은 덱 부피 = 자름 둘을 뺀 판(상대 0.5%, 자름이 빠지면 +13%)
  [A131] PackageLayer.GenerateRectangleTubeShape 솔리드 갈래의 메시 관리자 인자가 self.materialManage·self.nodesetManagerr(오타)라
        솔리드 RectangleTube 메시 모드(Hexa·Tetra)가 AttributeError 로 죽었다 → materialManager·nodesetManager. 판정은 시험이 덱을 직접
        읽어 — 관 파트 하나·요소 꼴·MID, 관 부피 = 바깥 − 안 × 층 두께(평면 형상이라 상대 1e-9)
  [A132] PKG Part 다각형(OE) 블록(Polynomial·PolynomialCut·PolynomialSweep·ShieldCan) — 점 줄을 OE 까지 읽는 루프가 파일 끝("")·빈 줄·
        점이 아닌 줄에서 IndexError·ValueError traceback 이었다 → 윤곽 읽기 하나로(K4 A121 꼴): OE 없이 파일 끝이면 블록을 끝내고 ⚠️
        (점이 셋보다 적으면 🔴), 빈 줄·주석은 건너뜀, 점이 아닌 줄(OE 를 빠뜨려 삼킨 뒤 절·다음 Part 머리 줄)은 그 수와 첫 줄을 짚고
        🔴 종료 코드 1. OE 로 끝나는 옛 꼴은 같은 점(리포 말뭉치 2364 개 대조는 커밋 기록)
  [A129] AIRMESH gmsh 메시 잠금 — gmsh 는 generate 가 예외로 끝나면 메시 잠금을 풀지 않아 같은 세션의 뒤 generate 가 모두 「I'm busy」로
        아무것도 하지 않았다: tetra·버퍼 사다리의 다음 알고리즘과 헥사 코어 실패 뒤 tetra 폴백이 요소 0 → E_INTERNAL 「tet4 외 발견:
        set()」(hex_core 는 버퍼 게이트 실패 뒤 같은 끝). → 예외가 나면 세션을 닫고 다시 띄워 처음부터(같은 입력이라 같은 모델) 남은
        길로 — 산출은 남은 알고리즘으로 처음부터 돈 것과 바이트 같다. 예외 없이 볼륨이 비면 그 알고리즘은 실패(예전엔 빈 볼륨으로
        status ok). 시험은 첫 3D generate 를 진짜 gmsh 예외(얇은 틈 공기의 HXT PLC 오류)로 바꾸는 주입과, 주입 없는 실제 입력(얇은 틈
        구 — hxt·delaunay 진짜 예외, frontal 은 틈 볼륨을 비움)·꼭짓점 맞닿은 상자(A123 검사를 끈 옛 길)로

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


def deck_parts(path):
    """KAM 덱의 파트별 {제목: {mid, n, kinds(서로 다른 절점 수 → 요소 수), vol, neg}} — 시험이 직접 센다. 부피는 8칸 요소를 사면체
    여섯으로(겹친 절점은 부피 0 사면체가 되어 사면체 n1 n2 n3 n4 n4…·오면체 n1…n4 n5 n5 n6 n6 꼴도 같은 식)."""
    import numpy as np

    def tet(a, b, c, d):
        return float(np.dot(np.cross(b - a, c - a), d - a) / 6.0)

    nodes, parts, elems, key, pend = {}, {}, [], None, []
    for ln in open(path, errors="replace"):
        if ln.startswith("*"):
            key, pend = ln.strip().upper(), []
            continue
        if ln.startswith("$") or not ln.strip():
            continue
        if key == "*NODE":
            nodes[int(ln[:8])] = np.array((float(ln[8:24]), float(ln[24:40]), float(ln[40:56])))
        elif key == "*PART":
            pend.append(ln.rstrip("\n"))
            if len(pend) == 2:
                f = pend[1].split()
                parts[int(f[0])] = [pend[0].strip(), int(f[2])]
        elif key == "*ELEMENT_SOLID":
            elems.append([int(v) for v in ln.split()])
    out = {}
    for pid, (title, mid) in parts.items():
        n, vol, neg, kinds = 0, 0.0, 0, {}
        for e in elems:
            if e[1] != pid:
                continue
            n += 1
            u = len(set(e[2:10]))
            kinds[u] = kinds.get(u, 0) + 1
            p = [nodes[i] for i in e[2:10]]
            v = sum(tet(p[a], p[b], p[c], p[d]) for a, b, c, d in
                    ((0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6)))
            vol += v
            neg += v <= 0
        out[title] = {"mid": mid, "n": n, "kinds": kinds, "vol": vol, "neg": neg}
    return out


# ---------------------------------------------------------------- A131
# 솔리드 RectangleTube 메시 — 바깥 (L+t)×(W+t), 안 (L−2t)×(W−2t)(옛 형상 그대로 — 벽 1.5t, 새로 찾은 것으로 보고), 층 두께 0.2
A131_PKG = ("*Layer,Frame\nLocation,0,0,0.0\nThickness,0.2\nMeshGenerationType,Solid,{mt}\nMeshPath,PackageMesh\n"
            "MeshSizeInPlane,0.05\nNumberofElementinThickness,2\nMaterialID,1\nRectangleTube,0.0,0.0,1.0,0.6,0.1\n*Material\nmat.txt\n*End\n")
A131_VOL = ((1.0 + 0.1) * (0.6 + 0.1) - (1.0 - 0.2) * (0.6 - 0.2)) * 0.2


def a131():
    print("[A131] PackageLayer RectangleTube 솔리드 메시 — self.materialManage·self.nodesetManagerr 오타로 AttributeError")
    d = BASE / "a131"
    d.mkdir()
    for mt, kind in (("Hexa", (8, 6)), ("Tetra", (4,))):     # Hexa = 4각 위주 2D 메시를 두께로 밀어 — 3각에서 오면체가 섞인다
        w = d / mt
        w.mkdir()
        (w / "mat.txt").write_text(MAT)
        (w / "tube.txt").write_text(A131_PKG.format(mt=mt))
        prc, out = kam(["PKG", "tube.txt", w, "false"], w, timeout=600)
        ok = prc == 0 and "Complete Exporting DynaMesh" in out and (w / "tube.k").exists()
        check(f"솔리드 {mt}: KAM PKG rc 0 · 'Complete Exporting DynaMesh'(예전엔 AttributeError 'materialManage' — 종료 코드 1)",
              ok, f"rc={prc} " + out[-1000:])
        if not ok:
            continue
        parts = deck_parts(w / "tube.k")
        tube = {k: v for k, v in parts.items() if k.startswith("Frame_RectangleTubeMesh")}
        v = next(iter(tube.values()), {})
        check(f"  {mt}: 파트 Frame_RectangleTubeMesh<번호> 하나 · 요소 {'·'.join(map(str, kind))}절점 · 부피 양수 · MID = 층 MaterialID 1",
              len(tube) == 1 and v.get("n", 0) > 0 and set(v.get("kinds", {})) <= set(kind) and kind[0] in v.get("kinds", {})
              and v.get("neg") == 0 and v.get("mid") == 1, json.dumps(parts)[:800])
        check(f"  {mt}: 관 부피 = 바깥 1.1×0.7 − 안 0.8×0.4, × 두께 0.2 = {A131_VOL:.6g}(상대 1e-9 — 평면 형상이라 이산값 = 해석값)",
              tube and abs(v["vol"] - A131_VOL) <= 1e-9 * A131_VOL, f"{v.get('vol')!r} vs {A131_VOL!r}")
        check(f"  {mt}: 판정기가 아는 불량(안 구멍이 빠진 판 1.1×0.7×0.2)을 부피로 잡는다", abs(1.1 * 0.7 * 0.2 - A131_VOL) > 1e-9 * A131_VOL)
        names = sorted(p.name for p in (w / "PackageMesh").iterdir()) if (w / "PackageMesh").is_dir() else []
        check(f"  {mt}: 메시 파일이 PackageMesh/ 에 그 파트 이름으로", all(k + ".msh" in names for k in tube), str(names[:6]))


# ---------------------------------------------------------------- A132
A132_HEAD = "*Layer,Pkg,Defined\nLocation,0,0\nThickness,0.5\n"
A132_SQ = "OB 0 0 I\nOS 1 0\nOS 1 1\nOS 0 1\nOS 0 0\n"          # 1×1 정사각형(ODB++ 꼴 — 첫 점을 끝에서 되풀이)
A132_SQ_PTS = [[0.0, 1.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 1.0, 0.0]]
A132_HOLE = "OB 0.25 0.25 H\nOS 0.75 0.25\nOS 0.75 0.75\nOS 0.25 0.75\nOS 0.25 0.25\n"
A132_HOLE_PTS = [[0.25, 0.75, 0.75, 0.25, 0.25], [0.25, 0.25, 0.75, 0.75, 0.25]]
A132_TAIL = "*Material\nmat.txt\n*End\n"


def a132_poly(lay):
    return [[p[0], p[1]] for p in lay["polynomialPartList"]]


def a132():
    print("[A132] PKG 다각형(OE) 블록 — OE 없이 파일 끝에 닿으면 IndexError traceback 이었다")
    d = BASE / "a132"
    d.mkdir()
    (d / "mat.txt").write_text(MAT)
    poly = "Part,Polynomial,Solid,1\n"
    # 옛 꼴 — 고치기 전에도 같아야 한다
    for name, text, why in (("ok.txt", A132_HEAD + poly + A132_SQ + "OE\n" + A132_TAIL, "OE 로 끝나는 다각형 뒤에 절"),
                            ("ok_last.txt", A132_HEAD + poly + A132_SQ + "OE", "마지막 줄 OE(줄바꿈 없음)")):
        rc, got, log = import_run(d, name, text)
        ok = rc == 0 and got is not None and got["exit"] is None and len(got["layers"]) == 1
        check(f"옛 꼴 — {why}: 읽힌다(rc 0)", ok, (log or "")[-800:])
        if ok:
            check(f"  {why}: 다각형 하나(점 다섯) · 알림 없음", a132_poly(got["layers"][0]) == [A132_SQ_PTS]
                  and "OE" not in got["log"], json.dumps(a132_poly(got["layers"][0])) + got["log"][-300:])
    # 파일 끝 — 예전엔 IndexError traceback
    for name, text, why in (("eof.txt", A132_HEAD + poly + A132_SQ, "점 줄 뒤 파일 끝"),
                            ("eof_nonl.txt", A132_HEAD + poly + A132_SQ.rstrip("\n"), "마지막 점 줄에 줄바꿈 없음"),
                            ("eof_blank.txt", A132_HEAD + poly + A132_SQ + "\n# 주석\n$ 주석\n\n", "점 줄 뒤 빈 줄·주석만")):
        rc, got, log = import_run(d, name, text)
        ok = rc == 0 and got is not None and got["exit"] is None and len(got["layers"]) == 1 and "Traceback" not in (log or "")
        check(f"OE 없음 — {why}: traceback 없이 끝난다(rc 0, 예전엔 IndexError)", ok, (log or "")[-800:])
        if ok:
            check(f"  {why}: 읽은 점 다섯으로 다각형 하나 · ⚠️ 「OE 없이 파일 끝」 한 번",
                  a132_poly(got["layers"][0]) == [A132_SQ_PTS] and got["log"].count("OE 없이 파일 끝") == 1 and "⚠️" in got["log"],
                  json.dumps(a132_poly(got["layers"][0])) + " " + got["log"][-600:])
    # 삼킨 줄·점 모자람 — 🔴 종료 코드 1 (예전엔 IndexError·ValueError traceback)
    for name, text, marks, why in (
            ("eof_lost.txt", A132_HEAD + poly + A132_SQ + A132_TAIL, ["줄 3개", "'*Material'"], "OE 를 빠뜨려 뒤 절을 삼킨 채 파일 끝"),
            ("next_part.txt", A132_HEAD + poly + A132_SQ + poly + A132_HOLE + "OE\n" + A132_TAIL, ["줄 1개", "'Part,Polynomial,Solid,1'"],
             "OE 를 빠뜨려 다음 Part 머리 줄을 삼킴(뒤 다각형의 OE 에서 끝남)"),
            ("eof_few.txt", A132_HEAD + poly + "OB 0 0 I\nOS 1 0\n", ["점이 2개뿐"], "점 둘 뒤 파일 끝(다각형을 만들 수 없다)")):
        rc, got, log = import_run(d, name, text)
        ok = rc == 0 and got is not None and got["exit"] == 1
        check(f"{why}: 🔴 종료 코드 1 · traceback 없음", ok and "Traceback" not in (log or ""), (log or "")[-800:])
        if ok:
            check(f"  {why}: 알림에 {' · '.join(marks)} · 다각형을 만들지 않는다",
                  "🔴" in got["log"] and all(m in got["log"] for m in marks) and all(not lay["polynomialPartList"] for lay in got["layers"]),
                  got["log"][-800:])
    # 여러 윤곽 블록 — PolynomialCut(바깥 + 자름), PolynomialSweep(아래 + 위), ShieldCan
    cut = "Part,PolynomialCut,Solid,1,False,1\n"
    for name, text, key, want, why in (
            ("cut_eof.txt", A132_HEAD + cut + A132_SQ + "OE\n" + A132_HOLE, "polynomialCutPartList",
             lambda v: v and v[0][:4] == [A132_SQ_PTS[0], A132_SQ_PTS[1], [A132_HOLE_PTS[0]], [A132_HOLE_PTS[1]]],
             "PolynomialCut 자름 윤곽이 OE 없이 파일 끝(⚠️)"),
            ("sweep_eof.txt", A132_HEAD + "Part,PolynomialSweep,1\n" + A132_SQ + "OE\n" + A132_HOLE, "polynomialSweepList",
             lambda v: v and v[0][:4] == [A132_SQ_PTS[0], A132_SQ_PTS[1], A132_HOLE_PTS[0], A132_HOLE_PTS[1]],
             "PolynomialSweep 위 윤곽이 OE 없이 파일 끝(⚠️)"),
            ("shield_eof.txt", A132_HEAD + "Part,ShieldCan,Solid,0.05,0.1,1\n" + A132_SQ, "shieldCanList",
             lambda v: v and v[0][:2] == A132_SQ_PTS, "ShieldCan 윤곽이 OE 없이 파일 끝(⚠️)")):
        rc, got, log = import_run(d, name, text)
        ok = rc == 0 and got is not None and got["exit"] is None and "Traceback" not in (log or "")
        check(f"{why}: traceback 없이 끝난다 · 읽은 윤곽 그대로 · ⚠️ 한 번",
              ok and want(got["layers"][0][key]) and got["log"].count("OE 없이 파일 끝") == 1,
              (json.dumps(got["layers"][0][key])[:500] + got["log"][-400:]) if ok else (log or "")[-800:])
    rc, got, log = import_run(d, "cut_outer_eof.txt", A132_HEAD + cut + A132_SQ)
    ok = rc == 0 and got is not None and got["exit"] == 1
    check("PolynomialCut 바깥 윤곽이 OE 없이 파일 끝 — 자름 윤곽이 없다: 🔴 종료 코드 1(자름을 말없이 빼고 만들지 않는다)",
          ok and "Traceback" not in (log or "") and "점이 0개뿐" in got["log"], (got or {}).get("log", log or "")[-800:])
    # 실제 진입점 — KooAutomatedModeller.py PKG (메시 없는 층이라 STEP 을 쓴다), STEP 부피 = 정사각형 1×1 × 두께 0.5
    for name, want_rc, marks, why in (("eof.txt", 0, ["⚠️", "Complete Exporting Step File"], "점 줄 뒤 파일 끝"),
                                      ("eof_lost.txt", 1, ["🔴", "종료 코드 1"], "뒤 절을 삼킨 채 파일 끝")):
        step = d / name.replace(".txt", ".step")
        prc, out = kam(["PKG", name, d, "false"], d, timeout=180)
        ok = prc == want_rc and all(m in out for m in marks) and "Traceback" not in out and (step.exists() if want_rc == 0 else True)
        check(f"KAM PKG 진입점 — {why}: 종료 코드 {want_rc} · {' · '.join(marks)} · traceback 없음", ok, f"rc={prc} " + out[-800:])
        if ok and want_rc == 0:
            _, vols, vlog = child(STEP_VOLUMES, step)
            check("  STEP 솔리드 부피 = 정사각형 1×1 × 두께 0.5(상대 1e-9)", vols is not None and len(vols) == 1
                  and abs(vols[0] - 0.5) <= 1e-9 * 0.5, f"{vols} " + (vlog or "")[-300:])


# ---------------------------------------------------------------- A129
# AIRMESH 한 번(설정 하나 — 자식마다). poison = 첫 3D generate 를 진짜 gmsh 예외로 바꾼다: 상자 − 거의 겹친 구면 둘(얇은 틈 공기)을
# HXT 로 메시해 「PLC Error … HXT 3D mesh failed」 — 이 세션에 gmsh 메시 잠금이 남는다(옛 코드는 같은 세션에서 다음 알고리즘·폴백을 돈다).
# nosharecheck = 꼭짓점 맞닿은 상자의 버퍼 앞 검사(A123)를 꺼 버퍼 HXT 가 진짜로 실패하게(K4 가 찾은 옛 길)
A129_RUN = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import gmsh
WD, step, mesh, h, pad = sys.argv[2], sys.argv[3], json.loads(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6])
mode = sys.argv[7] if len(sys.argv) > 7 else ""
if mode == "poison":
    real, state = gmsh.model.mesh.generate, {"n": 0}

    def poisoned(dim=3):
        if dim != 3 or state["n"]:
            return real(dim)
        state["n"] = 1
        cur = gmsh.model.getCurrent()
        keep = {k: gmsh.option.getNumber(k) for k in ("Mesh.Algorithm3D", "Mesh.MeshSizeMin", "Mesh.MeshSizeMax")}
        gmsh.model.add("poison")
        o = gmsh.model.occ
        box = o.addBox(-9, -9, -9, 18, 18, 18)
        a, b = o.addSphere(0, 0, 0, 6), o.addSphere(0, 0, 0, 5.05)
        hollow, _ = o.cut([(3, a)], [(3, b)])
        o.cut([(3, box)], hollow + [(3, o.addSphere(0, 0, 0, 5))])
        o.synchronize()
        for k, v in (("Mesh.Algorithm3D", 10), ("Mesh.MeshSizeMin", 2.0), ("Mesh.MeshSizeMax", 2.0)):
            gmsh.option.setNumber(k, v)
        err = None
        try:
            real(3)
        except Exception as e:
            err = str(e)
        for k, v in keep.items():
            gmsh.option.setNumber(k, v)
        gmsh.model.remove()
        gmsh.model.setCurrent(cur)
        if err is None:
            raise SystemExit("독 모델이 실패하지 않았다 — 시험 장치 고장")
        raise Exception("주입한 gmsh 예외: " + err)

    gmsh.model.mesh.generate = poisoned
elif mode == "nosharecheck":
    import numpy as np
    from KooAirMesh import AirMeshHexCore as HC
    HC._shared_shell_nodes = lambda shells: np.zeros(0, np.int64)
from KooAirMesh.AirMeshGenerator import run_from_config
os.makedirs(WD, exist_ok=True)
json.dump({"airmesh_version": 1, "input_step": step, "mesh_size": h, "padding": pad, "mesh": mesh},
          open(os.path.join(WD, "airmesh.json"), "w"))
os.chdir(WD)
run_from_config(os.path.join(WD, "airmesh.json"))
rep = json.load(open("airmesh_report.json"))
vols = None
if rep["status"] == "ok" and rep.get("mesh", {}).get("mode") != "hex_core":
    import numpy as np
    gmsh.initialize(readConfigFiles=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.open("airmesh_air.msh")
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        pos = np.full(int(tags.max()) + 1, -1)
        pos[tags] = np.arange(len(tags))
        X = xyz.reshape(-1, 3)
        vols = {}
        for _, t in gmsh.model.getEntities(3):
            n, v = 0, 0.0
            for et, _, en in zip(*gmsh.model.mesh.getElements(3, t)):
                tt = pos[np.asarray(en, np.int64).reshape(-1, 4)]
                a, b, c, d = (X[tt[:, k]] for k in range(4))
                v += float((np.einsum("ij,ij->i", np.cross(b - a, c - a), d - a) / 6.0).sum())
                n += len(tt)
            vols[t] = [n, v]
    finally:
        gmsh.finalize()
m = rep.get("mesh", {})
print("RESULT " + json.dumps({"status": rep["status"], "error": rep.get("error"), "mode": m.get("mode"),
                              "algo": m.get("algorithm3d_used"), "fb": m.get("fallback_triggered"), "n_tets": m.get("n_tets"),
                              "hex_core": rep.get("hex_core"), "restarts": rep.get("gmsh_restarts", []), "warnings": rep["warnings"],
                              "air_discrete": rep.get("volumes", {}).get("air_discrete"), "msh_vols": vols}, ensure_ascii=False))
"""
A129_STEPS = r"""
import sys
import gmsh
gmsh.initialize(readConfigFiles=False)
gmsh.option.setNumber("General.Terminal", 0)
o = gmsh.model.occ
gmsh.model.add("gap")            # 속 빈 구(6 / 5.05) 안에 구 5 — 틈 0.05 가 h 2 의 면 처짐(약 0.1)보다 좁아 두 면 메시가 엇갈린다
a, b = o.addSphere(0, 0, 0, 6), o.addSphere(0, 0, 0, 5.05)
o.cut([(3, a)], [(3, b)])
o.addSphere(0, 0, 0, 5)
o.synchronize()
gmsh.write(sys.argv[2])
gmsh.model.remove()
gmsh.model.add("corner")         # 꼭짓점으로만 맞닿은 상자 둘(K4 A123)
o.addBox(0, 0, 0, 10, 10, 10)
o.addBox(10, 10, 10, 10, 10, 10)
o.synchronize()
gmsh.write(sys.argv[3])
gmsh.finalize()
"""
A129_FILES = ("airmesh_air.msh", "airmesh_air.stl", "airmesh_cavity.stl", "airmesh_outer_box.stl")


def a129():
    import filecmp
    print("[A129] gmsh 메시 잠금 — HXT 가 예외로 끝나면 같은 세션의 뒤 generate 가 「I'm busy」로 아무것도 하지 않아 사다리·폴백이 요소 0"
          " → E_INTERNAL 이었다")
    d = BASE / "a129"
    d.mkdir()
    gap, corner = d / "sph_gap.step", d / "corner.step"
    rc, _, log = child(A129_STEPS, gap, corner, timeout=300)
    check("입력 STEP 둘(얇은 틈 구·꼭짓점 맞닿은 상자)", rc == 0 and gap.exists() and corner.exists(), (log or "")[-500:])
    golden = ROOT / "Examples" / "automatedmodeller" / "airmesh_sphere" / "sphere_cyl.stp"
    runs = {}
    for name, step, mesh, h, pad, mode in (
            ("tet_poison", golden, {}, 4.0, 15.0, "poison"),
            ("tet_delaunay", golden, {"algorithm3d": "delaunay"}, 4.0, 15.0, ""),
            ("hex_poison", golden, {"mode": "hex_core"}, 4.0, 20.0, "poison"),
            ("hex_delaunay", golden, {"mode": "hex_core", "algorithm3d": "delaunay"}, 4.0, 20.0, ""),
            ("hexnofb_poison", golden, {"mode": "hex_core", "algorithm3d": "delaunay", "fallback": False}, 4.0, 20.0, "poison"),
            ("tet_delaunay_nofb", golden, {"algorithm3d": "delaunay", "fallback": False}, 4.0, 20.0, ""),
            ("gap_default", gap, {}, 2.0, 3.0, ""),
            ("gap_frontal", gap, {"algorithm3d": "frontal", "fallback": False}, 2.0, 3.0, ""),
            ("corner_buffer_hxt", corner, {"mode": "hex_core", "fallback": False}, 2.0, 10.0, "nosharecheck")):
        rc, got, log = child(A129_RUN, d / name, step, json.dumps(mesh), h, pad, *([mode] if mode else []), timeout=1200)
        runs[name] = got
        if got is None:
            check(f"{name}: 자식이 리포트를 남긴다", False, f"rc={rc} " + (log or "")[-800:])

    def same(a, b):
        return {f: (d / a / f).exists() and (d / b / f).exists() and filecmp.cmp(d / a / f, d / b / f, shallow=False) for f in A129_FILES}

    def closed(r):      # 모든 공기 볼륨에 사면체가 있고 사면체 부피 합 = air.stl 부피(상대 1e-6) — 요소 0 볼륨이 ok 로 끝나지 않는다
        v = r.get("msh_vols") or {}
        tot = sum(x[1] for x in v.values())
        return bool(v) and all(x[0] > 0 for x in v.values()) and abs(tot - r["air_discrete"]) <= 1e-6 * abs(r["air_discrete"])

    g, ref = runs.get("tet_poison"), runs.get("tet_delaunay")
    if g and ref:
        rs = g["restarts"]
        check("tetra · hxt 가 진짜 gmsh 예외로 실패: status ok · delaunay(1) · fallback_triggered(예전엔 같은 세션의 delaunay 가 요소 0 → "
              "E_INTERNAL 「tet4 외 발견: set()」)", g["status"] == "ok" and g["algo"] == 1 and g["fb"] is True,
              json.dumps(g, ensure_ascii=False)[:900])
        check("  gmsh_restarts 하나(tetra · hxt · 그 예외) · ⚠️ 「gmsh 메시 잠금」 한 줄",
              [(r["stage"], r["algorithm"]) for r in rs] == [("tetra", "hxt")] and "HXT 3D mesh failed" in rs[0]["error"]
              and sum("gmsh 메시 잠금" in w for w in g["warnings"]) == 1, json.dumps(rs, ensure_ascii=False)[:600])
        check("  산출(msh·STL 셋) = 같은 STEP 을 처음부터 algorithm3d delaunay 로 돈 것과 바이트 같다(다시 세운 모델이 같다)",
              ref["status"] == "ok" and all(same("tet_poison", "tet_delaunay").values()), str(same("tet_poison", "tet_delaunay")))
        check("  .msh 공기 볼륨마다 사면체 · 사면체 부피 합 = air.stl", g["status"] == "ok" and closed(g), str(g.get("msh_vols")))
    g, ref = runs.get("hex_poison"), runs.get("hex_delaunay")
    if g and ref:
        check("hex_core · 버퍼 hxt 가 진짜 gmsh 예외로 실패: status ok · mode hex_core · delaunay(1)(예전엔 버퍼 delaunay 가 요소 0 → 게이트"
              " 실패 → 폴백 tetra 도 요소 0 → E_INTERNAL)", g["status"] == "ok" and g["mode"] == "hex_core" and g["algo"] == 1,
              json.dumps(g, ensure_ascii=False)[:900])
        check("  gmsh_restarts 하나(buffer · hxt) · 산출 = 처음부터 hex_core + delaunay 로 돈 것과 바이트 같다",
              [(r["stage"], r["algorithm"]) for r in g["restarts"]] == [("buffer", "hxt")] and ref["status"] == "ok"
              and all(same("hex_poison", "hex_delaunay").values()), str(same("hex_poison", "hex_delaunay")))
    g, ref = runs.get("hexnofb_poison"), runs.get("tet_delaunay_nofb")
    if g and ref:
        hc = g["hex_core"] or {}
        check("hex_core · 버퍼 사다리 하나(delaunay, fallback false)가 진짜 gmsh 예외: tetra 폴백 status ok · hex_core E_HEX_BUFFER"
              "(예전엔 같은 세션의 폴백 tetra 가 요소 0 → E_INTERNAL)", g["status"] == "ok" and g["mode"] == "tetra"
              and hc.get("status") == "fallback" and hc.get("code") == "E_HEX_BUFFER", json.dumps(g, ensure_ascii=False)[:900])
        check("  gmsh_restarts 하나(hex_core) · ⚠️ 「tetra 로 폴백」 · 산출 = 처음부터 tetra(delaunay, fallback false)와 바이트 같다",
              [r["stage"] for r in g["restarts"]] == ["hex_core"] and any("tetra 로 폴백" in w for w in g["warnings"])
              and ref["status"] == "ok" and all(same("hexnofb_poison", "tet_delaunay_nofb").values()),
              str(same("hexnofb_poison", "tet_delaunay_nofb")))
        check("  .msh 공기 볼륨마다 사면체 · 사면체 부피 합 = air.stl", g["status"] == "ok" and closed(g), str(g.get("msh_vols")))
    g = runs.get("gap_default")
    if g:
        e = g["error"] or {}
        check("얇은 틈 구(주입 없음) · 기본 사다리: hxt·delaunay 가 진짜 PLC 예외 → 둘 다 gmsh 를 다시 띄워 다음으로, frontal 은 틈 볼륨을"
              " 비움 → E_MESH(예전엔 E_INTERNAL 「tet4 외 발견: set()」)", g["status"] == "failed" and e.get("code") == "E_MESH"
              and "3D 요소가 없다" in e.get("message", ""), json.dumps(g, ensure_ascii=False)[:900])
        check("  gmsh_restarts 둘(tetra · hxt, tetra · delaunay — 둘 다 그 예외 글) — 사다리가 실제로 돌았다",
              [(r["stage"], r["algorithm"]) for r in g["restarts"]] == [("tetra", "hxt"), ("tetra", "delaunay")]
              and all(r["error"] for r in g["restarts"]), json.dumps(g["restarts"], ensure_ascii=False)[:600])
    g = runs.get("gap_frontal")
    if g:
        e = g["error"] or {}
        check("얇은 틈 구 · frontal 하나: 틈 공기 볼륨이 요소 0 이면 E_MESH(예전엔 그 볼륨이 빈 채 status ok — .msh 공기가 모자랐다)",
              g["status"] == "failed" and e.get("code") == "E_MESH" and "공기 볼륨 [2]" in e.get("message", ""),
              json.dumps(g, ensure_ascii=False)[:900])
    g = runs.get("corner_buffer_hxt")
    if g:
        hc = g["hex_core"] or {}
        check("꼭짓점 맞닿은 상자 · 버퍼 검사(A123) 끈 옛 길 · hex_core + hxt(fallback false): 버퍼 HXT 진짜 실패 → tetra 폴백 status ok"
              "(예전엔 E_INTERNAL — K4 가 찾은 그 길)", g["status"] == "ok" and g["mode"] == "tetra" and hc.get("code") == "E_HEX_BUFFER"
              and [r["stage"] for r in g["restarts"]] == ["hex_core"] and closed(g), json.dumps(g, ensure_ascii=False)[:900])


# ---------------------------------------------------------------- A130 이어서(새로 찾은 것)
# RectangleFilletCut 메시 — Hexa 갈래가 판 면(z)을 z−0.5 의 자름 면으로 잘라(겹치지 않음) 자름 없는 판을 밀었다(덱 부피 0.4).
# A130 전에는 블록이 끝나지 않아 닿지 않던 길. Tetra·STEP·셸 갈래는 자름 면을 프리즘으로 세워 자른다
A130M_PKG = ("*Layer,Board\nLocation,0,0,0\nThickness,0.2\nMeshGenerationType,Solid,{mt}\nMeshPath,PackageMesh\nMeshSizeInPlane,0.05\n"
             "NumberofElementinThickness,2\nMaterialID,1\nRectangleFilletCut,0.0,0.0,2.0,1.0\nRFCFillet,-0.5,0.0,0.4,0.3,0.05\n"
             "RFCChamfer,0.5,0.0,0.4,0.3,0.05\nEndRectangleFilletCut\n*Material\nmat.txt\n*End\n")


def a130m():
    print("[A130 이어서] RectangleFilletCut 메시 — Hexa 가 자름을 빼지 않은 판을 밀었다(자름 면이 판 면과 다른 높이)")
    d = BASE / "a130m"
    d.mkdir()
    plate = 0.2 * (2.0 - (0.12 - (4.0 - 3.141592653589793) * 0.0025) - (0.12 - 2 * 0.0025))
    for mt, kind in (("Hexa", (8, 6)), ("Tetra", (4,))):
        w = d / mt
        w.mkdir()
        (w / "mat.txt").write_text(MAT)
        (w / "rfc.txt").write_text(A130M_PKG.format(mt=mt))
        prc, out = kam(["PKG", "rfc.txt", w, "false"], w, timeout=600)
        ok = prc == 0 and "Complete Exporting DynaMesh" in out and (w / "rfc.k").exists()
        check(f"{mt}: KAM PKG rc 0 · 'Complete Exporting DynaMesh'", ok, f"rc={prc} " + out[-800:])
        if not ok:
            continue
        parts = deck_parts(w / "rfc.k")
        rfc = {k: v for k, v in parts.items() if k.startswith("Board_RectangleFilletCutMesh")}
        v = next(iter(rfc.values()), {})
        check(f"  {mt}: 파트 Board_RectangleFilletCutMesh<번호> 하나 · 요소 {'·'.join(map(str, kind))}절점 · 부피 양수 · MID 1",
              len(rfc) == 1 and v.get("n", 0) > 0 and set(v.get("kinds", {})) <= set(kind) and kind[0] in v.get("kinds", {})
              and v.get("neg") == 0 and v.get("mid") == 1, json.dumps(parts)[:600])
        check(f"  {mt}: 판 부피 = 자름 둘을 뺀 판 {plate:.6g}(상대 0.5% — 모깎기 호를 선분으로; 자름이 빠지면 0.4, +13%)",
              rfc and abs(v["vol"] - plate) <= 5e-3 * plate, f"{v.get('vol')!r} vs {plate!r}")


ITEMS = {"a130": a130, "a131": a131, "a132": a132, "a129": a129, "a130m": a130m}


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
