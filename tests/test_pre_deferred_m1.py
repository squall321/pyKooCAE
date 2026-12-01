#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M1(KMM 모드가 원문 좌표 카드를 따라 옮기기)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M1.

  [A22] 처방 운동 카드 3(DOF 9·10·11 회전축이 지나는 점 OFFSET1·OFFSET2)이 TRANSFORM 회전·거울과 파트만 옮기는 모드
        (PART_TRANSLATE·TRANSLATION_DOE·PART_LOCATION_DOE)를 따라가지 못해 🔴 종료 코드 3 이었다 → 90° 배수 회전·좌표 평면 거울은
        축(DOF)·점(OFFSET)·돌림 방향(SF 부호)을 옮기고, 파트 이동은 그 파트에 걸린 조건의 점을 같이 옮긴다. 90° 배수가 아닌 회전은
        축이 전역 축에 평행하지 않아 예전처럼 🔴 종료 코드 3
  [A21] TRANSFORM 이 절점·*DEFINE_COORDINATE_SYSTEM 점만 옮기고 원문 좌표 카드(*DEFINE_BOX(_LOCAL)·*DEFINE_VECTOR·
        *DEFINE_COORDINATE_VECTOR·*DEFINE_SD_ORIENTATION·강체벽·*INITIAL_VELOCITY_GENERATION·*DATABASE_CROSS_SECTION_PLANE·*_INERTIA)는
        알림만 냈다 → 단계를 모은 아핀 변환으로 R16 뜻대로(점·방향·속도·돌림·길이·텐서) 옮긴다. 회전 뒤 축에 나란하지 않은 전역 상자는
        *DEFINE_BOX_LOCAL 로 바꾸고, 축마다 다른 배율에서 뜻이 갈리는 카드와 변형 키워드는 덱 그대로 + ⚠️
  [A28] MIRROR 가 원문 *ELEMENT_TSHELL 줄 밖의 원문 요소 키워드는 알리기만 해 미러 뒤 요소가 뒤집혔다(자코비안 음수·법선 반대) →
        표준 카드와 같은 8절점 솔리드(*ELEMENT_SOLID_TET4TOTET10·H8TOH20/27/64 — LS-DYNA 퇴화 꼴 유지)와 3·4절점 셸(THICKNESS·MCID·
        OFFSET·DOF·SHL4_TO_SHL8 — 두께·DOF 절점은 절점을 따라간다)의 절점 차례를 뒤집는다. 재질 각도(BETA·COMPOSITE)·방향 벡터
        (ORTHO)·고차 요소는 예전처럼 ⚠️
  [A33] PART_EXCHANGE 의 *PIDS(여러 파트)는 정렬 격자 변환에만 쓰이고 단면·재료 교체는 *PID 하나에만 했다 → *PIDS 파트(ALL = 모든
        파트, *PID 와 같이 주면 합친 파트)에도 단면·재료를 바꾼다. 덱에 없는 번호는 ⚠️ 로 알리고 건너뛴다

실행: venv312/bin/python tests/test_pre_deferred_m1.py [a22 …] (KMM 열 번 안팎, 몇 분 — 이름을 주면 그 묶음만)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def rows(text, kw):
    """정확히 kw 인 블록마다 데이터 줄(주석 뺌, 빈 줄은 남기되 블록 끝 빈 줄은 뗀다)."""
    out, cur = [], None
    for ln in text.splitlines() + ["*"]:
        if ln.startswith("*"):
            while cur and not cur[-1].strip():
                cur.pop()
            cur = None
            if ln.split()[0].upper() == kw:
                cur = []
                out.append(cur)
            continue
        if cur is not None and not ln.startswith("$"):
            cur.append(ln.rstrip())
    return out


def opt(mode, block):
    return f"*Inputfile\nmodel.k\n*Mode\n{mode},1\n{block}*End\n"


def trans(*lines):
    return opt("TRANSFORM", "**Transform,1\n" + "".join(l + "\n" for l in lines) + "**EndTransform\n")


CURVE7 = "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{1.0:>20}\n"   # 점 카드는 20칸 두 칸


# ── A22 처방 운동 카드 3 을 회전·거울·파트 이동에 맞춰 ─────────────────────────────────────────────────────────────────
def pm_conds(text, kws=(("*BOUNDARY_PRESCRIBED_MOTION_NODE", 0), ("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID", 1))):
    """처방 운동 조건 → {절점(또는 셋): (DOF, SF, OFFSET1, OFFSET2)} — 여러 개 블록(카드 1·카드 3 짝)과 _ID 블록(ID·카드 1·카드 3)."""
    out = {}
    for kw, lead in kws:
        for b in rows(text, kw):
            k = lead
            while k + 1 < len(b):
                c1 = R.try_(lambda: R.ints(b[k][:40], 10), [])
                sf = R.try_(lambda: R.floats(b[k][40:50], 10)[0], None)
                c3 = R.try_(lambda: R.floats(b[k + 1][:20], 10), [])
                if len(c1) >= 2 and len(c3) == 2:
                    out[c1[0]] = (c1[1], sf, c3[0], c3[1])
                k += 2 + lead
    return out


def same(got, want):
    return got is not None and want is not None and got[0] == want[0] and all(R.near(g, w) or abs(g - w) < 1e-12 for g, w in zip(got[1:], want[1:]))


def red_axis(log):
    """회전축(카드 3)을 옮길 수 없다는 🔴 줄이 있나 — 옮긴 알림(「같이 옮겼다」)은 세지 않는다."""
    return any("🔴" in ln and "회전축" in ln for ln in log.splitlines())


# 절점 7(1,1,1) DOF 9 축 (y, z) = (0.5, 0.25) · 절점 6(1,0,1) DOF -10(반지름 방향 허용) 축 (z, x) = (0.25, 0.5), SF 2 ·
# _ID 71 절점 5(0,0,1) DOF 11 축 (x, y) = (0.5, 0.25)
PM3 = ("*BOUNDARY_PRESCRIBED_MOTION_NODE\n" + f10(7, 9, 0, 7, 1.0) + f10(0.5, 0.25) + f10(6, -10, 0, 7, 2.0) + f10(0.25, 0.5)
       + "*BOUNDARY_PRESCRIBED_MOTION_NODE_ID\n" + f10(71).rstrip() + "axis\n" + f10(5, 11, 0, 7, 1.0) + f10(0.5, 0.25) + CURVE7)
# Z 축 90° 회전(x→y, y→−x): DOF 9 → 10 (점 (·,0.5,0.25) → (−0.5,·,0.25)), DOF −10 → −9 이고 축이 −x 로 가 돌림 방향이 바뀐다(SF −2),
# DOF 11 은 그대로 축 점 (0.5,0.25) → (−0.25,0.5)
ROTZ90 = {7: (10, 1.0, 0.25, -0.5), 6: (-9, -2.0, 0.5, 0.25), 5: (11, 1.0, -0.25, 0.5)}
# XY 평면 거울(z→−z, det −1): 돌림 방향은 유사 벡터라 평면 안 축(x·y)은 뒤집히고(SF 부호) 평면에 수직인 축(z)은 그대로
MIRXY = {7: (9, -1.0, 0.5, -0.25), 6: (-10, -2.0, -0.25, 0.5), 5: (11, 1.0, 0.5, 0.25)}


def a22():
    print("[A22] 처방 운동 카드 3 — 90° 배수 회전·거울은 축·점·돌림 방향을, 파트 이동은 점을 옮긴다")
    for tag, lines, want in (("rotz90", ("Rotation,0,0,90",), ROTZ90), ("vrot", ("VectorRotation,0,1,0",), ROTZ90),
                             ("mirxy", ("Mirror,XY",), MIRXY)):
        d, rc, log = R.run("m1_a22_" + tag, {"model.k": R.cube_deck(PM3)}, trans(*lines))
        got = pm_conds(R.read(d, "model_trans.k"))
        check(f"[A22] TRANSFORM {lines[0]}: rc 0·🔴 없음(예전 종료 코드 3)", rc == 0 and not red_axis(log) and R.no_tb(log),
              f"rc={rc} " + log[-300:])
        for nid in (7, 6, 5):
            check(f"[A22] TRANSFORM {lines[0]}: 절점 {nid} (DOF, SF, OFFSET1, OFFSET2) = {want[nid]}", same(got.get(nid), want[nid]),
                  f"{got.get(nid)}")
    # 90° 배수가 아닌 회전 — 축이 전역 축에 평행하지 않다 → 예전처럼 🔴 종료 코드 3, 카드는 덱 그대로
    d, rc, log = R.run("m1_a22_rot30", {"model.k": R.cube_deck(PM3)}, trans("Rotation,0,0,30"))
    got = pm_conds(R.read(d, "model_trans.k"))
    check("[A22] TRANSFORM Rotation,0,0,30: 🔴 회전축을 옮길 수 없다, 종료 코드 3, 카드 3 은 덱 그대로",
          rc == 3 and red_axis(log) and same(got.get(7), (9, 1.0, 0.5, 0.25)), f"rc={rc} {got.get(7)} " + log[-300:])
    # 90° 회전 둘을 이어서(X 90° 다음 Z 90°) — 차례대로 쌓인다: DOF 9(x 축) → X 90° 는 그대로(점 (0.5,0.25) → (−0.25,0.5))
    # → Z 90° 로 DOF 10, 점 (·,−0.25,0.5) → (0.25,·,0.5) 의 (z, x) = (0.5, 0.25)
    d, rc, log = R.run("m1_a22_two", {"model.k": R.cube_deck(PM3)}, trans("Rotation,90,0,0", "Rotation,0,0,90"))
    got = pm_conds(R.read(d, "model_trans.k"))
    check("[A22] TRANSFORM Rotation X 90° → Z 90°: 절점 7 = (10, 1.0, 0.5, 0.25)", rc == 0 and same(got.get(7), (10, 1.0, 0.5, 0.25)),
          f"rc={rc} {got.get(7)} " + log[-300:])

    # 파트만 옮기는 모드 — 파트 1(절점 1~8)·파트 2(9~16), 절점 7 DOF 11 축 (x, y) = (0.5, 0.5)
    two = ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1) + R.part(2)
           + R.SOLID1 + R.ELASTIC + "*BOUNDARY_PRESCRIBED_MOTION_NODE\n" + f10(7, 11, 0, 7, 1.0) + f10(0.5, 0.5) + CURVE7 + "*END\n")
    pt = lambda pid: opt("PART_TRANSLATE", f"**PartTranslate,1\nTranslate,{pid},30,100,7\n**EndPartTranslate\n")
    d, rc, log = R.run("m1_a22_pt1", {"model.k": two}, pt(1))
    got = pm_conds(R.read(d, "model_trans.k") or R.read(d, "model_pt.k"))
    outs = sorted(p.name for p in Path(d).glob("model_*.k"))
    check("[A22] PART_TRANSLATE 파트 1(절점 7 이 든 파트) (30,100,7): rc 0·🔴 없음, 카드 3 점 (x, y) = (30.5, 100.5)",
          rc == 0 and not red_axis(log) and same(got.get(7), (11, 1.0, 30.5, 100.5)), f"rc={rc} {outs} {got.get(7)} " + log[-300:])
    d, rc, log = R.run("m1_a22_pt2", {"model.k": two}, pt(2))
    got = pm_conds(R.read(d, "model_trans.k") or R.read(d, "model_pt.k"))
    check("[A22] PART_TRANSLATE 파트 2(조건 없음): rc 0, 카드 3 은 덱 그대로", rc == 0 and same(got.get(7), (11, 1.0, 0.5, 0.5)),
          f"rc={rc} {got.get(7)} " + log[-300:])
    # TRANSLATION_DOE 두 표본(Fast 경로) — 표본마다 점이 그 표본 이동을 따른다(앞 표본 이동이 쌓이지 않는다)
    tdoe = opt("TRANSLATION_DOE", "**Translation_DOE,1\nTranslationX,1,0.0,30.0\nTranslationY,1,0.0,100.0\nTranslationZ,1,0.0,7.0\n**End\n")
    d, rc, log = R.run("m1_a22_tdoe", {"model.k": two}, tdoe)
    outs = [R.read(d, f"model_TranslationDOE_{i}.k") for i in (0, 1)]
    got = [pm_conds(t).get(7) for t in outs]
    nd = [R.nodes(t).get(7) for t in outs]
    check("[A22] TRANSLATION_DOE 두 표본: rc 0·🔴 없음, 카드 3 점 = 표본 0 (0.5, 0.5)·표본 1 (30.5, 100.5)",
          rc == 0 and not red_axis(log) and same(got[0], (11, 1.0, 0.5, 0.5)) and same(got[1], (11, 1.0, 30.5, 100.5)),
          f"rc={rc} {got} " + log[-300:])
    check("[A22] TRANSLATION_DOE 두 표본: 절점 7 도 같이 움직였다(표본 1 = (31, 101, 8))",
          nd[0] == (1.0, 1.0, 1.0) and nd[1] is not None and all(abs(a - b) < 1e-6 for a, b in zip(nd[1], (31.0, 101.0, 8.0))), f"{nd}")
    # PART_LOCATION_DOE(XY 평면 표본 둘) — 표본마다 점이 절점 7 의 이동(dx, dy)만큼
    pld = opt("PART_LOCATION_DOE", "**PartLocationDOE,1\n*PIDs,1\n*dx,0.5\n*dy,0.5\n*nx,10\n*ny,10\n*MaskPID,0\n*Dilation,1\n"
              "*Sampling,LatinHypercube,2\n**EndPartLocationDOE\n")
    d, rc, log = R.run("m1_a22_pld", {"model.k": two}, pld)
    outs = [p.read_text(errors="replace") for p in sorted(Path(d).glob("model_DX_*.k"))]
    ok = len(outs) == 2
    det = []
    for t in outs:
        n7, c = R.nodes(t).get(7), pm_conds(t).get(7)
        det.append((n7, c))
        ok = ok and n7 is not None and c is not None and same(c, (11, 1.0, 0.5 + n7[0] - 1.0, 0.5 + n7[1] - 1.0)) and (n7[0], n7[1]) != (1.0, 1.0)
    check("[A22] PART_LOCATION_DOE 두 표본: rc 0·🔴 없음, 카드 3 점 = (0.5, 0.5) + 절점 7 이동", rc == 0 and not red_axis(log) and ok,
          f"rc={rc} {det} " + log[-300:])


# ── A21 TRANSFORM 이 원문 좌표 카드도 옮긴다 ───────────────────────────────────────────────────────────────────────────
# 상자 1(전역, x 0~1·y 0~2·z 0~3) · 국부 상자 2(크기 x ±1·y ±2·z −1~3, 국부 축 = 전역, 원점 (5,6,7)) · 벡터 3(+x) · 국부 좌표계 4(전역 축) ·
# 스프링 방향 5(+z) · 강체벽(꼬리 (−1,0,0)·머리 원점 — 법선 +x, OFFSET 0.5) · IVG(중심 (0.5,0.5,0.5), 속도 (2,0,−3), 회전축 +x, OMEGA 10) ·
# 자름면(꼬리 (0,0,0.5)·머리 (0,0,1)·모서리 머리 (1,0,0.5), LENL 2·LENM 3) · 절점 강체 50(중심 (0.5,0.5,0), 텐서·속도 있음)·51(NODEID 5)
COORD = ("*DEFINE_BOX\n" + f10(1, 0.0, 1.0, 0.0, 2.0, 0.0, 3.0)
         + "*DEFINE_BOX_LOCAL\n" + f10(2, -1.0, 1.0, -2.0, 2.0, -1.0, 3.0) + f10(1.0, 0.0, 0.0, 0.0, 1.0, 0.0) + f10(5.0, 6.0, 7.0)
         + "*DEFINE_VECTOR\n" + f10(3, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0)
         + "*DEFINE_COORDINATE_VECTOR\n" + f10(4, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0)
         + "*DEFINE_SD_ORIENTATION\n" + f10(5, 0, 0.0, 0.0, 1.0)
         + "*RIGIDWALL_PLANAR\n" + f10(0, 0, 0, 0.5) + f10(-1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
         + "*INITIAL_VELOCITY_GENERATION\n" + f10(1, 2, 10.0, 2.0, 0.0, -3.0, 0, 0) + f10(0.5, 0.5, 0.5, 1.0, 0.0, 0.0, 0, 0)
         + "*DATABASE_CROSS_SECTION_PLANE\n" + f10(0, 0.0, 0.0, 0.5, 0.0, 0.0, 1.0, 0.0) + f10(1.0, 0.0, 0.5, 2.0, 3.0)
         + "*SET_NODE_LIST\n" + f10(11) + f10(1, 2, 3, 4) + "*SET_NODE_LIST\n" + f10(12) + f10(5, 6, 7, 8)
         + "*CONSTRAINED_NODAL_RIGID_BODY_INERTIA\n" + f10(50, 0, 11) + f10(0.5, 0.5, 0.0, "1.0E-3", 0)
         + f10(1.0, 0.1, 0.2, 2.0, 0.3, 3.0) + f10(1.0, 0.0, 0.0, 0.0, 0.0, 5.0)
         + "*CONSTRAINED_NODAL_RIGID_BODY_INERTIA\n" + f10(51, 0, 12) + f10(0.25, 0.25, 0.25, "1.0E-3", 0, 5)
         + f10(1.0, 0.0, 0.0, 1.0, 0.0, 1.0) + f10(0.0, 0.0, 0.0, 0.0, 0.0, 0.0))


def coord_cards(t):
    """출력의 좌표 카드 값 — 키 → 실수 묶음(없으면 None)."""
    fl = lambda r, n: R.try_(lambda: (R.floats(r, 10) + [0.0] * n)[:n], None)
    out = {}
    b = rows(t, "*DEFINE_BOX")
    out["box"] = fl(b[0][0], 7)[1:] if b and b[0] else None
    loc = [x for x in rows(t, "*DEFINE_BOX_LOCAL") if x and R.try_(lambda: R.ints(x[0][:10], 10)[0], 0) == 2]
    out["local"] = (fl(loc[0][0], 7)[1:] + fl(loc[0][1], 6) + fl(loc[0][2], 3)) if loc and len(loc[0]) == 3 else None
    conv = [x for x in rows(t, "*DEFINE_BOX_LOCAL") if x and R.try_(lambda: R.ints(x[0][:10], 10)[0], 0) == 1]
    out["conv"] = (fl(conv[0][0], 7)[1:] + fl(conv[0][1], 6) + fl(conv[0][2], 3)) if conv and len(conv[0]) == 3 else None
    v = rows(t, "*DEFINE_VECTOR")
    out["vec"] = fl(v[0][0], 7)[1:] if v and v[0] else None
    cv = rows(t, "*DEFINE_COORDINATE_VECTOR")
    out["cvec"] = fl(cv[0][0], 7)[1:] if cv and cv[0] else None
    sd = rows(t, "*DEFINE_SD_ORIENTATION")
    out["sd"] = fl(sd[0][0], 5)[2:] if sd and sd[0] else None
    rw = rows(t, "*RIGIDWALL_PLANAR")
    out["rw"] = (fl(rw[0][1], 6) + [fl(rw[0][0], 4)[3]]) if rw and len(rw[0]) >= 2 else None
    iv = rows(t, "*INITIAL_VELOCITY_GENERATION")
    out["ivg"] = (fl(iv[0][0], 6)[3:] + fl(iv[0][1], 6)) if iv and len(iv[0]) >= 2 else None
    cs = rows(t, "*DATABASE_CROSS_SECTION_PLANE")
    out["cs"] = (fl(cs[0][0], 8)[1:] + fl(cs[0][1], 5)) if cs and len(cs[0]) >= 2 else None
    cn = {R.try_(lambda: R.ints(x[0][:10], 10)[0], 0): x for x in rows(t, "*CONSTRAINED_NODAL_RIGID_BODY_INERTIA") if len(x) >= 4}
    out["cnrb50"] = (fl(cn[50][1], 3) + fl(cn[50][2], 6) + fl(cn[50][3], 6)) if 50 in cn else None
    out["cnrb51"] = fl(cn[51][1], 3) if 51 in cn else None
    return out


def close(got, want, tol=1e-6):
    """값 묶음이 같은가 — tol 은 상대 허용치(IVG 기록기는 >10.3e·>10.4f·>10.3f 라 돌린 값은 1e-3 으로 본다, 미룬 일 A13 범위)."""
    return got is not None and len(got) == len(want) and all(abs(g - w) <= tol * max(1.0, abs(w)) for g, w in zip(got, want))


C30, S30 = 0.8660254037844387, 0.5
BASE = {"box": [0, 1, 0, 2, 0, 3], "local": [-1, 1, -2, 2, -1, 3, 1, 0, 0, 0, 1, 0, 5, 6, 7], "vec": [0, 0, 0, 1, 0, 0],
        "cvec": [1, 0, 0, 0, 1, 0], "sd": [0, 0, 1], "rw": [-1, 0, 0, 0, 0, 0, 0.5], "ivg": [2, 0, -3, 0.5, 0.5, 0.5, 1, 0, 0],
        "cs": [0, 0, 0.5, 0, 0, 1, 0, 1, 0, 0.5, 2, 3], "cnrb50": [0.5, 0.5, 0, 1, .1, .2, 2, .3, 3, 1, 0, 0, 0, 0, 5],
        "cnrb51": [0.25, 0.25, 0.25]}
A21_CASES = (
    # 평행 이동(10,20,30) — 점만 옮고 방향·텐서·속도·길이는 그대로
    ("t", ("Translation,10,20,30",), {
        "box": [10, 11, 20, 22, 30, 33], "local": [-1, 1, -2, 2, -1, 3, 1, 0, 0, 0, 1, 0, 15, 26, 37],
        "rw": [9, 20, 30, 10, 20, 30, 0.5], "ivg": [2, 0, -3, 10.5, 20.5, 30.5, 1, 0, 0],
        "cs": [10, 20, 30.5, 10, 20, 31, 0, 11, 20, 30.5, 2, 3], "cnrb50": [10.5, 20.5, 30, 1, .1, .2, 2, .3, 3, 1, 0, 0, 0, 0, 5]}),
    # Z 90°(x→y, y→−x) — 상자는 축에 나란히, 방향·속도·회전축·텐서(R·I·Rᵀ)도 돈다
    ("rz90", ("Rotation,0,0,90",), {
        "box": [-2, 0, 0, 1, 0, 3], "local": [-1, 1, -2, 2, -1, 3, 0, 1, 0, -1, 0, 0, -6, 5, 7], "vec": [0, 0, 0, 0, 1, 0],
        "cvec": [0, 1, 0, -1, 0, 0], "rw": [0, -1, 0, 0, 0, 0, 0.5], "ivg": [0, 2, -3, -0.5, 0.5, 0.5, 0, 1, 0],
        "cs": [0, 0, 0.5, 0, 0, 1, 0, 0, 1, 0.5, 2, 3], "cnrb50": [-0.5, 0.5, 0, 2, -.1, -.3, 1, .2, 3, 0, 1, 0, 0, 0, 5]}),
    # XY 평면 거울(z→−z, det −1) — 국부 상자 z 범위가 뒤집히고, 회전축(유사 벡터)은 −M·n, 유한 자름면은 원점을 LENM 만큼 옮긴다
    ("mxy", ("Mirror,XY",), {
        "box": [0, 1, 0, 2, -3, 0], "local": [-1, 1, -2, 2, -3, 1, 1, 0, 0, 0, 1, 0, 5, 6, -7], "sd": [0, 0, -1],
        "ivg": [2, 0, 3, 0.5, 0.5, -0.5, -1, 0, 0], "cs": [0, 3, -0.5, 0, 3, -1, 0, 1, 3, -0.5, 2, 3],
        "cnrb50": [0.5, 0.5, 0, 1, .1, -.2, 2, -.3, 3, 1, 0, 0, 0, 0, 5]}),
    # 등방 배율 2 — 점·길이(OFFSET·LENL·LENM·국부 상자 크기)만 2 배, 방향·속도·텐서는 그대로
    ("s2", ("Scale,2,2,2",), {
        "box": [0, 2, 0, 4, 0, 6], "local": [-2, 2, -4, 4, -2, 6, 1, 0, 0, 0, 1, 0, 10, 12, 14], "rw": [-2, 0, 0, 0, 0, 0, 1.0],
        "ivg": [2, 0, -3, 1, 1, 1, 1, 0, 0], "cs": [0, 0, 1, 0, 0, 2, 0, 2, 0, 1, 4, 6],
        "cnrb50": [1, 1, 0, 1, .1, .2, 2, .3, 3, 1, 0, 0, 0, 0, 5]}),
    # 이어진 단계 — 평행 이동(10,0,0) 다음 Z 90°(쌓은 변환 x' = R·x + (0,10,0)): 상자 x = −y ∈ [−2,0], y = x + 10 ∈ [10,11]
    ("tr", ("Translation,10,0,0", "Rotation,0,0,90"), {
        "box": [-2, 0, 10, 11, 0, 3], "local": [-1, 1, -2, 2, -1, 3, 0, 1, 0, -1, 0, 0, -6, 15, 7], "vec": [0, 0, 0, 0, 1, 0],
        "cvec": [0, 1, 0, -1, 0, 0], "rw": [0, 9, 0, 0, 10, 0, 0.5], "ivg": [0, 2, -3, -0.5, 10.5, 0.5, 0, 1, 0],
        "cs": [0, 10, 0.5, 0, 10, 1, 0, 0, 11, 0.5, 2, 3], "cnrb50": [-0.5, 10.5, 0, 2, -.1, -.3, 1, .2, 3, 0, 1, 0, 0, 0, 5]}),
)


def a21():
    print("[A21] TRANSFORM — 원문 좌표 카드(상자·벡터·스프링 방향·강체벽·IVG·자름면·관성)도 모델과 같이 옮긴다")
    for tag, lines, want in A21_CASES:
        d, rc, log = R.run("m1_a21_" + tag, {"model.k": R.cube_deck(COORD)}, trans(*lines))
        got = coord_cards(R.read(d, "model_trans.k"))
        exp = dict(BASE, **want)
        check(f"[A21] TRANSFORM {' → '.join(lines)}: rc 0, 옮기지 않은 카드 알림 없음", rc == 0 and "옮기지 않고" not in log and R.no_tb(log),
              f"rc={rc} " + log[-400:])
        bad = {k: (got.get(k), exp[k]) for k in exp if not close(got.get(k), exp[k])}
        check(f"[A21] TRANSFORM {' → '.join(lines)}: 카드 값이 R16 뜻대로(점·방향·속도·돌림·길이·텐서)", not bad, f"{bad}")
        if tag == "mxy":   # 거울(det −1)·0 이 −0.0 이 되어 "-0.000" 으로 나오지 않는다
            t = R.read(d, "model_trans.k")
            neg0 = [r for kw in ("*INITIAL_VELOCITY_GENERATION", "*CONSTRAINED_NODAL_RIGID_BODY_INERTIA", "*DATABASE_CROSS_SECTION_PLANE",
                                 "*DEFINE_BOX", "*DEFINE_BOX_LOCAL", "*DEFINE_SD_ORIENTATION") for b in rows(t, kw) for r in b if "-0.000" in r]
            check("[A21] TRANSFORM Mirror,XY: 옮긴 카드에 음의 0(-0.000) 이 없다", not neg0, f"{neg0}")
    # 30° 회전 — 전역 상자는 축에 나란하지 않아 *DEFINE_BOX_LOCAL 로 바꾼다(R16 *INCLUDE_TRANSFORM 과 같다), 국부 상자는 축·원점이 돈다
    d, rc, log = R.run("m1_a21_rz30", {"model.k": R.cube_deck(COORD)}, trans("Rotation,0,0,30"))
    t = R.read(d, "model_trans.k")
    got = coord_cards(t)
    check("[A21] TRANSFORM Rotation 30°: rc 0, 전역 상자 1 은 *DEFINE_BOX 에서 빠지고 *DEFINE_BOX_LOCAL(크기 그대로·축 30°·원점 0)로",
          rc == 0 and got["box"] is None and close(got["conv"], [0, 1, 0, 2, 0, 3, C30, S30, 0, -S30, C30, 0, 0, 0, 0]), f"rc={rc} {got} " + log[-300:])
    check("[A21] TRANSFORM Rotation 30°: 국부 상자 2 — 크기 그대로, 축 30°, 원점 (5,6,7) 이 돈다",
          close(got["local"], [-1, 1, -2, 2, -1, 3, C30, S30, 0, -S30, C30, 0, 5 * C30 - 6 * S30, 5 * S30 + 6 * C30, 7]), f"{got['local']}")
    check("[A21] TRANSFORM Rotation 30°: IVG 중심·속도·회전축이 돈다",
          close(got["ivg"], [2 * C30, 2 * S30, -3, 0.5 * C30 - 0.5 * S30, 0.5 * S30 + 0.5 * C30, 0.5, C30, S30, 0], 1e-3), f"{got['ivg']}")
    # 축마다 다른 배율(1,2,3) — 축에 나란한 상자·방향(접선)만 옮기고, 법선·속도·텐서가 든 카드는 덱 그대로 두고 알린다
    d, rc, log = R.run("m1_a21_s123", {"model.k": R.cube_deck(COORD)}, trans("Scale,1,2,3"))
    got = coord_cards(R.read(d, "model_trans.k"))
    check("[A21] TRANSFORM Scale 1,2,3: 상자 1 (0~1, 0~4, 0~9)·국부 상자 2 크기 (±1, ±4, −3~9)·원점 (5,12,21)",
          rc == 0 and close(got["box"], [0, 1, 0, 4, 0, 9]) and close(got["local"], [-1, 1, -4, 4, -3, 9, 1, 0, 0, 0, 1, 0, 5, 12, 21]),
          f"rc={rc} {got['box']} {got['local']}")
    left = ("DEFINE_SD_ORIENTATION", "RIGIDWALL_PLANAR", "INITIAL_VELOCITY_GENERATION", "DATABASE_CROSS_SECTION_PLANE",
            "CONSTRAINED_NODAL_RIGID_BODY_INERTIA")
    alarm = [ln for ln in log.splitlines() if "⚠️" in ln and "옮기지 않고" in ln]
    check("[A21] TRANSFORM Scale 1,2,3: 스프링 방향·강체벽·IVG·자름면·관성은 덱 그대로 + ⚠️ 한 줄에 그 키워드와 까닭(축마다 다른 배율)",
          all(close(got[k], BASE[k]) for k in ("sd", "rw", "ivg", "cs", "cnrb50")) and len(alarm) == 1
          and all("*" + k in alarm[0] for k in left) and "배율" in alarm[0], f"{alarm} " + str({k: got[k] for k in ('sd', 'rw', 'ivg', 'cs')}))
    # 항등(Translation 0,0,0) — 아무것도 바꾸지 않고 알리지 않는다 / CID 국부 벡터·ICID IVG 는 좌표계가 따라가 그대로
    d, rc, log = R.run("m1_a21_id", {"model.k": R.cube_deck(COORD)}, TRANS0)
    got = coord_cards(R.read(d, "model_trans.k"))
    check("[A21] TRANSFORM Translation 0,0,0: 값 그대로, 좌표 카드 알림 없음",
          rc == 0 and all(close(got[k], BASE[k]) for k in BASE) and "좌표 카드" not in log, f"rc={rc} " + log[-300:])
    loc = (COORD.replace(f10(3, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0), f10(3, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 90))
           .replace(f10(1, 2, 10.0, 2.0, 0.0, -3.0, 0, 0), f10(1, 2, 10.0, 2.0, 0.0, -3.0, 0, 90))
           + "*DEFINE_COORDINATE_SYSTEM\n" + f10(90, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0) + f10(0.0, 1.0, 0.0))
    d, rc, log = R.run("m1_a21_cid", {"model.k": R.cube_deck(loc)}, trans("Rotation,0,0,90"))
    got = coord_cards(R.read(d, "model_trans.k"))
    check("[A21] CID 90 국부 벡터·ICID 90 IVG: 벡터·IVG 속도·회전축은 그대로(좌표계가 돈다), IVG 중심(전역)만 돈다",
          rc == 0 and close(got["vec"], BASE["vec"]) and close(got["ivg"], [2, 0, -3, -0.5, 0.5, 0.5, 1, 0, 0]), f"rc={rc} {got['vec']} {got['ivg']}")
    # 옮기지 않는 꼴 — 상자 변형 키워드는 덱 그대로 + ⚠️(예전과 같은 알림, rc 0). 원문 강체벽 변형은 평행 이동이면 점을 옮기고(미룬 일 A155 —
    # 예전엔 이것도 덱 그대로 + ⚠️), 회전도 옮긴다(미룬 일 A172 — 예전엔 덱 그대로 + ⚠️)
    odd = ("*DEFINE_BOX_ADAPTIVE\n" + f10(7, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0) + f10(1, 2)
           + "*RIGIDWALL_GEOMETRIC_SPHERE\n" + f10(0, 0, 0) + f10(0.0, 0.0, -5.0, 0.0, 0.0, -4.0) + f10(1.0))
    d, rc, log = R.run("m1_a21_odd", {"model.k": R.cube_deck(odd)}, trans("Translation,10,0,0"))
    t = R.read(d, "model_trans.k")
    ad, sp = rows(t, "*DEFINE_BOX_ADAPTIVE"), rows(t, "*RIGIDWALL_GEOMETRIC_SPHERE")
    alarm = [ln for ln in log.splitlines() if "⚠️" in ln and "옮기지 않고" in ln]
    check("[A21] 상자 변형(*DEFINE_BOX_ADAPTIVE): 덱 그대로 + ⚠️(rc 0) · 원문 강체벽 변형(*RIGIDWALL_GEOMETRIC_SPHERE)은 평행 이동을 따라간다(A155)",
          rc == 0 and ad and close(R.floats(ad[0][0], 10)[1:7], [0, 1, 0, 1, 0, 1]) and sp and close(R.floats(sp[0][1], 10)[:6], [10, 0, -5, 10, 0, -4])
          and len(alarm) == 1 and "*DEFINE_BOX_ADAPTIVE" in alarm[0] and "*RIGIDWALL_GEOMETRIC_SPHERE" not in alarm[0], f"rc={rc} {alarm} " + log[-300:])
    d, rc, log = R.run("m1_a21_odd_rot", {"model.k": R.cube_deck(odd)}, trans("Rotation,0,0,90"))
    t = R.read(d, "model_trans.k")
    sp = rows(t, "*RIGIDWALL_GEOMETRIC_SPHERE")
    alarm = [ln for ln in log.splitlines() if "⚠️" in ln and "옮기지 않고" in ln]
    check("[A21] 회전(z 90°): 원문 강체벽 변형(*RIGIDWALL_GEOMETRIC_SPHERE)도 돈다(중심 (0,0,−5) 은 축 위라 그대로) — ⚠️ 는 상자 변형만(A172)",
          rc == 0 and sp and close(R.floats(sp[0][1], 10)[:6], [0, 0, -5, 0, 0, -4]) and len(alarm) == 1
          and "*DEFINE_BOX_ADAPTIVE" in alarm[0] and "*RIGIDWALL_GEOMETRIC_SPHERE" not in alarm[0], f"rc={rc} {alarm} " + log[-300:])
    # 원문 *BOUNDARY_PRESCRIBED_MOTION_SET — KMM 이 해석하지 않아 카드 3 이 평행 이동도 따라가지 않았다(알림 없음). 해석한 처방 운동과 같은
    # 규칙으로: 셋 11 DOF 9 축 (y, z) = (0.5, 0.25) · 셋 12 DOF −10 축 (z, x) = (0.25, 0.5), SF 2
    pmset = ("*SET_NODE_LIST\n" + f10(11) + f10(1, 2, 3, 4) + "*SET_NODE_LIST\n" + f10(12) + f10(5, 6, 7, 8)
             + "*BOUNDARY_PRESCRIBED_MOTION_SET\n" + f10(11, 9, 0, 7, 1.0) + f10(0.5, 0.25) + f10(12, -10, 0, 7, 2.0) + f10(0.25, 0.5) + CURVE7)
    kws = (("*BOUNDARY_PRESCRIBED_MOTION_SET", 0),)
    for tag, line, want, wrc in (("t", "Translation,10,20,30", {11: (9, 1.0, 20.5, 30.25), 12: (-10, 2.0, 30.25, 10.5)}, 0),
                                 ("rz90", "Rotation,0,0,90", {11: ROTZ90[7], 12: ROTZ90[6]}, 0),
                                 ("rz30", "Rotation,0,0,30", {11: (9, 1.0, 0.5, 0.25), 12: (-10, 2.0, 0.25, 0.5)}, 3)):
        d, rc, log = R.run("m1_a21_pmset_" + tag, {"model.k": R.cube_deck(pmset)}, trans(line))
        got = pm_conds(R.read(d, "model_trans.k"), kws)
        check(f"[A21] 원문 *BOUNDARY_PRESCRIBED_MOTION_SET {line}: 종료 코드 {wrc}{'(🔴 회전축)' if wrc else ''}, 카드 3 = {want}",
              rc == wrc and (red_axis(log) == bool(wrc)) and all(same(got.get(k), v) for k, v in want.items()), f"rc={rc} {got} " + log[-300:])


TRANS0 = "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\nTranslation,0,0,0\n**EndTransform\n*End\n"


# ── A28 MIRROR 가 원문 요소 키워드(TSHELL 외)의 절점 차례도 뒤집는다 ─────────────────────────────────────────────────────
HEX_FACES = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))   # 바르게 놓인 육면체의 바깥 면


def hex_volume(X):
    """8절점(퇴화 사면체·오면체 포함) 부호 붙은 부피 — 바깥 면을 삼각형으로 나눠 발산 정리로(퇴화 면은 0). 양수 = 바르게 놓였다."""
    v = 0.0
    for f in HEX_FACES:
        for a, b, c in ((f[0], f[1], f[2]), (f[0], f[2], f[3])):
            p, q, r = X[a], X[b], X[c]
            v += p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0]) + p[2] * (q[0] * r[1] - q[1] * r[0])
    return v / 6.0


def raw_rows(t, kw, w=8):
    """kw 블록의 데이터 줄 → 칸 정수 목록(고정폭 w)."""
    return [R.try_(lambda: R.ints(r, w), []) for b in rows(t, kw) for r in b if r.strip()]


def a28():
    print("[A28] MIRROR — 원문 요소 키워드(*ELEMENT_SOLID_TET4TOTET10·*ELEMENT_SHELL_OFFSET·_MCID 등)의 절점 차례도 뒤집는다")
    # 파트 1 육면체(절점 1~8) 옆에 원문 요소 — 사면체 101(LS-DYNA 꼴 N4 되풀이)·오면체 102(N1 N2 N3 N4 N5 N5 N6 N6)·육면체 103,
    # 셸 OFFSET 201(사각형)·202(삼각형 N4=N3), MCID 셸 301(두께 THIC1~4 가 절점마다 다르다), 바뀌지 않는 꼴 BETA 셸 401
    pts = dict(R.cubes(1))
    pts.update({20: (3.0, 0.0, 0.0), 21: (4.0, 0.0, 0.0), 22: (3.0, 1.0, 0.0), 23: (3.0, 0.0, 1.0)})
    pts.update({30: (6.0, 0.0, 0.0), 31: (7.0, 0.0, 0.0), 32: (7.0, 1.0, 0.0), 33: (6.0, 1.0, 0.0), 34: (6.0, 0.0, 1.0), 35: (6.0, 1.0, 1.0)})
    pts.update({40 + k: (9.0 + x, y, z) for k, (x, y, z) in enumerate(R.CUBE)})
    pts.update({60: (0.0, 3.0, 0.0), 61: (1.0, 3.0, 0.0), 62: (1.0, 4.0, 0.0), 63: (0.0, 4.0, 0.0)})
    pts.update({24: (3.0, 3.0, 0.0), 25: (4.0, 3.0, 0.0), 26: (3.0, 4.0, 0.0), 27: (3.0, 3.0, 1.0)})   # 2줄 꼴·뒤 칸 0 사면체 104
    deck = ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + R.SOLID1 + R.ELASTIC
            + R.part(2, 2, 1) + "*SECTION_SOLID\n" + f10(2, 10) + R.part(3, 3, 1) + "*SECTION_SHELL\n" + f10(3, 2) + f10(0.1, 0.1, 0.1, 0.1)
            + "*ELEMENT_SOLID_TET4TOTET10\n" + "".join(f"{e:8d}{2:8d}" + "".join(f"{n:8d}" for n in ns) + "\n" for e, ns in (
                (101, (20, 21, 22, 23, 23, 23, 23, 23)), (102, (30, 31, 32, 33, 34, 34, 35, 35)), (103, tuple(range(40, 48)))))
            + "*ELEMENT_SOLID_TET4TOTET10\n" + f"{104:8d}{2:8d}\n" + f"{24:8d}{25:8d}{26:8d}{27:8d}\n"
            + "*ELEMENT_SHELL_OFFSET\n" + f"{201:8d}{3:8d}{60:8d}{61:8d}{62:8d}{63:8d}\n" + f"{0.05:16.4f}\n"
            + f"{202:8d}{3:8d}{60:8d}{61:8d}{62:8d}{62:8d}\n" + f"{-0.05:16.4f}\n"
            + "*ELEMENT_SHELL_MCID\n" + f"{301:8d}{3:8d}{60:8d}{61:8d}{62:8d}{63:8d}\n" + "".join(f"{x:16.4f}" for x in (0.1, 0.2, 0.3, 0.4)) + f"{90:16d}\n"
            + "*ELEMENT_SHELL_BETA\n" + f"{401:8d}{3:8d}{60:8d}{61:8d}{62:8d}{63:8d}\n" + "".join(f"{x:16.4f}" for x in (0.1, 0.1, 0.1, 0.1, 30.0)) + "\n"
            + "*DEFINE_COORDINATE_SYSTEM\n" + f10(90, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0) + f10(0.0, 1.0, 0.0) + "*END\n")
    for plane, M in (("XY", (1, 1, -1)), ("YZ", (-1, 1, 1)), ("XZ", (1, -1, 1))):
        d, rc, log = R.run("m1_a28_" + plane, {"model.k": deck}, trans(f"Mirror,{plane}"))
        t = R.read(d, "model_trans.k")
        nd = R.nodes(t)
        rr = raw_rows(t, "*ELEMENT_SOLID_TET4TOTET10")
        sol = {r[0]: r[2:10] for r in rr if len(r) >= 10}
        for k in range(len(rr) - 1):   # 2줄 꼴 — EID PID 줄 다음이 절점 줄(뒤 칸 0 → 사면체)
            if len(rr[k]) == 2 and rr[k][0] == 104:
                sol[104] = (rr[k + 1] + [0] * 8)[:4] + [rr[k + 1][3]] * 4 if len(rr[k + 1]) >= 4 else []
        vols = {e: R.try_(lambda: hex_volume([nd[n] for n in ns]), None) for e, ns in sol.items()}
        tet = sol.get(101, [])
        check(f"[A28] MIRROR {plane}: 원문 *ELEMENT_SOLID_TET4TOTET10 사면체(1줄·2줄 꼴)·오면체·육면체 부피가 모두 양수(뒤집히지 않았다), LS-DYNA 꼴 유지"
              f"(사면체 N4~N8 같음·오면체 N5=N6·N7=N8)",
              rc == 0 and R.no_tb(log) and len(vols) == 4 and all(v is not None and v > 0 for v in vols.values())
              and len(set(tet[3:])) == 1 and len(sol.get(102, [])) == 8 and sol[102][4] == sol[102][5] and sol[102][6] == sol[102][7],
              f"rc={rc} {sol} {vols} " + log[-300:])
        # 셸 — 뒤집은 차례의 법선이 원래 법선의 거울 상(M·n)이어야 한다(위·아래 면·OFFSET 쪽이 그대로)
        shells = {}
        for kw in ("*ELEMENT_SHELL_OFFSET", "*ELEMENT_SHELL_MCID"):
            b = [r for blk in rows(t, kw) for r in blk if r.strip()]
            k = 0
            while k + 1 < len(b):
                c1 = R.try_(lambda: R.ints(b[k][:48], 8), [])
                shells[c1[0] if c1 else -k] = (c1[2:6] if len(c1) >= 6 else None, b[k + 1])
                k += 2

        def normal(ns):
            p = [nd[n] for n in ns[:3]]
            u = [p[1][i] - p[0][i] for i in range(3)]
            v = [p[2][i] - p[0][i] for i in range(3)]
            return [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        want_n = [0.0 * M[0], 0.0 * M[1], 1.0 * M[2]]   # 원래 법선 +z(절점 60→61→62 반시계)의 거울 상
        ok_n = all(ns is not None and all(abs(a - b) < 1e-9 for a, b in zip(normal(ns), want_n)) for ns, _ in shells.values())
        tri = shells.get(202, (None, ""))[0]
        check(f"[A28] MIRROR {plane}: 원문 셸 201·202(OFFSET)·301(MCID) 법선이 원래 법선의 거울 상 M·n, 삼각형은 N4 = N3, OFFSET 값 그대로",
              len(shells) == 3 and ok_n and tri is not None and tri[2] == tri[3]
              and R.near(R.floats(shells[201][1], 16)[0], 0.05) and R.near(R.floats(shells[202][1], 16)[0], -0.05),
              f"{shells}")
        # MCID 셸 두께 THIC1~4 는 절점을 따라간다 — 절점 60·61·62·63 의 두께 0.1·0.2·0.3·0.4
        ns, th = shells.get(301, (None, ""))
        thic = R.try_(lambda: R.floats(th, 16)[:4], [])
        want_t = {60: 0.1, 61: 0.2, 62: 0.3, 63: 0.4}
        check(f"[A28] MIRROR {plane}: 원문 MCID 셸 두께 THIC1~4 가 절점을 따라간다, MCID 90 그대로",
              ns is not None and len(thic) == 4 and all(R.near(thic[i], want_t[ns[i]]) for i in range(4))
              and R.try_(lambda: R.ints(th[64:80], 16)[0], None) == 90, f"{ns} {thic} {th!r}")
        # 각도를 지닌 꼴(BETA)은 뒤집지 못해 덱 그대로 + ⚠️(예전과 같은 알림, 이제 그 꼴만)
        beta = raw_rows(t, "*ELEMENT_SHELL_BETA")
        alarm = [ln for ln in log.splitlines() if "MIRROR" in ln and "⚠️" in ln]
        check(f"[A28] MIRROR {plane}: *ELEMENT_SHELL_BETA 는 그대로 + ⚠️ 에 그 키워드만(뒤집은 꼴은 알림에서 빠진다)",
              beta and beta[0][2:6] == [60, 61, 62, 63] and len(alarm) == 1 and "*ELEMENT_SHELL_BETA" in alarm[0]
              and "TET4TOTET10" not in alarm[0] and "OFFSET" not in alarm[0] and "MCID" not in alarm[0], f"{beta[:1]} {alarm}")


# ── A33 PART_EXCHANGE 를 *PIDS 여러 파트로 ──────────────────────────────────────────────────────────────────────────────
PEX_CARDS = ("*SECTION_SOLID_TITLE\nNewSection\n" + f"{'SID':>10}{2:>10}\n"
             + "*MAT_ELASTIC_TITLE\nNewSteel\n" + f"{'MID':>10}{'7.850e-09':>10}{'2.100e+05':>10}{'3.000e-01':>10}\n")


def new_ids(t):
    """출력의 새 단면·재질 번호 — 덱의 1 말고 가장 큰 번호(PART_EXCHANGE 단면 제목은 카드 제목 — M3 A93 전엔 NewSolidSection)."""
    def top(kw):
        ids = [R.try_(lambda: int(b[1][:10]), None) for b in rows(t, kw) if len(b) >= 2]
        ids = [i for i in ids if i not in (None, 1)]
        return max(ids) if ids else None
    return top("*SECTION_SOLID_TITLE"), top("*MAT_ELASTIC_TITLE")


def a33():
    print("[A33] PART_EXCHANGE — 단면·재료 교체를 *PIDS 여러 파트에도(예전엔 *PID 하나에만)")
    deck = ("*KEYWORD\n" + R.node_block(R.cubes(3)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.hex_row(3, 3, 17)
            + R.part(1) + R.part(2) + R.part(3) + R.SOLID1 + R.ELASTIC + "*END\n")
    pex = lambda sel: opt("PART_EXCHANGE", "**PartExchange,1\n" + sel + PEX_CARDS + "**EndPartExchange\n")
    for tag, sel, changed in (("pids", "*PIDS,2,3\n", {2, 3}), ("pid_pids", "*PID,1\n*PIDS,3\n", {1, 3}), ("all", "*PIDS,ALL\n", {1, 2, 3}),
                              ("pid", "*PID,2\n", {2})):
        d, rc, log = R.run("m1_a33_" + tag, {"model.k": deck}, pex(sel))
        t = R.read(d, "model_pex.k")
        sid, mid = new_ids(t)
        pc = R.part_cards(t)
        want = {p: ((sid, mid) if p in changed else (1, 1)) for p in (1, 2, 3)}
        check(f"[A33] {sel.strip().replace(chr(10), ' ')}: rc 0, 파트 {sorted(changed)} 는 새 단면·재료({sid}, {mid}), 나머지는 그대로(1, 1)",
              rc == 0 and R.no_tb(log) and sid not in (None, 1) and mid not in (None, 1) and all(pc.get(p) == w for p, w in want.items()),
              f"rc={rc} {pc} sid={sid} mid={mid} " + log[-300:])
    # 덱에 없는 파트가 섞이면 있는 파트만 바꾸고 알린다
    d, rc, log = R.run("m1_a33_miss", {"model.k": deck}, pex("*PIDS,2,9\n"))
    t = R.read(d, "model_pex.k")
    sid, mid = new_ids(t)
    pc = R.part_cards(t)
    check("[A33] *PIDS,2,9(9 는 덱에 없다): rc 0, 파트 2 만 바뀌고 9 를 알린다(⚠️)",
          rc == 0 and pc.get(2) == (sid, mid) and pc.get(1) == (1, 1) and pc.get(3) == (1, 1) and "⚠️" in log and "9" in log
          and "PIDS" in log, f"rc={rc} {pc} " + log[-300:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a22)
    for f in (a22, a21, a28, a33):
        if only and f.__name__ not in only:
            continue
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:500])
    sys.exit(1 if FAILS else 0)
