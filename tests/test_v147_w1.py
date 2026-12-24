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
  [A315] *LOAD_BODY_* 의 빈 SF 를 0 으로 써 내 하중이 사라지던 것 → R16 기본값 1.0 과 한 줄 알림(덱에 적은 0 은 0 그대로)
"""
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


SECTIONS = [("A308", a308), ("A309", a309), ("A315", a315)]

if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for name, fn in SECTIONS:
        if not want or name in want:
            fn()
    print("실패 %d" % len(FAILS))
    for f in FAILS:
        print("  -", f)
    sys.exit(1 if FAILS else 0)
