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
  [A242] KAM *PCB 피처(ODB++ features)의 뜻 — ① 호(OC)를 꼭짓점·중심을 곧게 이은 현으로 만들었다 → 원호 ② L·A 줄은 외곽이 아니라 심볼 폭의
         획이라(ODB++ 8.1 — 외곽은 profile 의 면) 채우지 않는다. A 줄 하나가 삼각형 솔리드가 되던 것·솔리드가 하나도 없는데 종료 0 이던 것만
         고침 ③ 음극 면(S N)도 솔리드로 냈다 → 앞선 면만 지운다 ④ 한 블록에 같은 키가 두 번이면 뒤 블록 값이 밀렸다 → 🔴 종료 1 ⑤ \\G 경고
  [A284] IMPORT_MERGE_K 가 기준 덱이 *INCLUDE 로 남긴 파일(IGA 자동 보존·*PreserveIncludes)의 번호를 세지 않아, FE 만 가져와도 같은 PID·NID·EID·
         SECID·셋 번호가 두 벌이었다(rc 0) → 펼쳐 읽어 그 번호도 넘게 민다. 남긴 파일이 없는 덱은 그대로다
  [A285] KAM 이 거울 놓인 ArrayPCB 와 부품(아랫면 부품은 늘 거울)의 호를 덱 방향 그대로 돌려, 볼록 모서리가 파이고 파인 자리가 나왔다(rc 0)
         → 거울이면 도는 방향도 뒤집는다. 판정은 부피다(거울·회전으로 바뀌지 않는다)
  [A286] KAM *PCB 가 같은 면의 구멍을 모든 섬에서 빼, 구멍 안에 든 섬까지 지웠다 → 구멍보다 작은 섬은 뚫지 않는다. 끝점이 OB 와 다른 선 윤곽은
         말없이 음의 부피 솔리드였다 → 빼고 🔴·종료 1(STEP 은 나머지로 쓴다). 0.001 mm 안의 틈은 반올림으로 보고 잇는다
  [A287] KAM *ODB 한 블록에 ZLocation·Thickness 가 두 번이면 뒤 값이 다음 보드의 값이 됐다(rc 0) → *PCB 와 같이 🔴·종료 1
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
    t += "*IGA_SHELL\n" + f10(r(b + 2), r(p), 1.0, 1.0, r(b + 4), "", r(idfne) if idfne else 0)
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
    check("[A225] IDFNE 1000(가져온 덱에만) — 기준 덱 요소 1개 뒤로(1001)", rc == 0 and len(sh) == 1 and R.ints(sh[0].replace("1.0", "  1"), 10)[6] == 1001, str(sh))

    # 7. IGA 단면 _TITLE — 제목 줄은 번호로 보지 않는다(제목의 &글 도)
    d, rc, log, t = imo("title", {"base.k": base, "imp.k": K + iga_shell(1, 1, tag="tt", title=True) + "*END\n"})
    m, bad = iga_model(t)
    check("[A225] *SECTION_IGA_SHELL_TITLE — 종료 0, 겹침·끊김 없음, 제목 그대로", rc == 0 and not bad and len(m) == 3 and "sec &tag tt" in t, f"rc={rc} {bad} " + log[-400:])


# ── [A242] KAM PCB 피처 형식(ODB++ 호·획·극성, 한 블록 겹친 키, \G) ─────────────────────────────────────────────────
ODB_SAMPLE = Path("/home/koopark/claude/KooTheorySearcher/downloads/02_odb_samples/designodb_rigidflex.tgz")   # 공개 ODB++ 샘플(있을 때만)
SQ = "OB {x0} {y0} {k}\nOS {x0} {y1}\nOS {x1} {y1}\nOS {x1} {y0}\nOS {x0} {y0}\nOE\n"   # 시계 — 섬
HO = "OB {x0} {y0} {k}\nOS {x1} {y0}\nOS {x1} {y1}\nOS {x0} {y1}\nOS {x0} {y0}\nOE\n"   # 반시계 — 구멍


def sq(x0, y0, x1, y1, k="I"):
    return (SQ if k == "I" else HO).format(x0=x0, y0=y0, x1=x1, y1=y1, k=k)


def surf(pol, *contours):
    return f"S {pol} 0\n" + "".join(contours) + "SE\n"


def odb_areas(text):
    """피처 글에서 섬·구멍 윤곽 넓이 — 신발끈 + 호마다 활꼴(ODB++: OC xe ye xc yc cw, 시작 = 끝이면 한 바퀴)."""
    amp, isl, hol, a, p, kind = 1.0, [], [], 0.0, None, "I"
    for ln in text.splitlines():
        v = ln.split(" ")
        if ln.startswith(("UNITS", "U ")):
            amp = 25.4 if "INCH" in ln else 1.0
        elif v[0] == "OB":
            p, a, kind = (float(v[1]) * amp, float(v[2]) * amp), 0.0, v[3].strip()
        elif v[0] in ("OS", "OC"):
            q = (float(v[1]) * amp, float(v[2]) * amp)
            a += 0.5 * (p[0] * q[1] - q[0] * p[1])
            if v[0] == "OC":
                c = (float(v[3]) * amp, float(v[4]) * amp)
                s = (math.atan2(q[1] - c[1], q[0] - c[0]) - math.atan2(p[1] - c[1], p[0] - c[0])) % (2 * math.pi)
                if v[5].strip().upper() == "Y":
                    s -= 2 * math.pi
                if math.dist(p, q) < 1e-9:
                    s = 2 * math.pi
                a += 0.5 * math.dist(p, c) * math.dist(q, c) * (s - math.sin(s))
            p = q
        elif v[0] == "OE":
            (hol if kind == "H" else isl).append(abs(a))
    return isl, hol


CORNER = "OB 0 0 I\nOS 0 8\nOC 2 10 2 8 Y\nOS 10 10\nOS 10 0\nOS 0 0\nOE\n"                      # 반지름 2 볼록 모서리(시계)
NOTCH = "OB 0 0 I\nOS 0 10\nOS 4 10\nOC 6 10 5 10 N\nOS 10 10\nOS 10 0\nOS 0 0\nOE\n"             # 윗변에서 파인 반원(반시계)
KEY = "OB 0 0 I\nOS 0 6\nOC 2 6 1 7 Y\nOS 2 0\nOS 0 0\nOE\n"                                      # 270° 호 머리의 열쇠 꼴
DISK, DISK_H = "OB 5 0 I\nOC 5 0 0 0 Y\nOE\n", "OB 6 5 H\nOC 6 5 5 5 N\nOE\n"                    # 시작 = 끝 → 360°


def test_a242():
    import ast
    import json
    import tarfile
    import warnings
    os.environ.setdefault("KAM_GEN", str(GEN))
    import test_pre_deferred_k7 as K7
    d = K7.BASE / "a242"
    d.mkdir()
    mm = "U MM\n"

    def near_vols(got, want):
        return got is not None and len(got["vols"]) == len(want) and all(abs(a - b) <= 2e-6 for a, b in zip(got["vols"], sorted(want)))

    print("[A242] ① OC 호를 현으로 잇던 것 — 부피 = (섬 − 구멍 넓이) × 0.05")
    for name, body, rots in (("corner", surf("P", CORNER), ((0, False), (0, True), (90, True), (180, True), (270, False), (270, True))),
                             ("notch", surf("P", NOTCH), ((0, False), (90, False), (0, True))),
                             ("key270", surf("P", KEY), ((0, False), (0, True))),
                             ("disk360", surf("P", DISK), ((0, False), (180, True))),
                             ("round_hole", surf("P", sq(0, 0, 10, 10), DISK_H), ((0, False), (90, True)))):
        isl, hol = odb_areas(mm + body)
        want = (sum(isl) - sum(hol)) * 0.05
        for rot, mir in rots:
            got, log = K7.pcbgen_run(d, name + ".txt", mm + body, rot, mir)
            check(f"[A242] {name} 회전 {rot}·거울 {mir}: 부피 {want:.6f}, 알림 없음", near_vols(got, [want]) and "⚠️" not in got["log"], log[-300:])
    got, log = K7.pcbgen_run(d, "open.txt", mm + surf("P", CORNER.replace("OS 0 0\nOE", "OE"), sq(20, 0, 30, 10)))
    check("[A242] 끝점이 OB 와 다른(규격 밖) 호 윤곽은 ⚠️ 뒤 건너뛰고 옆 섬은 그대로 [5]", near_vols(got, [5.0])
          and "닫힌 외곽이 안 되는 윤곽 1개" in got["log"], log[-300:])
    if ODB_SAMPLE.exists():   # 실제 자료 — 보드 외곽(호 37)·호 네 층
        with tarfile.open(ODB_SAMPLE) as t:
            top = "designodb_rigidflex/steps/cellular_flip-phone/"
            for mem in ("profile", "layers/rigid_area/features", "layers/bend_area/features", "layers/fab_drc/features", "layers/flex_6/profile"):
                text = t.extractfile(top + mem).read().decode("latin1")
                isl, hol = odb_areas(text)
                want = (sum(isl) - sum(hol)) * 0.05
                got, log = K7.pcbgen_run(d, "sample.txt", text)
                check(f"[A242] 공개 ODB++ 샘플 {mem}(섬 {len(isl)}·구멍 {len(hol)}): 부피 {want:.6f} (상대 1e-6)", got is not None
                      and len(got["vols"]) == len(isl) and abs(sum(got["vols"]) - want) <= 1e-6 * want + 1e-6 * len(isl), log[-200:] + str(got and sum(got["vols"])))
    else:
        print("  (공개 ODB++ 샘플이 없어 실제 자료는 건너뜀)")

    print("[A242] ③ 면 극성 — S N 은 앞선 면만 지우고 솔리드가 아니다")
    P, N = sq(0, 0, 10, 10), sq(2, 2, 6, 6)
    for name, body, want in (
            ("P 뒤 N: 4×4 를 지움", surf("P", P) + surf("N", N), [4.2]),
            ("N 뒤 P 는 다시 덮음", surf("P", P) + surf("N", N) + surf("P", sq(3, 3, 4, 4)), [0.05, 4.2]),
            ("P 앞의 N 은 지울 것이 없음", surf("N", N) + surf("P", P), [5.0]),
            ("N 의 구멍 자리는 남음", surf("P", P) + surf("N", N, sq(3, 3, 5, 5, "H")), [4.4]),
            ("N 이 섬 둘에 걸침", surf("P", sq(0, 0, 4, 10), sq(5, 0, 10, 10)) + surf("N", sq(3, 4, 6, 6)), [1.9, 2.4]),
            ("N 이 섬 하나를 다 지움", surf("P", sq(0, 0, 1, 1)) + surf("P", sq(5, 0, 10, 10)) + surf("N", sq(-1, -1, 2, 2)), [2.5]),
            ("둥근 N(호)", surf("P", P) + surf("N", DISK_H.replace("H", "I").replace(" N", " Y")), [5 - math.pi * 0.05])):
        for rot, mir in ((0, False), (90, True)):
            got, log = K7.pcbgen_run(d, "neg.txt", mm + body, rot, mir)
            check(f"[A242] {name} (회전 {rot}·거울 {mir}): 부피 {[round(v, 6) for v in want]}", near_vols(got, want), log[-300:] + str(got and got["vols"]))
    got, log = K7.pcbgen_run(d, "neg_attr.txt", mm + surf("P", P) + surf("N", N).replace("S N 0", "S N 0;1=2,3 ;ID=7"))
    check("[A242] S N 줄에 속성·ID 가 붙어도 음극", near_vols(got, [4.2]), log[-300:])

    print("[A242] ② L·A 줄은 외곽이 아니라 획 — 채우지 않고, 솔리드가 하나도 없으면 🔴·종료 코드 1")
    rect = "L 0 0 0 10 0 P 0\nL 0 10 10 10 0 P 0\nL 10 10 10 0 0 P 0\nL 10 0 0 0 0 P 0\n"
    got, log = K7.pcbgen_run(d, "arc_line.txt", mm + surf("P", P) + "A 1 2 2 1 1 1 0 P 0 Y\n" + rect)
    check("[A242] A 줄 하나는 시작·끝·중심 삼각형 솔리드가 되지 않는다 [5] · ⚠️", near_vols(got, [5.0]) and "A 줄 1개는 건너뛴다" in got["log"]
          and "윤곽 4개(점 둘 이하" in got["log"], log[-300:] + str(got and got["vols"]))
    head = "*PCB\nFileName,{f}\nLocation,0.0,0.0,0.0\nRotation,0\n"
    tail = K7.PCB_TAIL.format(mir="False")

    def kam_pcb(name, *files):
        w = d / name
        w.mkdir()
        opt = ""
        for i, text in enumerate(files):
            K7.write(w, f"f{i}.txt", mm + text)
            opt += (head.format(f=f"f{i}.txt") + tail).replace("*End\n", "")
        K7.write(w, "pcb.txt", opt + "*End\n")
        rc, out = K7.kam(["PCB", "pcb.txt", w, "false"], timeout=300)
        return rc, out, [K7.stepbox(w / f"PCB_{i}.stp") if (w / f"PCB_{i}.stp").exists() else None for i in range(len(files))]

    rc, out, st = kam_pcb("outline", rect, surf("P", CORNER) + surf("N", N))
    want = (100 - (4 - math.pi)) * 0.05 - 0.8
    check("[A242] KAM PCB 둘(L 줄 외곽만·면): 종료 1 · 🔴 가 첫 파일 이름을 짚고 profile 을 안내 · 둘째 STEP 은 나온다", rc == 1 and st[0] is None
          and "🔴 솔리드를 하나도 못 만든 *PCB 1개(STEP 없음): f0.txt" in out and "profile" in out and "Traceback" not in out
          and st[1] is not None and abs(st[1]["volume"] - want) <= 1e-5, f"rc={rc} {st} " + out[-300:])
    rc, out, st = kam_pcb("good", surf("P", CORNER) + surf("N", N))
    check(f"[A242] KAM PCB 끝까지(둥근 모서리·음극 면): 종료 0 · STEP 솔리드 1 · 부피 {want:.6f}", rc == 0 and "🔴" not in out and st[0] is not None
          and len(st[0]["solids"]) == 1 and abs(st[0]["volume"] - want) <= 1e-5, f"rc={rc} {st} " + out[-300:])

    print("[A242] ④ 한 블록 안 같은 키 두 번")
    (d / "feature.txt").write_text((GEN / "KooODBCADManager" / "feature.txt").read_text())
    K7.write(d, "array_feature.txt", K7.ARRAY_FEATURE)
    cases, names = [], []
    for blk, mode in (("*PCB", "PCB"), ("*ArrayPCB", "ArrayPCB")):
        full = K7.FULL[blk]
        for k in K7.REQUIRED:
            line = next(ln for ln in full.splitlines(True) if ln.startswith(k + ","))
            K7.write(d, f"{mode}_dup_{k}.txt", full.replace(line, line * 2))
            cases.append((f"{mode}_dup_{k}.txt", mode, f"🔴 {blk} 블록 1번째에 같은 키가 두 번 이상 있다: {k} "))
        two = full.replace("*End\n", "") + full.replace("Rotation,0\n", "Rotation,90\nRotation,0\n")
        K7.write(d, f"{mode}_dup_second.txt", two)
        cases.append((f"{mode}_dup_second.txt", mode, f"🔴 {blk} 블록 2번째에 같은 키가 두 번 이상 있다: Rotation "))
        pat = "PatternFeatures,./l1/features,A\n"
        K7.write(d, f"{mode}_two_patterns.txt", full.replace(pat, pat + pat.replace(",A", ",B")))
    K7.write(d, "read_dup.txt", K7.FULL["*PCB"].replace("Rotation,0\n", "Rotation,0\nRotation,90\n"))
    names = [[c[0], c[1]] for c in cases] + [["PCB_two_patterns.txt", "PCB"], ["ArrayPCB_two_patterns.txt", "ArrayPCB"], ["read_dup.txt", "read"]]
    rc, got, log = K7.child(K7.KEYS_CHILD, json.dumps(names), timeout=600, cwd=d)
    res = {r["name"]: r for r in got} if got else {}
    for name, mode, line in cases:
        r = res.get(name)
        check(f"[A242] {name}: 종료 1 · 「{line.strip()}」 한 줄", r is not None and r["exit"] == 1 and r["err"] is None and r["log"].count(line) == 1
              and r["log"].count("🔴") == 1, json.dumps(r, ensure_ascii=False)[-300:] if r else log[-300:])
    for name in ("PCB_two_patterns.txt", "ArrayPCB_two_patterns.txt", "read_dup.txt"):
        r = res.get(name)
        check(f"[A242] {name}: 멈추지 않는다(PatternFeatures 는 층마다 한 줄 · 읽기만 하는 길은 그대로)", r is not None and r["exit"] is None
              and r["err"] is None and "🔴" not in r["log"], json.dumps(r, ensure_ascii=False)[-300:] if r else log[-300:])

    print("[A242] ⑤ 잘못된 이스케이프 \\G — KooODBCADManager 의 모든 파일")
    bad = []
    for p in sorted((GEN / "KooODBCADManager").glob("*.py")):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            compile(p.read_bytes(), p.name, "exec")
        bad += [f"{p.name}:{x.lineno}" for x in w if issubclass(x.category, SyntaxWarning)]
    check("[A242] SyntaxWarning 이 나는 파일 없음", not bad, bad)
    for n in ("Module.py", "Modules.py", "ModulesConnector.py"):
        src = (GEN / "KooODBCADManager" / n).read_bytes()
        vals = [c.value for c in ast.walk(ast.parse(src)) if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value.startswith("occProject")]
        check(f"[A242] {n}: 문자열 값은 그대로 occProject\\Generators", vals == ["occProject\\Generators"], vals)


# ── [A285] 거울 놓인 ArrayPCB·부품의 호 ─────────────────────────────────────────────────────────────────────────────
ARC_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PolygonManager import PolygonManager2D
from KooODBCADManager.PCBManager import PCBManager
from KooODBCADManager.PackageManager import PackageManager
from KooODBCADManager.ComponentManager import ComponentManager
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop
def vol(x):
    if x is None:
        return None
    g = GProp_GProps()
    brepgprop.VolumeProperties(x, g)
    c = g.CentreOfMass()
    return [g.Mass(), c.X(), c.Y()]
out, buf = {}, io.StringIO()
with contextlib.redirect_stdout(buf):
    for rot in (0, 90, 180, 270):
        for mir in (False, True):
            pm = PCBManager(PolygonManager2D())
            with open("arr.txt") as f:
                p = pm.ImportArrayPCBfromODB(f)
            p.SetThickness([0.05]); p.SetRotation(rot); p.SetMirror(mir)
            out["array %d %s" % (rot, mir)] = [vol(x) for x in p.Generate()]
    for top in (True, False):
        pk = PackageManager(PolygonManager2D(), 1.0)
        with open("eda.txt") as f:
            pk.ImportPackagesfromODB(f)
        cm = ComponentManager(1, "c", pk, top, 0.0, 1.0)
        with open("comp.txt") as f:
            cm.ImportComponentfromODB(f)
        for c in cm.components.values():
            c.SetPackageThickness(0.5); c.SetSolderJointThickness(0.1)
            for mir in (False, True):
                c.SetMirror(mir)
                body, sold = c.GenerateTop(0.0, ["ALL"]) if top else c.GenerateBottom(0.0, ["ALL"])
                out["%s %g %s" % ("top" if top else "bottom", c.rotation, mir)] = [vol(x) for x in body + sold]
print("RESULT " + json.dumps(out))
"""


def test_a285():
    os.environ.setdefault("KAM_GEN", str(GEN))
    import test_pre_deferred_k7 as K7
    d = K7.BASE / "a285"
    d.mkdir()
    print("[A285] 거울이면 호의 도는 방향도 뒤집힌다 — ArrayPCB 와 부품(윗면 거울 · 아랫면은 거울이 기본)")
    # 10×10 의 왼쪽 위 모서리 반지름 1(시계) — 넓이 100 − (1 − π/4). 부품은 한쪽은 볼록, 다른 쪽은 파인 반원(반시계)
    K7.write(d, "arr.txt", "U MM\nL 0 0 0 9 1 P 0 1\nA 0 9 1 10 1 9 1 P 0 Y 1\nL 1 10 10 10 1 P 0 1\nL 10 10 10 0 1 P 0 1\nL 10 0 0 0 1 P 0 1\n")
    K7.write(d, "eda.txt", "UNITS=MM\n# PKG 0\nPKG RND 1 0 0 10 10\nCT\nOB 0 0 I\nOS 0 8\nOC 2 10 2 8 Y\nOS 10 10\nOS 10 0\nOS 6 0\nOC 4 0 5 0 N\n"
             "OS 0 0\nOE\nCE\nPIN 1 S 5 5 0 U U\nCR 5 5 0.5\n#\n")
    K7.write(d, "comp.txt", "UNITS=MM\n" + "".join(f"# CMP {i}\nCMP 0 1 2 {r}.0 N U{i} RND\n#\n" for i, r in enumerate((0, 90, 180, 270))))
    rc, got, log = K7.child(ARC_CHILD, timeout=300, cwd=d)
    got = got or {}
    arr = (100 - (1 - math.pi / 4)) * 0.05
    body = (100 - (4 - math.pi) - math.pi / 2) * 0.5
    check("[A285] 재료: 배열 8 가지·부품 16 가지를 모두 만든다", len(got) == 24, log[-600:])
    for name, v in got.items():
        want = [arr] if name.startswith("array") else [body, math.pi * 0.25 * 0.1]
        check(f"[A285] {name}: 부피 {[round(x, 6) for x in want]}", len(v) == len(want) and all(
            a is not None and abs(a[0] - b) <= 1e-6 * b for a, b in zip(v, want)), v)
    w = d / "kam"
    w.mkdir()
    (w / "arr.txt").write_bytes((d / "arr.txt").read_bytes())
    K7.write(w, "array.txt", "*ArrayPCB\nFileName,arr.txt\nLocation,0.0,0.0,0.0\nRotation,90\n" + K7.PCB_TAIL.format(mir="True"))
    rc, out = K7.kam(["ArrayPCB", "array.txt", w, "false"], timeout=300)
    st = K7.stepbox(w / "ArrayPCB_0.stp") if (w / "ArrayPCB_0.stp").exists() else None
    check(f"[A285] KAM ArrayPCB 끝까지(거울·회전 90): 종료 0 · STEP 부피 {arr:.6f}", rc == 0 and st is not None and abs(st["volume"] - arr) <= 1e-5,
          f"rc={rc} {st} " + out[-300:])


def test_a288():
    os.environ.setdefault("KAM_GEN", str(GEN))
    import test_pre_deferred_k7 as K7
    print("[A288] 부품 윤곽의 호 — 시작·끝 반지름이 좌표 반올림만큼 달라도 부품이 빠지지 않는다")
    exact = (100 - (1 - math.pi / 4) * 4) * 0.5   # 10×10, 왼쪽 위 모서리 반지름 2
    # 호의 중심만 옮긴다 — 시작·끝점은 그대로라 윤곽은 닫힌다. 1 % 까지는 반올림(중심을 두 점의 수직이등분선으로), 50 % 는 호가 아니다
    for tag, center, rel in (("정확", "2 8", 1e-9), ("3e-6", "2.000006 8", 1e-5), ("1e-4", "2.0002 7.9999", 1e-4), ("1 %", "2.02 8", 2e-3)):
        d = K7.BASE / f"a288_{center.replace(' ', '_')}"
        d.mkdir()
        K7.write(d, "arr.txt", f"U MM\nL 0 0 0 8 1 P 0 1\nA 0 8 2 10 {center} 1 P 0 Y 1\nL 2 10 10 10 1 P 0 1\nL 10 10 10 0 1 P 0 1\nL 10 0 0 0 1 P 0 1\n")
        K7.write(d, "eda.txt", f"UNITS=MM\n# PKG 0\nPKG RND 1 0 0 10 10\nCT\nOB 0 0 I\nOS 0 8\nOC 2 10 {center} Y\nOS 10 10\nOS 10 0\nOS 0 0\nOE\nCE\n#\n")
        K7.write(d, "comp.txt", "UNITS=MM\n# CMP 0\nCMP 0 1 2 0.0 N U0 RND\n#\n")
        rc, got, log = K7.child(ARC_CHILD, timeout=300, cwd=d)
        got = got or {}
        ok = len(got) == 12 and all(v and all(a is not None and abs(a[0] - (exact / 10 if n.startswith("array") else exact)) <= rel * exact
                                              for a in v) for n, v in got.items())
        check(f"[A288] 중심 차 {tag}: 배열 8·부품 4 모두 솔리드이고 부피가 정확한 값과 {rel:g} 안", ok, f"{got} {log[-300:]}")
    d = K7.BASE / "a288_bad"
    d.mkdir()
    for n in ("arr.txt", "comp.txt"):
        (d / n).write_bytes((K7.BASE / "a288_2_8" / n).read_bytes())
    K7.write(d, "eda.txt", "UNITS=MM\n# PKG 0\nPKG RND 1 0 0 10 10\nCT\nOB 0 0 I\nOS 0 8\nOC 2 10 4 8 Y\nOS 10 10\nOS 10 0\nOS 0 0\nOE\nCE\n#\n")
    rc, got, log = K7.child(ARC_CHILD, timeout=300, cwd=d)
    parts = {k: v for k, v in (got or {}).items() if not k.startswith("array")}
    check("[A288] 반지름이 크게 다른(호가 아닌) 윤곽은 예전처럼 형상을 내지 않는다", len(parts) == 4 and not any(a for v in parts.values() for a in v), f"{parts} {log[-300:]}")


# ── [A286] 구멍 안의 섬 · 열린 윤곽 ─────────────────────────────────────────────────────────────────────────────────
def test_a286():
    os.environ.setdefault("KAM_GEN", str(GEN))
    import test_pre_deferred_k7 as K7
    d = K7.BASE / "a286"
    d.mkdir()
    mm = "U MM\n"

    def run(name, body, want, rot=0, mir=False, log=None):
        got, out = K7.pcbgen_run(d, "f.txt", mm + body, rot, mir)
        ok = got is not None and len(got["vols"]) == len(want) and all(abs(a - b) <= 2e-6 for a, b in zip(got["vols"], sorted(want)))
        check(f"[A286] {name} (회전 {rot}·거울 {mir}): 부피 {[round(v, 6) for v in want]}" + (f" · {log}" if log else ""),
              ok and ((log in got["log"]) if log else "⚠️" not in got["log"]), out[-300:] + str(got and got["vols"]))

    print("[A286] 구멍은 그것을 품은 섬만 뚫는다 — 구멍 안에 든 섬은 남는다(두께 0.05)")
    P, H, B = sq(0, 0, 10, 10), sq(2, 2, 8, 8, "H"), sq(4, 4, 6, 6)
    for rot, mir in ((0, False), (90, True)):
        run("섬 안 구멍 안 섬", surf("P", P, H, B), [3.2, 0.2], rot, mir)
        run("세 겹(섬·구멍·섬·구멍)", surf("P", P, H, B, sq(4.5, 4.5, 5.5, 5.5, "H")), [3.2, 0.15], rot, mir)
    run("안쪽 섬이 구멍보다 앞에 적힌 파일", surf("P", P, B, H), [3.2, 0.2])
    run("섬 둘에 구멍 하나씩 · 한 구멍 안에 섬", surf("P", P, sq(20, 0, 24, 4), H, B, sq(21, 1, 23, 3, "H")), [3.2, 0.2, 0.6])
    run("둥근 구멍 안의 둥근 섬(호)", surf("P", P, DISK_H, "OB 5.5 5 I\nOC 5.5 5 5 5 Y\nOE\n"), [5 - math.pi * 0.05, math.pi * 0.0125])
    run("음극 면의 구멍 안 섬은 거기를 지운다", surf("P", P) + surf("N", sq(1, 1, 9, 9), H, B), [5 - (64 - 36 + 4) * 0.05])

    print("[A286] 끝점이 OB 와 다른 윤곽 — 예전엔 선 윤곽이 말없이 음의 부피 솔리드")
    broken = "닫힌 외곽이 안 되는 윤곽 1개"
    openc = "OB 0 0 I\nOS 0 10\nOS 10 10\nOS 10 0\nOE\n"
    run("선 윤곽은 ⚠️ 뒤 건너뛰고 옆 섬은 그대로", surf("P", openc, sq(20, 0, 30, 10)), [5.0], log=broken)
    run("열린 구멍 윤곽도 ⚠️", surf("P", P, "OB 2 2 H\nOS 8 2\nOS 8 8\nOS 2 8\nOE\n"), [5.0], log=broken)
    for gap in ("0.0000005", "0.0004"):
        run(f"틈 {gap} mm 은 반올림으로 보고 잇는다(선)", surf("P", openc.replace("OE", f"OS {gap} 0\nOE")), [5.0])
        run(f"틈 {gap} mm 은 반올림으로 보고 잇는다(호)", surf("P", CORNER.replace("OS 0 0\nOE", f"OS {gap} 0\nOE")), [(100 - (4 - math.pi)) * 0.05])

    def kam_pcb(name, *files):
        w = d / name
        w.mkdir()
        opt = ""
        for i, text in enumerate(files):
            K7.write(w, f"f{i}.txt", mm + text)
            opt += (f"*PCB\nFileName,f{i}.txt\nLocation,0.0,0.0,0.0\nRotation,0\n" + K7.PCB_TAIL.format(mir="False")).replace("*End\n", "")
        K7.write(w, "pcb.txt", opt + "*End\n")
        rc, out = K7.kam(["PCB", "pcb.txt", w, "false"], timeout=300)
        return rc, out, [K7.stepbox(w / f"PCB_{i}.stp") if (w / f"PCB_{i}.stp").exists() else None for i in range(len(files))]

    rc, out, st = kam_pcb("open", surf("P", openc, sq(20, 0, 30, 10)), surf("P", P, H, B))
    check("[A286] KAM PCB 둘(열린 윤곽이 있는 것·구멍 안 섬): 종료 1 · 🔴 한 줄이 첫 파일과 개수를 짚는다 · STEP 둘 다 나온다(5 · 3.4)", rc == 1
          and out.count("🔴") == 1 and "🔴 닫힌 외곽이 안 되는 윤곽을 뺀 *PCB: f0.txt 1개" in out and "Traceback" not in out and None not in st
          and abs(st[0]["volume"] - 5.0) <= 1e-5 and abs(st[1]["volume"] - 3.4) <= 1e-5 and len(st[1]["solids"]) == 2, f"rc={rc} {st} " + out[-400:])
    rc, out, st = kam_pcb("good", surf("P", P, H, B))
    check("[A286] KAM PCB 구멍 안 섬: 종료 0 · 🔴 없음 · STEP 솔리드 2", rc == 0 and "🔴" not in out and st[0] is not None and len(st[0]["solids"]) == 2,
          f"rc={rc} {st} " + out[-300:])


# ── [A287] *ODB 블록의 겹친 키 ─────────────────────────────────────────────────────────────────────────────────────
ODB_CHILD = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.ODBCADManager import ODBCADManager
res = {}
for name in json.loads(sys.argv[2]):
    m, used, buf, code, err = ODBCADManager(), [], io.StringIO(), None, None
    m.ImportPCBDetail = lambda *a: []   # zip 을 여는 두 자리만 가짜로 — 보드마다 쓰는 z·두께를 적는다
    m.ImportODBZipforPackage = lambda i, path: used.append([os.path.basename(path), m.zLocationODBFile[i], m.thicknessODBFile[i]])
    try:
        with contextlib.redirect_stdout(buf):
            m.ImportModellingOptions(os.getcwd(), name)
            if not name.startswith("read_"):
                m.ImportPBA()
    except SystemExit as e:
        code = e.code
    except Exception as e:
        err = "%s: %s" % (type(e).__name__, e)
    res[name] = {"exit": code, "err": err, "used": used, "log": buf.getvalue()[-1500:]}
print("RESULT " + json.dumps(res, ensure_ascii=False))
"""


def test_a287():
    import json
    os.environ.setdefault("KAM_GEN", str(GEN))
    import test_pre_deferred_k7 as K7
    d = K7.BASE / "a287"
    d.mkdir()
    print("[A287] *ODB 한 블록에 같은 키 두 번 — *PCB 와 같은 규칙(🔴·종료 1)")
    one = ("*ODB\nODBFile,a.zip\nZLocation,0.5\nThickness,2e-5,3e-5\nThicknessSolderPaste,1e-5\nThicknessSolderMask,2e-5\nBoundaryBox,0,0,1,1\n"
           "MinimumSize,0.001\nUndefinedUnitAmps,1.0\nExportPackage,False\nDetailPAD,U1\nDetailPAD,U2\nSkipLayer,l1\nSkipLayer,l2\n"
           "PKG,R1,r1.txt\nPKG,R2,r2.txt\n")
    two = "*ODB\nODBFile,b.zip\nZLocation,1.0\nThickness,4e-5\n*End\n"
    cases = {"good.txt": one + "*End\n", "two.txt": one + two, "read_dup.txt": one.replace("ZLocation,0.5\n", "ZLocation,0.5\nZLocation,0.7\n") + two,
             "second.txt": one + two.replace("ZLocation,1.0\n", "ZLocation,1.0\n ZLocation,2.0\n")}
    once = [ln for ln in one.splitlines(True)[1:] if ln.split(",")[0] not in ("DetailPAD", "SkipLayer", "PKG")]
    for ln in once:
        cases["dup_%s.txt" % ln.split(",")[0]] = one.replace(ln, ln * 2) + two
    for name, text in cases.items():
        K7.write(d, name, text)
    rc, res, log = K7.child(ODB_CHILD, json.dumps(list(cases)), timeout=300, cwd=d)
    res = res or {}

    def is_red(r, n, key):
        return (r is not None and r["exit"] == 1 and r["err"] is None and r["used"] == [] and r["log"].count("🔴") == 1
                and f"🔴 *ODB 블록 {n}번째에 같은 키가 두 번 이상 있다: {key} " in r["log"])

    check("[A287] 재료: 한 번만 적는 키 9 가지", len(once) == 9, once)
    for ln in once:
        k = ln.split(",")[0]
        r = res.get(f"dup_{k}.txt")
        check(f"[A287] {k} 두 번: 보드를 열기 전에 종료 1 · 🔴 한 줄이 블록 1번째·키를 짚는다", is_red(r, 1, k), str(r)[-400:] + log[-200:])
    check("[A287] 둘째 블록의 ZLocation 두 번(앞에 빈칸): 블록 2번째를 짚는다", is_red(res.get("second.txt"), 2, "ZLocation"), str(res.get("second.txt"))[-400:])
    a, b = ["a.zip", 0.5, [0.02, 0.03]], ["b.zip", 1.0, [0.04]]
    for name, want in (("good.txt", [a]), ("two.txt", [a, b])):
        r = res.get(name)
        check(f"[A287] {name}(DetailPAD·SkipLayer·PKG 두 줄씩): 멈추지 않고 보드마다 제 값을 쓴다", r is not None and r["exit"] is None and r["err"] is None
              and "🔴" not in r["log"] and [u[:2] + [[round(x, 9) for x in u[2]]] for u in r["used"]] == want, str(r)[-400:])
    r = res.get("read_dup.txt")
    check("[A287] 읽기만 하는 길은 멈추지 않는다", r is not None and r["exit"] is None and r["err"] is None, str(r)[-400:])
    rc, out = K7.kam(["PBA", "dup_ZLocation.txt", d, "false"], timeout=300)
    check("[A287] KAM PBA 끝까지: 종료 1 · 🔴 · traceback 없음 · STEP 없음", rc == 1 and "🔴 *ODB 블록 1번째에 같은 키가 두 번 이상 있다: ZLocation " in out
          and "Traceback" not in out and not list(d.glob("*.st*p")), f"rc={rc} " + out[-400:])


# ── [A284] 기준 덱이 *INCLUDE 로 남긴 파일의 번호 ─────────────────────────────────────────────────────────────────────
def census(*texts):
    """덱 글들의 정의 번호 → {종류: 차례대로의 번호 목록}. 절점·요소는 줄마다, 나머지는 블록마다(제목 줄을 건너뛰고 카드 1 첫 칸)."""
    kinds = (("SECTION_", "SECID"), ("MAT_", "MID"), ("HOURGLASS", "HGID"), ("SET_NODE", "NSID"), ("SET_PART", "PSID"), ("SET_SEGMENT", "SSID"),
             ("SET_SOLID", "SET_SOLID"), ("DEFINE_COORDINATE_SYSTEM", "CID"), ("DEFINE_CURVE", "LCID"), ("IGA_SOLID", "IGA_SOLID"))
    out = {}
    for text in texts:
        kw, rows = None, []
        for ln in text.splitlines() + ["*END"]:
            if not ln.startswith("*"):
                if not ln.startswith("$") and ln.strip():
                    rows.append(ln)
                continue
            if kw == "NODE":
                out.setdefault("NID", []).extend(int(r[:8]) for r in rows)
            elif kw == "ELEMENT_SOLID":
                out.setdefault("EID", []).extend(int(r[:8]) for r in rows)
            elif kw == "PART":
                out.setdefault("PID", []).extend(int(r[:10]) for r in rows[1::2])
            for pre, kind in kinds:
                if kw and rows and kw.startswith(pre):
                    out.setdefault(kind, []).append(int(float(rows[1 if kw.endswith(("_TITLE", "_ID")) else 0][:10])))
            kw, rows = ln.split()[0][1:], []
    return out


def fe_model(b, dx, mid, rho="7.85E-09", extra=""):
    """번호를 모두 b 부터 매긴 육면체 하나 + 절점·파트·세그먼트·솔리드 셋(재질만 mid)."""
    return (R.node_block({b + k: (x + dx, y, z) for k, (x, y, z) in enumerate(R.CUBE)}) + "*ELEMENT_SOLID\n" + R.hex_row(b, b, b) + R.part(b, b, mid)
            + "*SECTION_SOLID\n" + f10(b, 1) + "*MAT_ELASTIC\n" + f10(mid, rho, 210000.0, 0.3)
            + "*SET_NODE_LIST\n" + f10(b) + f10(b, b + 1) + "*SET_PART_LIST\n" + f10(b) + f10(b) + "*SET_SEGMENT\n" + f10(b) + f10(b, b + 1, b + 2, b + 3)
            + "*SET_SOLID\n" + f10(b) + f10(b) + extra)


def test_a284():
    print("[A284] IMPORT_MERGE_K — 기준 덱이 *INCLUDE 로 남긴 파일(IGA 자동 보존·*PreserveIncludes)의 번호와도 겹치지 않는다")
    keep_opt = R.IMO.replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode")
    dup = lambda c: {k: sorted({i for i in v if v.count(i) > 1}) for k, v in c.items() if len(set(v)) < len(v)}   # noqa: E731

    def run(name, files, opt=R.IMO):
        d, rc, log = R.run(name, files, opt)
        return rc, log, R.read(d, "base_imported.k")

    # 1. IGA 자동 보존 — 가져온 덱은 FE 뿐
    old = K + iga_shell(3, 1, 50.0, n0=9, tag="old_sh") + iga_solid(2, 200, 70.0, tag="old_so") + "*END\n"
    rc, log, t = run("a284_iga", {"base.k": R.cube_deck("*INCLUDE\nold.k\n"), "old.k": old, "imp.k": R.cube_deck()})
    c = census(t, old)
    check("[A284] 남긴 IGA 파일(PID·SECID 2·3, 절점 9~12) + FE 가져오기 — 종료 0, 겹치는 번호 없음, 파트 1·2·3 뒤의 4",
          rc == 0 and R.no_tb(log) and "old.k" in t and not dup(c) and census(t)["PID"] == [1, 4] and len(census(t)["NID"]) == 16, f"rc={rc} {dup(c)} {c} " + log[-300:])
    check("[A284]   가져온 요소는 가져온 파트·절점을 가리킨다", [e[0][0] for k, e in sorted(R.elements(t).items())] == [1, 4]
          and set(R.elements(t).get(2, [(0, [])])[0][1]) == set(range(13, 21)), str(R.elements(t)))

    # 2. *PreserveIncludes 로 남긴 FE 파일 — 절점·요소·파트·단면·셋까지
    kept = K + fe_model(101, 10.0, 7) + "*END\n"
    imp = K + fe_model(101, 20.0, 8) + "*END\n"
    rc, log, t = run("a284_fe", {"base.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": kept, "imp.k": imp}, keep_opt)
    c, got = census(t, kept), census(t)
    check("[A284] 남긴 FE 파일과 번호가 모두 같은 덱 — 종료 0, NID·EID·PID·SECID·NSID·PSID·SSID·SET_SOLID 어느 것도 겹치지 않는다", rc == 0 and R.no_tb(log)
          and not dup(c) and all(len(c[k]) == n for k, n in (("PID", 3), ("NID", 24), ("EID", 3), ("SECID", 3), ("NSID", 2), ("PSID", 2), ("SSID", 2),
                                                             ("SET_SOLID", 2), ("MID", 3))), f"rc={rc} {dup(c)} {c} " + log[-300:])
    check("[A284]   남긴 파일 이름을 말한다", "기준 덱이 *INCLUDE 로 남긴 파일의 번호도 넘게 민다: keep.k" in log, log[-300:])
    small = K + fe_model(1, 10.0, 7) + "*END\n"
    base = K + fe_model(101, 0.0, 1) + "*INCLUDE\nkeep.k\n*END\n"
    rc, log, t = run("a284_small", {"base.k": base, "keep.k": small, "imp.k": imp}, keep_opt)
    check("[A284] 남긴 파일의 번호가 본 파일보다 작으면 미는 양은 예전 그대로", rc == 0 and census(t)["PID"] == [101, 202] and not dup(census(t, small)),
          f"rc={rc} {census(t)}")

    # 3. 번호를 보존하는 정의(재질·좌표계) — 같으면 한 벌, 다르면 번호 충돌
    csys = "*DEFINE_COORDINATE_SYSTEM\n" + f10(5, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0) + f10(0.0, 1.0, 0.0)
    kept = K + fe_model(101, 10.0, 7, extra=csys) + "*END\n"
    rc, log, t = run("a284_same", {"base.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": kept, "imp.k": K + fe_model(101, 20.0, 7, extra=csys) + "*END\n"}, keep_opt)
    c = census(t, kept)
    check("[A284] 남긴 파일에 있는 같은 재질 MID 7·좌표계 CID 5 는 다시 더하지 않는다 — 종료 0", rc == 0 and not dup(c) and sorted(c["MID"]) == [1, 7] and c["CID"] == [5],
          f"rc={rc} {c} " + log[-300:])
    rc, log, t = run("a284_diff", {"base.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": kept, "imp.k": K + fe_model(101, 20.0, 7, rho="1.00E-09") + "*END\n"}, keep_opt)
    check("[A284] 같은 MID 7 인데 내용이 다르면 번호 충돌 🔴 — 종료 3, 재질은 남긴 파일 것 하나", rc == 3 and not dup(census(t, kept))
          and "재질 MID 7(기준 덱이 *INCLUDE 로 남긴 파일)" in log, f"rc={rc} {census(t, kept)} " + log[-300:])

    # 4. 없는 인클루드 — 종료 코드는 예전 약속(A15)대로 두고, 있는 것은 센다
    rc, log, t = run("a284_gone", {"base.k": R.cube_deck("*INCLUDE\ngone.k\n"), "imp.k": R.cube_deck()})
    check("[A284] 남긴 파일이 없으면 🔴 로 말하고 예전처럼 민다(종료 0)", rc == 0 and census(t)["PID"] == [1, 2] and "gone.k 파일이 없어 그 안의 번호를 셀 수 없다" in log,
          f"rc={rc} {census(t)} " + log[-300:])
    rc, log, t = run("a284_gone2", {"base.k": R.cube_deck("*INCLUDE\ngone.k\n*INCLUDE\nkeep.k\n"), "keep.k": kept, "imp.k": imp}, keep_opt)
    check("[A284] 하나는 없고 하나는 있으면 있는 것의 번호를 넘는다", rc == 0 and not dup(census(t, kept)) and "gone.k 파일이 없어" in log, f"rc={rc} {dup(census(t, kept))}")

    rc, log, t = run("a284_bad", {"base.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": K + "*ELEMENT_SOLID\n      zz       1       1\n*END\n", "imp.k": imp}, keep_opt)
    check("[A284] KMM 이 읽지 못하는 남긴 파일 — 번호를 셀 수 없다고 🔴 · 종료 3 · 출력은 나온다", rc == 3 and R.no_tb(log) and "펼쳐 읽지 못해 그 안의 번호를 셀 수 없다" in log
          and census(t)["PID"] == [1, 102], f"rc={rc} " + log[-300:])

    # 5. 남긴 파일이 없는 덱 — 오프셋·알림이 예전 그대로
    rc, log, t = run("a284_none", {"base.k": R.cube_deck(), "imp.k": R.cube_deck()})
    check("[A284] 남긴 인클루드가 없으면 그대로 — 파트 1·2, 새 알림 없음", rc == 0 and census(t)["PID"] == [1, 2] and "남긴 파일" not in log, f"rc={rc} " + log[-300:])


TESTS = {"A215": test_a215, "A225": test_a225, "A242": test_a242, "A284": test_a284, "A285": test_a285, "A286": test_a286, "A287": test_a287, "A288": test_a288}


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
