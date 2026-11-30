#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M2(DWI·충격·낙하 모드)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M2.

  [A25] DWI BoundaryDistance(DampingSpring)가 바깥 요소를 지울 때 PID 0 *ELEMENT_MASS·*SET_NODE·*BOUNDARY_SPC_NODE 만 가리키는
        절점까지 *NODE 에서 지워 그 카드가 없는 절점을 가리켰다 → 그 절점은 남기고 알린다

실행: venv312/bin/python tests/test_pre_deferred_m2.py (KMM 열 번 안팎, 몇 분)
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


if __name__ == "__main__":
    for f in (a25,):
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:500])
    sys.exit(1 if FAILS else 0)
