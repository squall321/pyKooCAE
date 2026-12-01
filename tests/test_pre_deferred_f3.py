#!/usr/bin/env python3
# 전처리 미룬 일 묶음 F3(경계 번호 겹침·DWI 충격 지점 강체화·DampingSpring 빈 셋·DTI 찌꺼기·복합재 층 빈 칸)을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 F3 — F1·M6 이 고치다 찾은 것.

  [A167] (M6 발견) 덱 …_ID 경계(*BOUNDARY_SPC_SET_ID·*BOUNDARY_PRESCRIBED_MOTION_NODE_ID·_RIGID_ID)가 덱 ID 를 경계 매니저의 사전
         키로 써, ID 없는 경계(*BOUNDARY_SPC_NODE·_SPC_SET·_PRESCRIBED_MOTION_NODE)가 받은 자동 번호나 종류가 다른 덱 ID 와 겹치면 앞
         경계가 rc 0 으로 사라졌다(*BOUNDARY_SPC_NODE + *BOUNDARY_SPC_SET_ID 1 → SPC_NODE 소실). DTI 가 dynain 의 경계를 합칠 때도 같은
         키를 덮었다 → 겹치면 자동 번호 쪽을 새 번호로 옮기고(덱 번호는 그대로 쓴다), 둘 다 덱 번호면 새 키에 담는다

실행: venv312/bin/python tests/test_pre_deferred_f3.py [항목…]   (항목 없으면 모두 — 예: a167)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다 — dynain 은 앞 단계 덱 절점을 옮기고 초기 응력 카드를 단 것으로 대신한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — DTI 실행·Run 폴더 읽기·DWI 옵션을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def rows_of(t, kw):
    """정확히 kw 인 블록마다 데이터 줄 목록(줄 끝 공백 뺌)."""
    return [[r.rstrip() for r in rows] for _, rows in R.kw_blocks(t, kw)]


# ── A167 경계 번호 겹침 ────────────────────────────────────────────────────────────────────────────────────────
A167_SET = "*SET_NODE_LIST\n" + f10(5) + f10(5, 6, 7, 8)
A167_SPCN = "*BOUNDARY_SPC_NODE\n" + f10(1, 0, 1, 1, 1, 0, 0, 0)
A167_SPCS = "*BOUNDARY_SPC_SET\n" + f10(5, 0, 0, 0, 1, 0, 0, 0)
A167_PMN = "*BOUNDARY_PRESCRIBED_MOTION_NODE\n" + f10(2, 1, 0, 7, 1.0)
A167_CURVE = "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{1.0:>20}\n"


def a167_ssid(i):
    return "*BOUNDARY_SPC_SET_ID\n" + f"{i:10d}fix\n" + f10(5, 0, 1, 1, 1, 1, 1, 1)


def a167_pmnid(i):
    return "*BOUNDARY_PRESCRIBED_MOTION_NODE_ID\n" + f"{i:10d}pmn\n" + f10(3, 2, 0, 7, 1.0)


def a167_pmrid(i):
    return "*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID\n" + f"{i:10d}pmr\n" + f10(1, 3, 0, 7, 1.0)


def bnd_state(t):
    """경계 [(키워드, ID 또는 None, 첫 데이터 카드 첫 칸)] — 덱 차례대로."""
    out = []
    for kw, rows in C.blocks_like(t, "*BOUNDARY_"):
        k = 1 if kw.endswith("_ID") else 0
        if len(rows) <= k:
            continue
        bid = R.try_(lambda: int(rows[0][:10]), -1) if k else None
        for r in rows[k:]:
            out.append((kw, bid, R.try_(lambda: int(r[:10]), -1)))
    return out


def has(st, kw, first, bid="any"):
    return any(k == kw and f == first and (bid == "any" or b == bid) for k, b, f in st)


def a167():
    print("[A167] 덱 …_ID 경계의 번호가 자동 번호·다른 종류 덱 번호와 겹쳐도 앞 경계가 사라지지 않는다(덱 번호는 그대로)")
    cases = (
        ("SPC_NODE + SPC_SET_ID 1", A167_SPCN + a167_ssid(1),
         [("*BOUNDARY_SPC_NODE", 1, None), ("*BOUNDARY_SPC_SET_ID", 5, 1)]),
        ("SPC_SET(번호 없음) + SPC_SET_ID 1", A167_SPCS + a167_ssid(1),
         [("*BOUNDARY_SPC_SET_ID", 5, 1), ("*BOUNDARY_SPC_SET_ID", 5, "other")]),
        ("PRESCRIBED_MOTION_NODE + SPC_SET_ID 1", A167_PMN + a167_ssid(1) + A167_CURVE,
         [("*BOUNDARY_PRESCRIBED_MOTION_NODE", 2, None), ("*BOUNDARY_SPC_SET_ID", 5, 1)]),
        ("PRESCRIBED_MOTION_NODE_ID 1 + SPC_SET_ID 1", a167_pmnid(1) + a167_ssid(1) + A167_CURVE,
         [("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID", 3, 1), ("*BOUNDARY_SPC_SET_ID", 5, 1)]),
        ("PRESCRIBED_MOTION_RIGID_ID 1 + SPC_SET_ID 1", a167_pmrid(1) + a167_ssid(1) + A167_CURVE,
         [("*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID", 1, 1), ("*BOUNDARY_SPC_SET_ID", 5, 1)]),
        ("SPC_NODE + PRESCRIBED_MOTION_NODE_ID 1", A167_SPCN + a167_pmnid(1) + A167_CURVE,
         [("*BOUNDARY_SPC_NODE", 1, None), ("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID", 3, 1)]),
        ("SPC_NODE + PRESCRIBED_MOTION_RIGID_ID 1", A167_SPCN + a167_pmrid(1) + A167_CURVE,
         [("*BOUNDARY_SPC_NODE", 1, None), ("*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID", 1, 1)]),
        ("SPC_NODE + SPC_SET_ID 9(겹치지 않음 — 예전에도 둘 다)", A167_SPCN + a167_ssid(9),
         [("*BOUNDARY_SPC_NODE", 1, None), ("*BOUNDARY_SPC_SET_ID", 5, 9)]),
    )
    for tag, extra, want in cases:
        d, rc, log = R.run("f3_a167", {"model.k": R.cube_deck(A167_SET + extra)})
        st = bnd_state(R.read(d, "model_trans.k"))
        ok = rc == 0 and len(st) == len(want)
        for kw, first, bid in want:
            if bid == "other":   # 번호 없던 SPC_SET — 덱 번호(1)와 다른 번호로 쓴다
                ok = ok and any(k == kw and f == first and b not in (None, 1) for k, b, f in st)
            else:
                ok = ok and has(st, kw, first, bid)
        check(f"[A167] TRANSFORM 0 {tag}: 경계가 모두 남고 덱 번호는 그대로", ok, f"rc={rc} {st} " + log[-300:])
    # 모드 길 — DROP 덱에도 남는다
    d, rc, log = R.run("f3_a167_drop", {"model.k": R.cube_deck(A167_SET + A167_SPCN + a167_ssid(1))}, R.drop([0], "RunID,101\n"))
    rs = C.runs_of(d, "DropSet.k")
    st = bnd_state(rs[0][1]) if rs else []
    check("[A167] DROP SPC_NODE + SPC_SET_ID 1: DropSet.k 에 절점 1 구속과 SPC_SET_ID 1 이 함께 남는다",
          rc == 0 and has(st, "*BOUNDARY_SPC_NODE", 1) and has(st, "*BOUNDARY_SPC_SET_ID", 5, 1), f"rc={rc} {st} " + log[-300:])
    # IMPORT_MERGE_K — 가져온 덱 안에서 겹친 경계도 둘 다 옮긴다
    base = R.cube_deck()
    imp = R.cube_deck(A167_SET + A167_SPCN + a167_ssid(1))
    d, rc, log = R.run("f3_a167_imo", {"base.k": base, "imp.k": imp}, R.IMO)
    out = R.read(d, "base_imported.k")
    st = bnd_state(out)
    check("[A167] IMPORT_MERGE_K 가져온 덱 SPC_NODE + SPC_SET_ID 1: 둘 다 옮긴다(예전엔 SPC_NODE 가 가져올 때 사라졌다)",
          rc == 0 and sum(1 for k, _, _ in st if k == "*BOUNDARY_SPC_NODE") == 1 and sum(1 for k, _, _ in st if k == "*BOUNDARY_SPC_SET_ID") == 1,
          f"rc={rc} {st} " + log[-300:])
    # DTI — dynain 의 경계(자동 번호 1)가 덱의 경계(자동 번호 1)를 덮지 않는다
    model = R.cube_deck(A167_SPCN)
    d1, rc1, _ = R.run("f3_a167_dti_s1", {"model.k": model}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d1, "DropSet.k")
    deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    dyn = C.dynain_of(model).replace("*END\n", "*BOUNDARY_SPC_NODE\n" + f10(2, 0, 0, 0, 1, 0, 0, 0) + "*END\n")
    _, rc2, log2, t2 = C.dti("f3_a167_dti", "DropSet.k", deck1, txt1, dyn)
    st = bnd_state(t2)
    check("[A167] DTI: dynain 의 *BOUNDARY_SPC_NODE(절점 2)가 덱의 *BOUNDARY_SPC_NODE(절점 1)를 덮지 않는다 — 둘 다 남는다",
          rc1 == 0 and rc2 == 0 and has(st, "*BOUNDARY_SPC_NODE", 1) and has(st, "*BOUNDARY_SPC_NODE", 2), f"rc={rc1}/{rc2} {st} " + log2[-300:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a167)
    for f in (a167,):
        if only and f.__name__ not in only:
            continue
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            import traceback
            traceback.print_exc()
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:500])
    sys.exit(1 if FAILS else 0)
