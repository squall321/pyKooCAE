#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M2(DWI·충격·낙하 모드)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M2.

  [A25] DWI BoundaryDistance(DampingSpring)가 바깥 요소를 지울 때 PID 0 *ELEMENT_MASS·*SET_NODE·*BOUNDARY_SPC_NODE 만 가리키는
        절점까지 *NODE 에서 지워 그 카드가 없는 절점을 가리켰다 → 그 절점은 남기고 알린다
  [A26] 파트 지정(GenerationMode Part) DWI 의 3단 원통(Dimension 7값)이 NotImplementedError 로 죽었다 → 가운데 단 파트·재질·
        TIED 둘·초기 속도를 다른 두 경로와 같게 만든다
  [A29] IncludeWallInGeneral + RobustContact 에 모델 GENERAL 이 있으면 rc 1 이었다(RobustContact 가 바뀐 SINGLE_SURFACE 를 세그먼트
        묶음으로 바꿔 바닥판을 넣을 곳이 없었다) → 한 각도는 바닥판 바깥 면을 그 세그먼트 묶음에 넣는다. 여러 각도는 그 묶음을
        각도마다 덱에 바르게 싣지 못해(Fast 차분에 없고 비 Fast 는 되돌리지 않음 — 기존 결함) 예전처럼 rc 1 + 까닭.
        → M3 A86 이 풀었다: 여러 각도도 각도마다 바닥판 면을 넣는다(tests/test_pre_deferred_m3.py)
  [A30] 도움말 IncludeWallInGeneral 에 종료 코드 1 조건
  [A31] v131 리뷰 R8 남은 둘 — F2 짝이라 적었지만 상대가 되가리키지 않는 D2R 세트를 지울 때 그 상대(남은 사용자 짝)까지 지웠다 →
        서로 가리키는 짝만 함께 지운다(지운 세트를 가리키는 짝 아닌 세트는 예전처럼 지우되 알린다). F3 Fast 초기화가 실패한 여러 각도
        DROP 의 비 Fast 경로가 RigidWall 둘째 각도에서 AttributeError(바닥판이 없음), 앞 각도 바닥 벽도 지우지 않았다
  [A32] 임팩터 메시 크기 가드가 실린더의 가장 큰 치수로 크기를 정해 앞 끝이 거칠 수 있다·짝수 재질의 밀도 중앙값이 위쪽 값 —
        동작은 그대로 두고(사양 없음) 알린다

실행: venv312/bin/python tests/test_pre_deferred_m2.py [a25 a26 …] (KMM 열 번 안팎, 몇 분 — 이름을 주면 그 묶음만)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — DWI 옵션·Run 폴더 읽기를 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


# 6×6 절점 판(셸 5×5) — 충격점 (2.5, 2.5) 둘레 거리 1.0 밖 바깥 고리 셸 16개가 지워지고 가운데 3×3 이 남는다.
# 절점 번호 = 6·행 + 열 + 1 (x = 열, y = 행): 1 = (0,0), 6 = (5,0), 31 = (0,5), 36 = (5,5)
N6 = 6
NODES6 = {i * N6 + j + 1: (float(j), float(i), 0.0) for i in range(N6) for j in range(N6)}
QUADS6 = "".join(f"{(N6 - 1) * i + j + 1:8d}{1:8d}" + "".join(f"{n:8d}" for n in (N6 * i + j + 1, N6 * i + j + 2, N6 * i + j + N6 + 2, N6 * i + j + N6 + 1))
                 + "\n" for i in range(N6 - 1) for j in range(N6 - 1))


def plate6(extra=""):
    return ("*KEYWORD\n*CONTROL_TERMINATION\n" + f10(0.001) + R.node_block(NODES6) + "*ELEMENT_SHELL\n" + QUADS6 + R.part(1, 1, 1, "plate")
            + "*SECTION_SHELL\n" + f10(1, 2) + f10(0.5, 0.5, 0.5, 0.5) + "*MAT_ELASTIC\n" + f10(1, "2.70E-09", 70000, 0.33) + extra + "*END\n")


def dwi2(mode, imp, extra, xs, ys):
    """C.dwi_opt 의 충격점·높이·속도를 여러 점으로."""
    k = len(xs)
    rep = lambda v: ",".join([str(v)] * k)
    return (C.dwi_opt(mode, imp, extra)
            .replace("LocationX,1.5\nLocationY,1.5\n", f"LocationX,{','.join(map(str, xs))}\nLocationY,{','.join(map(str, ys))}\n")
            .replace("Height,100\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\n",
                     f"Height,{rep(100)}\nInitialVelocityX,{rep(0)}\nInitialVelocityY,{rep(0)}\nInitialVelocityZ,{rep(0)}\n"))


def runs_in_order(d, deck_name):
    """C.runs_of 와 같되 만든 차례(덱 mtime)로 — Run_<시각>_<무작위> 는 같은 초에 만든 폴더끼리 이름 차례가 만든 차례와 다르다."""
    return sorted(C.runs_of(d, deck_name), key=lambda r: (Path(r[0]) / deck_name).stat().st_mtime_ns)


def rows_of(text, kw):
    """정확히 kw 인 블록들의 데이터 줄(주석·빈 줄 뺌)을 한 목록으로."""
    return [r for _, rows in R.kw_blocks(text, kw) for r in rows]


# ── A25 DWI BoundaryDistance 절점 삭제 범위 ─────────────────────────────────────────────────────────────────────────
def a25():
    print("[A25] DWI BoundaryDistance — 질량·절점 셋·SPC 만 가리키는 바깥 절점은 남기고 알린다")
    refs = ("*ELEMENT_MASS\n" + f"{900:8d}{1:8d}{0.001:16.8e}{0:8d}\n"            # PID 0 질량 — 절점 1(구석, 바깥)
            + "*SET_NODE_LIST\n" + f10(7) + f10(2, 15)                             # 절점 2(바깥)·15(안)
            + "*BOUNDARY_SPC_NODE\n" + f10(3, 0, 1, 1, 1, 0, 0, 0)                  # 절점 3(바깥)
            + "*DATABASE_HISTORY_NODE_SET\n" + f10(7))
    d, rc, log = R.run("m2_a25", {"model.k": plate6(refs)},
                       dwi2("DampingSpring", C.IMPS[0][1], "BoundaryDistance,1.0\n", [2.5, 2.0], [2.5, 2.0]))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    check("[A25] rc 0·Traceback 없음, 충격점 둘 → Run 덱 둘", rc == 0 and R.no_tb(log) and len(rs) == 2, f"rc={rc} runs={len(rs)} " + log[-400:])
    for k, (_, t, _) in enumerate(rs):
        nd = R.nodes(t)
        mass = [R.try_(lambda: int(r[8:16]), -1) for r in rows_of(t, "*ELEMENT_MASS")]
        spc = [R.try_(lambda: int(r[:10]), -1) for r in rows_of(t, "*BOUNDARY_SPC_NODE")]
        s7 = []
        for _, rows in R.kw_blocks(t, "*SET_NODE_LIST"):
            if rows and R.try_(lambda: int(rows[0][:10]), -1) == 7:
                s7 = [n for r in rows[1:] for n in R.try_(lambda: R.ints(r, 10), []) if n]
        refd = mass + spc + s7
        check(f"[A25] 충격점 {k + 1}: 질량(절점 {mass})·SPC(절점 {spc})·셋 7(절점 {s7}) 이 가리키는 절점이 모두 *NODE 에 있다",
              mass == [1] and spc == [3] and sorted(s7) == [2, 15] and all(n in nd for n in refd),
              f"없는 절점 {[n for n in refd if n not in nd]}")
        # 아무 카드도 가리키지 않는 바깥 구석 절점(6·31·36)은 예전처럼 지운다 — 남기는 범위는 가리키는 카드가 있는 절점뿐
        check(f"[A25] 충격점 {k + 1}: 가리키는 카드 없는 바깥 절점(6·31·36)은 지운다", all(n not in nd for n in (6, 31, 36)),
              f"{[n for n in (6, 31, 36) if n in nd]}")
    check("[A25] 남긴 절점을 알린다(⚠️·「요소 밖 카드」)", "⚠️" in log and "요소 밖 카드" in log, log[-600:])


# ── A26 파트 지정 DWI 3단 원통 ────────────────────────────────────────────────────────────────────────────────────
def bypart(imp, locmode="1X1", extra=""):
    """파트 지정(GenerationMode Part) DWI — 판 파트 1, 충격점은 LocationMode 로."""
    return ("*Inputfile\nmodel.k\n*RunDirectoryMode,True,runs\n*Mode\nDROP_WEIGHT_IMPACT_TEST,1\n**DropWeightImpactTest,1\nTFinal,0.0001\n"
            "DT,1e-05\nHeight,100\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\nGravity,9810\n" + imp
            + "MeshSize,0.25\nDensityImpactor,7.85e-09\nYoungsModulusImpactor,200000.0\nPoissonRatioImpactor,0.3\n"
            f"GenerationMode,Part\nPartIDs,1\nLocationMode,{locmode}\n{extra}OffsetDistance,0.05\nYoungsModulusWall,10000.0\n"
            "PoissonRatioWall,0.3\nDensityWall,1e-09\n**EndDropWeightImpactTest\n*End\n")


def card1s(t, kw):
    """kw(_ID 꼴) 블록마다 ID 카드 다음 카드 1 의 앞 네 칸(SSID·MSID·SSTYP·MSTYP)."""
    return [R.try_(lambda: R.ints(rows[1][:40], 10), []) for _, rows in R.kw_blocks(t, kw) if len(rows) > 1]


def elastic_rho(t):
    """*MAT_ELASTIC(_TITLE) → {MID: RO}."""
    out = {}
    for kw in ("*MAT_ELASTIC", "*MAT_ELASTIC_TITLE"):
        for _, rows in R.kw_blocks(t, kw):
            r = rows[1] if kw.endswith("_TITLE") and len(rows) > 1 else (rows[0] if rows else "")
            mid, rho = R.try_(lambda: int(r[:10]), None), R.try_(lambda: float(r[10:20]), None)
            if mid is not None:
                out[mid] = rho
    return out


def a26():
    print("[A26] 파트 지정(GenerationMode Part) DWI 3단 원통 — 고무 끝·가운데 단·본체 (예전엔 NotImplementedError)")
    imp3 = C.IMPS[1][1]   # 반지름 0.3·바깥 0.4·앞 높이 0.2·가운데 반지름 0.35·가운데 높이 0.2·본체 반지름 0.4·본체 높이 0.2
    for tag, locmode, nrun, extra, want_rho in (("1x1", "1X1", 1, "DensityImpactorMid,5e-09\n", 5.0e-9), ("2x1", "2X1", 2, "", 7.85e-9)):
        d, rc, log = R.run("m2_a26_" + tag, {"model.k": C.PLATE}, bypart(imp3, locmode, extra))
        rs = runs_in_order(d, "DropWeightImpactTestSet.k")
        check(f"[A26] {locmode}: rc 0·Traceback 없음, Run 덱 {nrun}개", rc == 0 and R.no_tb(log) and len(rs) == nrun,
              f"rc={rc} runs={len(rs)} " + log[-500:])
        counts = []
        for k, (_, t, dti) in enumerate(rs):
            ties = [(f[0], f[1]) for f in card1s(t, "*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID") if len(f) >= 2]
            floor = [f[1] for f in card1s(t, "*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID") if len(f) >= 2]
            ivg = [R.try_(lambda: int(rows[0][:10]), -1) for _, rows in R.kw_blocks(t, "*INITIAL_VELOCITY_GENERATION")]
            # 묶음 둘: 앞 → 가운데, 가운데 → 본체
            front, mid, body = (ties[0][0], ties[0][1], ties[1][1]) if len(ties) == 2 and ties[0][1] == ties[1][0] else (None, None, None)
            check(f"[A26] {locmode} 덱 {k + 1}: TIED 둘(앞→가운데→본체), 바닥 접촉은 앞 단, 초기 속도 셋(앞·가운데·본체)",
                  mid is not None and front in floor and sorted(ivg) == sorted([front, mid, body]), f"ties={ties} floor={floor} ivg={ivg}")
            nd = R.nodes(t)
            mel = [nodes for eid, lst in R.elements(t).items() for pid, nodes in lst if pid == mid]
            zs = [nd[n][2] for ns in mel for n in ns if n in nd]
            # 가운데 단 = 앞 단 위(시편 꼭대기 0 + 띄움 0.05 + 앞 높이 0.2)부터 가운데 높이 0.2
            check(f"[A26] {locmode} 덱 {k + 1}: 가운데 단 솔리드가 있고 높이가 0.25 ~ 0.45", bool(mel) and zs and abs(min(zs) - 0.25) < 1e-4
                  and abs(max(zs) - 0.45) < 1e-4, f"요소 {len(mel)} z={min(zs) if zs else None}~{max(zs) if zs else None}")
            mid_mid = R.part_cards(t).get(mid, (None, None))[1]
            check(f"[A26] {locmode} 덱 {k + 1}: 가운데 단 재질 밀도 {want_rho:g}" + (" (DensityImpactorMid)" if extra else " (키 없으면 본체 값)"),
                  mid_mid is not None and R.near(elastic_rho(t).get(mid_mid) or 0.0, want_rho), f"MID {mid_mid} {elastic_rho(t)}")
            rm = C.directive(dti, "RemovePartbyID") or []
            check(f"[A26] {locmode} 덱 {k + 1}: 다음 단계 DTI 가 가운데 단 파트도 지운다", mid is not None and str(mid) in rm, f"{rm} mid={mid}")
            # 앞 충격점의 가운데 단이 남으면 절점이 두 원통(3 떨어짐)에 흩어진다 — 경계 상자가 원통 하나(지름 0.7) 크기여야 한다
            xs, ys = [nd[n][0] for ns in mel for n in ns if n in nd], [nd[n][1] for ns in mel for n in ns if n in nd]
            box = (max(xs) - min(xs), max(ys) - min(ys)) if xs else (-1.0, -1.0)
            cx = (max(xs) + min(xs)) / 2.0 if xs else None
            counts.append((len(ties), len(ivg), round(cx, 3) if cx is not None else None))
            check(f"[A26] {locmode} 덱 {k + 1}: 가운데 단 절점이 원통 하나(지름 0.7) 크기 안", 0.0 <= max(box) <= 0.7 + 1e-4, f"box={box}")
        if nrun > 1:   # 2X1 충격점 = 판 파트 x 최소·최대(0·3), y 가운데. 경계 상자 가운데는 사면체 절점 탓에 조금(< 0.05) 어긋난다.
            # DWI 는 RunID 를 받지 않아 Run 폴더 차례가 만든 차례와 다를 수 있다 — x 를 정렬해 견준다
            check(f"[A26] {locmode}: 충격점마다 장치가 쌓이지 않는다(TIED·초기 속도 수가 같고 가운데 단은 제 충격점 x 0·3 에)",
                  len({c[:2] for c in counts}) == 1 and None not in [c[2] for c in counts]
                  and [abs(cx - x) < 0.05 for cx, x in zip(sorted(c[2] for c in counts), (0.0, 3.0))] == [True, True],
                  f"{counts}")


# ── A29·A30 IncludeWallInGeneral + RobustContact(모델 GENERAL) ─────────────────────────────────────────────────────
GEN9 = ("*SET_PART_LIST\n" + f10(9) + f10(1) + "*CONTACT_AUTOMATIC_GENERAL_ID\n" + f"{5:10d}usergen\n" + f10(9, 0, 2, 0)
        + f10(0.2, 0.1) + f10(1.0, 1.0))


def seg_sets(t):
    """*SET_SEGMENT(_TITLE) → {SID: [절점 넷 frozenset…]}."""
    out = {}
    for kw in ("*SET_SEGMENT", "*SET_SEGMENT_TITLE"):
        for _, rows in R.kw_blocks(t, kw):
            k = 1 if kw.endswith("_TITLE") else 0
            if len(rows) <= k:
                continue
            sid = R.try_(lambda: int(rows[k][:10]), -1)
            out[sid] = [frozenset(R.try_(lambda: R.ints(r[:40], 10), [])) for r in rows[k + 1:]]
    return out


def a29():
    print("[A29] IncludeWallInGeneral + RobustContact(모델에 GENERAL) — 바닥판을 RobustContact 세그먼트 묶음에 넣는다 (예전엔 rc 1)")
    # 파트 1·2 정육면체가 x=1 면에서 TIED 로 붙고, 모델 GENERAL(파트 묶음 9 = 1·2)
    tied = "*CONTACT_TIED_SURFACE_TO_SURFACE_ID\n" + f"{7:10d}bond\n" + f10(1, 2, 3, 3) + f10(0.0, 0.0) + f10(1.0, 1.0)
    gen12 = GEN9.replace(f10(9) + f10(1), f10(9) + f10(1, 2))
    deck = ("*KEYWORD\n" + R.node_block(R.cubes(2, dx=1.0)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1)
            + R.part(2) + R.SOLID1 + R.ELASTIC + tied + gen12 + "*END\n")
    d, rc, log = R.run("m2_a29_one", {"model.k": deck}, R.drop([0], "IncludeWallInGeneral,True\nRobustContact,True\n"))
    rs = runs_in_order(d, "DropSet.k")
    t = rs[0][1] if rs else ""
    check("[A29] 한 각도: rc 0·Traceback 없음, DropSet.k 하나", rc == 0 and R.no_tb(log) and len(rs) == 1, f"rc={rc} " + log[-500:])
    plate = sorted(set(R.part_cards(t)) - {1, 2})
    pn = {n for lst in R.elements(t).values() for pid, ns in lst if plate and pid == plate[0] for n in ns}
    ss = [f for f in card1s(t, "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID") if len(f) >= 3]
    sets = seg_sets(t)
    segs = sets.get(ss[0][0], []) if len(ss) == 1 and ss[0][2] == 0 else []
    on_plate = [s for s in segs if s and s <= pn]
    check("[A29] 한 각도: 모델 GENERAL 이 바뀐 SINGLE_SURFACE 하나가 세그먼트 묶음(SSTYP 0)을 가리키고 그 묶음에 바닥판 면이 든다",
          len(plate) == 1 and len(ss) == 1 and ss[0][2] == 0 and len(on_plate) > 0, f"plate={plate} ss={ss} 묶음 {list(sets)} 바닥판 면 {len(on_plate)}")
    # x=1 에서 맞붙은 두 면(파트 1 의 절점 2·3·7·6, 파트 2 의 9·12·16·13)은 TIED 면 — 모델 면은 12 - 2 = 10
    tied_faces = [s for s in segs if s in (frozenset({2, 3, 7, 6}), frozenset({9, 12, 16, 13}))]
    check("[A29] 한 각도: TIED 로 붙은 x=1 면은 여전히 묶음에서 빠진다(바닥판만 더했다)", bool(segs) and not tied_faces and len(segs) - len(on_plate) == 10,
          f"TIED 면 {tied_faces} 모델 면 {len(segs) - len(on_plate)}")
    check("[A29] 한 각도: 바닥판을 RobustContact 세그먼트 묶음 범위에 넣었다고 알린다", "IncludeWallInGeneral" in log and "세그먼트 묶음" in log,
          log[-500:])
    # 여러 각도도 각도마다 바닥판 면을 그 묶음에 넣는다(미룬 일 A86 — 예전엔 묶음을 각도마다 덱에 싣지 못해 rc 1 이었다)
    two = R.drop([0, 30], "IncludeWallInGeneral,True\nRobustContact,True\n")
    runs2 = [("Fast",) + R.run("m2_a29_two", {"model.k": deck}, two)]
    if R.KMM_CMD[0] == R.PY:   # 비 Fast 경로(Fast 초기화 실패)는 소스로만 탈 수 있다
        runs2.append(("비 Fast",) + run_nofast("a29_two_nofast", {"model.k": deck}, two))
    for tag, d2, rc2, log2 in runs2:
        rs2 = runs_in_order(d2, "DropSet.k")
        got = []
        for _, t2, _ in rs2:
            pl2 = sorted(set(R.part_cards(t2)) - {1, 2})
            pn2 = {n for lst in R.elements(t2).values() for pid, ns in lst if pl2 and pid == pl2[0] for n in ns}
            ss2 = [f for f in card1s(t2, "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID") if len(f) >= 3]
            segs2 = seg_sets(t2).get(ss2[0][0], []) if len(ss2) == 1 and ss2[0][2] == 0 else []
            got.append(len([s for s in segs2 if s and s <= pn2]))
        check(f"[A29] 여러 각도({tag}): rc 0, 각도마다 SINGLE_SURFACE 의 세그먼트 묶음에 바닥판 면이 든다(미룬 일 A86 — 예전엔 rc 1)",
              rc2 == 0 and R.no_tb(log2) and len(rs2) == 2 and all(got), f"rc={rc2} 바닥판 면 {got} " + log2[-400:])


def a30():
    print("[A30] 도움말 — IncludeWallInGeneral 의 종료 코드 1 조건")
    sys.path.insert(0, str(R.GEN))
    from KooCLIHelp import kmm_catalog   # noqa: E402
    keys = [k for m in kmm_catalog.CATALOG.modes if m.name == "DROP_ATTITUDE" for k in m.keys if k.name == "IncludeWallInGeneral"]
    desc = keys[0].desc if keys else ""
    check("[A30] DROP_ATTITUDE IncludeWallInGeneral 설명에 종료 코드 1 조건(분해·범위)과 여러 각도·RobustContact 범위가 있다",
          "종료 코드 1" in desc and "DecomposeGeneralContact" in desc and "RobustContact" in desc and "여러 각도" in desc, desc)


# ── A31 v131 리뷰 R8 남은 둘 — 「짝」 D2R 닫힘, 비 Fast 경로 RigidWall ─────────────────────────────────────────────
def d2r(sw, code, entno, rel, paired):
    """덱 D2R 한 세트 — paired 1 = 파트 1 변형→강체, -1 = 강체→변형(test_v131_review R6 과 같은 꼴)."""
    c2 = f10(0, 0, 0, 0.0, 1, 0, 0.0) + f10(1, 0) if paired >= 0 else f10(0, 0, 0, 0.0, 0, 1, 0.0) + f10(1)
    return "*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(sw, code, 0.0, "1e20", 0.0, entno, rel, paired) + c2


def d2r_deck(extra):
    """파트 1·2·3(육면체) + 접촉 1(사용자: 1→2)·2(바닥: 1→3) + extra."""
    con = lambda cid, name, ms: f"*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID\n{cid:10d}{name}\n" + f10(1, ms, 3, 3) + f10(0.1, 0.1) + f10(1.0, 1.0)
    return ("*KEYWORD\n*CONTROL_TERMINATION\n" + f10(0.001) + R.node_block(R.cubes(3)) + "*ELEMENT_SOLID\n"
            + "".join(R.hex_row(k + 1, k + 1, 8 * k + 1) for k in range(3)) + "".join(R.part(k + 1) for k in range(3)) + R.SOLID1 + R.ELASTIC
            + con(1, "user", 2) + con(2, "floor", 3) + extra + "*END\n")


DYN3 = ("*KEYWORD\n" + R.node_block({k: (x, y, z + 0.01) for k, (x, y, z) in R.cubes(3).items()}) + "*ELEMENT_SOLID\n"
        + "".join(R.hex_row(k + 1, k + 1, 8 * k + 1) for k in range(3)) + "*END\n")
DTI_FLOOR = ("*Inputfile\nmodel.k\n*Mode\nDYNAIN_TO_INITIAL,1\n**DynainToInitial,1\n*DynainPath,dynain\n*IncludeStress,True\n"
             "*RemovePartbyID,3\n*RemoveContactbyID,2\n**EndDynainToInitial\n*End\n")


def d2r_sws(t):
    return sorted(R.try_(lambda: int(rows[0][:10]), -1) for _, rows in R.kw_blocks(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC") if rows)


# Fast 초기화를 일부러 실패시켜 여러 각도 DROP 의 비 Fast 경로를 탄다(_CacheBaseKeyword 가 예외) — 소스로만 돌 수 있다
WRAP = """# 시험용 — Fast 초기화를 실패시켜 KMM 을 돌린다
import runpy, sys
gen = sys.argv[1]
sys.path.insert(0, gen)
import KooCAEManager.KooDynaAdvancedModification as M
def _boom(self, *a, **k):
    raise RuntimeError("시험: Fast 초기화 실패")
M.KooDynaAdvancedModification._CacheBaseKeyword = _boom
sys.argv = [gen + "/KooMeshModifier.py", "opt.txt"]
runpy.run_path(gen + "/KooMeshModifier.py", run_name="__main__")
"""


def run_nofast(name, files, opt):
    import subprocess, tempfile, os
    d = Path(tempfile.mkdtemp(prefix=f"m2_{name}_", dir=os.environ.get("V131_TMP") or None))
    for fn, text in {**files, "wrap.py": WRAP}.items():
        (d / fn).write_text(text)
    (d / "opt.txt").write_text(opt)
    r = subprocess.run([R.PY, "wrap.py", str(R.GEN)], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
    return d, r.returncode, r.stdout + r.stderr


def a31():
    print("[A31] v131 리뷰 R8 남은 둘 — 서로 가리키지 않는 「짝」 D2R 닫힘, Fast 초기화가 실패한 여러 각도 RigidWall")
    # F2 — 바닥 세트 40 이 사용자 세트 10 을 짝(PAIRED 1·RELSW 10)이라 적었지만 10 은 20 과 짝이다. 접촉 2 를 지우면 40 만 지운다
    d, rc, log = R.run("m2_a31_asym", {"model.k": d2r_deck(d2r(20, 2, 1, 10, 1) + d2r(10, 4, 1, 20, -1) + d2r(40, 2, 2, 10, 1)),
                                       "dynain": DYN3}, DTI_FLOOR)
    sws = d2r_sws(R.read(d, "model_dti.k"))
    check("[A31] F2 바닥 세트 40 이 짝이라 적은 사용자 세트 10(짝은 20)은 남는다 — 40 만 지운다", rc == 0 and sws == [10, 20], f"rc={rc} {sws} " + log[-300:])
    # 지운 짝(20↔10)을 짝이 아닌 사용자 세트 30(PAIRED 0·RELSW 20)·50(RELSW 30)이 가리키면 — 남기면 없는 세트를 가리켜 예전처럼 함께
    # 지우되, 짝이 아니라 가리켜서 지운 것을 따로 알린다
    d, rc, log = R.run("m2_a31_dep", {"model.k": d2r_deck(d2r(20, 2, 2, 10, 1) + d2r(10, 4, 2, 20, -1) + d2r(30, 2, 1, 20, 0)
                                                          + d2r(50, 4, 1, 30, 0)), "dynain": DYN3}, DTI_FLOOR)
    sws = d2r_sws(R.read(d, "model_dti.k"))
    check("[A31] F2 지운 짝을 RELSW 로 가리키는 짝 아닌 세트 30·50: 예전처럼 함께 지우고 「짝이 아니지만」 따로 알린다",
          rc == 0 and sws == [] and "짝이 아니" in log and "30" in log, f"rc={rc} {sws} " + log[-400:])
    # F3 — Fast 초기화가 실패하면 여러 각도 DROP 이 비 Fast 경로를 탄다. RigidWall 바닥은 바닥판 파트가 없어 둘째 각도에서 죽었다
    if R.KMM_CMD[0] != R.PY:
        check("[A31] F3 비 Fast 경로(컴파일본은 Fast 를 끌 수 없어 건너뜀)", True)
        return
    opt = R.drop([0, 30], "DropSurface,RigidWall\nRunID,101,102\n")   # Run 폴더 이름을 고정해 각도 차례로 견준다
    d, rc, log = run_nofast("a31_nofast", {"model.k": R.cube_deck()}, opt)
    rs = C.runs_of(d, "DropSet.k")
    df, rcf, logf = R.run("m2_a31_fast", {"model.k": R.cube_deck()}, opt)
    rf = C.runs_of(df, "DropSet.k")
    check("[A31] F3 비 Fast 2각도 RigidWall: rc 0·Traceback 없음, Fast 초기화 실패 경로를 탔다, DropSet.k 둘",
          rc == 0 and R.no_tb(log) and "Fast DOE mode 초기화 실패" in log and len(rs) == 2, f"rc={rc} runs={len(rs)} " + log[-400:])
    for k in range(min(len(rs), len(rf))):
        w, wf = C.walls(rs[k][1]), C.walls(rf[k][1])
        rm = C.directive(rs[k][2], "RemoveRigidWallbyID")
        check(f"[A31] F3 각도 {k + 1}: 바닥 강체벽 하나(앞 각도 벽이 남지 않는다), 번호·평면이 Fast 와 같고 다음 단계가 그 벽을 지운다",
              len(w) == 1 and w == wf and rm == [str(w[0][1])], f"비 Fast {w} Fast {wf} 지움 {rm}")


# ── A32 mesh_size 가드·단위계 판정(짝수 재질 중앙값) ─────────────────────────────────────────────────────────────────
def a32():
    print("[A32] 임팩터 메시 크기 가드(실린더 가장 큰 치수)·짝수 재질 밀도 중앙값 — 동작은 그대로, 알린다")
    import json
    # MeshSize 없음 — 기본값 0.001 이 치수에 비해 너무 잘아 가장 큰 치수(본체 높이 2.0)/8 = 0.25 로 바뀐다. 앞 반지름 0.3 은 요소 두 개도 안 된다
    imp = "ImpactorType,Cylinder\nImpactorDimension,0.3,0.4,0.2,2.0,0.4\n"
    d, rc, log = R.run("m2_a32_mesh", {"model.k": C.PLATE}, C.dwi_opt("DampingSpring", imp).replace("MeshSize,0.25\n", ""))
    rs = runs_in_order(d, "DropWeightImpactTestSet.k")
    js = sorted(Path(d).glob("runs/Run_*/DropWeightImpactTestSet.json"))
    ms = R.try_(lambda: json.loads(js[0].read_text())["impactor"]["mesh_size"], None) if js else None
    check("[A32] 실린더 MeshSize 없음: rc 0, 메시 크기는 예전처럼 가장 큰 치수/8 = 0.25", rc == 0 and len(rs) == 1 and ms is not None and R.near(ms, 0.25),
          f"rc={rc} mesh_size={ms} " + log[-300:])
    check("[A32] 실린더 MeshSize 없음: 가장 작은 치수(0.2)가 메시 크기의 두 배도 안 돼 그 부분이 거칠다고 알린다(⚠️·MeshSize)",
          "⚠️" in log and "거칠" in log and "MeshSize" in log, log[-600:])
    # 재질 둘(짝수) — 밀도 2.7e-9(ton-mm-s)·1000(kg-m-s): 가운데 두 값의 단위계가 엇갈린다. 예전처럼 위쪽(1000 → g 9.81)으로 판정하고 알린다
    two = C.PLATE.replace("*END\n", "*MAT_ELASTIC\n" + f10(2, 1000.0, 70000, 0.33) + "*END\n")
    opt = C.dwi_opt("DampingSpring", C.IMPS[0][1]).replace("Gravity,9810\n", "")
    d, rc, log = R.run("m2_a32_median", {"model.k": two}, opt)
    check("[A32] 짝수 재질(2.7e-9·1000), Gravity 없음: rc 0, 예전처럼 위쪽 값으로 g = 9.81", rc == 0 and "g = 9.81" in log, f"rc={rc} " + log[-400:])
    check("[A32] 짝수 재질: 가운데 두 밀도의 단위계가 엇갈린다고 알린다(⚠️·Gravity 키)", "엇갈" in log and "Gravity" in log and "⚠️" in log, log[-600:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a26)
    for f in (a25, a26, a29, a30, a31, a32):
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
