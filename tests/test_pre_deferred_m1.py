#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M1(KMM 모드가 원문 좌표 카드를 따라 옮기기)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M1.

  [A22] 처방 운동 카드 3(DOF 9·10·11 회전축이 지나는 점 OFFSET1·OFFSET2)이 TRANSFORM 회전·거울과 파트만 옮기는 모드
        (PART_TRANSLATE·TRANSLATION_DOE·PART_LOCATION_DOE)를 따라가지 못해 🔴 종료 코드 3 이었다 → 90° 배수 회전·좌표 평면 거울은
        축(DOF)·점(OFFSET)·돌림 방향(SF 부호)을 옮기고, 파트 이동은 그 파트에 걸린 조건의 점을 같이 옮긴다. 90° 배수가 아닌 회전은
        축이 전역 축에 평행하지 않아 예전처럼 🔴 종료 코드 3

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
def pm_conds(text):
    """처방 운동 절점 조건 → {절점: (DOF, SF, OFFSET1, OFFSET2)} — 여러 절점 블록(카드 1·카드 3 짝)과 _ID 블록(ID·카드 1·카드 3)."""
    out = {}
    for kw, lead in (("*BOUNDARY_PRESCRIBED_MOTION_NODE", 0), ("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID", 1)):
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


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a22)
    for f in (a22,):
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
