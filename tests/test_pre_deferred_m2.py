#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M2(DWI·충격·낙하 모드)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M2.

  [A25] DWI BoundaryDistance(DampingSpring)가 바깥 요소를 지울 때 PID 0 *ELEMENT_MASS·*SET_NODE·*BOUNDARY_SPC_NODE 만 가리키는
        절점까지 *NODE 에서 지워 그 카드가 없는 절점을 가리켰다 → 그 절점은 남기고 알린다
  [A26] 파트 지정(GenerationMode Part) DWI 의 3단 원통(Dimension 7값)이 NotImplementedError 로 죽었다 → 가운데 단 파트·재질·
        TIED 둘·초기 속도를 다른 두 경로와 같게 만든다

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
        if nrun > 1:   # 2X1 충격점 = 판 파트 x 최소·최대(0·3), y 가운데. 경계 상자 가운데는 사면체 절점 탓에 조금(< 0.05) 어긋난다
            check(f"[A26] {locmode}: 충격점마다 장치가 쌓이지 않는다(TIED·초기 속도 수가 같고 가운데 단은 제 충격점 x 0·3 에)",
                  len({c[:2] for c in counts}) == 1 and [c[2] is not None and abs(c[2] - x) < 0.05 for c, x in zip(counts, (0.0, 3.0))] == [True, True],
                  f"{counts}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a26)
    for f in (a25, a26):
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
