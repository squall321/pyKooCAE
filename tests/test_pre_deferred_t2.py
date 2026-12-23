# 12-23 미룬 일 묶음 T2(CIDL 부모 좌표계의 거울·배율, IMPORT_MERGE_K 의 IGA 덱, KAM PCB 피처 형식)를 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_deferred_20261223/t2/tmp venv312/bin/python tests/test_pre_deferred_t2.py [A215 …]
      (인자를 주면 그 항목만. LS-DYNA 는 부르지 않는다. KMM 소스를 옵션 파일로 돌리고, 출력 덱을 이 파일이 R16 규칙으로 다시 풀어 견준다)
      KMM_GEN=<다른 나무의 occProject/Generators> : 그 나무의 소스로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도)

  [A215] *DEFINE_COORDINATE_SYSTEM 의 CIDL 부모가 점 좌표계(*DEFINE_COORDINATE_SYSTEM)·*DEFINE_COORDINATE_NODES 이면 TRANSFORM 은 자식 점을
         덱 그대로 두고 「부모를 따라간다」 고 보았다. 이동·돌림은 맞지만, 거울은 부모의 국부 z(= x × y)가 거울상의 반대로 서고 배율은 부모
         축이 단위 벡터라, 자식의 O·L·P 가 모델과 다른 자리로 갔다(rc 0, 알림 없음) → 옮긴 부모 축으로 국부 좌표를 다시 센다. 거울의
         국부 z 는 오른손 좌표계로 나타낼 수 없어 🔴 로 알린다
  [A225] IMPORT_MERGE_K 는 IGA 덱의 *IGA_·*SECTION_IGA_ 를 원문이라 옮기지 못한다고만 알렸다(rc 3) → R16 원문에서 번호 칸을 확인한 카드는
         번호를 밀어 옮긴다. 판정은 출력 덱의 IGA 셸·솔리드를 번호를 따라 풀어 쓴 모델(패치 제어점·모서리·점·절점·단면·세분·셋·질량)이
         기준 덱 + 가져온 덱을 따로 푼 것과 같은가다. 모르는 카드(*IGA_DEV_… 등)·읽을 수 없는 칸이 하나라도 있으면 하나도 옮기지 않는다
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


# ── [A225] IMPORT_MERGE_K 의 IGA 덱 ─────────────────────────────────────────────────────────────────────────────────
def f20(*v):
    return "".join(f"{x:>20}" for x in v) + "\n"


NODES4 = ((0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (0.0, 4.0, 0.0), (4.0, 4.0, 0.0))   # 물리 점 넷(제어점 차례 r 먼저)


def iga_shell(p, b, x0=0.0, n0=1, tag="sh", idfne=0, irid="0", ref=str, mat=True, title=False):
    """R16 카드만 쓴 트리밍 없는 쌍선형 IGA 셸 하나 — 물리 면(2D 패치)·매개 모서리 넷(매개 곡선 + 물리 모서리 + 매개 점 + 절점)·고리·세분·
    셋·질량. 번호는 b 부터(종류마다 따로 매기지만 일부러 섞는다), 파트·단면·재질 p, 절점 n0…n0+3. ref 는 번호를 글로 바꾼다."""
    r = ref
    pts = [(x0 + x, y, z) for x, y, z in NODES4]
    side = ((0, 1, (0, 0), (1, 0)), (1, 3, (1, 0), (1, 1)), (2, 3, (0, 1), (1, 1)), (0, 2, (0, 0), (0, 1)))   # 물리 모서리의 처음·끝 점, 매개 끝점
    t = R.node_block({n0 + k: q for k, q in enumerate(pts)})
    t += f"*PART\n{tag}\n" + f10(r(p), r(p), r(p))
    t += (f"*SECTION_IGA_SHELL_TITLE\nsec &tag {tag}\n" if title else "*SECTION_IGA_SHELL\n") + f10(r(p), 3, 0.8333, 9.0, 0, irid, 1) + f10(1.5 + p, 0.0)
    t += f10(*[10.0 * k for k in range(8)]) + f10(80.0)
    if mat:
        t += "*MAT_ELASTIC\n" + f10(r(p), "7.85E-09", 200000.0, 0.3)
    t += "*IGA_SHELL\n" + f10(r(b + 2), r(p), 1.0, 1.0, r(b + 4), r(idfne) if idfne else 0)
    t += "*IGA_FACE_XYZ\n" + f10(r(b + 2), r(b + 1), 0, r(b + 60), 0) + f10(r(b + 3))
    t += "*IGA_1D_BREP\n" + f10(r(b + 3)) + "$ 고리\n" + f10(*[r(b + 20 + k) for k in range(4)])
    t += "*IGA_2D_NURBS_XYZ\n" + f10(r(b + 1), 2, 2, 1, 1) + f10(0, 1) + f20(0.0, 0.0, 1.0, 1.0) + f20(0.0, 1.0) + "".join(f20(*q, 1.0) for q in pts)
    for k, (i, j, u, v) in enumerate(side):
        t += "*IGA_1D_NURBS_UVW\n" + f10(r(b + 10 + k), 2, 1) + f10(1) + f20(0.0, 1.0) + f20(*u, 0.0, 1.0) + f20(*v, 0.0, 1.0)
        t += "*IGA_EDGE_UVW\n" + f10(r(b + 20 + k), r(b + 40 + k), r(b + 10 + k), 0, 0.0, 1.0)
        t += "*IGA_1D_NURBS_XYZ\n" + f10(r(b + 30 + k), 2, 1) + f10(1) + f20(0.0, 1.0) + f20(*pts[i], 1.0) + f20(*pts[j], 1.0)
        t += "*IGA_POINT_UVW\n" + f10(r(b + 50 + 2 * k), r(n0 + i), 0.0) + "*IGA_POINT_UVW\n" + f10(r(b + 51 + 2 * k), r(n0 + j), 1.0)
    t += "*IGA_EDGE_XYZ\n" + "".join(f10(r(b + 40 + k), r(b + 30 + k), 0, r(b + 50 + 2 * k), r(b + 51 + 2 * k)) for k in range(4))
    t += "*IGA_REFINE_SHELL\n" + f10(r(b + 4), 2) + f10(2, 0.5, 0.5) + f10(2, 2)
    t += "*SET_IGA_POINT_UVW_LIST_GENERATE_INCREMENT\n" + f10(r(b + 60)) + f10(r(b + 50), r(b + 56), 2)
    t += "*SET_IGA_EDGE_UVW_LIST_TITLE\nset title 7\n" + f10(r(b + 61), 1.0) + f10(r(b + 20), r(b + 22))
    t += "*SET_IGA_FACE_XYZ_LIST_GENERATE\n" + f10(r(b + 62)) + f10(r(b + 2), r(b + 2))
    t += "*IGA_MASS_SET_EDGE_UVW\n" + f10(r(b + 61), 0.25) + "*IGA_MASS_FACE_XYZ\n" + f10(r(b + 2), 0.0, 0.125)
    return t


def iga_solid(p, b, x0=0.0, tag="so", ref=str, mat=True, dev=False):
    r = ref
    t = f"*PART\n{tag}\n" + f10(r(p), r(p), r(p)) + "*SECTION_IGA_SOLID\n" + f10(r(p), 0, 1)
    if mat:
        t += "*MAT_ELASTIC\n" + f10(r(p), "7.85E-09", 200000.0, 0.3)
    if dev:   # KMM FEM_TO_IGA·KooRemapper 산출 꼴 — R16 매뉴얼에 없는 *IGA_DEV_ 카드
        t += "*IGA_DEV_STABILIZATION\n" + f10(r(b), 4) + "*IGA_DEV_VOLUME_XYZ\n" + f10(r(b), r(b)) + "\n"
    else:
        t += "*IGA_VOLUME_XYZ\n" + f10(r(b), r(b)) + "\n"
    t += "*IGA_SOLID\n" + f10(r(b), r(p), 1.0, 1.0, 1.0, r(b))
    t += "*IGA_3D_NURBS_XYZ\n" + f10(r(b), 2, 2, 2, 1, 1, 1) + f10(1, 1, 1) + f20(0.0, 1.0) * 3
    t += "".join(f20(x0 + x, y, z, 1.0) for z in (0.0, 1.0) for y in (0.0, 1.0) for x in (0.0, 1.0))
    return t + "*IGA_REFINE_SOLID\n" + f10(r(b), 1) + f10(2, 0.5, 0.5, 0.5)


def iga_defs(text):
    """덱 → {(종류, 번호): [뜻]} — 번호 칸을 가리키는 정의로 바꿔 풀어, 번호를 어떻게 매겼든 같은 모델이면 같다. 이 시험의 카드만 읽는다."""
    blocks, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("*"):
            cur = [] if ln.split()[0] not in ("*KEYWORD", "*END") else None
            if cur is not None:
                blocks.append((ln.split()[0][1:], cur, 20 if ln.rstrip().endswith("+") else 10))
        elif cur is not None and not ln.startswith("$"):
            cur.append(ln)
    raw = {}
    for kw, rows, w in blocks:
        if not kw.startswith(("IGA_", "SECTION_IGA_", "SET_IGA_", "PART")) or not rows:
            continue
        name = None
        if kw == "PART":
            name, rows = rows[0].strip(), rows[1:]
        elif kw.endswith("_TITLE"):
            kw, rows = kw[:-6], rows[1:]
        cells = [[r[k:k + w].strip() for k in range(0, len(r.rstrip()), w)] for r in rows]
        for one in ([[c] for c in cells if c] if kw == "IGA_EDGE_XYZ" or kw.startswith("IGA_MASS_") else [cells]):
            raw.setdefault((kw, int(float(one[0][0]))), []).append((name, one))
    return raw


def num(c, k):
    v = c[k] if k < len(c) else ""
    return int(float(v)) if v else 0


def fl(row):
    return tuple(float(x) for x in row if x != "")


def iga_model(text):
    """IGA 셸·솔리드 → 풀어 쓴 모델(차례를 정한 목록), 겹친 정의·끊긴 참조 목록."""
    raw, bad = iga_defs(text), []
    nodes = R.nodes(text)
    for key, defs in raw.items():
        if len(defs) > 1 and not key[0].startswith("IGA_MASS_"):
            bad.append(f"겹침 {key}")

    def get(kw, i):
        d = raw.get((kw, i))
        if not d:
            bad.append(f"끊김 {kw} {i}")
            return None, [[""] * 8] * 3
        return d[0]

    def part(pid):
        name, c = get("PART", pid)
        return name, num(c[0], 1), num(c[0], 2)

    def patch(kw, i):
        _, c = get(kw, i)
        return tuple(num(c[0], k) for k in range(1, 7)), tuple(fl(r) for r in c[1:])

    def point(i):
        _, c = get("IGA_POINT_UVW", i)
        nid = num(c[0], 1)
        if nid not in nodes:
            bad.append(f"끊긴 절점 {nid}")
        return nodes.get(nid), fl(c[0][2:])

    def edge(i):
        _, c = get("IGA_EDGE_UVW", i)
        _, x = get("IGA_EDGE_XYZ", num(c[0], 1))
        return (fl(c[0][3:]), patch("IGA_1D_NURBS_UVW", num(c[0], 2)), patch("IGA_1D_NURBS_XYZ", num(x[0], 1)), num(x[0], 2), point(num(x[0], 3)),
                point(num(x[0], 4)))

    def refine(kw, i):
        _, c = get(kw, i)
        return num(c[0], 1), tuple(fl(r) for r in c[1:])

    out = []
    for (kw, i), defs in raw.items():
        c = defs[0][1]
        if kw == "IGA_SHELL":
            name, sec, mid = part(num(c[0], 1))
            _, s = get("SECTION_IGA_SHELL", sec)
            _, f = get("IGA_FACE_XYZ", i)
            _, loop = get("IGA_1D_BREP", num(f[1], 0))
            _, ps = get("SET_IGA_POINT_UVW_LIST_GENERATE_INCREMENT", num(f[0], 3))
            pts = tuple(point(k) for k in range(num(ps[1], 0), num(ps[1], 1) + 1, num(ps[1], 2) or 1))
            face = [r for (k, a), d in raw.items() if k == "SET_IGA_FACE_XYZ_LIST_GENERATE" for r in [d[0][1]] if num(r[1], 0) <= i <= num(r[1], 1)]
            es = [(a, [num(r, k) for r in d[0][1][1:] for k in range(len(r))]) for (k0, a), d in raw.items() if k0 == "SET_IGA_EDGE_UVW_LIST"]
            mine = {num(r, k) for r in loop[1:] for k in range(len(r))}
            es = [(a, v) for a, v in es if set(v) <= mine]
            mass = sorted((k0, fl(r[1:])) for (k0, a), d in raw.items() for _, rr in d for r in rr
                          if (k0 == "IGA_MASS_FACE_XYZ" and a == i) or (k0 == "IGA_MASS_SET_EDGE_UVW" and a in {x for x, _ in es}))
            out.append(("shell", name, mid, fl(s[0][1:]), tuple(fl(r) for r in s[1:]), fl(c[0][2:4]), refine("IGA_REFINE_SHELL", num(c[0], 4)),
                        patch("IGA_2D_NURBS_XYZ", num(f[0], 1)), tuple(edge(num(r, k)) for r in loop[1:] for k in range(len(r))), pts, len(face),
                        tuple(tuple(edge(e) for e in v) for _, v in es), tuple(mass), "IDFNE" if num(c[0], 5) else ""))
        elif kw == "IGA_SOLID":
            name, sec, mid = part(num(c[0], 1))
            _, s = get("SECTION_IGA_SOLID", sec)
            _, v = get("IGA_VOLUME_XYZ", i)
            out.append(("solid", name, mid, fl(s[0][1:]), fl(c[0][2:5]), refine("IGA_REFINE_SOLID", num(c[0], 5)),
                        patch("IGA_3D_NURBS_XYZ", num(v[0], 1))))
    return sorted(out, key=repr), bad


def imo(name, files):
    d, rc, log = R.run("t2_a225_" + name, files, R.IMO)
    return d, rc, log, R.read(d, "base_imported.k")


K = "*KEYWORD\n"
IGA_KW = ("*IGA_", "*SECTION_IGA_", "*SET_IGA_")


def iga_lines(text):
    """IGA 키워드 블록의 줄(주석 뺌) — 차례 없는 블록 목록."""
    out, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("*"):
            cur = [ln] if ln.startswith(IGA_KW) else None
            if cur:
                out.append(cur)
        elif cur is not None and not ln.startswith("$") and ln.strip():
            cur.append(ln.rstrip())
    return sorted(map(tuple, out))


def test_a225():
    print("[A225] IMPORT_MERGE_K — R16 카드만 쓴 IGA 덱은 번호를 밀어 옮기고, 모르는 카드가 있으면 하나도 옮기지 않는다")
    two = iga_shell(1, 1, tag="shell_in") + iga_solid(2, 200, 20.0, tag="solid_in")
    imp = K + two + "*END\n"
    m_imp, bad0 = iga_model(imp)
    SO = "*IGA_SOLID\n" + f10(200, 2, 1.0, 1.0, 1.0, 200)
    check("[A225] (시험 자체) 가져올 덱을 풀면 IGA 셸 하나·솔리드 하나, 겹침·끊김 없음", len(m_imp) == 2 and not bad0, bad0)

    # 1. 번호를 밀 필요가 없는 IGA(기준 덱에 IGA 없음) — IGA 번호는 덱 그대로, 파트·절점·단면은 민다
    fe = R.cube_deck().replace("*MAT_ELASTIC\n" + f10(1, "7.85E-09", 210000.0, 0.3), "*MAT_ELASTIC\n" + f10(1, "7.85E-09", 200000.0, 0.3))
    d, rc, log, t = imo("fe", {"base.k": fe, "imp.k": imp})
    m, bad = iga_model(t)
    check("[A225] 기준 덱에 IGA 가 없다 — 종료 0, 풀어 쓴 IGA 모델이 가져온 덱과 같고 겹침·끊김 없음", rc == 0 and R.no_tb(log) and m == m_imp and not bad,
          f"rc={rc} bad={bad} n={len(m)} " + log[-500:])
    same = [x for x in iga_lines(imp) if x[0].startswith("*IGA_") and x[0] not in ("*IGA_SHELL", "*IGA_SOLID", "*IGA_POINT_UVW")]
    got = iga_lines(t)
    check("[A225]   그 IGA 번호는 덱 글 그대로(밀지 않는다) — 파트·절점을 적은 카드만 바뀐다", bool(same) and all(x in got for x in same)
          and [x for x in got if x[0] == "*IGA_SOLID"] == [("*IGA_SOLID", f10(200, 3, 1.0, 1.0, 1.0, 200).rstrip())], str(got)[:600])
    check("[A225]   기준 덱 FE 요소·절점은 그대로", R.elements(t) == {1: [(1, list(range(1, 9)))]} and len(R.nodes(t)) == 12, "")

    # 2. 같은 번호의 기준 IGA — 모두 민다
    base = K + iga_shell(1, 1, 50.0, tag="shell_base") + iga_solid(2, 200, 70.0, tag="solid_base") + "*END\n"
    m_base, _ = iga_model(base)
    d, rc, log, t = imo("iga", {"base.k": base, "imp.k": imp})
    m, bad = iga_model(t)
    check("[A225] 기준 덱 IGA 와 번호가 모두 같다 — 종료 0, 풀어 쓴 모델 = 기준 + 가져온 것, 같은 번호 두 벌 없음", rc == 0 and R.no_tb(log) and not bad
          and m == sorted(m_base + m_imp, key=repr), f"rc={rc} bad={bad[:8]} n={len(m)} " + log[-500:])
    check("[A225]   기준 덱 IGA 카드는 글 그대로", all(x in iga_lines(t) for x in iga_lines(base)), "")

    # 3. *PARAMETER_LOCAL — 인클루드 둘이 같은 &id 를 쓰고, 기준 덱도 *INCLUDE 로 남긴 IGA 파일에서 같은 &id 를 쓴다
    def loc(i, body, extra=""):
        return K + "*PARAMETER_LOCAL\n" + f"I id{'':6}{i:>10}\n" + extra + body + "*END\n"
    one = lambda v: "&id"   # noqa: E731
    files = {"base.k": fe.replace("*END\n", "*INCLUDE\nold.k\n*END\n"), "old.k": loc(2, iga_solid(2, 2, 70.0, tag="old", ref=one, mat=False)
             + "*MAT_ELASTIC\n" + f10("&id", "7.85E-09", 200000.0, 0.3)),
             "imp.k": K + "*INCLUDE\na.k\n*INCLUDE\nb.k\n*END\n", "a.k": loc(2, iga_solid(2, 2, 0.0, tag="in_a", ref=one)),
             "b.k": loc(3, iga_solid(3, 3, 9.0, tag="in_b", ref=one))}
    d, rc, log, t = imo("local", files)
    whole = t.replace("*INCLUDE", "$").replace(" old.k", "$") + files["old.k"].replace("&id", "  2")
    m, bad = iga_model(whole)
    want = sorted((x for fn, i in (("old.k", "  2"), ("a.k", "  2"), ("b.k", "  3")) for x in iga_model(files[fn].replace("&id", i))[0]), key=repr)
    check("[A225] *PARAMETER_LOCAL — 두 인클루드의 &id(2·3)가 저마다의 값으로, 기준 덱이 *INCLUDE 로 남긴 파일의 번호(&id 2)와도 겹치지 않는다",
          rc == 0 and R.no_tb(log) and "&" not in "".join(l for l in t.splitlines(True) if not l.startswith("$")) and not bad and m == want and len(m) == 3,
          f"rc={rc} bad={bad} n={len(m)} " + log[-600:])
    mats = [int(float(r[0][:10])) for kw in ("*MAT_ELASTIC", "*MAT_ELASTIC_TITLE") for h, r in R.kw_blocks(whole, kw) for r in [r[1:] if "TITLE" in kw else r]]
    check("[A225]   남긴 파일에 이미 있는 같은 재질 MID 2 는 다시 더하지 않는다", sorted(mats) == [1, 2, 3], str(mats))
    files["old.k"] = files["old.k"].replace("200000.0", "111111.0")
    d, rc, log, t = imo("local2", files)
    check("[A225]   그 재질의 내용이 다르면 번호 충돌 🔴 — 종료 3", rc == 3 and "재질 MID 2(기준 덱이 *INCLUDE 로 남긴 파일)" in log, f"rc={rc} " + log[-400:])

    # 4. long('+') 꼴
    wide = lambda s: "".join(ln if ln.startswith("*") or not ln.strip() else "".join(f"{ln[k:k + 10]:>20}" for k in range(0, len(ln.rstrip()), 10)) + "\n"   # noqa: E731
                             for ln in s.splitlines(True))
    so = "*IGA_SOLID +\n" + wide(f10(200, 2, 1.0, 1.0, 1.0, 200))
    d, rc, log, t = imo("long", {"base.k": base, "imp.k": imp.replace(SO, so)})
    m, bad = iga_model(t)
    check("[A225] *IGA_SOLID + (20칸) 도 같은 모델", rc == 0 and not bad and m == sorted(m_base + m_imp, key=repr) and "*IGA_SOLID +" in t, f"rc={rc} {bad}")

    # 5. 옮기지 않는 것 — 하나라도 있으면 전부 막고 이름·까닭을 말한다(종료 3)
    def blocked(label, name, files, words):
        d, rc, log, t = imo(name, files)
        base_n = len(iga_lines(files["base.k"]))
        check(f"[A225] 막음 — {label}: IGA 카드 0개 · 이름과 까닭 · 종료 3", rc == 3 and R.no_tb(log) and "하나도 옮기지 않았다" in log
              and all(w in log for w in words) and len(iga_lines(t)) == base_n, f"rc={rc} iga={len(iga_lines(t))}/{base_n} " + log[-700:])
    blocked("R16 에 없는 *IGA_DEV_…(FEM_TO_IGA·KooRemapper 산출)", "dev", {"base.k": fe, "imp.k": K + iga_shell(1, 1) + iga_solid(2, 200, dev=True) + "*END\n"},
            ("*IGA_DEV_STABILIZATION", "*IGA_DEV_VOLUME_XYZ"))
    blocked("번호가 다른 파일에 있는 *IGA_2D_BEZIER_XYZ", "bez", {"base.k": fe, "imp.k": imp.replace("*END\n", "*IGA_2D_BEZIER_XYZ\nx.bez\n*END\n")},
            ("*IGA_2D_BEZIER_XYZ",))
    blocked("제어점 줄이 모자란 *IGA_2D_NURBS_XYZ", "short", {"base.k": fe, "imp.k": imp.replace(f20(4.0, 4.0, 0.0, 1.0) + "*IGA_1D", "*IGA_1D", 1)},
            ("*IGA_2D_NURBS_XYZ", "줄 수"))
    blocked("값을 모르는 &이름", "ref", {"base.k": fe, "imp.k": imp.replace(SO, SO.replace("       200", "     &nope", 1))}, ("*IGA_SOLID", "&"))
    blocked("*INTEGRATION_SHELL 규칙을 가리키는 QR/IRID", "irid", {"base.k": fe, "imp.k": K + iga_shell(1, 1, irid="-5") + "*END\n"},
            ("*SECTION_IGA_SHELL", "INTEGRATION_SHELL"))
    blocked("IDFNE 가 양쪽에", "idfne", {"base.k": K + iga_shell(1, 1, idfne=1000) + "*END\n", "imp.k": K + iga_shell(1, 1, idfne=1000) + "*END\n"}, ("IDFNE",))
    tied = "*IGA_TIED_EDGE_TO_EDGE\n" + f10(0, 0, 0, 1.0, 1.0, 1.0)
    blocked("모델 전체에 걸리는 *IGA_TIED_EDGE_TO_EDGE 가 가져온 덱에만", "tied", {"base.k": base, "imp.k": imp.replace("*END\n", tied + "*END\n")},
            ("*IGA_TIED_EDGE_TO_EDGE",))
    blocked("파트를 KMM 이 읽지 않은 IGA 셸", "nopart", {"base.k": fe, "imp.k": imp.replace(SO, SO.replace("         2", "        77", 1))}, ("77",))
    blocked("기준 덱의 *INCLUDE 파일이 없다", "noinc", {"base.k": fe.replace("*END\n", "*INCLUDE\ngone.k\n*END\n"), "imp.k": imp}, ("gone.k",))

    # 6. 모델 전체 카드가 기준 덱에도 같게 있으면 한 번만, 기준 덱에만 있으면 ⚠️
    d, rc, log, t = imo("tied2", {"base.k": base.replace("*END\n", tied + "*END\n"), "imp.k": imp.replace("*END\n", tied + "*END\n")})
    m, bad = iga_model(t)
    check("[A225] 같은 *IGA_TIED_EDGE_TO_EDGE 가 둘 다에 — 종료 0, 한 번만", rc == 0 and t.count("*IGA_TIED_EDGE_TO_EDGE") == 1 and len(m) == 4 and "더하지 않았다" in log,
          f"rc={rc} " + log[-400:])
    d, rc, log, t = imo("tied3", {"base.k": base.replace("*END\n", tied + "*END\n"), "imp.k": imp})
    check("[A225] 기준 덱에만 — 종료 0, 가져온 패치에도 먹는다고 ⚠️", rc == 0 and "*IGA_TIED_EDGE_TO_EDGE 는 모델의 모든 IGA 패치에" in log, f"rc={rc} " + log[-400:])
    d, rc, log, t = imo("idfne1", {"base.k": fe, "imp.k": K + iga_shell(1, 1, idfne=1000) + "*END\n"})
    sh = [x[1] for x in iga_lines(t) if x[0] == "*IGA_SHELL"]
    check("[A225] IDFNE 1000(가져온 덱에만) — 기준 덱 요소 1개 뒤로(1001)", rc == 0 and len(sh) == 1 and R.ints(sh[0].replace("1.0", "  1"), 10)[5] == 1001, str(sh))

    # 7. IGA 단면 _TITLE — 제목 줄은 번호로 보지 않는다(제목의 &글 도)
    d, rc, log, t = imo("title", {"base.k": base, "imp.k": K + iga_shell(1, 1, tag="tt", title=True) + "*END\n"})
    m, bad = iga_model(t)
    check("[A225] *SECTION_IGA_SHELL_TITLE — 종료 0, 겹침·끊김 없음, 제목 그대로", rc == 0 and not bad and len(m) == 3 and "sec &tag tt" in t, f"rc={rc} {bad} " + log[-400:])


TESTS = {"A215": test_a215, "A225": test_a225}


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
