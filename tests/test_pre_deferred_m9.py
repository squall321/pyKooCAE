#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M9(KMM 적대 리뷰가 찾은 기존 결함 — 원문 블록 중복·표와 곡선·HOURGLASS·MERGE 경로 등)를 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M9 — 둘째 차례 KMM 적대 리뷰(M01~M05)와 M7·M8 이 찾은 것.

  [A208] (리뷰 M01, 🔴 조용한 손상) KMM 이 해석하지 않는 키워드의 같은 글 원문 블록이 둘이면 출력에 하나만 남았다(rc 0) —
         *LOAD_SHELL_SET·*LOAD_NODE_SET 두 번이면 하중 절반, 같은 글 원문 강체벽 둘이면 하나 빠져 덱 D2R CODE 3 ENTNO 가 없는 벽을
         가리켰다. 원문 꼬리의 중복 거르기(KooRawKeywordDedup)가 매니저 판과의 중복(0aa1ef7e 가 막은 두 벌 출력)뿐 아니라 원문끼리의
         같은 글도 한 번만 썼다 → 매니저(덱 자리 강체벽 기록기 포함)가 이미 쓴 만큼만 개수로 거르고, 원문끼리는 거르지 않는다

실행: venv312/bin/python tests/test_pre_deferred_m9.py [항목…]   (항목 없으면 모두 — 예: a208)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — 블록 읽기·Run 폴더 읽기를 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def kw_list(t):
    return [ln.split()[0].upper() for ln in t.splitlines() if ln.startswith("*")]


# ── A208 원문 블록 중복 ────────────────────────────────────────────────────────────────────────────────────────
CYL = "*RIGIDWALL_GEOMETRIC_CYLINDER\n" + f10(0, 0, 0, 0.0, "1.0E+20") + f10(0.0, 0.0, -7.0, 0.0, 0.0, -6.0, 0.0) + f10(0.5, 2.0)


def pw(rwid, z):
    return "*RIGIDWALL_PLANAR_ID\n" + f10(rwid) + f10(0, 0, 0, 0.0, 0.0, "1.0E+20", 1.0) + f10(0.0, 0.0, float(z), 0.0, 0.0, float(z) + 1, 0.0, 0.0)


def d2r(entno):
    return "*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(5, 3, 0.0, 0.0, 0.0, entno, 0, 0) + f10(0, 0, 0, 0.0, 1, 0, 0.0) + f10(1, 0, "PART")


def wall_tags(t):
    """출력 강체벽 차례 — 원기둥은 'C', KMM 바닥 벽(*RIGIDWALL_PLANAR_MOVING_FORCES_ID)은 'F', 덱 평면 벽은 RWID."""
    return [("C" if "CYLINDER" in kw else "F" if "MOVING_FORCES" in kw else rid) for kw, rid, _ in C.walls(t)
            if kw != "*RIGIDWALL_FORCE_TRANSDUCER"]


def a208():
    print("[A208] 같은 글 원문 블록 둘 — 둘 다 남는다(매니저가 이미 쓴 같은 카드만 그 수만큼 거른다)")
    shell = ("*ELEMENT_SHELL\n" + f"{11:8d}{2:8d}{1:8d}{2:8d}{3:8d}{4:8d}\n" + R.part(2, 2) + "*SECTION_SHELL\n" + f10(2, 2)
             + f10(0.1, 0.1, 0.1, 0.1))
    common = ("*SET_NODE_LIST\n" + f10(1) + f10(5, 6, 7, 8) + "*SET_SHELL_LIST\n" + f10(1) + f10(11)
              + "*DEFINE_CURVE\n" + f10(1) + f"{0.0:>20}{1.0:>20}\n{1.0:>20}{1.0:>20}\n")
    blocks = {"LOAD_SHELL_SET": "*LOAD_SHELL_SET\n" + f10(1, 1, 1.0, 0.0),
              "LOAD_NODE_SET": "*LOAD_NODE_SET\n" + f10(1, 3, 1, -1.0, 0),
              "RIGIDWALL_GEOMETRIC_SPHERE": "*RIGIDWALL_GEOMETRIC_SPHERE\n" + f10(0, 0, 0, 0.0, "1.0E+20")
                                            + f10(0.5, 0.5, -3.0, 0.5, 0.5, -2.0, 0.0) + f10(1.0)}
    for kw, blk in blocks.items():
        d, rc, log = R.run(f"a208_{kw.lower()}", {"model.k": R.cube_deck(shell + common + blk + blk)})
        out = R.read(d, "model_trans.k")
        n = kw_list(out).count("*" + kw)
        check(f"[A208] *{kw} 같은 글 두 블록 → 출력에도 두 블록(예전 하나 — 하중 절반)", rc == 0 and n == 2, f"rc {rc} 블록 {n}")
    # 한 번만 있는 원문 블록은 한 번 — 두 벌로 늘지 않는다(0aa1ef7e 가 막은 것)
    d, rc, log = R.run("a208_once", {"model.k": R.cube_deck(shell + common + blocks["LOAD_NODE_SET"])})
    out = R.read(d, "model_trans.k")
    check("[A208] 한 번만 있는 원문 *LOAD_NODE_SET 은 한 번(두 벌로 늘지 않는다)", rc == 0 and kw_list(out).count("*LOAD_NODE_SET") == 1,
          f"rc {rc} {kw_list(out).count('*LOAD_NODE_SET')}")
    # 왕복(출력을 다시 입력으로)·MERGE_K(공용 기록기 뒤 원문 거르기를 한 번 더)·DECOMPOSE_K(globals.k) — 두 벌 그대로, 늘지도 줄지도 않는다
    twice = R.cube_deck(shell + common + blocks["LOAD_NODE_SET"] * 2 + CYL * 2)
    d, rc, log = R.run("a208_rt1", {"model.k": twice})
    d2, rc2, log2 = R.run("a208_rt2", {"model.k": R.read(d, "model_trans.k")})
    rt = R.read(d2, "model_trans.k")
    check("[A208] 왕복 두 번: *LOAD_NODE_SET·원문 원기둥 벽 두 벌 그대로", rc == rc2 == 0 and kw_list(rt).count("*LOAD_NODE_SET") == 2
          and wall_tags(rt) == ["C", "C"], f"rc {rc}/{rc2} {kw_list(rt).count('*LOAD_NODE_SET')} {wall_tags(rt)}")
    mopt = "*Inputfile\nmodel.k\n*Mode\nMERGE_K,1\n**MergeK,1\n**EndMergeK\n*End\n"
    d, rc, log = R.run("a208_merge", {"model.k": twice}, mopt)
    mg = R.read(d, "model_merged.k")
    check("[A208] MERGE_K: 두 벌 그대로", rc == 0 and kw_list(mg).count("*LOAD_NODE_SET") == 2 and wall_tags(mg) == ["C", "C"],
          f"rc {rc} {kw_list(mg).count('*LOAD_NODE_SET')} {wall_tags(mg)}")
    dopt = "*Inputfile\nmodel.k\n*Mode\nDECOMPOSE_K,1\n**DecomposeK,1\nOutputDir,dec\n**EndDecomposeK\n*End\n"
    d, rc, log = R.run("a208_dec", {"model.k": twice}, dopt)
    gl = R.read(Path(d) / "dec", "globals.k")
    check("[A208] DECOMPOSE_K globals.k: 두 벌 그대로(예전에도 맞던 길)", rc == 0 and kw_list(gl).count("*LOAD_NODE_SET") == 2
          and wall_tags(gl) == ["C", "C"], f"rc {rc} {kw_list(gl).count('*LOAD_NODE_SET')} {wall_tags(gl)}")

    # 같은 글 원문 강체벽 — 덱 정의 차례와 수가 그대로(R16 *DEFORMABLE_TO_RIGID_AUTOMATIC Remark 2: 강체벽 번호 = 정의 차례)
    inc = lambda *names: "*INCLUDE\n" + "".join(n + "\n" for n in names)
    cases = {
        "main_cc": ({"model.k": R.cube_deck(CYL + CYL + d2r(2))}, ["C", "C"]),
        "main_1cc": ({"model.k": R.cube_deck(pw(1, -1) + CYL + CYL + d2r(3))}, [1, "C", "C"]),
        "main_c1c": ({"model.k": R.cube_deck(CYL + pw(1, -1) + CYL + d2r(3))}, ["C", 1, "C"]),
        "inc_cc": ({"model.k": R.cube_deck(inc("c.k") + inc("c.k") + d2r(2)), "c.k": "*KEYWORD\n" + CYL + "*END\n"}, ["C", "C"]),
        "inc_1c4c": ({"model.k": R.cube_deck(pw(1, -1) + inc("c.k") + pw(4, -4) + inc("c.k") + d2r(4)),
                      "c.k": "*KEYWORD\n" + CYL + "*END\n"}, [1, "C", 4, "C"]),
    }
    for name, (files, want) in cases.items():
        d, rc, log = R.run(f"a208_{name}", files)
        got = wall_tags(R.read(d, "model_trans.k"))
        check(f"[A208] TRANSFORM 0 원문 벽 {name}: 강체벽 {want}(덱 차례·수 그대로)", rc == 0 and got == want, f"rc {rc} {got}")
    # 낙하 — 바닥이 판(Plane)이면 KMM 벽이 없다(예전 차례 기록기 길), 강체벽(RigidWall)이면 바닥 벽이 덱 벽 뒤에. 두 각도는 Fast 캐시 길
    files = {"model.k": R.cube_deck(pw(1, -1) + CYL + CYL + d2r(3))}
    for tag, extra, rolls, want in (("plane", "", [0], [1, "C", "C"]),
                                    ("rigidwall", "DropSurface,RigidWall\n", [0], [1, "C", "C", "F"]),
                                    ("rigidwall2", "DropSurface,RigidWall\n", [0, 30], [1, "C", "C", "F"])):
        d, rc, log = R.run(f"a208_drop_{tag}", files, R.drop(rolls, extra))
        decks = R.dropsets(d)
        got = [wall_tags(t) for t in decks]
        ent = [[R.try_(lambda: int(rows[0][50:60]), -1) for kw, rows in C.blocks_like(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC") if rows]
               for t in decks]
        check(f"[A208] DROP {tag}({len(rolls)}각도): 강체벽 {want} — 덱 D2R ENTNO 3 이 둘째 원기둥", rc == 0 and len(decks) == len(rolls)
              and all(g == want for g in got) and all(e == [3] for e in ent), f"rc {rc} {got} {ent}")

    # 거르기 규칙 자체 — 매니저가 쓴 같은 카드는 그 수만큼만 거르고, 원문끼리는 거르지 않는다
    if os.environ.get("KMM_BIN"):
        print("  (KMM_BIN — 거르기 함수 직접 판정은 건너뛴다)")
        return
    sys.path.insert(0, str(R.GEN))
    from KooCAEManager.KooRawKeywordDedup import filter_duplicate_raw_blocks as flt
    X, Y = ["         1         3         1      -1.0         0"], ["         2         3         1      -2.0         0"]
    raw = {"LOAD_NODE_SET": [X, list(X), Y]}
    w1 = "*LOAD_NODE_SET\n" + X[0] + "\n"
    got = {k: [b for _, b in flt(raw, {}, txt, set())] for k, txt in (("none", ""), ("once", w1), ("twice", w1 + w1))}
    check("[A208] 거르기: 매니저 판 없음 → 원문 셋 다(같은 글 둘 포함)", got["none"] == [X, X, Y], f"{got['none']}")
    check("[A208] 거르기: 매니저가 같은 카드 한 번 → 원문 같은 글 하나만 거르고 나머지(0aa1ef7e 두 벌 출력 막기 그대로)",
          got["once"] == [X, Y], f"{got['once']}")
    check("[A208] 거르기: 매니저가 같은 카드 두 번 → 원문 같은 글 둘 다 거른다", got["twice"] == [Y], f"{got['twice']}")
    check("[A208] 거르기: 해석 표시된 키워드는 예전처럼 건너뛴다", flt(raw, {"LOAD_NODE_SET": True}, "", set()) == [])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a208)
    for f in (a208,):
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
