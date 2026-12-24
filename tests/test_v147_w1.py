# v147 묶음 W1(KMM 좌표 변환 — 거울의 절점·벡터 방향 부호, 국부 좌표로 적은 점, CID 0 인 끄는 힘·파트 이동·선형 구속, 빈 SF)을 판정하는 시험
"""
실행: TMPDIR=<NFS 폴더> V131_TMP=<NFS 폴더> venv312/bin/python tests/test_v147_w1.py [A308 A309 …]   (인자를 주면 그 항목만)
      KMM_GEN=<다른 나무의 occProject/Generators> 그 나무의 소스로 · KMM_BIN=<KooMeshModifier 실행 파일> 컴파일본으로 돈다
LS-DYNA 는 부르지 않는다(라이선스 없음) — 옵션 파일로 TRANSFORM 을 돌리고, 옮기기 전·후 덱의 방향·점을 이 파일이 R16 규칙으로 처음부터 풀어 전역
벡터로 견준다(부호 규칙을 구현에서 베끼지 않는다). 모델이 x' = A·x + b 로 갔으면 힘은 Q·f, 돌림·모멘트는 det(Q)·Q·w, 점은 A·p + b 여야 한다.

  [A308] 거울이 CID 가 아닌 방향의 돌림을 반대로 두던 것 — 처방 운동 DOF ±8(VID 둘레), 팔로워 DOF 4(법선 힘)·8(M1→M2 둘레 모멘트),
        *INITIAL_VELOCITY_GENERATION NX −999(두 절점 축) → SF·OMEGA 부호와 M1~M3 차례
  [A309] 국부 좌표로 적은 회전 중심 — *LOAD_BODY_GENERALIZED XC~ZC(CID)가 배율을 안 받고, 원점이 (0,0,0) 에 남는 *DEFINE_COORDINATE_VECTOR 면
        이동도 안 따라가던 것(알림 없음). *LOAD_BODY_RX~RZ + CID 는 R16 이 뜻을 적지 않아 덱 그대로 + 🔴
  [A310] 전역(CID 0)으로 적은 *LOAD_SEGMENT(_SET)_NONUNIFORM V1~V3·*PART_MOVE·*CONSTRAINED_LINEAR_GLOBAL 이 회전·거울·배율을 안 따라가던 것(알림
        없음) → 벡터·거리는 돌리고, 선형 구속은 축이 전역 축으로 갈 때만 DOF·COEF 를 바꾸고 아니면 덱 그대로 + 🔴
  [A315] *LOAD_BODY_* 의 빈 SF 를 0 으로 써 내 하중이 사라지던 것 → R16 기본값 1.0 과 한 줄 알림(덱에 적은 0 은 0 그대로)
  [A323] 거울이 *LOAD_SEGMENT·*SET_SEGMENT·*LOAD_BLAST_SEGMENT 의 절점 차례를 뒤집지 않아 압력이 거울상의 반대로 걸리던 것(알림 없음) → 요소처럼
        차례를 뒤집고, 선분·솔리드 면 번호처럼 못 다루는 꼴은 덱 그대로 + 🔴
  [A324] *LOAD_NODE_POINT 의 빈 SF 를 0 으로 써 하중이 통째로 사라지던 것 → R16 기본값 1.0 과 한 줄 알림(이웃 하중·처방 운동 카드의 빈 SF 도 본다)
  [A325] *LOAD_BODY_VECTOR 의 빈 V 칸에서 죽던 것 → R16 기본값 0.0
  [A326] 전역(CID 0)으로 적은 *CONSTRAINED_LINEAR(_LOCAL)·*DEFINE_PLANE·*CONSTRAINED_COORDINATE 가 안 따라가던 것(알림 없음) → 식·점·축을 옮긴다.
        CID 칸을 지닌 나머지 카드의 CID 0 과 거울에서 돌림 방향이 절점 차례로 서는 관절은 덱 그대로 + 🔴
  [A327] 거울의 🔴 목록이 _ID 꼴(ID 줄은 키워드에 한 장)과 *ELEMENT_BEAM_SCALAR·_SCALR 의 CID 칸을 엉뚱한 자리에서 읽던 것
"""
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_v131_review as R        # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN)·덱 조각·출력 읽기
import test_pre_deferred_t2 as T    # noqa: E402 — 좌표계를 처음부터 푸는 solve_csys 와 행렬 도구
import test_v146_w3 as W            # noqa: E402 — 좌표계 여섯(CS292·CIDS)과 CID 로 적은 칸을 전역으로 펴는 physics

f10 = R.f10
FAILS = []


def check(name, cond, detail=""):
    print("  %-118s %s" % (name[:118], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1500]))


def trans(*lines):
    return R.TRANS.replace("Translation,0,0,0", "\n".join(lines))


def fl(line, n=8, w=10):
    """고정폭 카드 줄 → 실수 n 개(빈 칸 0)."""
    return [float(line[i * w:(i + 1) * w].strip() or 0.0) for i in range(n)]


def rows(text, kw):
    """kw(정확한 이름) 블록들의 데이터 줄을 이어 붙인 목록."""
    return [r for _, rr in R.kw_blocks(text, kw) for r in rr]


def near(a, b, tol=1e-5):
    return all(abs(x - y) <= tol * max(1.0, abs(y)) for x, y in zip(a, b))


def unit(v):
    n = sum(x * x for x in v) ** 0.5
    return [x / n for x in v]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


# 이름, 옵션 줄, Q(닮음의 직교 부분), 배율 s, 이동 b — 모델은 x' = s·Q·x + b
MIRRORS = [("거울 YZ", ("Mirror,YZ",), T.DIAG(-1, 1, 1), 1.0, (0, 0, 0)), ("거울 XY", ("Mirror,XY",), T.DIAG(1, 1, -1), 1.0, (0, 0, 0)),
           ("거울 XZ", ("Mirror,XZ",), T.DIAG(1, -1, 1), 1.0, (0, 0, 0)),
           ("돌림·거울 XZ·이동·배율 2", ("Rotation,10,20,30", "Mirror,XZ", "Translation,1,2,3", "Scale,2,2,2"),
            T.matmul(T.DIAG(1, -1, 1), T.rot(10, 20, 30)), 2.0, (2, 4, 6))]
MOVES = [("돌림", ("Rotation,10,20,30",), T.rot(10, 20, 30), 1.0, (0, 0, 0)), ("이동", ("Translation,1,2,3",), T.DIAG(1, 1, 1), 1.0, (1, 2, 3)),
         ("배율 2", ("Scale,2,2,2",), T.DIAG(1, 1, 1), 2.0, (0, 0, 0)),
         ("거울 둘", ("Mirror,YZ", "Mirror,XY"), T.DIAG(-1, 1, -1), 1.0, (0, 0, 0)),
         ("이동·돌림·배율 0.5", ("Translation,1,2,3", "Rotation,10,20,30", "Scale,0.5,0.5,0.5"), T.rot(10, 20, 30), 0.5,
          tuple(0.5 * x for x in T.mul(T.rot(10, 20, 30), (1, 2, 3))))]


def det(A):
    return sum(A[0][i] * cross(A[1], A[2])[i] for i in range(3))


def judge(p0, p1, Q, s, b, tol=1e-5):
    """옮기기 전 덱의 {이름: (종류, 전역 값)} 이 변환을 받은 값과 뒤 덱의 값이 다른 것 — 극성 p 는 Q·v, 축성 a 는 det(Q)·Q·w, 점 x 는 s·Q·p + b,
    옮기는 거리 d 는 s·Q·d."""
    bad = {}
    for k, (kind, g) in p0.items():
        v = T.mul(Q, g)
        want = {"p": v, "a": [det(Q) * x for x in v], "x": [s * x + y for x, y in zip(v, b)], "d": [s * x for x in v]}[kind]
        if k not in p1 or not near(p1[k][1], want, tol):
            bad[k] = (p1.get(k, ("", "없음"))[1], "기대", want)
    if set(p1) - set(p0):
        bad["더 있는 것"] = sorted(set(p1) - set(p0), key=str)
    return bad


CURVE = "*DEFINE_CURVE\n" + f10(1) + "%20.5f%20.5f\n" * 2 % (0, 1, 1, 1)


# ── [A315] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a315():
    print("[A315] *LOAD_BODY_* 의 빈 SF — R16 기본값 1.0(33-26)과 한 줄 알림, 덱에 적은 0 은 0 그대로")
    kws = ["*LOAD_BODY_" + a for a in ("X", "Y", "Z", "RX", "RY", "RZ", "VECTOR")]
    vec = lambda kw: f10(1.0, 0.0, 2.0) if kw.endswith("VECTOR") else ""   # noqa: E731
    out = lambda t, kw: [r[:20] for _, rr in R.kw_blocks(t, kw) for r in rr[:1]]   # noqa: E731 — LCID·SF 두 칸
    for name, card in (("빈 칸", f10(1, "", 0, 0.5)), ("줄이 짧다", "         1\n"), ("콤마", "1,,0,0.5\n")):
        d, rc, log = R.run("a315", {"model.k": R.cube_deck(CURVE + "".join(kw + "\n" + card + vec(kw) for kw in kws))})
        t = R.read(d, "model_trans.k")
        got = {kw: out(t, kw) for kw in kws}
        note = [l for l in log.splitlines() if "빈 SF" in l and "1.0" in l]
        check(f"{name}: 일곱 키워드 모두 SF 1.0 으로 나가고 키워드마다 한 줄 알린다", rc == 0 and len(note) == 7
              and all(len(v) == 1 and float(v[0][10:]) == 1.0 for v in got.values()), f"rc={rc} {got} {note}")
    for sf in ("0", "0.0", "1.5", "-9810.0"):
        d, rc, log = R.run("a315z", {"model.k": R.cube_deck(CURVE + "".join(kw + "\n" + f10(1, sf) + vec(kw) for kw in kws))})
        got = {kw: out(R.read(d, "model_trans.k"), kw) for kw in kws}
        check(f"덱에 적은 SF {sf} 는 그 값 그대로 · 알림 없음", rc == 0 and "빈 SF" not in log
              and all(len(v) == 1 and float(v[0][10:]) == float(sf) for v in got.values()), f"rc={rc} {got}")
    # 돌림·거울 — 빈 칸은 1.0 으로 뒤집히고, 적은 0 은 0 이다(하중이 없던 덱에 하중이 생기면 안 된다)
    deck = R.cube_deck(CURVE + "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0, 0, 0, 1, 0, 0, 0) + f10(0, 1, 0)
                       + "".join(f"*LOAD_BODY_{a}\n" + f10(1, sf, 0, 0, 0, 0, cid) for a in ("X", "Z") for sf in ("", "0.0") for cid in (0, 7)))
    for line, flip in (("Mirror,XY", {"X": 1.0, "Z": -1.0}), ("Rotation,0,180,0", {"X": -1.0, "Z": -1.0})):
        d, rc, log = R.run("a315m", {"model.k": deck}, trans(line))
        t = R.read(d, "model_trans.k")
        got = {a: [(int(f[6]), f[1]) for f in map(fl, rows(t, "*LOAD_BODY_" + a))] for a in ("X", "Z")}
        # CID 7 은 돌림에 그대로(좌표계가 따라간다), 거울 XY 에는 국부 z 가 뒤집혀 거울상 힘과 맞는다: z 로 적은 힘 M·z = −z 이고 국부 z' = x'×y' = +z
        want = {a: [(0, flip[a]), (7, -1.0 if a == "Z" and line.startswith("Mirror") else 1.0), (0, 0.0), (7, 0.0)] for a in ("X", "Z")}
        check(f"{line}: 빈 SF 는 1.0 의 부호가 바뀌고 적은 0 은 0 그대로", rc == 0 and got == want, f"rc={rc} {got} 기대 {want}")


# ── [A308] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
VEC308 = ("*DEFINE_COORDINATE_NODES\n" + f10(31, 101, 102, 104, 1, "Y") + "*DEFINE_VECTOR\n" + f10(5, 0.1, 0.2, 0.3, 1.1, -0.4, 0.9, 0)
          + "*DEFINE_VECTOR\n" + f10(6, 0.1, 0.2, 0.3, 1.1, -0.4, 0.9, 31) + "*DEFINE_VECTOR_NODES\n" + f10(7, 101, 103))
SETS308 = "*SET_NODE_LIST\n" + f10(1) + f10(1, 2, 3, 4)


def pm_rows(t):
    """처방 운동 카드 1 마다 (키워드, 카드 1 칸 여덟, 카드 3 또는 None) — KMM 은 RIGID 에 ID 줄을 붙여 쓴다."""
    for kw in ("NODE", "NODE_ID", "RIGID", "RIGID_ID", "SET", "SET_ID"):
        for _, rr in R.kw_blocks(t, "*BOUNDARY_PRESCRIBED_MOTION_" + kw):
            k = 0
            while k < len(rr):
                k += kw.endswith("_ID")
                c = fl(rr[k])
                c3 = fl(rr[k + 1], 2) if 9 <= abs(int(c[1])) <= 11 else None
                yield kw.replace("_ID", ""), c, c3
                k += 1 + (c3 is not None)


def physics308(t):
    """덱 글 → {(카드, 몇째): (극성 p·축성 a·점 x, 전역 값)} — 방향을 절점·벡터·좌표계에서 처음부터 푼다(R16 5-78~80·17-457·33-80·28-125)."""
    nd, fr = {k: v[:3] for k, v in R.nodes(t).items()}, T.solve_csys(t)[0]
    vec, out, seq = {}, {}, {}
    for r in rows(t, "*DEFINE_VECTOR"):
        f = fl(r)
        d = sub(f[4:7], f[1:4])
        ax = fr[int(f[7])][1] if f[7] else T.DIAG(1, 1, 1)
        vec[int(f[0])] = [sum(d[k] * ax[k][i] for k in range(3)) for i in range(3)]
    for r in rows(t, "*DEFINE_VECTOR_NODES"):
        f = fl(r, 3)
        vec[int(f[0])] = sub(nd[int(f[2])], nd[int(f[1])])

    def put(kw, kind, sf, u):
        seq[kw] = seq.get(kw, 0) + 1
        out[(kw, seq[kw])] = (kind, [sf * x for x in u])
    e = lambda k: [float(i == k) for i in range(3)]   # noqa: E731
    for kw, c, c3 in pm_rows(t):
        dof, sf = abs(int(c[1])), c[4] or 1.0
        if dof in (4, 8):
            put("PM_" + kw, "p" if dof == 4 else "a", sf, unit(vec[int(c[5])]))
        elif dof < 8:
            put("PM_" + kw, "p" if dof < 4 else "a", sf, e((dof - 1) % 4))
        else:   # 9 = x 축(OFFSET 은 y, z)·10 = y 축(z, x)·11 = z 축(x, y)
            a = dof - 9
            put("PM_" + kw, "a", sf, e(a))
            q = [0.0] * 3
            q[(a + 1) % 3], q[(a + 2) % 3] = c3
            out[("PM_" + kw, seq["PM_" + kw], "축에서 원점까지")] = ("x", q)
    for kw in ("LOAD_NODE_POINT", "LOAD_NODE_SET", "LOAD_NODE_SET_ONCE", "LOAD_RIGID_BODY"):
        rr = rows(t, "*" + kw)
        for r in rr[::2] if kw.endswith("ONCE") else rr:
            c = fl(r)
            dof, sf, m = int(c[1]), 1.0 if kw.endswith("ONCE") else c[3] or 1.0, [int(x) for x in c[5:]]   # _ONCE 는 SF 를 쓰지 않는다(33-79)
            if dof in (4, 8):
                v = sub(nd[m[1]], nd[m[0]])
                put(kw, "p" if dof == 4 else "a", sf, unit(cross(v, sub(nd[m[2]], nd[m[0]])) if m[2] > 0 else v))
            else:
                put(kw, "p" if dof < 4 else "a", sf, e((dof - 1) % 4))
    for _, rr in R.kw_blocks(t, "*INITIAL_VELOCITY_GENERATION"):
        c1, c2 = fl(rr[0]), fl(rr[1])
        ax = fr[int(c1[7])][1] if c1[7] else T.DIAG(1, 1, 1)
        if c2[3] == -999.0:   # 두 절점 축은 ICID 로 돌리지 않는다(28-125)
            put("IVG", "a", c1[2], unit(sub(nd[int(c2[5])], nd[int(c2[4])])))
        else:
            put("IVG", "a", c1[2], [sum(c2[3 + k] * ax[k][i] for k in range(3)) for i in range(3)])
        put("IVG", "p", 1.0, [sum(c1[3 + k] * ax[k][i] for k in range(3)) for i in range(3)])
    return out


def a308():
    print("[A308] 거울 — VID 둘레 돌림(DOF ±8)·팔로워 하중(DOF 4·8)·두 절점 회전축(NX −999)도 거울상이다")
    pm = "".join("*BOUNDARY_PRESCRIBED_MOTION_NODE\n" + f10(1 + i, d, 0, 1, sf, v) for i, (d, sf, v) in
                 enumerate(((8, 2.0, 5), (-8, "", 5), (8, -1.5, 6), (8, 3.0, 7), (4, 2.5, 5), (4, 2.5, 6))))
    pm += "".join("*BOUNDARY_PRESCRIBED_MOTION_RIGID\n" + f10(1, d, 0, 1, sf, v) for d, sf, v in ((8, 2.0, 5), (-8, 2.0, 7), (4, 1.5, 7)))
    pm += "*BOUNDARY_PRESCRIBED_MOTION_SET\n" + f10(1, 8, 0, 1, 2.0, 5) + f10(1, -8, 0, 1, "", 6) + f10(1, 4, 0, 1, 2.0, 7)
    pm += "*BOUNDARY_PRESCRIBED_MOTION_SET_ID\n" + f10(9, "spin") + f10(1, 8, 0, 1, 0.75, 7)
    m = lambda *v: f10(1, *v)   # noqa: E731
    load = "".join("*" + kw + "\n" + m(4, 1, 3.0, 0, 101, 102, 103) + m(8, 1, 3.0, 0, 101, 102, 103) + m(4, 1, 3.0, 0, 101, 102, 0)
                   + m(8, 1, 3.0, 0, 101, 102, 0) + m(4, 1, "", 7, 102, 103, 104) + m(8, 1, -2.0, 0, 103, 104, -1)
                   for kw in ("LOAD_NODE_POINT", "LOAD_NODE_SET", "LOAD_RIGID_BODY"))
    load += "*LOAD_NODE_SET_ONCE\n" + "".join(m(d, 1, 0.0, 0, 101, 102, n) + f10(1) for d in (4, 8) for n in (103, 0))
    ivg = "".join("*INITIAL_VELOCITY_GENERATION\n" + f10(1, 2, om, 1.5, -2.5, 3.5, 0, cid) + f10(0, 0, 0, -999, a, b, 0, 0)
                  for om, cid, a, b in ((12.5, 0, 101, 102), (-3.0, 31, 103, 101), (0.0, 0, 101, 102)))
    ivg += "*INITIAL_VELOCITY_GENERATION\n" + f10(1, 2, 12.5, 1.5, -2.5, 3.5, 0, 31) + f10(0.5, 0.25, 0.75, 0.6, 0.0, 0.8, 0, 0)
    deck = R.cube_deck(T.N215 + CURVE + SETS308 + VEC308 + pm + load + ivg)
    p0 = physics308(deck)
    for label, lines, Q, s, b in MIRRORS + MOVES:
        d, rc, log = R.run("a308", {"model.k": deck}, trans(*lines))
        bad = judge(p0, physics308(R.read(d, "model_trans.k")), Q, s, b)
        for g in dict.fromkeys(k[0] for k in p0):
            check(f"{label}: {g} {sum(k[0] == g for k in p0)}개", rc == 0 and not [k for k in bad if k[0] == g or k == "더 있는 것"],
                  f"rc={rc} " + str({k: v for k, v in bad.items() if k[0] == g}))
    # 축이 전역 축인 처방 운동 회전축(DOF ±9·10·11)·DOF 1~7 — 좌표 평면 거울에서 함께 맞는가(이웃 꼴 확인)
    axis = "".join("*BOUNDARY_PRESCRIBED_MOTION_SET\n" + f10(1, d, 0, 1, 2.0) + f10(0.5, 0.25) for d in (9, 10, 11, -9, -10, -11))
    axis += "".join("*BOUNDARY_PRESCRIBED_MOTION_SET\n" + f10(1, d, 0, 1, 2.0) for d in (1, 2, 3, 5, 6, 7))
    deck = R.cube_deck(CURVE + SETS308 + axis)
    p0 = physics308(deck)
    for label, lines, Q, s, b in MIRRORS[:3]:
        d, rc, log = R.run("a308ax", {"model.k": deck}, trans(*lines))
        bad = judge(p0, physics308(R.read(d, "model_trans.k")), Q, s, b)
        check(f"{label}: 이웃 꼴 — DOF ±9·10·11(카드 3 점과 돌림)·1·2·3·5·6·7", rc == 0 and not bad and len(p0) == 18, f"rc={rc} {bad}")
    # 손셈 — 육면체 아랫면 절점 1·2·3 의 법선은 +z. 거울 YZ 는 +z 힘을 +z 로 둔다: 거울 뒤 1·2·3 은 시계 방향(−z)이라 1·3·2 라야 +z 다
    hand = "*LOAD_NODE_SET\n" + f10(1, 4, 1, 3.0, 0, 1, 2, 3) + f10(1, 8, 1, 3.0, 0, 1, 2, 3) + f10(1, 4, 1, 3.0, 0, 1, 2, 0) + f10(1, 8, 1, 3.0, 0, 1, 2, 0)
    d, rc, log = R.run("a308h", {"model.k": R.cube_deck(CURVE + SETS308 + hand)}, trans("Mirror,YZ"))
    got = [[int(x) for x in fl(r)] for r in rows(R.read(d, "model_trans.k"), "*LOAD_NODE_SET")]
    check("손셈: 거울 YZ — 법선 힘 1 3 2, 법선 모멘트 1 2 3 그대로, 두 절점 힘 1 2 0 그대로, 두 절점 모멘트 2 1 0, SF 3 그대로",
          got == [[1, 4, 1, 3, 0, 1, 3, 2], [1, 8, 1, 3, 0, 1, 2, 3], [1, 4, 1, 3, 0, 1, 2, 0], [1, 8, 1, 3, 0, 2, 1, 0]], got)


# ── [A309] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a309():
    print("[A309] *LOAD_BODY_GENERALIZED 의 국부 회전 중심(CID)은 전역 점 o + R·c 로 펴서 A·p + b 다(좌표계 여섯 — 점·CIDL·_VECTOR·_NODES DIR X·Y·Z)")
    gen = lambda cid, om=(0.5, 0.75, -1.25), c=(0.5, 0.25, -0.75): "*LOAD_BODY_GENERALIZED_SET_PART\n" + f10(1, 0, 1, 0, *c) \
        + f10(1.5, -2.5, 3.5, *om, cid, "CORI")   # noqa: E731
    base = CURVE + "*SET_PART_LIST\n" + f10(1) + f10(1)
    cards = "".join(map(gen, W.CIDS))
    for where, deck in (("좌표계 뒤에 적은 카드", R.cube_deck(base + W.CS292 + cards)), ("좌표계보다 먼저 적은 카드", R.cube_deck(base + cards + W.CS292))):
        p0 = W.physics(deck)
        for label, lines, Q, s, b in MIRRORS + MOVES:
            d, rc, log = R.run("a309", {"model.k": deck}, trans(*lines))
            bad = judge(p0, W.physics(R.read(d, "model_trans.k")), Q, s, b)
            check(f"{where} · {label}: 회전 중심·가속도·각속도", rc == 0 and len(p0) == 18 and not bad, f"rc={rc} {bad}")
            check(f"  {label}: 다 옮겼으면 회전 중심 알림이 없다", "회전 중심" not in log, log[-500:])
    # 손셈 — x 축이 +y, z 축이 +z 인 *_VECTOR 좌표계(y 축 = −x)로 적은 (1, 2, 3) 은 전역 (−2, 1, 3). 이동 (10, 0, 0) → (8, 1, 3) = 국부 (1, −8, 3)
    vec = "*DEFINE_COORDINATE_VECTOR\n" + f10(10, 0, 1, 0, -1, 0, 0, 0)
    for line, want in (("Translation,10,0,0", [1, -8, 3]), ("Scale,2,2,2", [2, 4, 6]), ("Rotation,0,0,90", [1, 2, 3])):
        d, rc, log = R.run("a309h", {"model.k": R.cube_deck(base + vec + gen(10, c=(1, 2, 3)))}, trans(line))
        got = [fl(rr[0])[4:7] for _, rr in R.kw_blocks(R.read(d, "model_trans.k"), "*LOAD_BODY_GENERALIZED_SET_PART")]
        check(f"손셈: {line} — 국부 (1, 2, 3) → {want}", rc == 0 and len(got) == 1 and near(got[0], want), f"rc={rc} {got}")
    # 회전 중심은 돌림에만 쓴다(R16 33-31) — 각속도가 없으면 카드 글 그대로. 축마다 다른 배율은 정할 수 없어 ⚠️
    deck = R.cube_deck(base + W.CS292 + "".join(gen(c, om=("", "", "")) for c in W.CIDS))
    for line in ("Translation,1,2,3", "Scale,2,2,2", "Rotation,10,20,30", "Scale,2,1,1"):
        d, rc, log = R.run("a309z", {"model.k": deck}, trans(line))
        kw = "*LOAD_BODY_GENERALIZED_SET_PART"
        check(f"각속도가 없는 카드 — {line}: 글 그대로·알림 없음", rc == 0 and "회전 중심" not in log
              and rows(R.read(d, "model_trans.k"), kw) == rows(deck, kw), f"rc={rc} " + log[-300:])
    deck = R.cube_deck(base + W.CS292 + cards)
    d, rc, log = R.run("a309n", {"model.k": deck}, trans("Scale,2,1,1"))
    left = [l for l in log.splitlines() if "⚠️" in l and "LOAD_BODY_GENERALIZED_SET_PART" in l and "회전 중심" in l]
    kw = "*LOAD_BODY_GENERALIZED_SET_PART"
    check("축마다 다른 배율: 글 그대로 + ⚠️ 한 줄", rc == 0 and len(left) == 1 and rows(R.read(d, "model_trans.k"), kw) == rows(deck, kw), f"rc={rc} {left}")
    # *LOAD_BODY_RX~RZ + CID — 회전 중심이 CID 기준인지 R16 이 적지 않는다: 어느 쪽으로 읽어도 그대로인 때만 조용하다
    def rz(c):
        return "".join(f"*LOAD_BODY_{a}\n" + f10(1, 1.0, 0, *c, 7) for a in ("RX", "RY", "RZ"))
    for c, line, red in (((5.0, 0.0, 1.0), "Translation,1,2,3", True), ((5.0, 0.0, 1.0), "Rotation,0,0,90", True), ((5.0, 0.0, 1.0), "Scale,2,2,2", True),
                         ((5.0, 0.0, 1.0), "Mirror,YZ", True), ((0.0, 0.0, 0.0), "Translation,1,2,3", True), ((0.0, 0.0, 0.0), "Rotation,0,0,90", False),
                         ((0.0, 0.0, 1.0), "Rotation,0,0,30", False), ((0.0, 0.0, 1.0), "Scale,2,1,1", True),
                         ((0.0, 0.0, 0.0), "Scale,2,2,2", False), ((0.0, 0.0, 0.0), "Mirror,YZ", False)):
        d, rc, log = R.run("a309r", {"model.k": R.cube_deck(base + W.CS292 + rz(c))}, trans(line))
        t = R.read(d, "model_trans.k")
        got = [fl(r)[3:7] for a in ("RX", "RY", "RZ") for r in rows(t, "*LOAD_BODY_" + a)]
        lines = [l for l in log.splitlines() if "🔴" in l and "회전 중심" in l and all("LOAD_BODY_R" + a in l for a in "XYZ")]
        check(f"*LOAD_BODY_RX~RZ + CID, 중심 {c} · {line}: 덱 그대로" + (" + 🔴 한 줄" if red else " · 알림 없음"),
              rc == 0 and got == [[*c, 7.0]] * 3 and len(lines) == red and ("회전 중심" in log) == red, f"rc={rc} {got} {lines}")


# ── [A310] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
W_MOVE = (8, 16, 16, 16, 8, 8)   # *PART_MOVE 칸 너비(R16 37-38)
CARDS310 = {
    "LOAD_SEGMENT_NONUNIFORM": "*LOAD_SEGMENT_NONUNIFORM\n" + "".join(
        f10(lc, 1.0, 0, 0, cid, 0.6, -0.48, 0.64) + f10(1, 2, 3, 4) + f10(1.0, 1.0, 2.0, 2.0) for lc, cid in ((1, 0), (-1, 0), (1, 7))),
    "LOAD_SEGMENT_SET_NONUNIFORM": "*LOAD_SEGMENT_SET_NONUNIFORM\n" + "".join(
        f10(1, lc, 2.0) + f10(cid, 0.6, -0.48, 0.64) for lc, cid in ((1, 0), (1, 7), (-1, 0)))
        + "*LOAD_SEGMENT_SET_NONUNIFORM\n1,1,2.0\n0,0.6,-0.48,0.64\n",
    "LOAD_SEGMENT_SET_NONUNIFORM_ID": "*LOAD_SEGMENT_SET_NONUNIFORM_ID\n" + f10(5, "traction") + (f10(1, 1, 2.0) + f10(0, 0.6, -0.48, 0.64)) * 2,
    "PART_MOVE": "*PART_MOVE\n" + "".join("%8d%16.4f%16.4f%16.4f%8d%8d\n" % (1, 1.5, -2.5, 3.5, cid, 0) for cid in (0, 7, -5))
                 + "*PART_MOVE\n1,1.5,-2.5,3.5,0,0\n"}
CS310 = "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0.5, 0.2, 0.1, 1.5, 1.2, 0.4, 0) + f10(0.1, 1.3, 0.9) + "*DEFINE_VECTOR\n" + f10(5, 0.1, 0.2, 0.3, 1.1, -0.4, 0.9, 0)
BASE310 = CURVE + "*SET_SEGMENT\n" + f10(1) + f10(1, 2, 3, 4)
# 식 하나가 키워드 하나 — LCID 와 항(절점, DOF, COEF): 한 축, 병진 셋, 돌림 둘, 병진·돌림 섞임(계수의 비가 길이), 전압
EQS = {1: [(1, 3, 1.0), (2, 3, -1.0)], 2: [(1, 1, 1.0), (2, 2, -0.5), (3, 3, 0.25)], 3: [(1, 4, 1.0), (2, 6, 2.0)],
       4: [(1, 1, 1.0), (2, 1, -1.0), (2, 5, 0.75), (3, 6, -1.5)], 5: [(1, 7, 1.0), (2, 7, -2.0)]}


def eq_text(eqs):
    return "".join("*CONSTRAINED_LINEAR_GLOBAL\n" + f10(i) + "".join(f10(n, d, c) for n, d, c in e) for i, e in eqs.items())


def eq_read(t):
    return {int(fl(rr[0], 1)[0]): [(int(a), int(b), c) for a, b, c in (fl(r, 3) for r in rr[1:])] for _, rr in R.kw_blocks(t, "*CONSTRAINED_LINEAR_GLOBAL")}


def eq_same(e0, e1, Q, s):
    """옮기기 전 식 e0 의 남은 값 Σ C·u 가 임의의 변위·돌림·전압 마당에서 뒤 식 e1 에 옮긴 마당(u' = s·Q·u, θ' = det(Q)·Q·θ, 전압 그대로)을 넣은 값과
    늘 같은 비인가 — 비가 0 이 아닌 상수면 두 식은 같은 구속이다."""
    rng, ratio = random.Random(147), []
    for _ in range(12):
        f0 = {n: ([rng.uniform(-1, 1) for _ in range(3)], [rng.uniform(-1, 1) for _ in range(3)], rng.uniform(-1, 1)) for n in (1, 2, 3)}
        f1 = {n: ([s * x for x in T.mul(Q, u)], [det(Q) * x for x in T.mul(Q, th)], v) for n, (u, th, v) in f0.items()}
        res = [sum(c * ((f[n][0] + f[n][1])[d - 1] if d < 7 else f[n][2]) for n, d, c in e) for e, f in ((e0, f0), (e1, f1))]
        ratio.append(res[1] / res[0])
    return abs(ratio[0]) > 1e-9 and max(abs(r / ratio[0] - 1) for r in ratio) < 1e-6


def physics310(t):
    fr, out, seq = T.solve_csys(t)[0], {}, {}
    vec = {int(f[0]): sub(f[4:7], f[1:4]) for f in map(fl, rows(t, "*DEFINE_VECTOR"))}

    def cells(r, widths):
        if "," in r:
            return [float(x or 0) for x in r.split(",")] + [0.0] * 8
        at = [sum(widths[:i]) for i in range(len(widths))]
        return [float(r[a:a + w].strip() or 0.0) for a, w in zip(at, widths)]

    def put(kw, cid, kind, v):
        seq[kw] = seq.get(kw, 0) + 1
        ax = fr[cid][1] if cid > 0 else T.DIAG(1, 1, 1)
        out[(kw, seq[kw], cid)] = (kind, [sum(v[k] * ax[k][i] for k in range(3)) for i in range(3)])
    for kw, first, step in (("LOAD_SEGMENT_NONUNIFORM", 0, 3), ("LOAD_SEGMENT_SET_NONUNIFORM", 1, 2), ("LOAD_SEGMENT_SET_NONUNIFORM_ID", 2, 2)):
        for _, rr in R.kw_blocks(t, "*" + kw):
            for r in rr[first::step]:
                c = cells(r, (10,) * 8)[0 if "SET" in kw else 4:]
                put(kw, int(c[0]), "p", c[1:4])
    for r in rows(t, "*PART_MOVE"):
        c = cells(r, W_MOVE)
        put("PART_MOVE", int(c[4]), "d", [c[3] * x for x in unit(vec[-int(c[4])])] if c[4] < 0 else c[1:4])   # CID < 0 — ZMOV 만큼 벡터 쪽으로
    return out


def a310():
    print("[A310] 전역으로 적은 끄는 힘 방향·파트 이동·선형 구속도 모델과 같이 돈다(뒤 덱에서 처음부터 푼 전역 벡터·구속식의 뜻으로 견준다)")
    deck = R.cube_deck(BASE310 + CS310 + "".join(CARDS310.values()) + eq_text(EQS))
    p0 = physics310(deck)
    turns = [("돌림 z 90°", ("Rotation,0,0,90",), T.rot(0, 0, 90), 1.0, (0, 0, 0)), ("돌림 x 90°·y 180°", ("Rotation,90,180,0",), T.rot(90, 180, 0), 1.0, (0, 0, 0)),
             ("돌림 z 90°·거울 XZ·배율 2", ("Rotation,0,0,90", "Mirror,XZ", "Scale,2,2,2"), T.matmul(T.DIAG(1, -1, 1), T.rot(0, 0, 90)), 2.0, (0, 0, 0))]
    for label, lines, Q, s, b in MIRRORS + MOVES + turns:
        d, rc, log = R.run("a310", {"model.k": deck}, trans(*lines))
        t = R.read(d, "model_trans.k")
        bad = judge(p0, physics310(t), Q, s, b)
        if det(Q) < 0:   # 국부 좌표(CID 7)로 적은 성분의 부호는 A292 가 🔴 로 알린다 — 값은 여기서 보지 않는다
            red = " ".join(l for l in log.splitlines() if "🔴" in l and "부호를 바꾸지 못했다" in l)
            told = [k for k in bad if len(k) == 3 and k[2] == 7 and "*" + k[0] + "(CID 7" in red]
            bad = {k: v for k, v in bad.items() if k not in told}
        for kw in CARDS310:
            n = sum(k[0] == kw for k in p0)
            check(f"{label}: *{kw} {n}개", rc == 0 and n > 1 and not [k for k in bad if k[0] == kw or k == "더 있는 것"], f"rc={rc} {bad}")
        eq, mono = eq_read(t), all(sum(abs(x) > 1e-9 for x in r) == 1 for r in Q)
        red = [l for l in log.splitlines() if "🔴" in l and "CONSTRAINED_LINEAR_GLOBAL" in l]
        if mono:
            check(f"{label}: *CONSTRAINED_LINEAR_GLOBAL 다섯 식이 같은 구속이고 알림이 없다", set(eq) == set(EQS) and not red
                  and all(len(eq[i]) == len(e) and eq_same(e, eq[i], Q, s) for i, e in EQS.items()), f"{eq} {red}")
        else:   # 한 식의 DOF 번호로 적을 수 없다 — 덱 그대로 + 🔴(전압 식 5 는 방향이 없어 말하지 않는다)
            check(f"{label}: *CONSTRAINED_LINEAR_GLOBAL 덱 그대로 + 🔴 한 줄(LCID 1~4)", eq == EQS and len(red) == 1 and "1, 2, 3, 4" in red[0], f"{eq} {red}")
    # 손셈 — z 둘레 90°: x → +y, y → −x
    d, rc, log = R.run("a310h", {"model.k": deck}, trans("Rotation,0,0,90"))
    t = R.read(d, "model_trans.k")
    v = [fl(r)[5:8] for r in rows(t, "*LOAD_SEGMENT_NONUNIFORM")[::3]]
    m = [[float(r[a:a + 16]) for a in (8, 24, 40)] for r in rows(t, "*PART_MOVE")[:3]]
    check("손셈: z 90° — V (0.6, −0.48, 0.64) → (0.48, 0.6, 0.64), CID 7 은 그대로", rc == 0 and near(v[0], [0.48, 0.6, 0.64]) and near(v[2], [0.6, -0.48, 0.64]), v)
    check("  파트 이동 (1.5, −2.5, 3.5) → (2.5, 1.5, 3.5), CID 7·−5 는 그대로", near(m[0], [2.5, 1.5, 3.5]) and m[1] == m[2] == [1.5, -2.5, 3.5], m)
    check("  구속식 C1·ux1 − 0.5·uy2 + 0.25·uz3 → uy1 + 0.5·ux2 + 0.25·uz3", eq_read(t).get(2) == [(1, 2, 1.0), (2, 1, 0.5), (3, 3, 0.25)], eq_read(t))
    # 축을 도는 임의 각 — z 만 쓰는 식은 그대로 맞고(알림 없음) x·y 가 든 식만 🔴
    d, rc, log = R.run("a310z", {"model.k": R.cube_deck(eq_text({k: EQS[k] for k in (1, 2, 5)}))}, trans("Rotation,0,0,30"))
    red = [l for l in log.splitlines() if "🔴" in l and "CONSTRAINED_LINEAR_GLOBAL" in l]
    check("z 30°: z 만 쓰는 식 1 은 조용하고 식 2 만 🔴", rc == 0 and len(red) == 1 and "LCID 2 " in red[0] and eq_read(R.read(d, "model_trans.k")) == {k: EQS[k] for k in (1, 2, 5)}, red)
    # 축마다 다른 배율 — 파트 이동은 A·d(절점이 그만큼 간다), 끄는 힘 방향·축이 섞인 식은 정할 수 없다, 국부·벡터로 적은 거리도
    d, rc, log = R.run("a310n", {"model.k": deck}, trans("Scale,2,1,1"))
    t = R.read(d, "model_trans.k")
    m = [[float(r[a:a + 16]) for a in (8, 24, 40)] for r in rows(t, "*PART_MOVE")[:3]]
    left = " ".join(l for l in log.splitlines() if "⚠️" in l and "옮기지 않고" in l)
    red = [l for l in log.splitlines() if "🔴" in l and "CONSTRAINED_LINEAR_GLOBAL" in l]
    check("Scale,2,1,1: 파트 이동 CID 0 은 (3, −2.5, 3.5), CID 7·−5 는 그대로 + ⚠️", rc == 0 and near(m[0], [3.0, -2.5, 3.5]) and m[1] == m[2] == [1.5, -2.5, 3.5]
          and "*PART_MOVE(" in left, f"{m} {left}")
    check("  끄는 힘 방향은 그대로 + ⚠️", all(f"*{k}(" in left for k in CARDS310) and rows(t, "*LOAD_SEGMENT_NONUNIFORM") == rows(deck, "*LOAD_SEGMENT_NONUNIFORM"), left)
    check("  구속식은 축이 섞인 2·3·4 만 🔴 · 글 그대로", len(red) == 1 and "LCID 2, 3, 4 " in red[0] and eq_read(t) == EQS, red)
    # 평행 이동 — 글 그대로·알림 없음 / 줄 수가 모자란 블록 — 그대로 + ⚠️ / long 카드
    d, rc, log = R.run("a310t", {"model.k": deck}, trans("Translation,1,2,3"))
    t = R.read(d, "model_trans.k")
    check("Translation,1,2,3: 글 그대로·알림 없음", rc == 0 and "🔴" not in log and not any("*" + k + "(" in log or "*" + k + " " in log for k in CARDS310)
          and all(rows(t, "*" + k) == rows(deck, "*" + k) for k in [*CARDS310, "CONSTRAINED_LINEAR_GLOBAL"]), log[-600:])
    pair = f10(1, 1, 2.0) + f10(0, 0.6, -0.48, 0.64)
    short = "*LOAD_SEGMENT_SET_NONUNIFORM\n" + pair + "*LOAD_SEGMENT_SET_NONUNIFORM\n" + pair + f10(1, 1, 2.0)
    d, rc, log = R.run("a310s", {"model.k": R.cube_deck(BASE310 + short)}, trans("Rotation,0,0,90"))
    kw = "*LOAD_SEGMENT_SET_NONUNIFORM"
    check("한 블록이라도 카드 줄 수가 맞지 않으면 그 키워드는 모두 글 그대로 + ⚠️", rc == 0 and rows(R.read(d, "model_trans.k"), kw) == rows("*KEYWORD\n" + short + "*END\n", kw)
          and any("⚠️" in l and kw + "(" in l for l in log.splitlines()), log[-400:])
    d, rc, log = R.run("a310l", {"model.k": R.cube_deck(BASE310 + "*LOAD_SEGMENT_SET_NONUNIFORM+\n" + "%20d%20d%20.5f\n" % (1, 1, 2.0)
                                                         + "%20d%20.6f%20.6f%20.6f\n" % (0, 0.6, -0.48, 0.64))}, trans("Rotation,0,0,90"))
    r = [r for k, rr in R.kw_blocks(R.read(d, "model_trans.k"), "*LOAD_SEGMENT_SET_NONUNIFORM") for r in rr]   # KMM 은 머리와 + 를 띄어 쓴다
    check("long('+') 20칸 카드: V (0.48, 0.6, 0.64)", rc == 0 and len(r) == 2 and near([float(r[1][a:a + 20]) for a in (20, 40, 60)], [0.48, 0.6, 0.64]), r)


# ── [A323] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
# 육면체 바닥(z = 0) 모서리 가운데 절점과 뿔(9) — 9 는 육면체 밖이라 세모 두 장의 법선이 축에 나란하지 않다
MID323 = "*NODE\n" + "".join(f"{i:8d}{x:16.6f}{y:16.6f}{z:16.6f}\n" for i, x, y, z in (
    (9, 0.4, 0.3, 1.7), (211, 0.5, 0, 0), (212, 1, 0.5, 0), (213, 0.5, 1, 0), (214, 0, 0.5, 0), (215, 0.5, 0.5, 0)))
SEG323 = (MID323 + "*LOAD_SEGMENT\n" + f10(1, 1.0, 0, 1, 4, 3, 2) + f10(1, 2.0, 0, 5, 6, 9, 9) + f10(1, 3.0, 0, 6, 7, 9)       # 네모·세모(N4 = N3)·세모(N4 빈칸)
          + f10(1, 4.0, 0, 1, 4, 3, 2, 214) + f10(213, 212, 211) + f10(1, 5.0, 0, 1, 3, 2, 215, 212) + f10(211)                 # 8절점·6절점
          + f10(1, 6.0, 0, 1, 3, 2, 2, 215) + f10(212, 2, 211)                                                                  # 8절점 꼴로 적은 세모(N3 = N4 = N7)
          + "*LOAD_SEGMENT_ID\n" + f10(29, "side") + f10(1, 7.0, 0, 1, 2, 6, 5)
          + "*SET_SEGMENT\n" + f10(1) + f10(1, 4, 3, 2, 0.5, 0.6, 0.7, 0.8) + f10(5, 6, 9, 9, 0.1, 0.2, 0.3, 0.4) + f10(6, 7, 9)
          + "*SET_SEGMENT_TITLE\nseg set two\n" + f10(2, 0.1, 0.2, 0.3, 0.4) + f10(1, 2, 6, 5, 1.5, 1.6, 1.7, 1.8)
          + "*SET_SEGMENT_COLLECT\n" + f10(3) + f10(1, 4, 3, 2, 0.5, 0.6) + "5,6,9,9,0.1\n"
          + "*SET_SEGMENT_GENERAL\n" + f10(4) + f10("SEG", 1, 4, 3, 2, 0.5) + f10("DSEG", 5, 6, 9, 9) + f10("PART", 1)
          + "*SET_SEGMENT_GENERAL_TITLE\ntitle 1 2 3 4\n" + f10(5) + f10("SEG", 1, 2, 6, 5)
          + "*SET_SEGMENT_ADD\n" + f10(6) + f10(1, 2)
          + "*LOAD_SEGMENT_SET\n" + f10(1, 1, 1.0) + "*LOAD_BLAST_SEGMENT\n" + f10(1, 1, 4, 3, 2, 0, 0, 1.0) + f10(1, 5, 6, 9, 9)
          + "*LOAD_SEGMENT_NONUNIFORM\n" + f10(1, 1.0, 0, 0, 0, 0.6, -0.48, 0.64) + f10(1, 4, 3, 2, 214, 213, 212, 211) + f10(1, 2, 3, 4, 5, 6, 7, 8)
          + "".join("*LOAD_SEGMENT_SET_NONUNIFORM\n" + f10(2, -1, 1.0, 0, 0, "EF%d" % k) + f10(0, 0.6, -0.48, 0.64) for k in (1, 2, 3, 4)))


def seg_facts(ns, xyz):
    """세그먼트 절점 칸(4·6·8절점 꼴, 0 은 빈칸) → 양의 압력이 미는 방향(극성 벡터), 모서리(절점 쌍) → 가운데 절점 — R16 33-101 그림 33-12, Remark 5."""
    ns = (list(ns) + [0] * 8)[:8]
    six = ns[4] and not ns[6]                                   # 6절점 꼴 — N4 는 세모의 첫 모서리 가운데 절점
    c = ns[:3] if six or ns[3] in (0, ns[2]) else ns[:4]
    a, b = sub(xyz[c[1]], xyz[c[0]]), sub(xyz[c[2]], xyz[c[0]])
    m = {}
    if ns[4]:
        ring, mid = (ns[:3], ns[3:6]) if six else (ns[:4], ns[4:])
        m = {frozenset((ring[k], ring[(k + 1) % len(ring)])): n for k, n in enumerate(mid)}
    return ("p", [-x for x in unit(cross(a, b))]), m, frozenset(c)


def physics323(t):
    """덱 → ({이름: 압력 방향}, {이름: 방향이 아닌 사실 — 모서리 가운데 절점·절점의 값·셋 속성·모서리 하중이 걸리는 절점 쌍})."""
    xyz, way, rest = R.nodes(t), {}, {}
    ints = lambda r, a=0, n=8: [int(x or 0) for x in ([c.strip() for c in r.split(",")] if "," in r else [r[i:i + 10].strip() for i in range(0, 80, 10)])[a:a + n] + [""] * 8][:n]   # noqa: E731

    def put(name, ns, extra=()):
        d, m, c = seg_facts(ns, xyz)
        way[name], rest[name] = d, (m, c, extra)
    for kw, head in (("*LOAD_SEGMENT", 0), ("*LOAD_SEGMENT_ID", 1)):
        for _, rr in R.kw_blocks(t, kw):
            k = head
            while k < len(rr):
                ns = ints(rr[k], 3, 5)
                if ns[4]:
                    k += 1
                    ns += ints(rr[k], 0, 3)
                put(("하중", fl(rr[k - bool(ns[4])])[1]), ns)
                k += 1
    for kw, head, a in (("*SET_SEGMENT", 0, 0), ("*SET_SEGMENT_TITLE", 1, 0), ("*SET_SEGMENT_COLLECT", 0, 0), ("*SET_SEGMENT_GENERAL", 0, 1),
                        ("*SET_SEGMENT_GENERAL_TITLE", 1, 1)):
        for _, rr in R.kw_blocks(t, kw):
            for k, r in enumerate(rr[head + 1:]):
                if a and r[:10].strip() not in ("SEG", "DSEG"):
                    rest[("셋", int(rr[head][:10]), k)] = r
                else:
                    put(("셋", int(rr[head][:10]), k), ints(r, a, 4), tuple(float(x or 0) for x in ((r.split(",") + [""] * 8)[4:8] if "," in r else
                                                                                                [r[i:i + 10].strip() for i in range(40 + 10 * a, 80, 10)])))
    for k, r in enumerate(rows(t, "*LOAD_BLAST_SEGMENT")):
        put(("폭풍", k), ints(r, 1, 4), tuple(fl(r)[5:]))
    q = rows(t, "*LOAD_SEGMENT_NONUNIFORM")
    if q:
        rest["절점마다의 값"] = {n: p for n, p in zip(ints(q[1]), fl(q[2]))}
    s2 = next((ints(rr[2], 0, 4) for _, rr in R.kw_blocks(t, "*SET_SEGMENT_TITLE") if int(rr[1][:10]) == 2), None)
    for k, r in enumerate(rows(t, "*LOAD_SEGMENT_SET_NONUNIFORM")[::2]):   # EF1 N1–N2 · EF2 N2–N3 · EF3 N3–N4 · EF4 N4–N1(그림 33-14)
        e = int(r[50:60].strip()[2:]) - 1
        rest[("모서리 하중", k)] = frozenset((s2[e], s2[(e + 1) % 4]))
    return way, rest


def a323():
    print("[A323] 거울과 세그먼트의 절점 차례 — 양의 압력은 N1→N2→N3 법선의 반대로 민다(R16 33-101). 거울상의 압력은 거울상 방향이어야 한다")
    deck = R.cube_deck(CURVE + SEG323)
    w0, r0 = physics323(deck)
    names = [k for k in w0 if k != ("셋", 4, 1)]
    check("덱 확인 — 바닥·옆면은 육면체 안쪽으로 민다", near(w0[("하중", 1.0)][1], [0, 0, 1]) and near(w0[("하중", 7.0)][1], [0, 1, 0]) and len(names) >= 17, w0)
    for name, lines, Q, s, b in MIRRORS + MOVES:
        d, rc, log = R.run("a323", {"model.k": deck}, trans(*lines))
        w1, r1 = physics323(R.read(d, "model_trans.k"))
        bad = judge(w0, w1, Q, s, b)
        check(f"{name}: 세그먼트 {len(w0)}개의 압력 방향이 모델과 같이 간다", rc == 0 and not bad, bad)
        check("  가운데 절점의 모서리·셋 속성·절점마다의 값·모서리 하중이 걸리는 변은 그대로 · 🔴 없음", r1 == r0 and "🔴" not in log,
              ([(k, r0[k], r1.get(k)) for k in r0 if r0[k] != r1.get(k)], [l for l in log.splitlines() if "🔴" in l]))
        moved = " ".join(l for l in log.splitlines() if "같이 옮겼다" in l)
        check("  " + ("옮긴 개수를 알린다" if det(Q) < 0 else "거울이 아니면 차례 그대로·알림 없음"),
              all(("*" + k in moved) == (det(Q) < 0) for k in ("LOAD_SEGMENT ", "SET_SEGMENT ", "SET_SEGMENT_COLLECT", "SET_SEGMENT_GENERAL", "LOAD_BLAST_SEGMENT")), moved)
    # 거울이 아니면 글자까지 그대로 — 원문으로 지나가는 셋·폭풍 하중
    raw = ("*SET_SEGMENT_COLLECT", "*SET_SEGMENT_GENERAL", "*SET_SEGMENT_GENERAL_TITLE", "*SET_SEGMENT_ADD", "*LOAD_BLAST_SEGMENT")
    d, rc, log = R.run("a323t", {"model.k": deck}, trans("Rotation,10,20,30"))
    check("돌림: 원문으로 지나가는 셋 글 그대로", all(rows(R.read(d, "model_trans.k"), k) == rows(deck, k) for k in raw))
    # 못 다루는 꼴 — 선분(2차원: 방향이 전역 z 로 선다), 솔리드 면 번호(요소 절점 차례가 거울에서 바뀐다), 세모가 섞이거나 요소에서 만드는 셋의 EF2~4
    pair = lambda sid, e: "*LOAD_SEGMENT_SET_NONUNIFORM\n" + f10(sid, 1, 1.0, 0, 0, e) + f10(0, 0.6, -0.48, 0.64)   # noqa: E731
    base = MID323 + "*SET_SEGMENT\n" + f10(1) + f10(5, 6, 9, 9) + "*SET_SEGMENT\n" + f10(2) + f10(1, 4, 3, 2)
    for name, card, kw, red in (
            ("*LOAD_SEGMENT 선분(N4 = N3 = N2)", "*LOAD_SEGMENT\n" + f10(1, 1.0, 0, 1, 2, 2, 2), "LOAD_SEGMENT", True),
            ("*LOAD_SEGMENT 선분(N3 N4 빈칸)", "*LOAD_SEGMENT\n" + f10(1, 1.0, 0, 1, 2), "LOAD_SEGMENT", True),
            ("*LOAD_SEGMENT 모르는 꼴(N5 만)", "*LOAD_SEGMENT\n" + f10(1, 1.0, 0, 1, 4, 3, 2, 214) + f10(0), "LOAD_SEGMENT", True),
            ("*SET_SEGMENT 선분", "*SET_SEGMENT\n" + f10(8) + f10(1, 2, 2, 2) + f10(1, 4, 3, 2), "SET_SEGMENT", True),
            ("*SET_SEGMENT_COLLECT 선분", "*SET_SEGMENT_COLLECT\n" + f10(8) + f10(1, 2), "SET_SEGMENT_COLLECT", True),
            ("*SET_SEGMENT_GENERAL PSLDF3(솔리드 면 번호)", "*SET_SEGMENT_GENERAL\n" + f10(8) + f10("PSLDF3", 1), "SET_SEGMENT_GENERAL", True),
            ("*SET_SEGMENT_GENERAL SET_SLDF1", "*SET_SEGMENT_GENERAL\n" + f10(8) + f10("SET_SLDF1", 1), "SET_SEGMENT_GENERAL", True),
            ("*SET_SEGMENT_GENERAL PART(요소가 뒤집힌다)", "*SET_SEGMENT_GENERAL\n" + f10(8) + f10("PART", 1), "SET_SEGMENT_GENERAL", False),
            ("EF2 + 네모 셋", pair(2, "EF2"), "LOAD_SEGMENT_SET_NONUNIFORM", False),
            ("EF1 + 세모 셋", pair(1, "EF1"), "LOAD_SEGMENT_SET_NONUNIFORM", False),
            ("EF2 + 세모 셋", pair(1, "EF2"), "LOAD_SEGMENT_SET_NONUNIFORM", True),
            ("EF1 + 요소에서 만드는 셋", "*SET_SEGMENT_GENERAL\n" + f10(8) + f10("PART", 1) + pair(8, "EF1"), "LOAD_SEGMENT_SET_NONUNIFORM", True),
            ("ELTYPE 빈칸 + 요소에서 만드는 셋", "*SET_SEGMENT_GENERAL\n" + f10(8) + f10("PART", 1) + pair(8, ""), "LOAD_SEGMENT_SET_NONUNIFORM", False)):
        d, rc, log = R.run("a323u", {"model.k": R.cube_deck(CURVE + base + card)}, trans("Mirror,YZ"))
        said = [l for l in log.splitlines() if "🔴" in l and "*" + kw + "(" in l]
        t = R.read(d, "model_trans.k")
        same = "GENERAL" not in name or rows(t, "*SET_SEGMENT_GENERAL") == rows(card, "*SET_SEGMENT_GENERAL")
        check(f"{name}: {'덱 그대로 + 🔴' if red else '🔴 없음'}", rc == 0 and bool(said) == red and same, f"rc={rc} {said} {log[-300:]}")
        d, rc, log = R.run("a323v", {"model.k": R.cube_deck(CURVE + base + card)}, trans("Rotation,10,20,30"))
        if red:
            check("  돌림에는 조용하다", rc == 0 and "🔴" not in log, log[-300:])
    # 거울 뒤에도 셋이 육면체 바깥을 본다 — 접촉·팔로워 하중이 쓰는 법선
    d, rc, log = R.run("a323o", {"model.k": R.cube_deck(CURVE + "*SET_SEGMENT\n" + f10(1) + f10(1, 4, 3, 2) + f10(5, 6, 7, 8) + f10(1, 2, 6, 5) + f10(2, 3, 7, 6)
                                                        + f10(3, 4, 8, 7) + f10(4, 1, 5, 8))}, trans("Mirror,XZ"))
    t = R.read(d, "model_trans.k")
    xyz, segs = R.nodes(t), [[int(x) for x in fl(r)[:4]] for r in rows(t, "*SET_SEGMENT_TITLE")[2:]]
    mid = [sum(xyz[n][k] for n in range(1, 9)) / 8 for k in range(3)]
    out = [sum(-a * (sum(xyz[n][k] for n in s) / 4 - mid[k]) for k, a in enumerate(seg_facts(s, xyz)[0][1])) for s in segs]
    check("Mirror,XZ 뒤 육면체 여섯 면의 법선이 모두 바깥을 본다", len(out) == 6 and all(x > 0.4 for x in out), out)


# ── [A324]·[A325] ─────────────────────────────────────────────────────────────────────────────────────────────────────
def node_loads(t):
    """*LOAD_NODE_POINT 줄 → {(NID, DOF, CID): SF}."""
    return {(int(f[0]), int(f[1]), int(f[4])): f[3] for f in (fl(r) for r in rows(t, "*LOAD_NODE_POINT"))}


def a324():
    print("[A324] 빈 SF — *LOAD_NODE_POINT 는 R16 기본값 1.0 과 한 줄 알림(덱에 적은 0 은 하중이 없는 줄이라 예전처럼 쓰지 않는다)")
    kw, frame = "*LOAD_NODE_POINT\n", "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0, 0, 0, 1, 0, 0, 0) + f10(0, 1, 0)
    deck = R.cube_deck(CURVE + frame + kw + f10(1, 1, 1, "", 0) + "         2         2         1\n" + "3,3,1,,0\n" + kw + f10(4, 3, 1, "", 7)
                       + kw + f10(5, 3, 1, "0.0", 0) + f10(6, 3, 1, -2.5, 0) + kw + f10(7, 4, 1, "", 0, 1, 2, 3))
    d, rc, log = R.run("a324", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    note = [l for l in log.splitlines() if "빈 SF" in l]
    want = {(1, 1, 0): 1.0, (2, 2, 0): 1.0, (3, 3, 0): 1.0, (4, 3, 7): 1.0, (6, 3, 0): -2.5, (7, 4, 0): 0.0}   # 7 은 원문 줄 — 빈 칸 그대로
    check("빈 칸·짧은 줄·콤마·CID 모두 SF 1.0, 적은 0 은 하중 없음, 적은 −2.5 는 그대로", rc == 0 and node_loads(t) == want, (rc, node_loads(t)))
    check("원문으로 남는 팔로워(DOF 4) 줄은 빈 SF 글 그대로", f10(7, 4, 1, "", 0, 1, 2, 3).rstrip("\n") in rows(t, "*LOAD_NODE_POINT"), rows(t, "*LOAD_NODE_POINT"))
    check("블록이 여럿이어도 알림은 한 줄 — 카드 4장", len(note) == 1 and "LOAD_NODE_POINT" in note[0] and "4장" in note[0] and "1.0" in note[0], note)
    for line, exp in (("Mirror,XY", {(1, 1, 0): 1.0, (2, 2, 0): 1.0, (3, 3, 0): -1.0, (4, 3, 7): -1.0, (6, 3, 0): 2.5}),
                      ("Rotation,0,0,90", {(1, 2, 0): 1.0, (2, 1, 0): -1.0, (3, 3, 0): 1.0, (4, 3, 7): 1.0, (6, 3, 0): -2.5})):
        d, rc, log = R.run("a324m", {"model.k": deck}, trans(line))
        got = {k: v for k, v in node_loads(R.read(d, "model_trans.k")).items() if k[1] != 4}
        check(f"{line}: 빈 SF 의 하중도 1.0 으로 옮겨진다", rc == 0 and got == exp, (rc, got))
    d, rc, log = R.run("a324q", {"model.k": R.cube_deck(CURVE + kw + f10(1, 1, 1, 1.0, 0) + f10(2, 1, 1, 0, 0))})
    check("SF 를 다 적은 덱은 알림 없음", rc == 0 and "빈 SF" not in log and node_loads(R.read(d, "model_trans.k")) == {(1, 1, 0): 1.0}, log[-300:])
    # 이웃 하중 카드 — 빈 SF 가 0 이 되면 안 된다(해석하는 것은 1.0, 원문은 빈 칸 그대로)
    near_kw = {"*LOAD_NODE_SET": f10(1, 3, 1), "*LOAD_RIGID_BODY": f10(1, 3, 1), "*LOAD_SEGMENT": f10(1, "", 0, 1, 4, 3, 2), "*LOAD_SEGMENT_SET": f10(1, 1),
               "*LOAD_SHELL_SET": f10(1, 1), "*BOUNDARY_PRESCRIBED_MOTION_NODE": f10(6, 3, 2, 1), "*BOUNDARY_PRESCRIBED_MOTION_RIGID": f10(1, 3, 2, 1),
               "*BOUNDARY_PRESCRIBED_MOTION_SET": f10(1, 3, 2, 1)}
    sets = SETS308 + "*SET_SEGMENT\n" + f10(1) + f10(1, 4, 3, 2) + "*SET_SHELL_LIST\n" + f10(1) + f10(9)
    d, rc, log = R.run("a324n", {"model.k": R.cube_deck(CURVE + sets + "".join(k + "\n" + v for k, v in near_kw.items()))})
    t = R.read(d, "model_trans.k")
    seen = {k: [r for h in (k, k + "_ID") for r in rows(t, h)] for k in near_kw}
    raw = [k for k in near_kw if rows(t, k) == [near_kw[k].rstrip("\n")]]
    sf = {"*LOAD_SEGMENT": 1, "*LOAD_SEGMENT_SET": 2, "*BOUNDARY_PRESCRIBED_MOTION_NODE": 4, "*BOUNDARY_PRESCRIBED_MOTION_RIGID": 4}
    check("이웃 카드의 빈 SF 도 0 이 되지 않는다", rc == 0 and all(k in raw or seen[k] and fl(seen[k][-1])[sf[k]] == 1.0 for k in near_kw), seen)


def a325():
    print("[A325] *LOAD_BODY_VECTOR 의 빈 V 칸 — R16 기본값 0.0(예전엔 ValueError, rc 1)")
    kw = "*LOAD_BODY_VECTOR\n"
    vec = lambda t: [(fl(a)[1], fl(b)[:3]) for a, b in zip(*[iter(rows(t, "*LOAD_BODY_VECTOR"))] * 2)]   # noqa: E731 — (SF, V)
    deck = R.cube_deck(CURVE + kw + f10(1, 2.0) + f10("", "", 1.0) + kw + f10(1, 3.0) + "       1.0\n" + kw + f10(1, 4.0) + ",0.5,\n" + kw + f10(1, 5.0) + f10(1.0, 2.0, 3.0))
    for line, want in (("Translation,1,0,0", [(2.0, [0, 0, 1]), (3.0, [1, 0, 0]), (4.0, [0, 0.5, 0]), (5.0, [1, 2, 3])]),
                       ("Mirror,XY", [(2.0, [0, 0, -1]), (3.0, [1, 0, 0]), (4.0, [0, 0.5, 0]), (5.0, [1, 2, -3])]),
                       ("Rotation,0,0,90", [(2.0, [0, 0, 1]), (3.0, [0, 1, 0]), (4.0, [-0.5, 0, 0]), (5.0, [-2, 1, 3])])):
        d, rc, log = R.run("a325", {"model.k": deck}, trans(line))
        got = vec(R.read(d, "model_trans.k")) if rc == 0 else None
        check(f"{line}: 빈 V 는 0 으로 읽는다", rc == 0 and len(got) == 4 and all(a[0] == b[0] and near(a[1], b[1]) for a, b in zip(got, want)), (rc, got, log[-200:]))


# ── [A326] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def lin_text(kw, eqs, cid=None):
    return "".join(f"*{kw}\n" + f10(i) + "".join(f10(*((n, d, c) if cid is None else (n, d, g[0] if g else cid, c))) for n, d, c, *g in e) for i, e in eqs.items())


def lin_read(t):
    """*CONSTRAINED_LINEAR(옛 이름 — 전역)·_LOCAL → {(키워드, LCID): [(절점, 종류 u 변위·r 돌림·v 전압, 전역으로 편 축, 계수)]}."""
    fr, out = T.solve_csys(t)[0], {}
    for kw, k in (("CONSTRAINED_LINEAR", 0), ("CONSTRAINED_LINEAR_LOCAL", 1)):
        for _, rr in R.kw_blocks(t, "*" + kw):
            out[(kw, int(fl(rr[0])[0]))] = e = []
            for f in map(fl, rr[1:]):
                d, cid = int(f[1]), int(f[2]) if k else 0
                e.append((int(f[0]), "v" if d > 6 else "r" if d > 3 else "u", (0, 0, 0) if d > 6 else (fr[cid][1] if cid else T.DIAG(1, 1, 1))[(d - 1) % 3], f[2 + k]))
    return out


def lin_same(e0, e1, Q, s):
    """임의의 변위·돌림·전압 마당과 그것을 모델과 같이 옮긴 마당(u' = s·Q·u, θ' = det(Q)·Q·θ)에서 두 식의 남은 값이 늘 같은 비인가(eq_same 과 같은 뜻, CID 도)."""
    rng, ratio = random.Random(326), []
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))   # noqa: E731
    for _ in range(12):
        f0 = {n: {"u": [rng.uniform(-1, 1) for _ in range(3)], "r": [rng.uniform(-1, 1) for _ in range(3)], "v": rng.uniform(-1, 1)} for n in (1, 2, 3)}
        f1 = {n: {"u": [s * x for x in T.mul(Q, f["u"])], "r": [det(Q) * x for x in T.mul(Q, f["r"])], "v": f["v"]} for n, f in f0.items()}
        res = [sum(c * (f[n]["v"] if k == "v" else dot(ax, f[n][k])) for n, k, ax, c in e) for e, f in ((e0, f0), (e1, f1))]
        ratio.append(res[1] / res[0])
    return len(e0) == len(e1) and abs(ratio[0]) > 1e-9 and max(abs(r / ratio[0] - 1) for r in ratio) < 1e-5


MIX326 = {6: [(1, 3, 1.0, 0), (2, 1, -1.0, 7)], 7: [(1, 1, 1.0, 0), (2, 2, 2.0, 7), (3, 5, 0.75, 7), (3, 6, -0.5, 0)]}   # CID 0 과 7 이 섞인 식
PLANE326 = ("*DEFINE_PLANE\n" + f10(5, 1.0, 2.0, 3.0, 2.0, 2.5, 3.0, 0) + f10(1.0, 3.0, 3.5) + f10(6, 1.0, 2.0, 3.0, 2.0, 2.5, 3.0, 7) + f10(1.0, 3.0, 3.5)
            + "*DEFINE_PLANE_TITLE\nplane 1 2 3\n" + f10(8, -1.0, 0.5, 0.0, 0.25, 0.0, 1.0) + f10(0.0, 0.0, 2.0) + "*DEFINE_PLANE\n9,1.,0.,0.,0.,1.,0.\n0.,0.,1.\n")
IDIR = {1: (0, (0,)), 2: (0, (1,)), 3: (0, (2,)), 11: (1, (0,)), 12: (1, (1,)), 13: (1, (2,)), 14: (1, (0, 1)), 15: (1, (1, 2)), 16: (1, (0, 2)), 17: (1, (0, 1, 2))}
COORD326 = ("*CONSTRAINED_COORDINATE\n" + "".join(f10(i, 1, sg * d, 0.25, 0.5, 0.75) for i, (d, sg) in enumerate(((d, 1 if k % 2 else -1) for k, d in enumerate(IDIR)), 1))
            + "*CONSTRAINED_COORDINATE_LOCAL\n" + f10(21, -1, -13, 0.25, 0.5, 0.75, 7) + f10(22, 1, 2, 1.25, 0.5, 0.75, 0))


def physics326(t):
    """점들(전역으로 편 것)과 구속 축({ID: (돌림인가, 축마다의 절댓값 벡터 묶음, IDIR 부호)})."""
    fr, pts, axes = T.solve_csys(t)[0], {}, {}
    put = lambda key, cid, p: pts.__setitem__(key, ("x", list(p) if not cid else [fr[cid][0][i] + sum(p[k] * fr[cid][1][k][i] for k in range(3)) for i in range(3)]))   # noqa: E731
    num = lambda r: [float(x or 0) for x in (r.split(",") + [""] * 8)[:8]] if "," in r else fl(r)   # noqa: E731
    for kw, title in (("*DEFINE_PLANE", 0), ("*DEFINE_PLANE_TITLE", 1)):
        for _, rr in R.kw_blocks(t, kw):
            for k in range(title, len(rr), 2 + title):
                a, b = num(rr[k]), num(rr[k + 1])
                for i, p in enumerate((a[1:4], a[4:7], b[0:3])):
                    put(("plane", int(a[0]), i), int(a[7]), p)
    for r in rows(t, "*CONSTRAINED_COORDINATE") + rows(t, "*CONSTRAINED_COORDINATE_LOCAL"):
        f = fl(r)
        put(("coord", int(f[0])), int(f[6]), f[3:6])
        rot, ks = IDIR[abs(int(f[2]))]
        ax = fr[int(f[6])][1] if f[6] else T.DIAG(1, 1, 1)
        axes[int(f[0])] = (rot, sorted([round(abs(x), 4) + 0.0 for x in ax[k]] for k in ks), f[2] > 0)
    return pts, axes


# 옮기지 않고 알리는 카드(CID 0 = 전역) — 이름: (CID 로 지은 글, 어긋나는 변환: p 모든 변환·l 이동 말고·d 회전·거울·축마다 다른 배율)
TELL326 = {
    "CONSTRAINED_LOCAL": (lambda c: f10(3, 7, 1, 0.5, 0.0, 0.0, c), "p"), "CONSTRAINED_LOCAL_ID": (lambda c: f10(9, "wall") + f10(3, 7, 1, 0.5, 0.0, 0.0, c), "p"),
    "CONTROL_FORMING_PRE_BENDING_LOCAL": (lambda c: f10(1, -10.0, 1.0, 0, 0, 0.5, 0, 0) + f10(c), "p"),
    "DEFINE_CONTACT_VOLUME": (lambda c: f10(1, c, 0, 0.5, 0, 0) + f10(0, 1, 0, 1, 0, 1), "p"),
    "DEFINE_DE_INJECTION": (lambda c: f10(1, 1, 0.5, 0, 0, 1, 1, c) + f10(1.0, 0.1, 0.1, 0, 0, 1.0) + f10(0), "p"),
    "DEFINE_FORMING_BLANKMESH": (lambda c: f10(1, 0.1, 1.0, 1.0, 0, 1, c) + f10(1, 1, 1, 0.5), "p"),
    "DEFINE_REGION": (lambda c: f10(1, "region") + f10(0, c, 0) + f10(0, 1, 0, 1, 0, 1), "p"),
    "DEFINE_SPH_ACTIVE_REGION": (lambda c: f10(1, 0, 0, 1, 0, c, 0) + f10(0, 0, 0, 1, 1, 1) + f10(-1, -1, -1, 2, 2, 2), "p"),
    "DEFINE_SPH_INJECTION_SIMPLIFIED": (lambda c: f10(1, 1.0, 1.0, 0.1, 0, c, 0) + f10(0.5, 0, 0, 0, 0, 1.0), "p"),
    "ELEMENT_BEARING": (lambda c: f10(1, 1, 1, c, 2, c, 8) + f10(1, 0.3, 1, 0.3), "d"),
    "ELEMENT_INERTIA": (lambda c: "%8d%8d%8d\n" % (91, 1, 7) + f10(1, 0, 0, 2, 0, 3, 1) + "%8d%8d%8d\n" % (92, 2, c) + f10(1, 0.1, 0, 2, 0, 3, 1), "d"),
    "ELEMENT_INERTIA_OFFSET": (lambda c: "%8d%8d%8d\n" % (93, 1, 7) + f10(1, 0, 0, 2, 0, 3, 1) + f10(0.1) + "%8d%8d%8d\n" % (94, 2, c) + f10(1, 0, 0, 2, 0, 3, 1) + f10(0.1), "l"),
    "FREQUENCY_DOMAIN_RANDOM_VIBRATION": (lambda c: f10(1, 5, 0, 100, 0) + f10(0.01) + f10(1, 0, 0, 0, 1, 1, 1) + f10() + f10(0, 0, 3, 1, 0, 0, 0, c), "d"),
    "INITIAL_VOLUME_FRACTION_GEOMETRY": (lambda c: f10(1, 1, 1, 3) + f10(5, 0, 2) + f10(0, 0, 0, 1, 1, 1, c), "p"),
    "INTERFACE_LINKING_NODE_SET_LOCAL": (lambda c: f10(1, 1) + f10(c, 0, 0, 0), "d"),
    "LOAD_NURBS_SHELL": (lambda c: f10(1, 1, 1.0, 0, 0, "TRACT", "RS") + f10(c, 0, 0, 1.0) + f10(0, 0, 1, 1), "d"),
    "LOAD_SEISMIC_SSI_NODE": (lambda c: f10(1, 1, 1, 1) + f10(1.0, c), "d"), "LOAD_SEISMIC_SSI_POINT": (lambda c: f10(1, 0.5, 0, 0, 1, 1, 1) + f10(1.0, c), "p"),
    "PERTURBATION_NODE": (lambda c: f10(1, 1, 0.1, 3, 0, c) + f10(1.0, 5.0), "p"),
    "ALE_STRUCTURED_MESH": (lambda c: f10(1, 1) + f10(1, 1, 1, 0, c), "p"),
    "COSIM_FMI_INTERFACE": (lambda c: f10("EXP", "NSET", 1, "FX", 0, 1.0, c), "d"),
    "SENSOR_DEFINE_FORCE": (lambda c: f10(1, "SPC", 1, "Z", 7) + f10(2, "SPC", 1, "Z", c), "d"),
    "SENSOR_DEFINE_FORCE_UPDATE": (lambda c: f10(3, "SPC", 1, "X", 7) + f10(0, 1) + f10(4, "SPC", 1, "X", c) + f10(0, 1), "d"),
    "LOAD_MOTION_NODE": (lambda c: f10(1, 1, 1, 1.0, c, 2, 5, c), "d")}
BEAM326 = "%8d%8d%8d%8d%8d\n%16.3f%16.3f%16d%16d%16d\n"   # 요소 줄 + SCALAR·SCALR 카드(두 칸씩 — R16 19-9)


def a326():
    print("[A326] 전역(CID 0)으로 적은 나머지 카드 — 식·점은 옮기고, 못 옮기는 카드와 절점 차례로 도는 관절은 알린다")
    lin = lin_text("CONSTRAINED_LINEAR", {10 + k: e for k, e in EQS.items()}) + lin_text("CONSTRAINED_LINEAR_LOCAL", {20 + k: e for k, e in EQS.items() if k < 5}, 0) \
        + lin_text("CONSTRAINED_LINEAR_LOCAL", MIX326, 0)
    deck = R.cube_deck(BASE310 + CS310 + lin + PLANE326 + COORD326)
    e0, (p0, a0) = lin_read(deck), physics326(deck)
    turns = [("돌림 z 90°", ("Rotation,0,0,90",), T.rot(0, 0, 90), 1.0, (0, 0, 0)), ("돌림 x 90°·y 180°", ("Rotation,90,180,0",), T.rot(90, 180, 0), 1.0, (0, 0, 0)),
             ("돌림 z 90°·거울 XZ·배율 2", ("Rotation,0,0,90", "Mirror,XZ", "Scale,2,2,2"), T.matmul(T.DIAG(1, -1, 1), T.rot(0, 0, 90)), 2.0, (0, 0, 0))]
    for label, lines, Q, s, b in MIRRORS + MOVES + turns:
        d, rc, log = R.run("a326", {"model.k": deck}, trans(*lines))
        t = R.read(d, "model_trans.k")
        e1, (p1, a1), mono = lin_read(t), physics326(t), all(sum(abs(x) > 1e-9 for x in r) == 1 for r in Q)
        stuck = " ".join(l for l in log.splitlines() if "🔴" in l and "한 카드로 옮길 수 없어" in l)
        red = " ".join(l for l in log.splitlines() if "🔴" in l and "부호를 바꾸지 못했다" in l)
        skip7 = det(Q) < 0   # 거울에서 CID 7 로 적은 성분·점의 부호는 A292 가 🔴 로 알린다
        bad = [k for k in e0 if not (skip7 and k[1] in MIX326) and not lin_same(e0[k], e1.get(k, []), Q, s)]
        if mono:
            check(f"{label}: 선형 구속 {len(e0)}식이 같은 구속이다(CID 0·7 이 섞인 식도)", rc == 0 and set(e1) == set(e0) and not bad and "CONSTRAINED_LINEAR" not in stuck, f"{bad} {stuck}")
        else:   # 전압 식 15 만 방향이 없다
            check(f"{label}: 선형 구속은 덱 그대로 + 🔴(전압만 쓰는 식은 말하지 않는다)", rc == 0 and all(rows(t, k) == rows(deck, k) for k in ("*CONSTRAINED_LINEAR", "*CONSTRAINED_LINEAR_LOCAL"))
                  and "*CONSTRAINED_LINEAR(LCID 11, 12, 13, 14 " in stuck and "*CONSTRAINED_LINEAR_LOCAL(LCID 21, 22, 23, 24, 6, 7 " in stuck, stuck)
        # 국부 좌표(CID 7)의 점은 좌표계를 따라간다 — 배율(길이)과 거울(부호)은 이 항목의 몫이 아니다
        keep = {k: v for k, v in p0.items() if not (k[:2] in (("plane", 6), ("coord", 21)) and (skip7 or s != 1.0)) and (mono or k[0] != "coord" or k[1] == 21)}
        bad = judge(keep, {k: v for k, v in p1.items() if k in keep}, Q, s, b)
        check(f"  *DEFINE_PLANE·*CONSTRAINED_COORDINATE 의 점 {len(keep)}개가 모델과 같이 간다", not bad, bad)
        if mono:
            want = {i: (rot, sorted([round(abs(x), 4) + 0.0 for x in T.mul(Q, v)] for v in vs), sg) for i, (rot, vs, sg) in a0.items()}
            check("  구속 축(IDIR)도 같이 간다 · 🔴 없음", want == a1 and "CONSTRAINED_COORDINATE" not in stuck, (want, a1, stuck))
        else:   # 셋 다 묶는 17 은 어떤 돌림에도 맞다
            check("  IDIR 이 전역 축으로 가지 않는 점은 카드째 덱 그대로 + 🔴(셋 다 묶는 17 은 옮긴다)", "*CONSTRAINED_COORDINATE(ID 1, 2, 3, 4, 5, 6, 7, 8, 9 " in stuck
                  and [r for r in rows(t, "*CONSTRAINED_COORDINATE")][:9] == rows(deck, "*CONSTRAINED_COORDINATE")[:9]
                  and not judge({0: p0[("coord", 10)]}, {0: p1[("coord", 10)]}, Q, s, b), stuck)
        if skip7:
            check("  거울 — CID 7 로 적은 것은 예전처럼 🔴(CID 7)", all(f"*{k}(CID 7" in red for k in ("CONSTRAINED_LINEAR_LOCAL", "DEFINE_PLANE", "CONSTRAINED_COORDINATE_LOCAL")), red)
    d, rc, log = R.run("a326h", {"model.k": deck}, trans("Rotation,0,0,90"))
    t = R.read(d, "model_trans.k")
    check("손셈: z 90° — ux1 − uz2(CID 7) 은 uy1 이 되고 CID 7 항은 덱 그대로", [r.split() for r in rows(t, "*CONSTRAINED_LINEAR_LOCAL")][-5:] ==
          [["7"], ["1", "2", "0", "1.0"], ["2", "2", "7", "2.0"], ["3", "5", "7", "0.75"], ["3", "6", "0", "-0.5"]], rows(t, "*CONSTRAINED_LINEAR_LOCAL")[-5:])
    d, rc, log = R.run("a326n", {"model.k": deck}, trans("Scale,2,1,1"))
    t = R.read(d, "model_trans.k")
    stuck = " ".join(l for l in log.splitlines() if "🔴" in l)
    check("Scale,2,1,1: 점은 x 만 두 배, 한 축 식은 그대로 맞고 축·CID 가 섞인 식은 🔴", rc == 0 and near(physics326(t)[0][("plane", 5, 1)][1], [4.0, 2.5, 3.0])
          and near(physics326(t)[0][("coord", 9)][1], [0.5, 0.5, 0.75]) and "*CONSTRAINED_LINEAR(LCID 12, 13, 14 " in stuck and "*CONSTRAINED_LINEAR_LOCAL(LCID 22, 23, 24, 6, 7 " in stuck, stuck)
    # R16 의 세 칸(NID DOF COEF)보다 많이 적힌 카드는 뜻을 정하지 않는다
    old = "*CONSTRAINED_LINEAR\n" + f10(2) + f10(1, 0, 0, 1, 0, 0, 0, 1.0) + f10(2, 0, 0, 1, 0, 0, 0, -1.0)
    d, rc, log = R.run("a326o", {"model.k": R.cube_deck(old)}, trans("Rotation,0,0,90"))
    check("*CONSTRAINED_LINEAR 에 칸이 셋보다 많으면 덱 그대로 + 🔴", rc == 0 and any("🔴" in l and "*CONSTRAINED_LINEAR(" in l for l in log.splitlines())
          and rows(R.read(d, "model_trans.k"), "*CONSTRAINED_LINEAR") == rows("*KEYWORD\n" + old + "*END\n", "*CONSTRAINED_LINEAR"), log[-300:])

    def said(log):
        line = " ".join(l for l in log.splitlines() if "🔴" in l and "한 카드로 옮길 수 없어" in l)
        return {k for k in [*TELL326, "ELEMENT_BEAM_SCALAR", "ELEMENT_BEAM_SCALR"] if re.search(rf"\*{k}\([^;]*CID 0 — ", line)}
    text = lambda c: "".join("*" + k + "\n" + fn(c) for k, (fn, _) in TELL326.items()) + "".join(   # noqa: E731
        f"*ELEMENT_BEAM_{k}\n" + BEAM326 % (e, 9, 1, 2, 0, 1.0, 1.0, 7, a, b) + BEAM326 % (e + 1, 9, 1, 2, 0, 1.0, 1.0, c, a, b) for k, e, a, b in (("SCALAR", 71, 1, 1), ("SCALR", 73, 7, 1)))
    kinds = {**{k: v for k, (_, v) in TELL326.items()}, "ELEMENT_BEAM_SCALAR": "d", "ELEMENT_BEAM_SCALR": "d"}
    zero, seven = R.cube_deck(BASE310 + CS310 + text(0)), R.cube_deck(BASE310 + CS310 + text(7))
    for lines, see in ((("Translation,1,2,3",), "p"), (("Scale,2,2,2",), "pl"), (("Rotation,10,20,30",), "pld"), (("Mirror,YZ",), "pld"), (("Mirror,YZ", "Mirror,XY"), "pld"), (("Scale,2,1,1",), "pld")):
        d, rc, log = R.run("a326t", {"model.k": zero}, trans(*lines))
        t, got = R.read(d, "model_trans.k"), said(log)
        want = {k for k, v in kinds.items() if v in see}
        check(f"{'·'.join(lines)}: CID 0 카드 {len(want)}종을 🔴 로 알리고 덱 그대로 쓴다", rc == 0 and got == want and all(rows(t, "*" + k) == rows(zero, "*" + k) for k in kinds),
              f"rc={rc} 더 {got - want} 덜 {want - got} 글 {[k for k in kinds if rows(t, '*' + k) != rows(zero, '*' + k)]}")
        d, rc, log = R.run("a326s", {"model.k": seven}, trans(*lines))
        check("  CID 를 적은 같은 카드에는 그 알림이 없다", rc == 0 and not said(log), said(log))
    # 좌표로 읽는 DOF2 1~3 은 평행 이동에도 어긋난다 / CID 0 이 전역 값이 아니거나(다른 좌표계를 쓴다·없다) 전역 성분이 없는 카드는 조용하다
    for name, card, line, tell in (("*LOAD_MOTION_NODE DOF2 3(좌표)", "*LOAD_MOTION_NODE\n" + f10(1, 1, 1, 1.0, 0, 2, 3, 0), "Translation,1,2,3", True),
                                   ("*LOAD_MOTION_NODE CID1 7·CID2 0", "*LOAD_MOTION_NODE\n" + f10(1, 1, 1, 1.0, 7, 2, 5, 0), "Rotation,0,0,90", True),
                                   ("*LOAD_NURBS_SHELL PRESS", "*LOAD_NURBS_SHELL\n" + f10(1, 1, 1.0, 0, 0, "PRESS", "RS") + f10(0, 0, 1, 1), "Rotation,0,0,90", False),
                                   ("*SENSOR_DEFINE_FORCE VID 5(벡터가 따라간다)", "*SENSOR_DEFINE_FORCE\n" + f10(1, "SPC", 1, 5), "Rotation,0,0,90", False),
                                   ("*BOUNDARY_SPH_NOSLIP VID 5", "*BOUNDARY_SPH_NOSLIP\n" + f10(1, 0, 0, 5, 1), "Rotation,0,0,90", False),
                                   ("*CONSTRAINED_JOINT_STIFFNESS CIDB 0(= CIDA)", "*CONSTRAINED_JOINT_STIFFNESS_GENERALIZED\n" + f10(1, 1, 1, 7, 0) + f10(1, 1, 1), "Rotation,0,0,90", False),
                                   ("*DEFINE_DE_INJECT_SHAPE(CID 칸이 없다)", "*DEFINE_DE_INJECT_SHAPE\n" + f10(1, 0, 1), "Rotation,0,0,90", False),
                                   ("*ALE_STRUCTURED_MESH NID0 1 이동", "*ALE_STRUCTURED_MESH\n" + f10(1, 1) + f10(1, 1, 1, 1, 0), "Translation,1,2,3", False),
                                   ("*ALE_STRUCTURED_MESH NID0 1 돌림", "*ALE_STRUCTURED_MESH\n" + f10(1, 1) + f10(1, 1, 1, 1, 0), "Rotation,0,0,90", True)):
        d, rc, log = R.run("a326q", {"model.k": R.cube_deck(BASE310 + CS310 + card)}, trans(line))
        kw = card.split("\n")[0]
        check(f"{line} {name}: {'🔴' if tell else '조용하다'}", rc == 0 and any("🔴" in l and kw + "(" in l for l in log.splitlines()) == tell, log[-300:])
    # 절점 차례로 도는 방향이 서는 관절·각도 압력 — 거울에서만 알린다(R16 10-64 PARM·10-68 나선각·그림 10-26, 33-118)
    joint = lambda *par: f10(1, 2, 3, 4, 5, 6) + f10(*par)   # noqa: E731
    js = {"CONSTRAINED_JOINT_ROTATIONAL_MOTOR": (joint("", 1, 0), True), "CONSTRAINED_JOINT_SCREW_ID": (f10(5, "screw") + joint(0.5), True), "CONSTRAINED_JOINT_RACK_AND_PINION": (joint(0.5), True),
          "CONSTRAINED_JOINT_GEARS": (joint(2.0, 0, 0, 1.0, 20.0), True), "CONSTRAINED_JOINT_GEARS_ID": (f10(6, "spur") + joint(2.0, 0, 0, 1.0), False),
          "CONSTRAINED_JOINT_TRANSLATIONAL_MOTOR": (joint("", 1, 0), False), "CONSTRAINED_JOINT_REVOLUTE": (f10(1, 2, 3, 4), False), "CONSTRAINED_JOINT_PULLEY": (joint(2.0), False),
          "LOAD_SEGMENT_SET_ANGLE": (f10(1, 1, 1, 1.0) + f10(1, 2, 3, 4), True)}
    deck = R.cube_deck(BASE310 + "".join("*" + k + "\n" + c for k, (c, _) in js.items()))
    for lines, mirror in ((("Mirror,XY",), True), (("Rotation,10,20,30",), False), (("Mirror,YZ", "Mirror,XY"), False)):
        d, rc, log = R.run("a326j", {"model.k": deck}, trans(*lines))
        red = " ".join(l for l in log.splitlines() if "🔴" in l)
        got = {k for k in js if f"*{k}(" in red}
        check(f"{'·'.join(lines)}: 돌림 방향이 절점 차례로 서는 관절은 {'거울에서 🔴' if mirror else '조용하다'}", rc == 0 and got == ({k for k, (_, x) in js.items() if x} if mirror else set()), red)


# ── [A327] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a327():
    print("[A327] 거울의 🔴 목록이 _ID 꼴의 CID 칸을 읽는 자리 — ID 줄은 키워드에 한 장이다(R16 33-112·33-119)")
    two = lambda c: f10(3, 1, 1.0) + f10(c, 0, 0, 1.0)                      # noqa: E731 — SSID LCID SF / CID V
    one = lambda c: f10(1, 1.0, 0, 0, c, 0, 0, 1.0) + f10(1, 4, 3, 2, 9) + f10(1, 1, 1, 1)   # noqa: E731 — … CID V / N1~N5 / P
    sets = "*SET_SEGMENT\n" + f10(3) + f10(1, 4, 3, 2)
    ids = lambda log, kw: {int(x) for m in re.findall(rf"\*{kw}\(CID ([\d, ]+) — ", log) for x in m.split(",")}   # noqa: E731
    for kw, fn in (("LOAD_SEGMENT_SET_NONUNIFORM", two), ("LOAD_SEGMENT_NONUNIFORM", one)):
        for name, cids in (("둘째 묶음만 CID 7", (0, 7)), ("셋째 묶음만 CID 7", (0, 0, 7)), ("모두 CID 0", (0, 0, 0, 0, 0)), ("모두 CID 7", (7, 7))):
            for tail, head in (("", ""), ("_ID", f10(5, "traction"))):
                d, rc, log = R.run("a327", {"model.k": R.cube_deck(BASE310 + CS310 + sets + f"*{kw}{tail}\n" + head + "".join(map(fn, cids)))}, trans("Mirror,YZ"))
                check(f"*{kw}{tail} {name}", rc == 0 and ids(log, kw + tail) == set(cids) - {0}, (ids(log, kw + tail), log[-300:]))
    # *ELEMENT_BEAM_SCALAR·_SCALR 의 CID 칸 — 카드는 두 칸(16자)씩이다(R16 19-9). SCALAR 의 넷째 값은 CID 가 아니라 DOFN1
    for kw, a in (("ELEMENT_BEAM_SCALAR", 3), ("ELEMENT_BEAM_SCALR", 7)):
        d, rc, log = R.run("a327b", {"model.k": R.cube_deck(CS310 + f"*{kw}\n" + BEAM326 % (71, 9, 1, 2, 0, 1.0, 1.0, 0, 3 if a == 3 else 0, 3) + BEAM326 % (72, 9, 1, 2, 0, 1.0, 1.0, 7, a, 3))},
                           trans("Mirror,YZ"))
        check(f"*{kw}: 요소 72 의 CID 7 과 요소 71 의 CID 0(전역 — A326)만 읽는다", rc == 0 and ids(log, kw) == {0, 7}, (ids(log, kw), log[-300:]))


SECTIONS = [("A308", a308), ("A309", a309), ("A310", a310), ("A315", a315), ("A323", a323),
            ("A324", a324), ("A325", a325), ("A326", a326), ("A327", a327)]

if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for name, fn in SECTIONS:
        if not want or name in want:
            fn()
    print("실패 %d" % len(FAILS))
    for f in FAILS:
        print("  -", f)
    sys.exit(1 if FAILS else 0)
