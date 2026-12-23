# 12-23 미룬 일 묶음 T2(CIDL 부모 좌표계의 거울·배율, IMPORT_MERGE_K 의 IGA 덱, KAM PCB 피처 형식)를 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_deferred_20261223/t2/tmp venv312/bin/python tests/test_pre_deferred_t2.py [A215 …]
      (인자를 주면 그 항목만. LS-DYNA 는 부르지 않는다. KMM 소스를 옵션 파일로 돌리고, 출력 덱을 이 파일이 R16 규칙으로 다시 풀어 견준다)
      KMM_GEN=<다른 나무의 occProject/Generators> : 그 나무의 소스로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도)

  [A215] *DEFINE_COORDINATE_SYSTEM 의 CIDL 부모가 점 좌표계(*DEFINE_COORDINATE_SYSTEM)·*DEFINE_COORDINATE_NODES 이면 TRANSFORM 은 자식 점을
         덱 그대로 두고 「부모를 따라간다」 고 보았다. 이동·돌림은 맞지만, 거울은 부모의 국부 z(= x × y)가 거울상의 반대로 서고 배율은 부모
         축이 단위 벡터라, 자식의 O·L·P 가 모델과 다른 자리로 갔다(rc 0, 알림 없음) → 옮긴 부모 축으로 국부 좌표를 다시 센다. 거울의
         국부 z 는 오른손 좌표계로 나타낼 수 없어 🔴 로 알린다
"""
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_v131_review as R   # noqa: E402 — KMM 실행·덱 조각·출력 읽기(KMM_GEN 도 이 모듈이 읽는다)

GEN = R.GEN
f10 = R.f10
FAILS = []


def check(name, cond, detail=""):
    print("  %-110s %s" % (name[:110], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1200]))


# ── [A215] CIDL 부모가 점 좌표계·_NODES ────────────────────────────────────────────────────────────────────────────
def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def unit(a):
    n = math.sqrt(sum(x * x for x in a))
    return [x / n for x in a]


def frame3(o, a, b, first=0):
    """R16 *DEFINE_COORDINATE_NODES — first 축 = N1→N2, 다음 축과 이루는 면에 N3. DIR X: z = x × ȳ, y = z × x(Y·Z 는 차례를 돌린다)
    → (원점, [x, y, z])."""
    u, w = unit(sub(a, o)), unit(cross(sub(a, o), sub(b, o)))
    ax = [None] * 3
    ax[first], ax[(first + 1) % 3], ax[(first + 2) % 3] = u, cross(w, u), w
    return list(o), ax


def glob(fr, p):
    o, ax = fr
    return [o[i] + sum(p[k] * ax[k][i] for k in range(3)) for i in range(3)]


def solve_csys(text):
    """덱 글 → {CID: (전역 원점, [전역 x·y·z 축], 점 셋의 전역 자리 또는 None)} — R16 규칙(CIDL 은 재귀)으로 처음부터 푼다."""
    nd = R.nodes(text)
    pts, out = {}, {}
    for kw in ("*DEFINE_COORDINATE_SYSTEM", "*DEFINE_COORDINATE_SYSTEM_TITLE"):
        for h, rows in R.kw_blocks(text, kw):
            rows = rows[1:] if kw.endswith("_TITLE") else rows
            for k in range(0, len(rows) - 1, 2):
                a, b = R.floats(rows[k], 10) + [0.0] * 8, R.floats(rows[k + 1], 10) + [0.0] * 3
                pts[int(a[0])] = ([a[1:4], a[4:7], b[:3]], int(a[7]))
    for kw in ("*DEFINE_COORDINATE_VECTOR", "*DEFINE_COORDINATE_VECTOR_TITLE"):
        for h, rows in R.kw_blocks(text, kw):
            for r in rows[1:] if kw.endswith("_TITLE") else rows:
                a = R.floats(r, 10)
                out[int(a[0])] = frame3([0.0] * 3, a[1:4], a[4:7]) + (None,)
    for kw in ("*DEFINE_COORDINATE_NODES", "*DEFINE_COORDINATE_NODES_TITLE"):
        for h, rows in R.kw_blocks(text, kw):
            for r in rows[1:] if kw.endswith("_TITLE") else rows:
                c = [r[i:i + 10].strip() for i in range(0, 60, 10)]
                if all(int(n) in nd for n in c[1:4]):
                    out[int(c[0])] = frame3(*[nd[int(n)] for n in c[1:4]], first="XYZ".index(c[5].upper() or "X")) + (None,)

    def solve(cid):
        if cid not in out and cid in pts:
            p3, cidl = pts[cid]
            parent = solve(cidl) if cidl else ([0.0] * 3, [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]], None)
            if parent is None:
                return None
            g = [glob(parent[:2], p) for p in p3]
            out[cid] = frame3(*g) + (g,)
        return out.get(cid)
    for cid in pts:
        solve(cid)
    return out, pts


N215 = "*NODE\n" + "".join(f"{i:8d}{x:16.6f}{y:16.6f}{z:16.6f}\n" for i, (x, y, z) in {
    101: (0.3, 0.1, 0.2), 102: (1.4, 0.9, 0.7), 103: (0.2, 1.3, 1.1), 104: (-0.5, 0.4, 1.6)}.items())
CS215 = (N215
         + "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0.5, 0.2, 0.1, 1.5, 1.2, 0.4, 0) + f10(0.1, 1.3, 0.9)                 # 점 좌표계(기운 축)
         + "*DEFINE_COORDINATE_SYSTEM\n" + f10(9, 0.3, 0.2, 0.7, 1.1, 0.4, 0.9, 7) + f10(0.2, 1.5, 1.3)                 # CIDL 7
         + "*DEFINE_COORDINATE_SYSTEM_TITLE\nchain8\n" + f10(8, 0.1, -0.4, 0.6, 0.9, 0.3, -0.2, 9) + f10(0.4, 0.8, 1.7)  # CIDL 9(사슬)
         + "*DEFINE_COORDINATE_NODES\n" + f10(30, 101, 102, 103)                                                         # DIR 빈칸 = X
         + "*DEFINE_COORDINATE_NODES_TITLE\nny\n" + f10(31, 101, 102, 104, 1, "Y")
         + "*DEFINE_COORDINATE_NODES\n" + f10(32, 104, 102, 103, 0, "Z")
         + "".join("*DEFINE_COORDINATE_SYSTEM\n" + f10(c, 0.3, 0.2, 0.7, 1.1, 0.4, 0.9, c - 10) + f10(0.2, 1.5, 1.3) for c in (40, 41, 42))
         + "*DEFINE_COORDINATE_VECTOR\n" + f10(10, 0.6, 0.8, 0.1, -0.3, 1.0, 0.5, 0)
         + "*DEFINE_COORDINATE_SYSTEM\n" + f10(12, 0.5, 0.5, 0.5, 1.5, 0.5, 0.9, 10) + f10(0.5, 1.5, 0.8)               # CIDL 10(A192)
         + "*DEFINE_COORDINATE_SYSTEM\n" + f10(13, 0.3, 0.2, 0.7, 1.1, 0.4, 0.9, 12) + f10(0.2, 1.5, 1.3))              # CIDL 12(사슬)
KIDS = (9, 8, 40, 41, 42, 12, 13)


def tr(*lines):
    return R.TRANS.replace("Translation,0,0,0", "\n".join(lines))


def near(a, b, tol=1e-5):
    return all(abs(x - y) <= tol * max(1.0, abs(y)) for x, y in zip(a, b))


def mul(A, v):
    return [sum(A[i][k] * v[k] for k in range(3)) for i in range(3)]


def matmul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def rot(ax, ay, az):
    """KMM Rotation(trsfX·trsfY·trsfZ) — Rx·Ry·Rz."""
    c, s = [math.cos(math.radians(a)) for a in (ax, ay, az)], [math.sin(math.radians(a)) for a in (ax, ay, az)]
    X = [[1, 0, 0], [0, c[0], -s[0]], [0, s[0], c[0]]]
    Y = [[c[1], 0, s[1]], [0, 1, 0], [-s[1], 0, c[1]]]
    Z = [[c[2], -s[2], 0], [s[2], c[2], 0], [0, 0, 1]]
    return matmul(matmul(X, Y), Z)


DIAG = lambda a, b, c: [[a, 0, 0], [0, b, 0], [0, 0, c]]   # noqa: E731


def test_a215():
    print("[A215] CIDL 부모가 점 좌표계·*DEFINE_COORDINATE_NODES — 거울·배율에서도 자식 좌표계의 점·축이 모델과 같은 변환을 받는다")
    deck = R.cube_deck(CS215)
    before, pts0 = solve_csys(deck)
    I3 = DIAG(1, 1, 1)
    # 이름, 옵션 줄, A, b, 거울인가, 닮음인가, 자식 값이 덱 그대로여야 하나(이동·돌림 — 부모를 따라간다)
    cases = [("거울 YZ", ("Mirror,YZ",), DIAG(-1, 1, 1), (0, 0, 0), True, True, False),
             ("거울 XY", ("Mirror,XY",), DIAG(1, 1, -1), (0, 0, 0), True, True, False),
             ("배율 2", ("Scale,2,2,2",), DIAG(2, 2, 2), (0, 0, 0), False, True, False),
             ("배율 0.001", ("Scale,0.001,0.001,0.001",), DIAG(.001, .001, .001), (0, 0, 0), False, True, False),
             ("축마다 다른 배율 (1,2,3)", ("Scale,1,2,3",), DIAG(1, 2, 3), (0, 0, 0), False, False, False),
             ("이동·돌림·거울 XZ·배율 3", ("Translation,1,2,3", "Rotation,10,20,30", "Mirror,XZ", "Scale,3,3,3"),
              matmul(DIAG(3, 3, 3), matmul(DIAG(1, -1, 1), rot(10, 20, 30))), None, True, True, False),
             ("거울 둘(YZ·XY — 돌림과 같다)", ("Mirror,YZ", "Mirror,XY"), DIAG(-1, 1, -1), (0, 0, 0), False, True, True),
             ("이동 (1,2,3)", ("Translation,1,2,3",), I3, (1, 2, 3), False, True, True),
             ("돌림 (10,20,30)", ("Rotation,10,20,30",), rot(10, 20, 30), (0, 0, 0), False, True, True)]
    for label, lines, A, b, mirror, sim, keep in cases:
        b = mul(A, (1, 2, 3)) if b is None else b   # 이동을 먼저 하고 나머지를 하는 경우
        f = lambda p: [x + y for x, y in zip(mul(A, p), b)]   # noqa: E731
        d, rc, log = R.run("t2_a215", {"model.k": deck}, tr(*lines))
        t = R.read(d, "model_trans.k")
        after, pts1 = solve_csys(t)
        bad = []
        for cid in KIDS:
            o0, ax0, g0 = before[cid]
            if cid not in after:
                bad.append((cid, "출력에 없음"))
                continue
            o1, ax1, g1 = after[cid]
            for nm, p, q in zip("OLP", g0, g1):
                if not near(q, f(p), 1e-5 if label != "배율 0.001" else 1e-7):
                    bad.append((cid, nm, [round(x, 5) for x in q], [round(x, 5) for x in f(p)]))
            want = [unit(mul(A, a)) for a in ax0]
            for k in range(3) if sim else (0,):   # 닮음이 아니면 축 셋이 서로 수직으로 남지 않는다 — x 축(O→L)만 정해진다
                w = [-x for x in want[k]] if (mirror and k == 2) else want[k]   # 거울의 국부 z 는 오른손 규칙이라 반대쪽
                if not near(ax1[k], w, 5e-5):
                    bad.append((cid, "xyz"[k] + " 축", [round(x, 5) for x in ax1[k]], [round(x, 5) for x in w]))
        check(f"[A215] {label} — 자식 {', '.join(map(str, KIDS))} 의 O·L·P 전역 자리와 축 = 직접 옮긴 값 · 종료 0",
              rc == 0 and R.no_tb(log) and not bad, f"rc={rc} {bad} " + log[-300:])
        red = [ln for ln in log.splitlines() if "🔴" in ln and "국부 z" in ln]
        check(f"  [A215] {label} — " + ("국부 z 를 거울상으로 나타낼 수 없음을 🔴 로(자식 번호와 함께)" if mirror else "거울이 아니면 그 🔴 는 없다"),
              (len(red) == 1 and all(str(c) in red[0] for c in KIDS)) if mirror else not red, red)
        if keep:
            moved = [c for c in (9, 8, 40, 41, 42, 13) if pts1.get(c) != pts0[c]]
            check(f"  [A215] {label} — 자식 9·8·40·41·42·13 의 국부 좌표는 덱 값 그대로(부모를 따라간다)", not moved, [(c, pts1.get(c)) for c in moved])
    # DROP 원점 이동 — 평행 이동뿐이라 자식 국부 좌표 그대로
    d, rc, log = R.run("t2_a215_drop", {"model.k": deck}, R.drop([0], "RunID,101\n"))
    _, pd = solve_csys((R.dropsets(d) or [""])[0])
    check("[A215] DROP 원점 이동 — 점 좌표계·_NODES 자식의 국부 좌표는 덱 값 그대로 · 종료 0",
          rc == 0 and all(pd.get(c) == pts0[c] for c in (9, 8, 40, 41, 42, 13)), f"rc={rc} " + str({c: pd.get(c) for c in (9, 40)}) + log[-300:])
    # 부모 축을 덱에서 셀 수 없으면 덱 그대로 + ⚠️ — 없는 절점, 나란한 세 점, 없는 CIDL, IGES
    odd = R.cube_deck(N215 + "*DEFINE_COORDINATE_NODES\n" + f10(30, 101, 102, 9999)
                      + "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0) + f10(2.0, 0.0, 0.0)
                      + "".join("*DEFINE_COORDINATE_SYSTEM\n" + f10(c, 0.3, 0.2, 0.7, 1.1, 0.4, 0.9, p) + f10(0.2, 1.5, 1.3)
                                for c, p in ((40, 30), (41, 7), (42, 777))))
    p0 = solve_csys_points(odd)
    d, rc, log = R.run("t2_a215_odd", {"model.k": odd}, tr("Mirror,YZ"))
    p1 = solve_csys_points(R.read(d, "model_trans.k"))
    warn = [ln for ln in log.splitlines() if "⚠️" in ln and "CIDL" in ln]
    check("[A215] 부모 축을 덱에서 셀 수 없는 꼴(없는 절점·나란한 세 점·없는 CIDL) — 거울에서 자식은 덱 그대로 + ⚠️ 에 CIDL 30·7·777 · 종료 0",
          rc == 0 and all(p1.get(c) == p0[c] for c in (40, 41, 42)) and warn and all(f"CIDL {c}" in warn[0] for c in (30, 7, 777)),
          f"rc={rc} {warn} {p1} " + log[-400:])
    d, rc, log = R.run("t2_a215_odd_t", {"model.k": odd}, tr("Translation,1,2,3"))
    check("  [A215] 같은 덱의 이동 — 자식 값·알림 예전 그대로", rc == 0 and "CIDL" not in log
          and all(solve_csys_points(R.read(d, "model_trans.k")).get(c) == p0[c] for c in (40, 41, 42)), log[-400:])


def solve_csys_points(text):
    """덱 글 → {CID: (O·L·P, CIDL)} — 축은 풀지 않는다(풀 수 없는 덱)."""
    out = {}
    for h, rows in R.kw_blocks(text, "*DEFINE_COORDINATE_SYSTEM"):
        for k in range(0, len(rows) - 1, 2):
            a, b = R.floats(rows[k], 10) + [0.0] * 8, R.floats(rows[k + 1], 10) + [0.0] * 3
            out[int(a[0])] = ([a[1:4], a[4:7], b[:3]], int(a[7]))
    return out


TESTS = {"A215": test_a215}


def main():
    want = [a.upper() for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    for k in want:
        try:
            TESTS[k]()
        except Exception as e:   # 고치기 전 코드로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
