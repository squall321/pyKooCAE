# v146 묶음 W2(DTI 원복 기준·응력 회전, DWI 경계 댐퍼, DWI 충격체 높이)를 작은 덱의 손셈으로 판정하는 시험
"""
실행: TMPDIR=<NFS 폴더> V131_TMP=<NFS 폴더> venv312/bin/python tests/test_v146_w2.py [b47 …]   (항목 없으면 모두)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 는 부르지 않는다 — dynain 은 앞 단계 덱의 절점에 아는 강체 운동(과 변형)을 준 것으로 대신하고, 출력 덱을 이 파일이 다시 풀어 견준다.

  [B47] DYNAIN_TO_INITIAL 원복은 모델 상자 구석에 가까운 절점 셋으로 맞췄다 — 바닥판 낙하에서는 그 셋이 모두 바닥판 절점이라 시편이 떨어지고
        돈 자리 그대로 다음 단계로 갔고, 바닥이 강체벽이면 절점만 돌아오고 초기 응력은 앞 단계 끝 방향 그대로였다 → 시편 절점 모두의 최소제곱
        강체 맞춤으로 되돌리고, 전체 좌표계 응력·변형률도 같은 회전으로 돌린다. 돌리지 못하는 것(이력 변수 등)은 알린다
  [B49] DROP_WEIGHT_IMPACT_TEST DampingSpring 의 댐퍼 보를 공에 걸친 요소마다 공 밖 절점에 달아, 자르지 않은 시편 둘레가 고정 끝에 묶이고 한
        절점에 여러 개가 겹쳤다 → 잘라 낸 경계(지운 요소와 남은 요소가 함께 쓰는 절점)에만, 절점마다 하나
  [B50] DWI 충격체를 늘 모델 맨 위 z 위에 놓아, 충격 위치가 가장 높은 곳이 아니면 그 틈만큼 더 떨어져야 했다(TFinal 안에 닿지 않기도 했다) →
        그 위치에서 충격체의 실제 아래쪽 모양이 시편에 처음 닿는 높이에. 옆의 높은 파트가 발자국 안이면 거기에 먼저 닿는 높이(겹치지 않는다) + ⚠️
  [A304] TRANSFORM 의 회전·거울이 절점만 옮기고 덱의 *INITIAL_STRESS_*·*INITIAL_STRAIN_* 은 옛 방향으로 남겼다(rc 0, 알림 없음) → 같은 회전·거울을
        응력에도 준다. 견줄 행렬은 출력 절점에서 따로 구한다(KMM 의 회전 차례를 믿지 않는다)
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — KMM 실행·덱 조각·출력 읽기(KMM_GEN·KMM_BIN 도 이 모듈이 읽는다)
import test_cumulative_chain as C   # noqa: E402 — DTI 실행·Run 폴더 읽기·DWI 옵션을 같이 쓴다
import test_pre_deferred_f3 as F3   # noqa: E402 — 솔리드 판
import test_pre_deferred_f4 as F4   # noqa: E402 — 판 위에 선 높은 파트·절점 옮긴 덱

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-118s %s" % (name[:118], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1500]))


# ── [B47] DTI 원복 ──────────────────────────────────────────────────────────────────────────────────────────────
def rot(axis, deg):
    """로드리게스 회전 행렬."""
    k = np.array(axis, dtype=float) / np.linalg.norm(axis)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    a = math.radians(deg)
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


Q0 = rot((1, 2, -0.5), 25.0)          # 앞 단계에서 시편이 돈 회전 — 원복은 그 역 B = Q0ᵀ
T0 = np.array([0.3, -0.2, -5.0])
B = Q0.T


def back(s6, m=None):
    """전체 좌표계 텐서(xx yy zz xy yz zx)를 원복한 값 — 손셈 B·σ·Bᵀ."""
    m = B if m is None else m
    t = m @ np.array([[s6[0], s6[3], s6[5]], [s6[3], s6[1], s6[4]], [s6[5], s6[4], s6[2]]]) @ m.T
    return [t[0, 0], t[1, 1], t[2, 2], t[0, 1], t[1, 2], t[2, 0]]


def close(a, b, tol):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def nb(pts):
    """유효숫자를 다 담은 *NODE(10칸 실수 16칸)."""
    return "*NODE\n" + "".join(f"{i:8d}" + "".join(f"{x:16.8f}" for x in p) + "\n" for i, p in sorted(pts.items()))


def moved(deck, ids, Q=None, t=None, extra=None):
    """덱의 ids 절점에 강체 운동 Q·x + t(와 절점마다 더할 변위 extra)를 준 자리 — 나머지 절점은 그대로."""
    Q, t = Q0 if Q is None else Q, T0 if t is None else t
    p = R.nodes(deck)
    return {n: tuple(Q @ (np.array(x) + (extra or {}).get(n, 0.0)) + t) if n in ids else x for n, x in p.items()}


def far_off(deck, out, ids, ref=None):
    """출력 덱의 ids 절점이 deck 자리에서 가장 멀리 떨어진 거리(ref: 견줄 자리 {NID: …})."""
    a, b = ref or R.nodes(deck), R.nodes(out)
    return max((math.dist(a[n], b[n]) for n in ids if n in b), default=9e9) if b else 9e9


S6 = (11.0, 12.0, 13.0, 1.0, 2.0, 3.0)
STRESS1 = "*INITIAL_STRESS_SOLID\n" + f10(1, 1, 0, 0, 0, 0, 0, 0) + f10(*S6, 0.01)


def solid_stress(text):
    """*INITIAL_STRESS_SOLID 첫 요소의 (응력 여섯, EPS) — LARGE 0·1."""
    rows = [r for _, b in R.kw_blocks(text, "*INITIAL_STRESS_SOLID") for r in b]
    if len(rows) < 2:
        return [], None
    if R.ints(rows[0], 10)[3] == 0:
        v = R.floats(rows[1], 10)
        return v[:6], v[6] if len(v) > 6 else 0.0
    v = R.floats(rows[1], 16)[:5] + R.floats(rows[2], 16)
    return v[:6], v[6]


def b47_modes():
    """앞 단계 모드마다 — 바닥판·강체벽 낙하, 충격 둘 — 시편만 움직인 dynain 을 원복한다."""
    cube = R.cube_deck(n=2)
    cases = [("바닥판 낙하", "DropSet.k", cube, R.drop([30], "")), ("강체벽 낙하", "DropSet.k", cube, R.drop([30], "DropSurface,RigidWall\n"))]
    cases += [(f"충격 {m}·{n}", "DropWeightImpactTestSet.k", C.PLATE, C.dwi_opt(m, i)) for m, (n, i) in
              (("DampingSpring", C.IMPS[1]), ("OutsideRigidElement", C.IMPS[0]))]
    for k, (tag, name, model, opt) in enumerate(cases):
        ids = set(R.nodes(model))
        d1, rc1, _ = R.run(f"b47_m{k}", {"model.k": model}, opt)
        deck, txt = C.runs_of(d1, name)[0][1:]
        solid = name == "DropSet.k"
        st = STRESS1 if solid else "*INITIAL_STRESS_SHELL\n" + f10(1, 1, 1, 0, 0, 0, 0, 0) + f10(0.0, *S6, 0.02)
        dyn = "*KEYWORD\n" + nb(moved(deck, ids)) + st + "*END\n"
        _, rc2, log, out = C.dti(f"b47_m{k}_dti", name, deck, txt, dyn)
        off = far_off(deck, out, ids)
        check(f"[B47] {tag}: 시편이 25° 돌고 5.0 떨어진 dynain — 원복한 시편 절점이 앞 단계 덱 자리(오차 1e-5 안)",
              rc1 == 0 and rc2 == 0 and set(R.nodes(out)) >= ids and off < 1e-5, f"rc {rc1}/{rc2} 최대 {off} " + log[-600:])
        got = R.try_(lambda: solid_stress(out)[0] if solid else R.floats(R.kw_blocks(out, "*INITIAL_STRESS_SHELL")[0][1][1], 10)[1:7], [])
        check(f"[B47] {tag}: 초기 응력도 같은 회전으로 되돌린다(손셈 B·σ·Bᵀ)", close(got, back(S6), 2e-5), f"{got} 손셈 {back(S6)}")


def b47_fit():
    cube = R.cube_deck(n=2)
    ids = set(R.nodes(cube))
    d1, _, _ = R.run("b47_f", {"model.k": cube}, R.drop([0], "DropSurface,RigidWall\n"))
    deck, txt = C.runs_of(d1, "DropSet.k")[0][1:]
    # 변형이 섞인 dynain — 남는 차이는 준 변형이고, 맞춤은 어느 한 구석이 아니라 시편 전체의 것이다(최소제곱 — 강체를 더해도 더 줄지 않는다)
    rng = np.random.default_rng(7)
    u = {n: rng.normal(0, 0.02, 3) for n in ids}
    dyn = "*KEYWORD\n" + nb(moved(deck, ids, extra=u)) + STRESS1 + "*END\n"
    _, rc, log, out = C.dti("b47_f_def", "DropSet.k", deck, txt, dyn)
    a, b = R.nodes(deck), R.nodes(out)
    P, D = np.array([a[n] for n in sorted(ids)]), np.array([b.get(n, (9e9,) * 3) for n in sorted(ids)])
    r, c = D - P, P - P.mean(axis=0)
    want = math.sqrt(sum(float(v @ v) for v in u.values()))
    check("[B47] 변형(표준편차 0.02)이 섞인 dynain: 남는 차이의 합제곱근이 준 변형보다 크지 않고, 남는 이동·회전 성분이 0(최소제곱)",
          rc == 0 and np.linalg.norm(r) <= want + 1e-6 and np.abs(r.mean(axis=0)).max() < 1e-6
          and np.abs(np.cross(D - D.mean(axis=0), c).sum(axis=0)).max() < 1e-5, f"rc {rc} |r| {np.linalg.norm(r)} 준 것 {want} " + log[-500:])
    # 움직이지 않은 dynain — 원복이 아무것도 하지 않는다(응력 글도 dynain 그대로)
    dyn = "*KEYWORD\n" + "".join("*NODE\n" + "\n".join(rows) + "\n" for _, rows in R.kw_blocks(deck, "*NODE")) + STRESS1 + "*END\n"
    _, rc, log, out = C.dti("b47_f_same", "DropSet.k", deck, txt, dyn)
    rows = [x for _, b in R.kw_blocks(out, "*NODE") for x in b]
    ref = [x for _, b in R.kw_blocks(deck, "*NODE") for x in b]
    check("[B47] 움직이지 않은 dynain: 절점 줄이 앞 단계 덱과 글자까지 같고 응력도 그대로, 원복 알림이 없다",
          rc == 0 and rows == ref and close(solid_stress(out)[0], S6, 1e-9) and "DTI 원복" not in log, f"rc {rc} " + log[-400:])
    # 이동만 — 응력은 그대로
    dyn = "*KEYWORD\n" + nb(moved(deck, ids, np.eye(3))) + STRESS1 + "*END\n"
    _, rc, log, out = C.dti("b47_f_shift", "DropSet.k", deck, txt, dyn)
    check("[B47] 이동만 한 dynain: 절점은 덱 자리, 응력은 그대로(돌리지 않는다)",
          rc == 0 and far_off(deck, out, ids) < 1e-5 and close(solid_stress(out)[0], S6, 1e-9) and "응력·변형률도" not in log, f"rc {rc} " + log[-400:])
    # dynain 에 없는 절점(침식된 둘째 요소)은 앞 단계 덱 자리 그대로 — 예전엔 모두 옮겨 엉뚱한 자리로 갔다
    p = {n: x for n, x in moved(deck, ids).items() if n <= 8}
    dyn = "*KEYWORD\n" + nb(p) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + STRESS1 + "*END\n"
    _, rc, log, out = C.dti("b47_f_erode", "DropSet.k", deck, txt, dyn)
    check("[B47] 둘째 요소가 침식된 dynain(그 절점이 없다): 남은 요소도, dynain 에 없는 절점도 덱 자리",
          rc == 0 and far_off(deck, out, ids) < 1e-5 and set(R.elements(out)) == {1}, f"rc {rc} {far_off(deck, out, ids)} " + log[-400:])
    # *MovetoOriginbyNode 를 적으면(자동이 아닐 때) 그 절점들로 맞춘다 — 한 구석(1·2·4)만 강체로 움직이고 나머지는 변형
    u = {n: np.array([0.0, 0.0, 0.3]) for n in ids - {1, 2, 4}}
    opt = txt.replace("*MovetoOriginAutomatic,True", "*MovetoOriginAutomatic,False\n*MovetoOriginbyNode,1,2,4")
    _, rc, log, out = C.dti("b47_f_nodes", "DropSet.k", deck, opt, "*KEYWORD\n" + nb(moved(deck, ids, extra=u)) + STRESS1 + "*END\n")
    ref = {n: tuple(np.array(x) + u.get(n, 0.0)) for n, x in R.nodes(deck).items()}
    check("[B47] *MovetoOriginbyNode 1·2·4: 그 셋이 덱 자리로 돌아오고 나머지는 변형(z 0.3)만큼 떨어진다",
          rc == 0 and far_off(deck, out, ids, ref) < 1e-5, f"rc {rc} {far_off(deck, out, ids, ref)} " + log[-400:])
    # 90° 넘게 뒤집힌 시편 — 맞춤이 거울상으로 빠지지 않는다
    q = rot((0.2, 1, 0.1), 170.0)
    _, rc, log, out = C.dti("b47_f_flip", "DropSet.k", deck, txt, "*KEYWORD\n" + nb(moved(deck, ids, q)) + STRESS1 + "*END\n")
    check("[B47] 170° 뒤집힌 시편도 덱 자리·응력 원복", rc == 0 and far_off(deck, out, ids) < 1e-5
          and close(solid_stress(out)[0], back(S6, q.T), 2e-5), f"rc {rc} {far_off(deck, out, ids)} " + log[-400:])


TT = ("*KEYWORD\n" + R.node_block({**R.cubes(2), **{17 + k: (6.0 + x, y, 0.0) for k, (x, y) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1), (2, 0), (2, 1)))},
                                   **{31 + k: (9 + x, y, 0.3 * z) for k, (x, y, z) in enumerate(R.CUBE)},
                                   41: (0.0, 5.0, 0.0), 42: (1.0, 5.0, 0.0), 43: (0.0, 6.0, 0.0), 44: (2.0, 5.0, 0.0)})
      + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 1, 9)
      + "*ELEMENT_SHELL\n" + "".join(f"{v:8d}" for v in (11, 2, 17, 18, 19, 20)) + "\n" + "".join(f"{v:8d}" for v in (12, 2, 18, 21, 22, 19)) + "\n"
      + "*ELEMENT_TSHELL\n" + R.hex_row(21, 3, 31)
      + "*ELEMENT_BEAM\n" + "".join(f"{v:8d}" for v in (31, 4, 41, 42, 43)) + "\n" + "".join(f"{v:8d}" for v in (32, 5, 42, 44, 43)) + "\n"
      + R.part(1) + R.SOLID1 + R.part(2, 2, 2) + "*SECTION_SHELL\n" + f10(2, 2) + f10(0.1, 0.1, 0.1, 0.1)
      + R.part(3, 3, 1) + "*SECTION_TSHELL\n" + f10(3, 1) + R.part(4, 4, 1) + "*SECTION_BEAM\n" + f10(4, 1, 1.0, 2, 0) + f10(0.1, 0.1, 0.1, 0.1)
      + R.part(5, 5, 1) + "*SECTION_BEAM\n" + f10(5, 2) + f10(0.01, 0.001, 0.001, 0.002)
      + R.ELASTIC + "*MAT_PLASTIC_KINEMATIC\n" + f10(2, "7.85E-09", 210000.0, 0.3, 300.0, 1000.0, 0.0) + f10(0, 0, 0, 0) + "*END\n")
DTI = "*Inputfile\nmodel.k\n*Mode\nDYNAIN_TO_INITIAL,1\n**DynainToInitial,1\n*DynainPath,dynain\n*IncludeStress,True\n**EndDynainToInitial\n*End\n"


def e16(*v):
    return "".join(f"{x:16.8e}" for x in v) + "\n"


def b47_cards():
    """카드 종류마다 — 한 덱에 모두 싣고 회전한 텐서·글자 그대로인 칸을 본다(NHISV 등 카드 차례는 R16 Vol I)."""
    ids = set(R.nodes(TT))
    s = [tuple(round(x * k, 6) for x in S6) for k in (1.0, 1.1, 1.3, 1.7, 1.9)]
    ez, e2, e3 = (tuple(round(k * x * 1e-3, 6) for x in S6) for k in (1, 2, 3))
    st = ("*INITIAL_STRESS_SOLID\n" + f10(1, 1, 0, 0, 0, 0, 0, 0) + f10(*s[0], 0.01)
          + f10(2, 1, 0, 1, 0, 0, 0, 0) + e16(*s[1][:5]) + e16(s[1][5], 0.0123, 0.0, 0.0, 0.0)
          # 셸 — LARGE 0·이력 9(두 장)·두께 둘 / LARGE 1·이력 2·NTENSR 6·열 카드(NTHINT 1·NTHHSV 2)
          + "*INITIAL_STRESS_SHELL\n" + f10(11, 1, 2, 9, 0, 0, 0, 0)
          + "".join(f10(z, *s[k], 0.02) + f10(*range(101, 109)) + f10(109) for k, z in ((2, -0.5774), (3, 0.5774)))
          + f10(12, 1, 1, 2, 6, 1, 1, 2) + e16(0.0, *s[4][:4]) + e16(*s[4][4:], 0.0345) + e16(7.0, 8.0) + e16(*s[0][:5]) + e16(s[0][5]) + e16(301.0, 302.0)
          + "*INITIAL_STRESS_TSHELL\n" + f10(21, 1, 2, 0, 0) + f10(-0.5774, *s[0], 0.0) + f10(0.5774, *s[1], 0.0)
          + "*INITIAL_STRAIN_SHELL\n" + f10(11, 0, 0, 0, 0) + f10(*ez) + f10(*e2) + f10(12, 1, 1, 1, 1) + e16(*ez[:5]) + e16(ez[5], 0.5)
          + "*INITIAL_STRAIN_SOLID\n" + f10(1) + f10(*ez)
          + "*INITIAL_STRAIN_TSHELL\n" + f10(21) + f10(*ez) + f10(*e3)
          + "*INITIAL_STRESS_BEAM\n" + f10(31, 2, 1, 0, 0, 0, 0) + f10(*s[2], 0.04) + f10(32, 1, 1, 0, 0, 0, 0) + f10(*s[3], 0.05))
    d, rc, log = R.run("b47_c", {"model.k": TT, "dynain": "*KEYWORD\n" + nb(moved(TT, ids)) + st + "*END\n"}, DTI)
    out = R.read(d, "model_dti.k")
    check("[B47] 모든 카드 종류가 든 dynain: rc 0·절점 덱 자리(MovetoOrigin 줄이 없는 THERM·VIB 의 DTI 글에서도 되돌린다)",
          rc == 0 and R.no_tb(log) and far_off(TT, out, ids) < 1e-5, f"rc {rc} {far_off(TT, out, ids)} " + log[-800:])
    rows = lambda kw: [r for _, b in R.kw_blocks(out, kw) for r in b]   # noqa: E731
    F = lambda kw, k, w=10: R.try_(lambda: R.floats(rows(kw)[k], w), []) or []   # noqa: E731

    def tens(name, got, want, tol):
        check(f"[B47] {name}: 텐서 = 손셈 B·σ·Bᵀ", close(got, back(want), tol), f"{got} 손셈 {back(want)}")
    SOL, SH, TS = "*INITIAL_STRESS_SOLID", "*INITIAL_STRESS_SHELL", "*INITIAL_STRESS_TSHELL"
    tens("STRESS_SOLID LARGE 0(10칸)", F(SOL, 1)[:6], s[0], 2e-5)
    large = [r for r in rows(SOL)]
    k = next((i for i, r in enumerate(large) if r[:10].strip() == "2"), 0)
    tens("STRESS_SOLID LARGE 1(16칸)", (F(SOL, k + 1, 16) + F(SOL, k + 2, 16))[:6], s[1], 1e-7)
    tens("STRESS_SHELL LARGE 0 첫 적분점", F(SH, 1)[1:7], s[2], 2e-4)
    tens("STRESS_SHELL LARGE 0 둘째 적분점(이력 9 뒤)", F(SH, 4)[1:7], s[3], 2e-4)
    check("[B47] STRESS_SHELL: T·EPS·이력 변수 칸은 글자 그대로",
          rows(SH)[1:3] != [] and [rows(SH)[1][:10], rows(SH)[1][70:80]] == [f10(-0.5774).rstrip("\n"), f10(0.02).rstrip("\n")]
          and rows(SH)[2] + "\n" == f10(*range(101, 109)) and rows(SH)[6] + "\n" == f10(109), rows(SH)[:7])
    tens("STRESS_SHELL LARGE 1", (F(SH, 8, 16)[1:] + F(SH, 9, 16)[:2])[:6], s[4], 1e-7)
    check("[B47] STRESS_SHELL LARGE 1: EPS·이력·열 카드는 글자 그대로",
          rows(SH)[9:10] != [] and rows(SH)[9][32:] + "\n" == e16(0.0345) and rows(SH)[10] + "\n" == e16(7.0, 8.0) and rows(SH)[-1] + "\n" == e16(301.0, 302.0), rows(SH)[8:])
    tens("STRESS_SHELL TENij(NTENSR 6 — 전체 좌표계)", (F(SH, 11, 16) + F(SH, 12, 16))[:6], s[0], 1e-7)
    tens("STRESS_TSHELL 첫 적분점", F(TS, 1)[1:7], s[0], 2e-5)
    tens("STRESS_TSHELL 둘째 적분점", F(TS, 2)[1:7], s[1], 2e-5)
    tens("STRAIN_SHELL 안면", F("*INITIAL_STRAIN_SHELL", 1)[:6], ez, 2e-8)
    tens("STRAIN_SHELL 바깥면", F("*INITIAL_STRAIN_SHELL", 2)[:6], e2, 1e-7)
    check("[B47] STRAIN_SHELL ILOCAL 1(요소 국부 축): 그대로 둔다",
          rows("*INITIAL_STRAIN_SHELL")[4:5] == [e16(*ez[:5]).rstrip("\n")], rows("*INITIAL_STRAIN_SHELL"))
    tens("STRAIN_SOLID", F("*INITIAL_STRAIN_SOLID", 1)[:6], ez, 2e-8)
    tens("STRAIN_TSHELL 아래·위", F("*INITIAL_STRAIN_TSHELL", 2)[:6], e3, 1e-7)
    tens("STRESS_BEAM LOCAL 0(휴즈-리우)", F("*INITIAL_STRESS_BEAM", 1)[:6], s[2], 2e-4)
    check("[B47] STRESS_BEAM 벨리치코-슈버 합력(국부 축): 그대로 둔다",
          rows("*INITIAL_STRESS_BEAM")[3:4] == [f10(*s[3], 0.05).rstrip("\n")], rows("*INITIAL_STRESS_BEAM"))
    inv = lambda v: np.sort(np.linalg.eigvalsh([[v[0], v[3], v[5]], [v[3], v[1], v[4]], [v[5], v[4], v[2]]]))   # noqa: E731
    g = (F(SOL, k + 1, 16) + F(SOL, k + 2, 16))[:6]
    check("[B47] 돌린 응력의 주응력은 그대로", len(g) == 6 and np.abs(inv(g) - inv(s[1])).max() < 1e-6, g)
    check("[B47] 이력 변수가 있는 셸(*MAT_PLASTIC_KINEMATIC — 배응력)을 🔴 로 알린다",
          any("🔴 DTI 원복" in ln and "이력 변수" in ln and "MID 2" in ln for ln in log.splitlines()), log[-1500:])


def b47_hist():
    cube = R.cube_deck(n=2)
    ids = set(R.nodes(cube))
    m24 = "*MAT_PIECEWISE_LINEAR_PLASTICITY\n" + f10(1, "7.85E-09", 210000.0, 0.3, 300.0, 1000.0) + f10(0, 0, 0, 0) + f10(0) + f10(0)
    st = lambda nh, iv=0: ("*INITIAL_STRESS_SOLID\n" + f10(1, 1, nh, 1, iv, 0, 0, 0) + e16(*S6[:5]) + e16(S6[5], 0.01, *[5.0 * k for k in range(1, 4)]))   # noqa: E731
    dyn = lambda s: "*KEYWORD\n" + nb(moved(cube, ids)) + s + "*END\n"   # noqa: E731
    _, rc, log = R.run("b47_h1", {"model.k": cube.replace(R.ELASTIC, m24), "dynain": dyn(st(2))}, DTI)
    check("[B47] 이력 변수 + 방향이 있다고 볼 근거가 없는 재질(024): ⚠️ 로만 알린다",
          rc == 0 and any("⚠️ DTI 원복" in x and "이력 변수" in x for x in log.splitlines())
          and not any("🔴 DTI 원복" in x for x in log.splitlines()), f"rc {rc} " + log[-900:])
    _, rc, log = R.run("b47_h2", {"model.k": cube, "dynain": dyn(st(1, 1))}, DTI)
    check("[B47] 이력 칸이 처음 부피뿐(NHISV 1·IVEFLG 1 — 실제 dynain 꼴): 알림이 없다",
          rc == 0 and "이력 변수(HISV)" not in log and "응력·변형률도 같은 회전" in log, f"rc {rc} " + log[-900:])
    axes = "*INITIAL_STRESS_BEAM\n" + f10(1, 1, 1, 0, 0, 0, 12) + f10(*S6, 0.0) + f10(1, 0, 0, 0, 1) + f10(0, 0, 0, 1) + f10(0, 0)
    d, rc, log = R.run("b47_h3", {"model.k": cube, "dynain": dyn(axes)}, DTI)
    check("[B47] 돌리는 법을 모르는 것(보 국부 축 카드 NAXES 12)은 🔴 로 알린다",
          rc == 0 and any("🔴 DTI 원복" in x and "NAXES 12" in x for x in log.splitlines()), f"rc {rc} " + log[-900:])


def shift_of(text):
    for ln in text.splitlines():
        if ln.startswith("KMM_ORIGIN_SHIFT"):
            return np.array([float(x) for x in ln.split()[1:4]])
    return np.zeros(3)


def b47_chain():
    """두 단계 이상 — 앞 단계에서 돈 만큼이 다음 단계에 겹치거나(두 번 돎) 빠지지 않는다. 움직이지 않은 dynain 으로 이은 체인과 견준다."""
    cube = R.cube_deck(n=2)
    ids = set(R.nodes(cube))
    orig = R.nodes(cube)
    for surf, extra in (("바닥판", ""), ("강체벽", "DropSurface,RigidWall\n")):
        got = {}
        for tag, moves in (("돎", True), ("안돎", False)):
            model, res = cube, []
            for s, roll in enumerate((30, 65, 110), 1):
                # 피치 17° — 맨 아래 절점이 하나라, 바닥판 가운데를 고르는 데 반올림 끝자리가 끼어들지 않는다
                d, rc, _ = R.run(f"b47_ch{s}", {"model.k": model}, R.drop([roll], extra).replace("EulerPitching,0\n", "EulerPitching,17\n"))
                deck, txt = C.runs_of(d, "DropSet.k")[0][1:]
                q = rot((1, 2, -0.5), 25.0 + 40 * s)
                dyn = "*KEYWORD\n" + (nb(moved(deck, ids, q)) if moves else nb(R.nodes(deck))) + STRESS1 + "*END\n"
                _, rc2, log, model = C.dti(f"b47_ch{s}_dti", "DropSet.k", deck, txt, dyn)
                res.append((rc, rc2, deck, model, q))
            got[tag] = res
        ok, why = True, []
        for (rc, rc2, da, ma, q), (_, _, db, mb, _) in zip(got["돎"], got["안돎"]):
            na, n2 = R.nodes(da), R.nodes(db)
            err = max((math.dist(na[n], n2[n]) for n in n2 if n in na), default=9e9) if set(na) == set(n2) else 9e9   # 바닥판 절점까지
            sh = max(math.dist(np.array(R.nodes(ma)[n]) - shift_of(ma), orig[n]) for n in ids)
            sig = close(solid_stress(ma)[0], back(S6, q.T), 2e-5)
            va, vb = ([x for _, b in C.blocks_like(t, "*INITIAL_VELOCITY") + C.blocks_like(t, "*RIGIDWALL") for r in b for x in R.floats(r, 10)]
                      for t in (da, db))
            vel = bool(va) and close(va, vb, 2e-5)
            ok = ok and rc == 0 and rc2 == 0 and err < 2e-5 and sh < 2e-5 and sig and vel
            why.append((rc, rc2, round(err, 6), round(sh, 6), sig, vel))
        check(f"[B47] {surf} 낙하 3단계(30°→65°→110°, 단계마다 65°·105°·145° 돎): 단계마다 덱(바닥 포함)·속도가 안 돈 체인과 같고 원래 좌표 + 옮긴 양",
              ok, why)
    # 낙하 → 충격: 원래 좌표로 적은 LocationX·Y 아래를 친다
    plate = C.PLATE
    pid = set(R.nodes(plate))
    d, _, _ = R.run("b47_dw1", {"model.k": plate}, R.drop([30], ""))
    deck, txt = C.runs_of(d, "DropSet.k")[0][1:]
    _, rc, log, m2 = C.dti("b47_dw1_dti", "DropSet.k", deck, txt, "*KEYWORD\n" + nb(moved(deck, pid)) + "*END\n")
    o = C.dwi_opt("DampingSpring", C.IMPS[0][1]).replace("LocationX,1.5\nLocationY,1.5\n", "LocationX,0.5\nLocationY,1.1\n")
    d, rc2, log = R.run("b47_dw2", {"model.k": m2}, o)
    t = C.runs_of(d, "DropWeightImpactTestSet.k")
    t = t[0][1] if t else ""
    nd = R.nodes(t)
    imp = [v for k, v in nd.items() if k not in pid and v[2] > 0.01]
    c = [(min(v[k] for v in imp) + max(v[k] for v in imp)) / 2 for k in (0, 1)] if imp else [9e9, 9e9]
    want = np.array([0.5, 1.1]) + shift_of(m2)[:2]
    flat = max(abs(nd[n][2]) for n in pid) if pid <= set(nd) else 9e9
    check("[B47] 낙하(바닥판) → 충격: 판이 다시 눕고(z 0) 충격체가 원래 좌표 (0.5, 1.1) + 옮긴 양 위에 선다 — 예전엔 25° 기운 판을 엉뚱한 자리에서 쳤다",
          rc == 0 and rc2 == 0 and flat < 1e-5 and abs(c[0] - want[0]) < 0.02 and abs(c[1] - want[1]) < 0.02, f"rc {rc}/{rc2} z {flat} {c} 바란 것 {want}")


def b47():
    print("[B47] DTI 원복 — 시편 절점 기준 강체 맞춤 + 초기 응력·변형률 회전")
    b47_modes()
    b47_fit()
    b47_cards()
    b47_hist()
    b47_chain()


# ── [B49] DWI 경계 댐퍼 ─────────────────────────────────────────────────────────────────────────────────────────────
def dwi(tag, model, x, y, extra="", imp=None, mode="DampingSpring"):
    """충격 덱 하나 — (rc, 로그, [위치마다 DropWeightImpactTestSet.k])."""
    o = C.dwi_opt(mode, imp or C.IMPS[0][1], extra).replace("LocationX,1.5\nLocationY,1.5\n", f"LocationX,{x}\nLocationY,{y}\n")
    if "," in str(x):   # 위치가 여럿이면 위치별 값도 그 수만큼
        n = str(x).count(",") + 1
        o = "\n".join(",".join([k] + [v] * n) if k in ("Height", "InitialVelocityX", "InitialVelocityY", "InitialVelocityZ") else ln
                      for ln in o.splitlines() for k, _, v in [ln.partition(",")]) + "\n"
    d, rc, log = R.run(tag, {"model.k": model}, o)
    return rc, log, [t for _, t, _ in C.runs_of(d, "DropWeightImpactTestSet.k")]


def bodies(t):
    """{EID: 절점들} — 셸·솔리드(시편 번호만 쓰려고 부르는 쪽이 거른다)."""
    return {(kw, e): [n for n in v[0][1] if n] for kw in ("*ELEMENT_SHELL", "*ELEMENT_SOLID") for e, v in R.elements(t, kw).items() if e > 0}


def dampers(t):
    """댐퍼 보의 (경계 절점, 고정 끝 절점) 목록."""
    return [(v[0][1][0], v[0][1][1]) for e, v in sorted(R.elements(t, "*ELEMENT_BEAM").items()) if e > 0]


def cut_nodes(model, t):
    """잘라 낸 경계의 정답 — 입력 덱 요소 가운데 출력에 없는 것과 남은 것이 함께 쓰는 절점. 반환: (정답 절점, 지운 요소 수)."""
    a, b = bodies(model), bodies(t)
    kept, gone = {n for e in a if e in b for n in a[e]}, {n for e in a if e not in b for n in a[e]}
    return kept & gone, len([e for e in a if e not in b])


DAMP = "DimensionDamper,0.1,0.1,1.0\nYoungsModulusDamper,1000\n"


def b49():
    print("[B49] DampingSpring — 댐퍼 보는 잘라 낸 경계에만, 절점마다 하나")
    # 손셈 — 3×3 판, 가운데, 공 0.6: 구석 요소 넷이 잘리고 남은 다섯(더하기 꼴)과 함께 쓰는 절점은 판 네 모서리 끝을 뺀 12개
    rc, log, ts = dwi("b49_plate", C.PLATE, 1.5, 1.5, DAMP + "BoundaryDistance,0.6\n")
    t = ts[0] if ts else ""
    d = dampers(t)
    want, n = cut_nodes(C.PLATE, t)
    check("[B49] 3×3 판·공 0.6: 잘린 요소 4, 댐퍼는 손셈 12절점에 하나씩(예전엔 요소마다 겹쳐 20개)",
          rc == 0 and n == 4 and want == set(range(1, 17)) - {1, 4, 13, 16} and sorted(a for a, _ in d) == sorted(want), f"rc {rc} 자름 {n} 댐퍼 {d}")
    sec = [R.floats(x, 10)[:4] for _, b in R.kw_blocks(t, "*SECTION_BEAM_TITLE") + R.kw_blocks(t, "*SECTION_BEAM") for x in b[-1:]]
    check("[B49] 댐퍼 하나는 적은 단면(0.1×0.1) 그대로 — 축 강성 E·폭·높이/길이 = 10, 경계 합 12×10 = 120(예전 20×10 = 200), 로그에 개수·강성",
          [0.1] * 4 in sec and "절점 12개에 댐퍼 보를 하나씩" in log and "= 10(" in log and "겹쳐 20개였다" in log, f"{sec} " + log[-600:])
    nd = R.nodes(t)
    c = np.array([1.5, 1.5, 0.0])
    ok = all(a in nd and b in nd and np.allclose(np.array(nd[b]) - nd[a], (np.array(nd[a]) - c) / np.linalg.norm(np.array(nd[a]) - c), atol=2e-6) for a, b in d)
    check("[B49] 댐퍼 방향·길이는 예전 그대로(충격점에서 바깥쪽, 길이 1)", bool(d) and ok, d)
    sets = [{n for x in b[2 if kw.endswith("_TITLE") else 1:] for n in R.ints(x, 10)} for kw, b in C.blocks_like(t, "*SET_NODE")]
    spc = R.try_(lambda: [R.ints(b[-1], 10)[0] for _, b in C.blocks_like(t, "*BOUNDARY_SPC_SET")], [])
    check("[B49] 고정 끝 셋(SPC)은 댐퍼 바깥 끝 12개", len(spc) == 1 and any(s - {0} == {b for _, b in d} for s in sets), f"{spc} {sets}")
    # 자르지 않은 판 — 공 1.2 는 구석 요소에도 닿아 아무것도 지우지 않는다. 예전엔 둘레 절점을 고정 끝에 묶었다
    rc, log, ts = dwi("b49_uncut", C.PLATE, 1.5, 1.5, DAMP + "BoundaryDistance,1.2\n")
    t = ts[0] if ts else ""
    check("[B49] 공이 판 모든 요소에 닿아 자르지 않음(공 1.2, 둘레 절점은 공 밖): 댐퍼·절점 셋·SPC 가 없다(예전엔 자르지 않은 둘레를 묶었다)",
          rc == 0 and cut_nodes(C.PLATE, t) == (set(), 0) and dampers(t) == [] and not C.blocks_like(t, "*BOUNDARY_SPC_SET")
          and not C.blocks_like(t, "*SET_NODE"), f"rc {rc} {dampers(t)}")
    # 솔리드 판 가장자리 — 판 둘레(x = 0)에는 달지 않고 자른 면에만
    block = F3.hexblock(5, 5)
    rc, log, ts = dwi("b49_block", block, 0.5, 2.5, DAMP + "BoundaryDistance,1.6\n")
    t = ts[0] if ts else ""
    want, n = cut_nodes(block, t)
    d = [a for a, _ in dampers(t)]
    kept = {m for e, v in bodies(t).items() if e in bodies(block) for m in v}
    free = {m for m in kept - want if math.dist(R.nodes(block)[m], (0.5, 2.5, 1.0)) > 1.6}
    check("[B49] 5×5 솔리드 판 가장자리 가까이(0.5, 2.5)·공 1.6: 댐퍼는 자른 면 절점에 하나씩, 공 밖이어도 자르지 않은 절점에는 없다",
          rc == 0 and 0 < n < 25 and bool(free) and len(d) == len(set(d)) and set(d) == want, f"rc {rc} 자름 {n} 댐퍼 {sorted(d)} 정답 {sorted(want)} 둘레 {free}")
    # 파트 경계에서 잘린다 — 남은 파트와 지운 파트가 함께 쓰는 절점(파트마다 따로 세면 놓친다). 가장자리 질량 요소는 경계가 아니다
    two = (C.PLATE.replace(C.QUADS, "".join(ln[:8] + f"{2:8d}" + ln[16:] + "\n" if k % 3 == 2 else ln + "\n" for k, ln in enumerate(C.QUADS.splitlines())))
           .replace("*END\n", R.part(2, 1, 1, "right") + "*ELEMENT_MASS\n" + f"{900:8d}{1:8d}{1e-6:16.6e}\n" + "*END\n"))
    rc, log, ts = dwi("b49_two", two, 0.5, 1.5, DAMP + "BoundaryDistance,1.4\n")
    t = ts[0] if ts else ""
    d = sorted(a for a, _ in dampers(t))
    check("[B49] 옆 파트가 통째로 잘림(x ≥ 2) + 판 구석 질량 요소: 두 파트가 함께 쓰는 절점 3·7·11·15 에만 하나씩",
          rc == 0 and cut_nodes(two, t) == ({3, 7, 11, 15}, 3) and d == [3, 7, 11, 15], f"rc {rc} {cut_nodes(two, t)} {d}")
    # 충격점 둘 — 둘째 덱은 그 자리 하나만 친 덱과 같은 댐퍼
    rc, _, ts = dwi("b49_multi", C.PLATE, "1.5,0.5", "1.5,0.5", DAMP + "BoundaryDistance,0.6\n")
    rc1, _, t1 = dwi("b49_one", C.PLATE, 0.5, 0.5, DAMP + "BoundaryDistance,0.6\n")
    got = sorted(sorted(a for a, _ in dampers(t)) for t in ts)
    ref = sorted([sorted(set(range(1, 17)) - {1, 4, 13, 16}), sorted(a for a, _ in dampers(t1[0]))]) if t1 else []
    check("[B49] 충격점 둘: 위치마다 그 자리의 잘라 낸 경계에 하나씩(둘째 위치가 하나만 친 덱과 같다)",
          rc == 0 and rc1 == 0 and got == ref and all(len(set(g)) == len(g) for g in got), f"rc {rc}/{rc1} {got} {ref}")


# ── [B50] DWI 충격체 높이 ───────────────────────────────────────────────────────────────────────────────────────────
def low_high(t, spec):
    """충격체(시편 spec 의 절점이 아니고 시편보다 위에 선 사면체 파트)의 [(맨 아래 z, 맨 위 z)] — 파트마다, 낮은 것부터."""
    nd, out = R.nodes(t), {}
    for e, v in R.elements(t).items():
        pid, ns = v[0]
        if e > 0 and len(set(ns)) == 4 and not set(ns) & spec:
            out.setdefault(pid, set()).update(nd[n][2] for n in ns)
    return sorted((min(z), max(z)) for z in out.values())


def b50_part(model, pid, x3="1X1"):
    o = C.dwi_opt("Part", C.IMPS[0][1], f"PartIDs,{pid}\nLocationMode,{x3}\n")
    d, rc, log = R.run("b50_part", {"model.k": model}, o)
    return rc, log, [t for _, t, _ in C.runs_of(d, "DropWeightImpactTestSet.k")]


def b50():
    print("[B50] DWI 충격체를 충격 위치에서 시편에 처음 닿는 높이에 놓는다(구 반지름 0.5, 틈 0.05)")
    spec = lambda m: set(R.nodes(m))   # noqa: E731

    def bottom(ts, m, k=0):
        lh = low_high(ts[k], spec(m)) if len(ts) > k else []
        return lh[0][0] if lh else None
    is_ = lambda v, w, tol=2e-4: v is not None and abs(v - w) <= tol   # noqa: E731
    bump = F4.BUMP   # 3×3 판(z 0, 0..3) + 구석 위 높이 2 의 기둥(파트 3, x·y 2.6..3.0)
    cyl5 = "ImpactorType,Cylinder\nImpactorDimension,0.2,0.3,0.1,0.5,0.8\n"   # 앞면 0.2, 외곽 0.3·높이 0.1, 뒤 단 반지름 0.8(필렛 0.245)
    # 평평한 판·가장 높은 면 — 예전 자리 그대로
    rc, log, ts = dwi("b50_flat", C.PLATE, 1.5, 1.5)
    check("[B50] 평평한 판(가장 높은 면): 구 맨 아래 = 판 + 0.05(예전 그대로), 알림 없음", rc == 0 and is_(bottom(ts, C.PLATE), 0.05) and "처음 닿는 높이" not in log,
          f"rc {rc} {bottom(ts, C.PLATE)} " + log[-500:])
    rc, log, ts = dwi("b50_top", bump, 2.8, 2.8)
    check("[B50] 높은 기둥 윗면(가장 높은 면)을 친다: 구 맨 아래 2.05(예전 그대로)", rc == 0 and is_(bottom(ts, bump), 2.05), f"rc {rc} {bottom(ts, bump)}")
    # 옆에 높은 파트 — 세 생성 방식
    for mode, bd in (("DampingSpring", ""), ("DampingSpring", "BoundaryDistance,0.6\n"), ("OutsideRigidElement", "BoundaryDistance,0.6\n"),
                     ("OutsideRigidPart", "BoundaryDistance,0.6\n")):
        rc, log, ts = dwi("b50_low", bump, 1.5, 1.5, bd, mode=mode)
        check(f"[B50] {mode}{'(공 0.6)' if bd else ''} 판 가운데, 1.56 떨어진 곳에 높이 2 의 기둥: 구 맨 아래 0.05(예전 2.05 — 2.0 을 더 떨어졌다)",
              rc == 0 and is_(bottom(ts, bump), 0.05) and "처음 닿는 높이 z 0" in log, f"rc {rc} {bottom(ts, bump)} " + log[-600:])
    rc, log, ts = b50_part(bump, 1)
    check("[B50] GenerationMode,Part 판 가운데: 구 맨 아래 0.05", rc == 0 and is_(bottom(ts, bump), 0.05), f"rc {rc} {bottom(ts, bump)} " + log[-600:])
    # 기둥이 구 발자국 안 — 축에서 기둥까지 0.3, 구가 기둥 모서리에 먼저 닿는 높이 2 − (0.5 − √(0.5² − 0.3²)) = 1.9
    rc, log, ts = dwi("b50_near", bump, 2.3, 2.8)
    lh = low_high(ts[0], spec(bump))[0] if ts else (9e9, 9e9)
    zc = (lh[0] + lh[1]) / 2
    gap = math.hypot(0.3, zc - 2.0) - 0.5
    check("[B50] 기둥이 발자국 안(축에서 0.3): 구 맨 아래 1.95(닫힌 식 1.9 + 틈), 기둥과 겹치지 않는다(가장 가까운 거리 > 0), ⚠️ 로 알린다",
          rc == 0 and is_(lh[0], 1.95) and 0.0 < gap <= 0.05 and any("⚠️" in x and "옆의 높은 파트 3" in x for x in log.splitlines()),
          f"rc {rc} {lh} 거리 {gap} " + log[-600:])
    # 기운 판 z = 0.5·x — 구는 축 옆에서 먼저 닿는다: 0.75 + 0.5·(√1.25 − 1)
    rc, log, ts = dwi("b50_tilt", F4.TILT, 1.5, 1.5)
    z = 0.75 + 0.5 * (math.sqrt(1.25) - 1)
    lh = low_high(ts[0], spec(F4.TILT))[0] if ts else (9e9, 9e9)
    check("[B50] 기운 판(z = 0.5·x) 가운데: 구 맨 아래 = 0.75 + r(√1.25 − 1) + 0.05(예전 1.55), 판까지 수직 거리 = 0.05/√1.25, 같은 파트라 ⚠️ 없음",
          rc == 0 and is_(lh[0], z + 0.05) and is_(((lh[0] + lh[1]) / 2 - 0.75) / math.sqrt(1.25) - 0.5, 0.05 / math.sqrt(1.25))
          and "옆의 높은 파트" not in log, f"rc {rc} {lh} 바란 것 {z + 0.05} " + log[-600:])
    # 원통 — 앞면(반지름 0.2)은 기둥을 비켜 가지만 뒤 단(0.8)이 기둥에 먼저 닿는다. 앞 단 높이보다 낮은 턱은 뒤 단 아래로 지나간다
    rc, log, ts = dwi("b50_cyl", bump, 2.1, 2.8, imp=cyl5)
    check("[B50] 원통 뒤 단(반지름 0.8, 앞 단 높이 0.1)이 축에서 0.5 떨어진 기둥(높이 2)에 먼저 닿는다: 앞면 2 − 0.1 + 0.05 = 1.95",
          rc == 0 and is_(bottom(ts, bump), 1.95) and "옆의 높은 파트 3" in log, f"rc {rc} {bottom(ts, bump)} " + log[-600:])
    curb = C.PLATE.replace("*END\n", F4.bump(2.6, 2.6, 0.08) + "*END\n")
    rc, log, ts = dwi("b50_curb", curb, 2.1, 2.8, imp=cyl5)
    check("[B50] 같은 자리의 턱이 앞 단 높이보다 낮으면(0.08): 앞면이 판에 처음 닿는다(0.05)", rc == 0 and is_(bottom(ts, curb), 0.05),
          f"rc {rc} {bottom(ts, curb)} " + log[-600:])
    rc, log, ts = dwi("b50_cyl_low", bump, 1.2, 1.2, imp=C.IMPS[1][1])
    lh = low_high(ts[0], spec(bump)) if ts else []
    check("[B50] 3단 원통이 판 가운데: 앞면 0.05, 가운데 단·뒤 단은 앞 단 높이(0.2)·가운데 단 높이(0.2)만큼 위 그대로",
          rc == 0 and len(lh) == 3 and is_(lh[0][0], 0.05) and is_(lh[1][0], 0.25) and is_(lh[2][0], 0.45), f"rc {rc} {lh} " + log[-600:])
    # 시편 밖 — 예전처럼 맨 위
    rc, log, ts = dwi("b50_out", bump, 10.0, 10.0)
    check("[B50] 내려오는 길에 시편이 없는 위치(10, 10): 예전처럼 모델 맨 위 2.05 + ⚠️", rc == 0 and is_(bottom(ts, bump), 2.05)
          and any("⚠️" in x and "시편이 없다" in x for x in log.splitlines()), f"rc {rc} {bottom(ts, bump)} " + log[-600:])
    # 위치 셋(Fast DOE) — 위치마다 따로
    rc, log, ts = dwi("b50_multi", bump, "1.5,2.8,2.3", "1.5,2.8,2.8")
    got = sorted(bottom(ts, bump, k) or 9e9 for k in range(len(ts)))
    check("[B50] 위치 셋(가운데·기둥 위·기둥 옆): 0.05·2.05·1.95", rc == 0 and len(got) == 3 and all(is_(a, b) for a, b in zip(got, (0.05, 1.95, 2.05))),
          f"rc {rc} {got}")


def a304():
    print("[A304] TRANSFORM — 초기 응력·변형률도 같은 회전·거울로")
    s = [tuple(round(x * k, 6) for x in S6) for k in (1.0, 1.1, 1.3)]
    ez = tuple(round(x * 1e-3, 6) for x in S6)
    st = ("*INITIAL_STRESS_SOLID\n" + f10(1, 1, 0, 0, 0, 0, 0, 0) + f10(*s[0], 0.01) + f10(2, 1, 0, 1, 0, 0, 0, 0) + e16(*s[1][:5]) + e16(s[1][5], 0.0123, 0.0, 0.0, 0.0)
          + "*INITIAL_STRESS_SHELL\n" + f10(11, 1, 1, 0, 0, 0, 0, 0) + f10(0.5, *s[2], 0.02) + "*INITIAL_STRAIN_SHELL\n" + f10(11, 0, 0, 0, 0) + f10(*ez) + f10(*ez)
          + "*INITIAL_VELOCITY_NODE\n" + f10(1, 100.0, 0.0, 0.0))
    deck = TT.replace("*END\n", st + "*END\n")
    P = np.array([p for _, p in sorted(R.nodes(deck).items())])
    six = lambda out, kw, k, a=0: (R.try_(lambda: R.floats([r for _, b in R.kw_blocks(out, kw) for r in b][k], 10)[a:a + 6], []) or [])   # noqa: E731
    outs = {}
    for name, opt in (("z 90°", "Rotation,0,0,90"), ("10°·20°·30°", "Rotation,10,20,30"), ("벡터 → 벡터", "VectorToVectorRotation,1,0,0,1,1,1"), ("거울 XY", "Mirror,XY"),
                      ("거울 YZ", "Mirror,YZ"), ("거울 XZ 뒤 회전, 배율·이동", "Mirror,XZ\n*Scale,2,2,2\n*Rotation,0,40,0\n*Translation,1,2,3")):
        d, rc, log = R.run("a304", {"model.k": deck}, "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n*" + opt + "\n**EndTransform\n*End\n")
        out = R.read(d, "model_trans.k")
        outs[name] = (out, log)
        Q = np.array([p for _, p in sorted(R.nodes(out).items())])
        if Q.shape != P.shape:
            check(f"[A304] {name}: 출력 덱", False, f"rc {rc} " + log[-900:])
            continue
        M = np.linalg.lstsq(P - P.mean(axis=0), Q - Q.mean(axis=0), rcond=None)[0].T   # 출력 절점에서 구한 선형 변환
        M /= abs(np.linalg.det(M)) ** (1 / 3)                                          # 배율은 응력에 들지 않는다
        got = [solid_stress(out)[0], six(out, "*INITIAL_STRESS_SHELL", 1, 1), six(out, "*INITIAL_STRAIN_SHELL", 1), six(out, "*INITIAL_STRAIN_SHELL", 2)]
        want = [back(v, M) for v in (s[0], s[2], ez, ez)]
        check(f"[A304] {name}: 솔리드·셸 응력과 셸 변형률 = M·σ·Mᵀ(M 은 출력 절점에서)",
              rc == 0 and R.no_tb(log) and all(close(g, w, t) for g, w, t in zip(got, want, (2e-4, 2e-4, 2e-7, 2e-7))), f"rc {rc} {got} 바란 것 {want} " + log[-700:])
        check(f"[A304] {name}: 로그가 무엇을 돌렸는지 적고, 속도는 못 돌린 것으로 세지 않는다", "TRANSFORM: 전체 좌표계 응력·변형률도" in log and "🔴 TRANSFORM" not in log, log[-900:])
    check("[A304] 거울이면 면 안 적분점이 여럿인 요소의 차례를 ⚠️ 로 알리고, 회전이면 알리지 않는다",
          "⚠️ TRANSFORM 거울" in outs["거울 XY"][1] and "⚠️ TRANSFORM 거울" not in outs["z 90°"][1], outs["거울 XY"][1][-500:])
    d, rc, log = R.run("a304_t", {"model.k": deck}, "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n*Translation,1,2,3\n**EndTransform\n*End\n")
    out = R.read(d, "model_trans.k")
    check("[A304] 지킴: 이동만 하면 응력 글이 그대로고 알림도 없다", rc == 0 and close(solid_stress(out)[0], s[0], 1e-9) and "응력·변형률도" not in log
          and [b for _, b in R.kw_blocks(out, "*INITIAL_STRESS_SHELL")] == [b for _, b in R.kw_blocks(deck, "*INITIAL_STRESS_SHELL")], f"rc {rc} " + log[-500:])


def main():
    only = {a.lower() for a in sys.argv[1:]}
    for name, fn in (("b47", b47), ("b49", b49), ("b50", b50), ("a304", a304)):
        if not only or name in only:
            fn()
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)}건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
