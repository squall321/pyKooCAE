# v146 묶음 W4(A291) — KAM PBA 가 보드(*ODB) 둘을 겹치지 않게 짓고, 빠진 키를 형상 전에 알리는지 실제 zip 으로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_v146/w4/tmp venv312/bin/python tests/test_v146_w4.py
      KAM_GEN=<다른 나무의 occProject/Generators> : 그 나무의 소스로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도)

  [A291] ① *ODB 블록에 ODBFile·ZLocation·Thickness 가 빠지면 뒤 블록의 값이 앞 보드로 당겨지거나 IndexError 로 끝났다 → 형상 전에 🔴·종료 1
         ② 보드가 둘이면 판이 두 번, 첫 보드의 부품이 두 번 지어져 _total.step 에 겹쳐 들어가고, _pcb.stp·_unitfeature.txt 는 뒤 보드가 덮었다.
            패키지 번호도 보드끼리 섞였다(둘째 eda/data 에 없는 번호가 첫 보드 것을 집었다) → 보드마다 한 번, 둘째 보드부터 이름에 _board2
         판정은 zip 두 개로 끝까지 돌린 STEP 의 솔리드 부피·높이다
  [A293] 직선(OS)뿐인 윤곽을 「꼭짓점이 한 원 위에 있으면 원호」 로 바꿔, 직사각형 보드·모따기한 패드가 활꼴이 됐다(rc 0). 한 변 위에 점이
         잇따르면 0 으로 나눠 윤곽이 통째로 빠졌다 → 잘게 나눈 원호(변의 중심각 35도 이하)만 원호로. 판정은 다각형의 넓이다
  [A294] zip 안에서 부품(components)이 패키지(eda/data)보다 앞이면 모든 부품이 빠졌다(rc 0, .tgz 는 폴더 읽는 차례로 다시 묶어 생길 수
         있다) → 스텝마다 패키지를 먼저 읽는다
  [A295] 층의 윤곽에 호(OC)가 하나라도 있으면 호를 모두 현으로 이었다(둥근 모서리는 모따기, 원은 사라짐, rc 0) → 원호로. 판정은 해석식 넓이다
  [A296] 면의 구멍(OB … H)과 음극(N)도 구리로 지어, 접지면의 틈(안티패드)과 보드의 따낸 자리가 메워졌다(rc 0) → 섬에서 뺀다
  [A297] 층 파일을 끝까지 읽지 않았다(rc 0) — zip 압축이 다 풀리면 남은 줄을 버려 끝 피처가(작은 파일은 전부) 빠지고, UNITS= 단위 줄과
         「OB」 가 든 설명 줄에서 끊겼다 → 끝까지 읽고, 못 읽으면 🔴·종료 1
         A296·A297 의 판정은 BoundaryBox 로 끝까지 돌린 _CU.stp 의 부피다
"""
import json
import math
import os
import sys
import tarfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_k7 as K7   # noqa: E402 — KAM 실행·STEP 읽기(KAM_GEN 도 이 모듈이 읽는다)

BASE = K7.BASE
FAILS = []


def check(name, cond, detail=""):
    print("  %-110s %s" % (name[:110], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[-1500:]))


def rect(x0, y0, x1, y1):
    return "OB {0} {1} I\nOS {0} {3}\nOS {2} {3}\nOS {2} {1}\nOS {0} {1}\nOE\n".format(x0, y0, x1, y1)


def ell(w, h):
    """ㄴ자 보드(넓이 3/4·w·h) — 직사각형은 PBA 가 원호로 바꾸는 다른 결함이 있어 여기선 피한다."""
    return "OB 0 0 I\nOS 0 {h}\nOS {a} {h}\nOS {a} {b}\nOS {w} {b}\nOS {w} 0\nOS 0 0\nOE\n".format(w=w, h=h, a=w / 2, b=h / 2)


def board_files(w, h, pkgs, comps, outline=None):
    """최소 ODB++ 한 벌 — 신호층 하나, ㄴ자 보드 w×h, 패키지 [(번호, 이름, 크기)], 윗면 부품 [(패키지 번호, x, y, 높이)] (모두 mm)."""
    eda = "UNITS=MM\n"
    for n, name, a in pkgs:
        # PKG 줄이 7칸이면 바로 다음 윤곽(CT…CE)을 본체로 읽는다
        eda += "# PKG {n}\nPKG {name} 1 0 0 {a} {a}\nCT\n{r}CE\n#\n".format(n=n, name=name, a=a, r=rect(-a / 2, -a / 2, a / 2, a / 2))
    comp = "UNITS=MM\n"
    for i, (n, x, y, t) in enumerate(comps):
        comp += "# CMP {i}\nCMP {n} {x} {y} 0 N U{i} P\nPRP COMP_HEIGHT '{t}'\n#\n".format(i=i, n=n, x=x, y=y, t=t)
    return {
        "matrix/matrix": "STEP {\n   COL=1\n   NAME=PCB\n}\nLAYER {\n   ROW=1\n   CONTEXT=BOARD\n   TYPE=SIGNAL\n   NAME=TOP\n   POLARITY=POSITIVE\n"
                         "   START_NAME=\n   END_NAME=\n   OLD_NAME=\n}\n",
        "steps/pcb/profile": "UNITS=MM\nS P 0\n" + (outline or ell(w, h)) + "SE\n",
        "steps/pcb/layers/top/features": "UNITS=MM\n",
        "steps/pcb/eda/data": eda + "#\n",
        "steps/pcb/layers/comp_+_top/components": comp + "#\n",
    }


def pack(path, files):
    if str(path).endswith(".tgz"):   # 실제 ODB++ 꾸러미처럼 꼭대기 폴더 하나 안에
        with tarfile.open(path, "w:gz") as t:
            src = path.parent / ("src_" + path.stem)
            for k, v in files.items():
                p = src / k
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(v)
            t.add(src, arcname=path.stem)
        return
    with zipfile.ZipFile(path, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)


# A 보드 20×10, 패키지 0 = 2 mm·1 = 3 mm / B 보드 30×10, 패키지 0 = 4 mm 뿐 — B 의 둘째 부품은 없는 번호 1 을 부른다
A = board_files(20, 10, [(0, "PA0", 2), (1, "PA1", 3)], [(0, 5, 5, 0.6), (1, 12, 5, 0.7)])
B = board_files(30, 10, [(0, "PB0", 4)], [(0, 8, 5, 0.9), (1, 20, 5, 0.8)])


def odb(name, z, t, extra=""):
    return "*ODB\nODBFile,{n}\nZLocation,{z}\nThickness,{t}\n{e}".format(n=name, z=z, t=t, e=extra)


def run(tag, text, files, timeout=300):
    d = BASE / tag
    d.mkdir()
    for k, v in files.items():
        pack(d / k, v)
    K7.write(d, "in.txt", text)
    rc, log = K7.kam(["PBA", "in.txt", d, "false"], timeout=timeout)
    return d, rc, log


def box(d, name):
    return K7.stepbox(d / name) if (d / name).exists() else None


def vols(b):
    return b and b["solids"]


def near(got, want, tol=1e-4):
    return got is not None and len(got) == len(want) and all(abs(a - b) < tol for a, b in zip(sorted(got), sorted(want)))


def t_two():
    print("[A291] 보드 둘 — 판·부품이 한 번씩")
    d1, rc1, log1 = run("one", odb("a.zip", 0.5, "1e-3") + "*End\n", {"a.zip": A})
    one = box(d1, "in_total.step")
    check("보드 하나 — 종료 0", rc1 == 0, log1)
    print("     보드 하나 in_total.step 솔리드:", vols(one))
    d, rc, log = run("two", odb("a.zip", 0.5, "1e-3") + odb("b.zip", 5.0, "2e-3") + "*End\n", {"a.zip": A, "b.zip": B})
    check("보드 둘 — 종료 0", rc == 0, log)
    d2, rc2, log2 = run("oneb", odb("b.zip", 5.0, "2e-3") + "*End\n", {"b.zip": B})
    oneb = box(d2, "in_total.step")
    two = box(d, "in_total.step")
    print("     B 하나:", vols(oneb), "\n     둘:", vols(two))
    want = (vols(one) or []) + (vols(oneb) or [])
    check("둘을 함께 지은 _total.step = 하나씩 지은 것의 합(겹친 솔리드 없음)", near(vols(two), want), (vols(two), want))
    pa, pb = box(d, "in_pcb.stp"), box(d, "in_board2_pcb.stp")
    check("첫 보드의 판은 in_pcb.stp (150 mm³, z 0.5~1.5)", pa is not None and near(vols(pa), [150.0]) and
          abs(pa["min"][2] - 0.5) < 1e-6 and abs(pa["max"][2] - 1.5) < 1e-6, pa)
    check("둘째 보드의 판은 in_board2_pcb.stp (450 mm³, z 5~7)", pb is not None and near(vols(pb), [450.0]) and
          abs(pb["min"][2] - 5.0) < 1e-6 and abs(pb["max"][2] - 7.0) < 1e-6, pb)
    pk, k1, k2 = box(d, "in_PKG.stp"), box(d1, "in_PKG.stp"), box(d2, "in_PKG.stp")
    check("_PKG.stp 는 모든 보드의 패키지 본체를 한 번씩", pk is not None and near(vols(pk), (vols(k1) or []) + (vols(k2) or [])),
          (vols(pk), vols(k1), vols(k2)))
    fa, fb, f1, f2 = (d / "in_unitfeature.txt", d / "in_board2_unitfeature.txt", d1 / "in_unitfeature.txt", d2 / "in_unitfeature.txt")
    check("_unitfeature.txt 도 보드마다(첫 보드는 예전 이름)", all(p.exists() for p in (fa, fb, f1, f2)) and
          fa.read_bytes() == f1.read_bytes() and fb.read_bytes() == f2.read_bytes(), sorted(p.name for p in d.iterdir()))
    check("둘째 보드에 없는 패키지 번호를 첫 보드에서 집지 않는다(Package 1 not found)", "Package 1 not found" in log, log)
    check("보드 하나일 때는 _board 파일이 없다", not list(d1.glob("*board*")), sorted(p.name for p in d1.iterdir()))


def t_export():
    print("[A291] 패키지 내보내기 — 보드끼리 덮지 않는다")
    ex = "ExportPackage,true,PK\n"
    d, rc, log = run("exp", odb("a.zip", 0.5, "1e-3", ex) + odb("b.zip", 5.0, "2e-3") + "*End\n",
                     {"a.zip": A, "b.zip": board_files(30, 10, [(0, "PA0", 4)], [(0, 8, 5, 0.9)])})
    check("종료 0", rc == 0, log)
    a, b = d / "PK" / "PA0.txt", d / "PK_board2" / "PA0.txt"
    check("같은 이름의 패키지가 보드마다 따로 남는다(PK/·PK_board2/)", a.exists() and b.exists() and a.read_bytes() != b.read_bytes(),
          sorted(str(p.relative_to(d)) for p in d.rglob("*.txt")))


def t_missing():
    print("[A291] 빠진 키 — 형상 전에 알리고 종료 1")
    two = {"a.zip": A, "b.zip": B}
    cases = [("ZLocation 이 첫 블록에 없음", "*ODB\nODBFile,a.zip\nThickness,1e-3\n" + odb("b.zip", 5.0, "2e-3"), "ZLocation"),
             ("Thickness 가 둘째 블록에 없음", odb("a.zip", 0.5, "1e-3") + "*ODB\nODBFile,b.zip\nZLocation,5.0\n", "Thickness"),
             ("ODBFile 이 첫 블록에 없음", "*ODB\nZLocation,0.5\nThickness,1e-3\n" + odb("b.zip", 5.0, "2e-3"), "ODBFile")]
    for i, (name, text, key) in enumerate(cases):
        d, rc, log = run("miss%d" % i, text + "*End\n", two)
        red = [ln for ln in log.splitlines() if "🔴" in ln]
        check("%s — 종료 1·빠진 키 이름·STEP 없음" % name, rc == 1 and any(key in ln and "종료 코드 1" in ln for ln in red) and
              not list(d.glob("*.st*p")) and "Traceback" not in log, (rc, red, log[-600:]))
    d, rc, log = run("thk", "*ODB\nODBFile,a.zip\nZLocation,0.5\nThicknessSolderMask,2e-5\n*End\n", two)
    check("ThicknessSolderMask 만 있으면 Thickness 는 빠진 것이다", rc == 1 and "🔴" in log and "Traceback" not in log, (rc, log[-600:]))


def t_tgz():
    print("[A291] .tgz — 폴더를 붙인 경로와 상대 경로, 둘째 보드")
    want_a, want_b = [150.0], [450.0]
    d, rc, log = run("tgz1", odb("a.tgz", 0.5, "1e-3") + odb("b.tgz", 5.0, "2e-3") + "*End\n", {"a.tgz": A, "b.tgz": B})
    check("작업 폴더의 .tgz 둘 — 종료 0·판 둘", rc == 0 and near(vols(box(d, "in_pcb.stp")), want_a) and
          near(vols(box(d, "in_board2_pcb.stp")), want_b), (rc, log[-900:]))
    d = BASE / "tgz2"
    (d / "sub").mkdir(parents=True)
    pack(d / "sub" / "a.tgz", A)
    pack(d / "b.zip", B)
    K7.write(d, "in.txt", odb("sub/a.tgz", 0.5, "1e-3") + odb("b.zip", 5.0, "2e-3") + "*End\n")
    rc, log = K7.kam(["PBA", "in.txt", d, "false"], timeout=300)
    check("sub/a.tgz + b.zip — 종료 0·판 둘", rc == 0 and near(vols(box(d, "in_pcb.stp")), want_a) and
          near(vols(box(d, "in_board2_pcb.stp")), want_b), (rc, log[-900:]))
    d = BASE / "tgz3"
    d.mkdir()
    pack(d / "a.tgz", A)
    K7.write(d, "in.txt", odb(str(d / "a.tgz"), 0.5, "1e-3") + "*End\n")
    rc, log = K7.kam(["PBA", "in.txt", d, "false"], timeout=300)
    check("절대 경로 .tgz 하나(예전에도 되던 꼴) — 종료 0·판 하나", rc == 0 and near(vols(box(d, "in_pcb.stp")), want_a), (rc, log[-900:]))


OUTLINE_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.Layer import AISLayer, Layer
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_FACE
out = {}
for name, p in json.loads(sys.argv[2]).items():
    a = AISLayer(Layer("x", 0.1), 0.0)
    # 점 [x, y] 는 OS, [x, y, cx, cy, 시계방향?] 은 OC — 첫 점이 OB, 닫는 변은 끝에 붙인다(호로 닫으면 첫 점을 끝에 또 적는다)
    if p[-1][:2] != p[0][:2]:
        p = p + [p[0][:2]]
    seg = list(zip(p, p[1:]))
    xs = [[u[0], v[0]] + ([v[2]] if len(v) > 2 else []) for u, v in seg]
    ys = [[u[1], v[1]] + ([v[3]] if len(v) > 2 else []) for u, v in seg]
    with contextlib.redirect_stdout(io.StringIO()):
        s = a.GetOBShape(xs, ys, 0.0, 1.0, [(1 if v[4] else 0) if len(v) > 2 else None for u, v in seg])
    if s is None:
        out[name] = None
        continue
    g = GProp_GProps()
    brepgprop.VolumeProperties(s, g)
    k, e = 0, TopExp_Explorer(s, TopAbs_FACE)
    while e.More():
        k += 1
        e.Next()
    out[name] = [abs(g.Mass()), k]
print("RESULT " + json.dumps(out))
"""


def area(p):
    return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))) / 2


def ring(n, r=5.0, a0=0.0, a1=360.0, cx=0.0, cy=0.0, last=False):
    """중심각 a0~a1 을 n 변으로 나눈 점들(last 면 끝점까지)."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + (1 if last else 0))]


def t_outline():
    print("[A293] 직선뿐인 윤곽 — 다각형 그대로")
    c, w, h = 2.0, 10.0, 6.0
    rounded = (ring(9, c, 180, 270, c, c, True) + ring(9, c, 270, 360, w - c, c, True) + ring(9, c, 0, 90, w - c, h - c, True)
               + ring(9, c, 90, 180, c, h - c, True))
    flat = {   # 이름 → 점(다각형 그대로여야 하는 것)
        "직사각형": [(0, 0), (0, 6.5), (13.3, 6.5), (13.3, 0)],
        "돌린 직사각형": [(0, 0), (3, 4), (-1, 7), (-4, 3)],
        "모따기한 패드(8각형)": [(1, 0), (3, 0), (4, 1), (4, 3), (3, 4), (1, 4), (0, 3), (0, 1)],
        "정삼각형": ring(3), "정육각형": ring(6), "정팔각형": ring(8),
        "한 변 위에 점 셋": [(0, 0), (1, 0), (2, 0), (3, 0), (10, 0), (10, 5), (0, 5)],
        "모든 변에 중점": [(0, 0), (5, 0), (10, 0), (10, 2), (10, 5), (5, 5), (0, 5), (0, 2)],
        "모서리 바로 옆 점(실제 보드의 꼴)": [(33.99, -4.38), (33.99, -3.61), (34.19, -3.61), (34.19, -3.625), (34.19, -4.38)],
        "대칭 사다리꼴": [(0, 0), (10, 0), (9.7, 1), (0.3, 1)],
        "ㄴ자": [(0, 0), (0, 10), (10, 10), (10, 5), (20, 5), (20, 0)],
    }
    arcs = {"36각형(원)": ring(36), "모서리를 10도씩 나눈 둥근 직사각형": rounded}   # 잘게 나눈 원호 — 예전처럼 원호로 잇는다
    rc, got, log = K7.child(OUTLINE_CHILD, json.dumps({**flat, **arcs}))
    got = got or {}
    for name, p in flat.items():
        g = got.get(name)
        check("%s — 넓이가 다각형과 같다(%.4f)" % (name, area(p)), g is not None and abs(g[0] - area(p)) < 1e-6 * area(p), (g, log[-300:]))
    g = got.get("36각형(원)")
    check("36각형 — 원호로 잇는다(옆면 2, 넓이는 원과 36각형 사이)", g is not None and g[1] == 4 and area(arcs["36각형(원)"]) < g[0] < math.pi * 25 + 1e-6, g)
    g, exact = got.get("모서리를 10도씩 나눈 둥근 직사각형"), w * h - (4 - math.pi) * c * c
    check("둥근 직사각형 — 모서리를 원호로 이어 면이 준다(42 → 18 이하), 넓이 %.4f 와 0.2%% 안" % exact, g is not None and g[1] <= 18 and
          abs(g[0] - exact) < 2e-3 * exact, g)
    b = board_files(13.3, 6.5, [], [], "OB 0 0 I\nOS 13.3 0\nOS 13.3 6.5\nOS 0 6.5\nOS 0 0\nOE\n")
    d, rc, log = run("rect", odb("r.zip", 0.0, "1e-3") + "*End\n", {"r.zip": b})
    s = box(d, "in_pcb.stp")
    check("PBA 끝까지 — 직사각형 보드의 _pcb.stp 가 13.3×6.5×1", rc == 0 and s is not None and near(vols(s), [86.45]) and
          all(abs(x - y) < 1e-6 for x, y in zip(s["min"] + s["max"], [0, 0, 0, 13.3, 6.5, 1.0])), (rc, s))


def t_arc():
    print("[A295] 호가 든 윤곽 — 원호로")
    pi = math.pi
    cases = {   # 이름 → (점, 해석식 넓이)
        "모서리 하나 반지름 2(볼록)": ([(0, 0), (8, 0), (10, 2, 8, 2, False), (10, 10), (0, 10)], 100 - (4 - pi)),
        "모서리 하나 반지름 2(오목)": ([(0, 0), (8, 0), (10, 2, 10, 0, True), (10, 10), (0, 10)], 100 - pi),
        "반원 둘로 된 원": ([(5, 0), (-5, 0, 0, 0, False), (5, 0, 0, 0, False)], 25 * pi),
        "한 줄로 된 원(시작 = 끝)": ([(5, 0), (5, 0, 0, 0, True)], 25 * pi),
        "긴 구멍 꼴(시계 방향)": ([(0, 0), (0, 2, 0, 1, True), (6, 2), (6, 0, 6, 1, True), (0, 0)], 12 + pi),
        "4분의 3 바퀴": ([(0, 0), (4, 0), (0, -4, 0, 0, False), (0, 0)], 12 * pi),
        "반지름이 6e-5 다른 호(실제 자료의 꼴)": ([(0, 0), (8, 0), (10, 2.00006, 8, 2, False), (10, 10), (0, 10)], 100 - (4 - pi)),
        "같은 점이 두 번": ([(0, 0), (8, 0), (8, 0), (10, 2, 8, 2, False), (10, 10), (0, 10)], 100 - (4 - pi)),
    }
    rc, got, log = K7.child(OUTLINE_CHILD, json.dumps({k: v[0] for k, v in cases.items()}))
    got = got or {}
    for name, (p, want) in cases.items():
        g = got.get(name)
        check("%s — 넓이 %.4f" % (name, want), g is not None and abs(g[0] - want) < 2e-5 * want, (g, log[-300:]))


def sq(x0, y0, x1, y1, kind="I", cw=True):
    xy = [(x0, y1), (x1, y1), (x1, y0), (x0, y0)] if cw else [(x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return "OB {0} {1} {2}\n".format(x0, y0, kind) + "".join("OS {0} {1}\n".format(*q) for q in xy) + "OE\n"


def copper(tag, features, z="1e-3", outline=None):
    """보드 하나(20×10)의 윗면 층 글 → (종료 코드, 동박 솔리드 부피, 프리프레그 솔리드 부피, 글). 상세 구역은 10×5 mm."""
    f = board_files(20, 10, [], [], outline)
    f["steps/pcb/layers/top/features"] = features
    d, rc, log = run(tag, odb("a.zip", 0.0, z, "BoundaryBox,0.0,0.0,0.01,0.005\n") + "*End\n", {"a.zip": f})
    return rc, vols(box(d, "in_pcb_multiscale_CU.stp")), vols(box(d, "in_pcb_multiscale_PPG.stp")), log


def t_hole():
    print("[A296] 면의 구멍·음극")
    pi, isl = math.pi, sq(1, 1, 7, 4)
    cases = [("구멍 없음", "S P 0\n" + isl + "SE\n", [18.0]),
             ("구멍(섬과 반대 방향)", "S P 0\n" + isl + sq(2, 2, 4, 3, "H", False) + "SE\n", [16.0]),
             ("구멍(섬과 같은 방향)", "S P 0\n" + isl + sq(2, 2, 4, 3, "H") + "SE\n", [16.0]),
             ("원 구멍(반원 둘)", "S P 0\n" + isl + "OB 6 2.5 H\nOC 4 2.5 5 2.5 N\nOC 6 2.5 5 2.5 N\nOE\nSE\n", [18 - pi]),
             ("구멍 안의 섬은 남는다", "S P 0\n" + isl + sq(2, 2, 5, 3, "H", False) + sq(3, 2.2, 4, 2.8) + "SE\n", [15.0, 0.6]),
             ("다른 면이 구멍 위를 덮으면 남는다", "S P 0\n" + sq(2, 2, 3, 3) + "SE\nS P 0\n" + isl + sq(2, 2, 4, 3, "H", False) + "SE\n", [17.0]),
             ("음극 면은 앞선 구리를, 뒤 양극은 그 위에", "S P 0\n" + isl + "SE\nS N 0\n" + sq(2, 2, 4, 3) + "SE\nS P 0\n" + sq(2, 2, 3, 3) + "SE\n", [17.0]),
             ("음극 패드(P … N)", "$0 r1000\nS P 0\n" + isl + "SE\nP 3 2.5 0 N 0 0\n", [18 - pi / 4]),
             ("구역 경계에 걸친 구멍·음극, 구역 밖 구멍", "S P 0\n" + sq(1, 1, 15, 8) + sq(9, 2, 12, 3, "H", False) + sq(11, 6, 13, 7, "H", False) + "SE\nS N 0\n" +
              sq(8, 4, 12, 7) + "SE\n", [33.0]),
             ("글자 N 이 든 속성은 음극이 아니다", "$0 r1000\nP 3 2.5 0 P 0 0 ;0=1,N=2\n", [pi / 4])]
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(lambda k: copper("hole%d" % k[0], "U MM\n#\n" + k[1][1]), enumerate(cases)))
    for (name, _, want), (rc, cu, ppg, log) in zip(cases, got):
        check("%s — 동박 %s·나머지 %.4f" % (name, [round(v, 4) for v in want], 50 - sum(want)), rc == 0 and near(cu, want) and ppg is not None and
              abs(sum(ppg) + sum(want) - 50) < 1e-4, (rc, cu, ppg, log[-300:]))
    # 보드의 따낸 자리 — profile 의 구멍
    f = board_files(20, 10, [], [], sq(0, 0, 20, 10) + sq(2, 2, 6, 5, "H", False))
    d, rc, log = run("cutout", odb("a.zip", 0.0, "1e-3") + "*End\n", {"a.zip": f})
    check("보드의 따낸 자리(profile 의 H) — _pcb.stp 가 200 - 12", rc == 0 and near(vols(box(d, "in_pcb.stp")), [188.0]), (rc, vols(box(d, "in_pcb.stp"))))


def t_trace():
    print("[A301] 호 배선(A) — 폭 0.4, 중심 (4, 2.5)·반지름 1.5")
    pi, cap = math.pi, math.pi * 0.04
    cases = [("반시계 90도", "A 5.5 2.5 4 4 4 2.5 0 P 0 N", 0.6 * pi / 2 + cap), ("시계 270도", "A 5.5 2.5 4 4 4 2.5 0 P 0 Y", 0.6 * 1.5 * pi + cap),
             ("한 바퀴", "A 5.5 2.5 5.5 2.5 4 2.5 0 P 0 N", 0.6 * 2 * pi), ("반지름 0.1(폭의 절반보다 작다) 한 바퀴", "A 4.1 2.5 4.1 2.5 4 2.5 0 P 0 Y", 0.09 * pi)]
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(lambda k: copper("trace%d" % k[0], "UNITS=MM\n$0 r400\n" + k[1][1] + " ;;ID=1\n"), enumerate(cases)))
    for (name, _, want), (rc, cu, ppg, log) in zip(cases, got):
        check("%s — 동박 한 덩이 %.4f" % (name, want), rc == 0 and near(cu, [want]) and "not correct" not in log, (rc, cu, log[-300:]))


def t_stack():
    print("[A298·A299·A302] 전원·접지 동박 층, 음극으로 그린 층, 드릴 층 여럿")
    layer = "LAYER {{\n   ROW={0}\n   CONTEXT=BOARD\n   TYPE={1}\n   NAME={2}\n   POLARITY={3}\n   START_NAME={4}\n   END_NAME={5}\n   OLD_NAME=\n}}\n"
    pad = "UNITS=MM\nS P 0\n" + sq(1, 1, 7, 4) + "SE\n"                      # 18 mm²
    f = board_files(20, 10, [], [])
    f["matrix/matrix"] = "STEP {\n   COL=1\n   NAME=PCB\n}\n" + "".join(layer.format(i + 1, *r) for i, r in enumerate([
        ("SIGNAL", "TOP", "POSITIVE", "", ""), ("POWER_GROUND", "GND", "NEGATIVE", "", ""), ("MIXED", "PWR", "POSITIVE", "", ""),
        ("DRILL", "D1", "POSITIVE", "GND", "PWR"), ("DRILL", "D2", "POSITIVE", "TOP", "PWR")]))
    f.update({"steps/pcb/layers/top/features": pad.replace("UNITS=MM\n", "UNITS=MM\n$0 r300\n") + "L 8 2 9 2 0 P 0\n", "steps/pcb/layers/pwr/features": pad,
              "steps/pcb/layers/gnd/features": pad + "S N 0\n" + sq(5, 2, 6, 3) + "SE\n",       # 음극 층에서 다시 음극 = 구리
              "steps/pcb/layers/d1/features": "UNITS=MM\n$0 r1000\nP 9 1 0 P 0 0\nP 3 2 0 P 0 0\n"})   # 비아 하나는 구리 판에, 하나는 그린 빈 곳에
    f["steps/pcb/layers/d2/features"] = "UNITS=MM\n$0 r400\nP 9 4.5 0 P 0 0\n"      # 심볼 번호는 층마다 0 부터다 — D1 의 지름 1 과 섞이면 안 된다
    d, rc, log = run("stack", odb("a.zip", 0.0, "1e-3,2e-3,1e-3,2e-3,1e-3", "BoundaryBox,0.0,0.0,0.01,0.005\n") + "*End\n", {"a.zip": f})
    cu, ppg = ([vols(box(d, "in_pcb_multiscale_%s_%d.stp" % (k, i))) for i in range(5)] for k in ("CU", "PPG"))
    via = math.pi / 4
    small = math.pi * 0.04
    trace = 0.3 + math.pi * 0.0225                                              # 폭 0.3·길이 1 — 심볼 0 은 D2 에도 있다
    want = [[18.0, trace, small], [2 * small], [32.0, via, 1.0], [2 * via, 2 * via, 2 * small], [18.0]]
    check("동박 세 층(SIGNAL·POWER_GROUND·MIXED)과 그 사이 절연 둘 — 종료 0", rc == 0 and all((x is None) == (not w) for x, w in zip(cu, want)), (rc, cu, log[-600:]))
    check("음극 접지층 — 그린 곳만 비고(32), 그 안의 비아와 다시 음극인 면은 구리", near(cu[2], want[2]), cu[2])
    check("전원층 18, 접지~전원 비아 둘은 절연층을 지난다", near(cu[4], want[4]) and cu[3] and near(sorted(cu[3])[-2:], want[3][:2]), (cu[3], cu[4]))
    check("[A302] 드릴 층 둘 — 비아마다 제 드릴 층의 지름(1.0·0.4)", all(near(cu[i], want[i]) for i in (0, 1, 3)), (cu[0], cu[1], cu[3]))
    check("[A302] 드릴 층을 합친 동박 층의 배선은 제 폭 그대로(0.3)", cu[0] is not None and any(abs(v - trace) < 1e-4 for v in cu[0]), cu[0])
    check("층마다 동박 + 절연 = 구역 부피", all(abs(sum(ppg[i] or []) + sum(cu[i] or []) - t * 50) < 1e-4 for i, t in enumerate((1, 2, 1, 2, 1))), ppg)


def t_read():
    print("[A297] 층 파일을 끝까지 읽는다")
    big = "".join("P {0} {1} 0 P 0 0\n".format(round(0.5 + 0.9 * (i % 10), 3), round(0.5 + 0.8 * (i // 10), 3)) for i in range(50))   # 지름 0.4 패드 50개
    one, pi = math.pi * 0.04, math.pi
    cases = [("작은 파일(예전엔 한 줄도 안 읽음)", "U MM\n$0 r400\nP 3 2 0 P 0 0\n", 1),
             ("패드 50개 모두", "U MM\n#\n$0 r400\n" + big, 50),
             ("UNITS=MM(ODB++ 8)", "UNITS=MM\nID=7\n#\n$0 r400\n" + big, 50),
             ("「OB」 가 든 설명 줄", "U MM\n$0 r400\n@0 .string\n&0 SMOBC BOTH SIDES\n" + big, 50)]
    with ThreadPoolExecutor(4) as ex:
        got = list(ex.map(lambda k: copper("read%d" % k[0], k[1][1]), enumerate(cases)))
    for (name, _, n), (rc, cu, ppg, log) in zip(cases, got):
        check("%s — 동박 솔리드 %d개" % (name, n), rc == 0 and near(cu, [one] * n), (rc, cu and len(cu), log[-300:]))
    # 이름·속성 글이 UTF-8 이 아니다(라틴-1 의 ± — 공개 표본 보드의 부품 파일)
    f = {k: v.replace("PA0", "PA0\xb1").encode("latin-1") for k, v in dict(A, **{"steps/pcb/layers/top/features": "U MM\n$0 r400\n&0 5\xb11\nP 3 2 0 P 0 0\n"}).items()}
    f["steps/pcb/layers/comp_+_top/components"] = f["steps/pcb/layers/comp_+_top/components"].replace(b"PRP ", b"PRP NOTE '\xb1'\nPRP ", 1)
    d, rc, log = run("latin", odb("a.zip", 0.0, "1e-3", "BoundaryBox,0.0,0.0,0.01,0.005\n") + "*End\n", {"a.zip": f})
    cu, comp = vols(box(d, "in_pcb_multiscale_CU.stp")), log.count("\nImport Component ")
    check("[A303] UTF-8 이 아닌 글자 — 종료 0·동박 하나·부품 둘", rc == 0 and near(cu, [one]) and comp == 2, (rc, cu, comp, log[-400:]))
    rc, cu, ppg, log = copper("bad", "U MM\n$0 r400\nP 3 2\n")
    check("읽지 못하는 줄 — 종료 1·🔴 가 층 이름을 짚는다", rc == 1 and "🔴 층 top 의 features 를 읽지 못했다" in log, (rc, log[-400:]))


def t_order():
    print("[A294] zip 안 차례 — 부품이 패키지보다 앞이어도 짓는다")
    d, rc, log = run("rev", odb("a.zip", 0.5, "1e-3") + "*End\n", {"a.zip": dict(reversed(list(A.items())))})
    got = vols(box(d, "in_total.step"))
    check("부품이 앞 — 종료 0·패키지 둘(2.4·6.3)과 판", rc == 0 and near(got, [2.4, 6.3, 150.0]) and "not found" not in log, (rc, got))
    # 스텝이 둘이면 번호가 섞이지 않는다 — 뒤 스텝의 패키지 0(4 mm)이 앞 스텝의 부품에 가지 않는다
    two = dict(A)
    for k in ("steps/pcb/eda/data", "steps/pcb/layers/comp_+_top/components"):
        two[k.replace("/pcb/", "/panel/")] = B[k]
    d, rc, log = run("steps", odb("a.zip", 0.5, "1e-3") + "*End\n", {"a.zip": two})
    got = vols(box(d, "in_PKG.stp"))
    check("스텝 둘 — 앞 스텝의 부품은 앞 스텝의 패키지로", rc == 0 and got is not None and {2.4, 6.3} <= {round(v, 4) for v in got}, (rc, got))


if __name__ == "__main__":
    print("KAM:", K7.GEN, "· 작업 폴더:", BASE)
    # 인자를 주면 그 묶음만(two·export·missing·tgz·outline·arc·hole·trace·stack·read·order)
    for t in (t_two, t_export, t_missing, t_tgz, t_outline, t_arc, t_hole, t_trace, t_stack, t_read, t_order):
        if not sys.argv[1:] or t.__name__[2:] in sys.argv[1:]:
            t()
    print()
    if FAILS:
        print("FAIL %d" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        sys.exit(1)
    print("ALL PASS")
