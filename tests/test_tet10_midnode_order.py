# 10절점 사면체 중간절점 차례(R16 Vol I 그림 19-31: 8=2-4·9=3-4·10=1-4)를 강체 질량특성과 TRANSFORM 거울이 지키는지 보는 시험
"""
실행: venv312/bin/python tests/test_tet10_midnode_order.py   (작업 폴더 TET10_TEST_DIR, 기본 /data/koopark/Test_tet10_order_20261222/test)
KMM_BIN=<컴파일본·감싸개> 를 주면 [MIRROR]·[KEEP] 을 그 KMM 으로 돌린다([MASS] 는 늘 소스).

  [MASS]   곧은 변 사면체(좌표가 고르지 않은 것 둘) — 질량·무게중심·관성이 같은 꼭짓점의 4절점 사면체와 같다
  [MIRROR] TRANSFORM Mirror XY·YZ·XZ — 산출 카드의 중간절점 여섯이 매뉴얼 모서리의 가운데이고 꼭짓점 부피가 양수, 절점 번호 집합은 그대로
  [KEEP]   평행 이동은 카드의 절점 차례를 바꾸지 않는다
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("TET10_TEST_DIR", "/data/koopark/Test_tet10_order_20261222/test"))
WORK.mkdir(parents=True, exist_ok=True)
os.environ["RIGID_BODY_TEST_DIR"] = str(WORK / "rb")
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np

import test_rigid_body_properties as T

EDGES = [(0, 1), (1, 2), (2, 0), (1, 3), (2, 3), (0, 3)]      # 5=1-2 6=2-3 7=3-1 8=2-4 9=3-4 10=1-4
TETS = [[(0, 0, 0), (3, 0.2, 0), (0.4, 2, 0.1), (0.3, 0.5, 1.5)], [(5, 1, 1), (6, 1, 1), (5, 3, 1), (5.5, 1.5, 4)]]
FAILS = []


def check(name, cond, detail=""):
    print("  %-90s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def deck(ten):
    nodes, rows = {}, []
    for e, c in enumerate(TETS):
        n0 = 100 * (e + 1)
        pts = [np.array(p, float) for p in c]
        pts += [(pts[a] + pts[b]) / 2 for a, b in EDGES] if ten else []
        nodes.update({n0 + i: tuple(p.tolist()) for i, p in enumerate(pts)})
        ids = [n0 + i for i in range(len(pts))]
        if ten:
            rows += [f"{e + 1:8d}{1:8d}", "".join(f"{n:8d}" for n in ids)]
        else:
            rows += ["".join(f"{n:8d}" for n in (e + 1, 1, *ids, *[ids[3]] * 4))]
    return T.kdeck(T.solid_part(1, T.RHO), T.kw_nodes(nodes), ["*ELEMENT_SOLID", *rows])


def read(path):
    """산출 .k → (절점 좌표, {EID: 절점 열 개})."""
    kw, nodes, cards = "", {}, []
    for line in open(path):
        if line.startswith("*"):
            kw = line.split()[0].upper()
        elif line.startswith("$") or not line.strip():
            continue
        elif kw == "*NODE":
            nodes[int(line[:8])] = np.array([float(line[8 + 16 * i:24 + 16 * i]) for i in range(3)])
        elif kw == "*ELEMENT_SOLID":
            cards.append([int(line[i:i + 8]) for i in range(0, len(line.rstrip()), 8)])
    return nodes, {a[0]: b for a, b in zip(cards[::2], cards[1::2])}


def transform(name, line):
    d = WORK / name
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.k"):
        f.unlink()
    (d / "model.k").write_text(deck(True))
    (d / "opt.txt").write_text(f"*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n{line}\n**EndTransform\n*End\n")
    kmm = [os.environ["KMM_BIN"]] if os.environ.get("KMM_BIN") else [sys.executable, str(ROOT / "occProject/Generators/KooMeshModifier.py")]
    r = subprocess.run([*kmm, "opt.txt"], cwd=d, capture_output=True, text=True)
    out = d / "model_trans.k"
    return r.returncode, (read(out) if out.exists() else ({}, {}))


def main():
    print("[MASS] 10절점 = 같은 꼭짓점의 4절점")
    rb4, _ = T.compute(T.load("t4", deck(False))[0])
    rb10, _ = T.compute(T.load("t10", deck(True))[0])
    vol = sum(abs(np.linalg.det(np.array(c[1:], float) - np.array(c[0], float))) / 6 for c in TETS)
    check("4절점 질량 = ρ·부피(기준이 맞다)", abs(rb4["mass"] / (T.RHO * vol) - 1) < 1e-9, rb4["mass"])
    check("10절점 질량 = ρ·부피", abs(rb10["mass"] / (T.RHO * vol) - 1) < 1e-9, rb10["mass"] / (T.RHO * vol))
    T.FAILS.clear()
    p4 = T.part_of(rb4, 1)
    T.check_body("10절점 무게중심·관성 = 4절점", T.part_of(rb10, 1), (p4["mass"], np.array(p4["com"]), np.array(p4["inertia_com"])), 1e-9)
    FAILS.extend(T.FAILS)

    src, cards0 = read(WORK / "rb" / "t10" / "model.k")
    for plane in ("XY", "YZ", "XZ"):
        rc, (nodes, cards) = transform("mirror_" + plane, "Mirror," + plane)
        check(f"[MIRROR {plane}] rc 0, 요소 둘, 절점 번호 집합 그대로",
              rc == 0 and {e: set(n) for e, n in cards.items()} == {e: set(n) for e, n in cards0.items()}, (rc, cards))
        for e, ns in cards.items():
            x = [nodes[n] for n in ns]
            bad = [i + 5 for i, (a, b) in enumerate(EDGES) if not np.allclose(x[4 + i], (x[a] + x[b]) / 2, atol=1e-5)]
            check(f"[MIRROR {plane}] 요소 {e} 꼭짓점 부피 양수·중간절점 여섯이 제 모서리", not bad and
                  np.dot(np.cross(x[1] - x[0], x[2] - x[0]), x[3] - x[0]) > 0, f"어긋난 칸 N{bad}")
    rc, (_, cards) = transform("move", "Translation,1,0,0")
    check("[KEEP] 평행 이동은 카드 차례를 바꾸지 않는다", rc == 0 and cards == cards0, cards)
    print("\n" + ("ALL PASS" if not FAILS else f"FAIL {len(FAILS)}\n  " + "\n  ".join(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
