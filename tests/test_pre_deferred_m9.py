#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M9(KMM 적대 리뷰가 찾은 기존 결함 — 원문 블록 중복·표와 곡선·HOURGLASS·MERGE 경로 등)를 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M9 — 둘째 차례 KMM 적대 리뷰(M01~M05)와 M7·M8 이 찾은 것.

  [A208] (리뷰 M01, 🔴 조용한 손상) KMM 이 해석하지 않는 키워드의 같은 글 원문 블록이 둘이면 출력에 하나만 남았다(rc 0) —
         *LOAD_SHELL_SET·*LOAD_NODE_SET 두 번이면 하중 절반, 같은 글 원문 강체벽 둘이면 하나 빠져 덱 D2R CODE 3 ENTNO 가 없는 벽을
         가리켰다. 원문 꼬리의 중복 거르기(KooRawKeywordDedup)가 매니저 판과의 중복(0aa1ef7e 가 막은 두 벌 출력)뿐 아니라 원문끼리의
         같은 글도 한 번만 썼다 → 매니저(덱 자리 강체벽 기록기 포함)가 이미 쓴 만큼만 개수로 거르고, 원문끼리는 거르지 않는다
  [A213] (M8 발견, 🔴 예전부터) 옵션 없는 *DEFINE_TABLE(_TITLE) 이 그 곡선과 떨어져 나갔다 — 곡선은 곡선 매니저 자리에, 표는 원문 꼬리에
         써서 표끼리 붙었다(R16 *DEFINE_TABLE Remark 6: 표 바로 뒤에 그 곡선이 차례로) → 덱에서 그 표 바로 뒤에 읽은 곡선을 표 차례로 붙여
         표 바로 뒤에 쓴다(_2D·_3D 등 번호로 가리키는 꼴은 그대로)
  [A209] (리뷰 M04, 1월부터) *HOURGLASS 빈 QB/VDC·QW 를 실수 칸에 글자 'QM' 으로 썼다(R16 기본값 QM·0. — 빈 칸이 기본값) → 빈 칸은
         빈 칸으로, 덱 숫자는 그대로
  [A210] (리뷰 M05) 하위 폴더 상대 경로 덱(IMPORT_MERGE_K ImportFile imp/imp.k·*Inputfile sub/model.k·DTI DynainPath Output/dynain)이
         FileNotFoundError traceback 으로 멈췄다(리더가 덱 폴더로 옮긴 뒤 같은 상대 경로를 또 붙임) → 작업 폴더를 옮기지 않고 절대 경로로
  [A211] (리뷰 M03) *PART 의 SECID·MID '1.5' 가 알림 없이 0 → 값은 예전대로, SECID·MID 🔴·그 밖 정수 칸 ⚠️
  [A196] (M7 발견·리뷰 M02) REMESH_TETRA *PID 에 같은 PID 를 두 번 적으면 두 번 리메시 → 한 번만 + ⚠️
  [A214] (M8 발견) IMPORT_MERGE_K 가져온 곡선 번호가 기준 덱 원문 곡선류와 겹쳐도 알림이 없었다 → 출력 그대로 + ⚠️(B52 전)
  [A193] (M7 발견) IMPORT_MERGE_K 가 가져온 덱의 *RIGIDWALL_FORCE_TRANSDUCER 를 옮기지 못했다(🔴 rc 3) → TID·RWID·NSID 를 밀어 옮긴다
  [A195] (M7 발견, 주석만) 리더 덤프의 *RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID DISPLAY 카드 머리 주석 → PID RO E PR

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



# ── A213 옵션 없는 *DEFINE_TABLE 과 그 곡선 ───────────────────────────────────────────────────────────────────────────
def tcurve(lcid, title=None, y=1.0):
    return (f"*DEFINE_CURVE_TITLE\n{title}\n" if title else "*DEFINE_CURVE\n") + f10(lcid) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{y:>20}\n"


def table(tbid, values, title=None):
    return (f"*DEFINE_TABLE_TITLE\n{title}\n" if title else "*DEFINE_TABLE\n") + f10(tbid) + "".join(f"{v:>20}\n" for v in values)


def defseq(t):
    """출력의 곡선·표 블록 차례 [(키워드, 번호)] — *DEFINE_CURVE(_TITLE)·*DEFINE_TABLE…, 사이에 다른 키워드가 끼면 ('*', 키워드)."""
    out, lines = [], t.splitlines()
    for i, ln in enumerate(lines):
        if not ln.startswith("*"):
            continue
        kw = ln.split()[0].upper()
        if not kw.startswith(("*DEFINE_CURVE", "*DEFINE_TABLE")):
            out.append(("*", kw))
            continue
        rows = [x for x in lines[i + 1:i + 6] if not x.startswith("$")]
        rows = [x for x in (rows[1:] if kw.endswith("_TITLE") else rows) if x.strip()]   # _TITLE 첫 줄은 빈 줄이어도 제목
        out.append((kw, R.try_(lambda: int(rows[0][:10]), -1)))
    return out


def follows(t, tbid, lcids):
    """표 tbid 바로 뒤에 곡선 lcids 가 그 차례로 붙어 있는가(사이에 다른 키워드 없음), 표는 한 번만."""
    s = defseq(t)
    at = [i for i, (kw, n) in enumerate(s) if kw.startswith("*DEFINE_TABLE") and kw[13:16] not in ("_2D", "_3D") and n == tbid]
    if len(at) != 1:
        return False
    nxt = s[at[0] + 1:at[0] + 1 + len(lcids)]
    return [n for kw, n in nxt if kw in ("*DEFINE_CURVE", "*DEFINE_CURVE_TITLE")] == list(lcids)


TBL = (tcurve(9, "free") + table(100, [0.0, 100.0]) + tcurve(101) + tcurve(102, "rate100", 2.0)
       + table(200, [20.0, 80.0, 150.0], title="temp") + tcurve(201, "t20") + tcurve(202) + tcurve(203, "t150", 3.0)
       + "*DEFINE_TABLE_2D\n" + f10(300) + f"{0.0:>20}{9:>20}\n{1.0:>20}{101:>20}\n" + tcurve(8))


def a213():
    print("[A213] 옵션 없는 *DEFINE_TABLE(_TITLE) — 그 곡선이 표 바로 뒤에, 표 차례로(R16 *DEFINE_TABLE Remark 6)")
    d, rc, log = R.run("a213_t0", {"model.k": R.cube_deck(TBL)})
    out = R.read(d, "model_trans.k")
    check("[A213] TRANSFORM 0: 표 100 바로 뒤 곡선 101·102, 표 200(_TITLE) 바로 뒤 곡선 201·202·203",
          rc == 0 and follows(out, 100, [101, 102]) and follows(out, 200, [201, 202, 203]), f"rc {rc} {defseq(out)}")
    n2d = sum(1 for kw, _ in defseq(out) if kw == "*DEFINE_TABLE_2D")
    check("[A213] 표·곡선이 한 벌씩(원문 꼬리에 표가 다시 나가지 않는다), *DEFINE_TABLE_2D 는 그대로 하나",
          [kw for kw, _ in defseq(out)].count("*DEFINE_TABLE") == 1 and [kw for kw, _ in defseq(out)].count("*DEFINE_TABLE_TITLE") == 1
          and n2d == 1 and sorted(n for kw, n in defseq(out) if kw.startswith("*DEFINE_CURVE")) == [8, 9, 101, 102, 201, 202, 203],
          f"{defseq(out)}")
    # 왕복 — 다시 읽어도 그대로
    d2, rc2, log2 = R.run("a213_rt", {"model.k": out})
    rt = R.read(d2, "model_trans.k")
    check("[A213] 왕복: 표·곡선 차례 그대로, 표 한 벌", rc2 == 0 and follows(rt, 100, [101, 102]) and follows(rt, 200, [201, 202, 203])
          and defseq(rt) == defseq(out), f"{defseq(rt)}")
    # 낙하(RigidWall 두 각도 — Fast 캐시 길)·MERGE_K·DECOMPOSE_K(globals.k)
    d, rc, log = R.run("a213_drop", {"model.k": R.cube_deck(TBL)}, R.drop([0, 30], "DropSurface,RigidWall\n"))
    decks = R.dropsets(d)
    check("[A213] DROP 두 각도: 단계 덱마다 표 바로 뒤 그 곡선", rc == 0 and len(decks) == 2
          and all(follows(t, 100, [101, 102]) and follows(t, 200, [201, 202, 203]) for t in decks), f"rc {rc} {[defseq(t) for t in decks]}")
    mopt = "*Inputfile\nmodel.k\n*Mode\nMERGE_K,1\n**MergeK,1\n**EndMergeK\n*End\n"
    d, rc, log = R.run("a213_merge", {"model.k": R.cube_deck(TBL)}, mopt)
    mg = R.read(d, "model_merged.k")
    check("[A213] MERGE_K: 표 바로 뒤 그 곡선, 표 한 벌", rc == 0 and follows(mg, 100, [101, 102]) and follows(mg, 200, [201, 202, 203]),
          f"rc {rc} {defseq(mg)}")
    dopt = "*Inputfile\nmodel.k\n*Mode\nDECOMPOSE_K,1\n**DecomposeK,1\nOutputDir,dec\n**EndDecomposeK\n*End\n"
    d, rc, log = R.run("a213_dec", {"model.k": R.cube_deck(TBL)}, dopt)
    gl = R.read(Path(d) / "dec", "globals.k")
    check("[A213] DECOMPOSE_K globals.k: 표 바로 뒤 그 곡선, 표 한 벌", rc == 0 and follows(gl, 100, [101, 102])
          and follows(gl, 200, [201, 202, 203]), f"rc {rc} {defseq(gl)}")
    # 빈 제목 줄(_TITLE 의 첫 줄은 빈 줄이어도 제목이다) — 표·곡선 모두
    blank = ("*DEFINE_TABLE_TITLE\n\n" + f10(600) + f"{0.0:>20}\n{1.0:>20}\n" + "*DEFINE_CURVE_TITLE\n\n" + f10(601)
             + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{1.0:>20}\n" + tcurve(602) + tcurve(7))
    d, rc, log = R.run("a213_blank", {"model.k": R.cube_deck(blank)})
    out = R.read(d, "model_trans.k")
    check("[A213] 빈 제목 줄 표·곡선: 표 600 바로 뒤 곡선 601·602", rc == 0 and follows(out, 600, [601, 602]), f"rc {rc} {defseq(out)}")
    # 덱부터 규칙에 맞지 않는 표(바로 뒤가 곡선이 아님) — 예전처럼(원문 꼬리), 멈추지 않는다
    bad = table(400, [0.0, 1.0]) + "*DEFINE_TABLE_2D\n" + f10(401) + f"{0.0:>20}{9:>20}\n" + tcurve(9) + tcurve(10)
    d, rc, log = R.run("a213_bad", {"model.k": R.cube_deck(bad)})
    out = R.read(d, "model_trans.k")
    check("[A213] 바로 뒤가 곡선이 아닌 표(덱부터 R16 에 어긋남): 예전처럼 쓰고 rc 0", rc == 0 and R.no_tb(log)
          and [kw for kw, _ in defseq(out)].count("*DEFINE_TABLE") == 1, f"rc {rc} {defseq(out)}")



# ── A209 *HOURGLASS 빈 QB/VDC·QW ──────────────────────────────────────────────────────────────────────────────────
def hg_fields(t):
    """*HOURGLASS 데이터 줄 → {HGID: [칸 1~8 글(10칸)]}."""
    return {R.try_(lambda: int(r[:10]), -1): [r[k:k + 10] for k in range(0, 80, 10)] for kw, rows in C.blocks_like(t, "*HOURGLASS")
            if kw == "*HOURGLASS" for r in rows}


def a209():
    print("[A209] *HOURGLASS 빈 QB/VDC·QW 는 빈 칸으로(R16 기본값 QM·0.) — 실수 칸에 글자 'QM' 을 쓰지 않는다")
    hg = ("*HOURGLASS\n" + f10(1, 6, 0.1) + "*HOURGLASS\n" + f10(2, 4, 0.05, "", 1.5, 0.06, 0.02, 0.03)
          + "*HOURGLASS\n" + f10(3, 4, 0.05, "", 1.5, 0.06, "", 0.04))
    d, rc, log = R.run("a209_t0", {"model.k": R.cube_deck(hg)})
    out = R.read(d, "model_trans.k")
    f = hg_fields(out)
    check("[A209] HGID 1(QB/VDC·QW 빈 칸): 출력도 빈 칸, 'QM' 글 없음", rc == 0 and 1 in f and f[1][6].strip() == "" and f[1][7].strip() == ""
          and "QM" not in out, f"rc {rc} {f.get(1)}")
    check("[A209] HGID 2(0.02·0.03): 덱 값 그대로", 2 in f and R.try_(lambda: (float(f[2][6]), float(f[2][7])), None) == (0.02, 0.03), f"{f.get(2)}")
    check("[A209] HGID 3(QB 빈 칸·QW 0.04): 빈 칸과 값", 3 in f and f[3][6].strip() == "" and R.try_(lambda: float(f[3][7]), None) == 0.04,
          f"{f.get(3)}")
    # 예전 KMM 출력(실수 칸에 'QM')을 다시 읽어도 빈 칸으로 — 누적 체인에서 앞 단계 덱이 그 꼴이다
    old = "*HOURGLASS\n" + f10(1, 6, 0.1, "", 1.5, 0.06, "QM", "QM")
    d, rc, log = R.run("a209_oldqm", {"model.k": R.cube_deck(old)})
    f = hg_fields(R.read(d, "model_trans.k"))
    check("[A209] 예전 출력의 'QM' 글을 다시 읽으면 빈 칸으로 쓴다(rc 0)", rc == 0 and 1 in f and f[1][6].strip() == f[1][7].strip() == "",
          f"rc {rc} {f.get(1)}")
    # 낙하 덱(DropSet.k)에도
    d, rc, log = R.run("a209_drop", {"model.k": R.cube_deck(hg)}, R.drop([0]))
    decks = R.dropsets(d)
    check("[A209] DROP 덱에도 'QM' 글 없음·HGID 1 빈 칸", rc == 0 and len(decks) == 1 and "QM" not in decks[0]
          and hg_fields(decks[0]).get(1, [""] * 8)[6].strip() == "", f"rc {rc}")



# ── A210 IMPORT_MERGE_K ImportFile 하위 폴더 상대 경로 ────────────────────────────────────────────────────────────────
def a210():
    print("[A210] 하위 폴더 상대 경로 덱 — IMPORT_MERGE_K ImportFile imp/imp.k(인클루드 포함)·*Inputfile sub/model.k 가 traceback 없이 돈다")
    mesh = R.node_block({101 + j: (x, y, z + 5.0) for j, (x, y, z) in enumerate(R.CUBE)}) + "*ELEMENT_SOLID\n" + R.hex_row(101, 7, 101)
    imp = "*KEYWORD\n" + mesh + R.part(7) + R.SOLID1 + R.ELASTIC + "*END\n"
    imp_inc = "*KEYWORD\n*INCLUDE\nmesh.k\n" + R.part(7) + R.SOLID1 + R.ELASTIC + "*END\n"   # 인클루드는 그 덱 폴더(imp/) 기준
    opt = lambda fn: f"*Inputfile\nmodel.k\n*Mode\nIMPORT_MERGE_K,1\n**ImportMergeK,1\nImportFile,{fn}\n**End\n*End\n"
    for tag, files, fn in (("same", {"imp.k": imp}, "imp.k"), ("sub", {"imp/imp.k": imp}, "imp/imp.k"),
                           ("sub_inc", {"imp/imp.k": imp_inc, "imp/mesh.k": "*KEYWORD\n" + mesh + "*END\n"}, "imp/imp.k")):
        d = Path(R.tempfile.mkdtemp(prefix=f"m9_a210_{tag}_", dir=os.environ.get("V131_TMP") or None))
        for name, text in dict({"model.k": R.cube_deck()}, **files).items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text)
        (d / "opt.txt").write_text(opt(fn))
        r = R.subprocess.run(R.KMM_CMD + ["opt.txt"], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
        out = R.read(d, "model_imported.k")
        els = R.elements(out)
        check(f"[A210] ImportFile {fn}: rc 0·traceback 없음·병합 덱에 요소 둘(가져온 요소 포함)·출력은 본 모델 옆에",
              r.returncode == 0 and R.no_tb(r.stdout + r.stderr) and len(els) == 2 and len({p for v in els.values() for p, _ in v}) == 2
              and not (d / "imp" / "model_imported.k").exists(), f"rc {r.returncode} {(r.stdout + r.stderr)[-300:]}")
    # 본 모델이 하위 폴더 — 산출은 그 덱 옆(같은 폴더 덱과 같은 규칙)
    d = Path(R.tempfile.mkdtemp(prefix="m9_a210_main_", dir=os.environ.get("V131_TMP") or None))
    (d / "sub").mkdir()
    (d / "sub" / "model.k").write_text(R.cube_deck())
    (d / "opt.txt").write_text(R.TRANS.replace("model.k", "sub/model.k"))
    r = R.subprocess.run(R.KMM_CMD + ["opt.txt"], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
    check("[A210] *Inputfile sub/model.k: rc 0·traceback 없음·sub/model_trans.k", r.returncode == 0 and R.no_tb(r.stdout + r.stderr)
          and (d / "sub" / "model_trans.k").exists(), f"rc {r.returncode} {(r.stdout + r.stderr)[-300:]}")
    # DTI 의 dynain 이 하위 폴더 상대 경로(Output/dynain) — 같은 뿌리(예전 traceback). 절대 경로 dynain 은 예전처럼 작업 폴더가 그 폴더로
    # 옮겨져 _dti.k 가 거기 쓰이고(누적 러너가 쓰는 길 — 바뀌지 않음), 상대 경로는 작업 폴더에 쓴다
    for tag in ("abs", "rel"):
        d = Path(R.tempfile.mkdtemp(prefix=f"m9_a210_dti_{tag}_", dir=os.environ.get("V131_TMP") or None))
        (d / "Output").mkdir()
        (d / "model.k").write_text(R.cube_deck())
        (d / "Output" / "dynain").write_text(C.dynain_of(R.cube_deck()))
        dp = str(d / "Output" / "dynain") if tag == "abs" else "Output/dynain"
        (d / "opt.txt").write_text("*Inputfile\nmodel.k\n*Mode\nDYNAIN_TO_INITIAL,1\n**DynainToInitial,1\n**DynainPath," + dp
                                   + "\n*IncludeStress,True\n**EndDynainToInitial\n*End\n")
        r = R.subprocess.run(R.KMM_CMD + ["opt.txt"], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
        want = d / ("Output/model_dti.k" if tag == "abs" else "model_dti.k")
        check(f"[A210] DTI DynainPath {'절대 경로(예전 그대로 Output/model_dti.k)' if tag == 'abs' else 'Output/dynain(상대 — 작업 폴더에 model_dti.k)'}",
              r.returncode == 0 and R.no_tb(r.stdout + r.stderr) and want.exists(), f"rc {r.returncode} {(r.stdout + r.stderr)[-300:]}")



# ── A211 *PART 정수 칸의 정수 아닌 수 ─────────────────────────────────────────────────────────────────────────────
def a211():
    print("[A211] *PART SECID·MID 의 '1.5' — 예전처럼 0 으로 읽되 🔴, 그 밖 정수 칸(HGID 등)은 ⚠️(출력·종료 코드 예전 그대로)")
    deck = ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9)
            + "*PART\npartA\n" + f10(1, "1.0", "1.5", 0, 0, 0, 0, 0)           # SECID 1.0(정수값 — 알리지 않음) · MID 1.5
            + "*PART\npartB\n" + f10(2, 1, 2, "", "2.5", 0, 0, 0)               # HGID 2.5
            + R.SOLID1 + R.ELASTIC + "*MAT_ELASTIC\n" + f10(2, "7.85E-09", 210000.0, 0.3) + "*END\n")
    d, rc, log = R.run("a211", {"model.k": deck})
    out = R.read(d, "model_trans.k")
    pc = R.part_cards(out)
    red = [ln for ln in log.splitlines() if "🔴" in ln and "*PART" in ln and "MID '1.5'" in ln]
    warn = [ln for ln in log.splitlines() if "⚠️" in ln and "*PART" in ln and "HGID '2.5'" in ln]
    check("[A211] 출력은 예전 그대로 — PID 1 SECID 1·MID 0, 종료 코드 0", rc == 0 and pc.get(1) == (1, 0), f"rc {rc} {pc}")
    check("[A211] MID '1.5' 를 0 으로 읽었다고 🔴 한 줄(PID·칸·글)", len(red) == 1 and "PID 1" in red[0], f"{red}")
    check("[A211] HGID '2.5' 는 ⚠️ 한 줄(빈 칸·기본값으로 읽음)", len(warn) == 1 and "PID 2" in warn[0], f"{warn}")
    check("[A211] 정수값 '1.0' 은 알리지 않는다", not any("'1.0'" in ln and "*PART" in ln for ln in log.splitlines()), log[-400:])
    d, rc, log = R.run("a211_clean", {"model.k": R.cube_deck()})
    check("[A211] 정수 칸이 바른 덱은 알림 없음", rc == 0 and not any("*PART" in ln and ("🔴" in ln or "⚠️" in ln) for ln in log.splitlines()),
          log[-300:])



# ── A196 REMESH_TETRA *PID 같은 PID 두 번 ──────────────────────────────────────────────────────────────────────────
def tet_deck(n=3):
    """n×n×n 육면체를 사면체 6개씩(퇴화 8칸 꼴)으로 — 파트 1."""
    pts, nid, k = {}, {}, 1
    for i in range(n + 1):
        for j in range(n + 1):
            for l in range(n + 1):
                pts[k] = (float(i), float(j), float(l))
                nid[(i, j, l)] = k
                k += 1
    tets = []
    for i in range(n):
        for j in range(n):
            for l in range(n):
                c = [nid[(i + a, j + b, l + e)] for a, b, e in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))]
                tets += [[c[x] for x in t] for t in ((0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6))]
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n"
            + "".join(f"{e + 1:8d}{1:8d}" + "".join(f"{q:8d}" for q in (t + [t[3]] * 4)) + "\n" for e, t in enumerate(tets))
            + R.part(1) + "*SECTION_SOLID\n" + f10(1, 10) + R.ELASTIC + "*END\n")


def remesh_opt(pids):
    return ("*Inputfile\nmodel.k\n*Mode\nREMESH_TETRA,1\n**RemeshTetra,1\n*PID," + ",".join(map(str, pids)) + "\n*TargetEdgeLength,1.0\n"
            "*PreserveSharedNodes,True\n**EndRemeshTetra\n*End\n")


def a196():
    print("[A196] REMESH_TETRA *PID 에 같은 PID 두 번 — 한 번만 리메시하고 ⚠️")
    deck = tet_deck()
    d1, rc1, log1 = R.run("a196_once", {"model.k": deck}, remesh_opt([1]))
    d2, rc2, log2 = R.run("a196_twice", {"model.k": deck}, remesh_opt([1, 1]))
    o1, o2 = R.read(d1, "model_remesh.k"), R.read(d2, "model_remesh.k")
    check("[A196] *PID,1,1 산출 = *PID,1 산출(같은 메시를 두 번 리메시하지 않는다)", rc1 == rc2 == 0 and o1 != "" and o1 == o2,
          f"rc {rc1}/{rc2} 요소 {len(R.elements(o1))}/{len(R.elements(o2))}")
    check("[A196] 같은 PID 를 여러 번 적었다고 ⚠️ 한 줄", any("⚠️" in ln and "같은 PID" in ln and "[1]" in ln for ln in log2.splitlines())
          and not any("같은 PID" in ln for ln in log1.splitlines()), log2[-400:])
    check("[A196] 요약은 1/1 파트", "1/1 파트 리메시 완료" in log2, [ln for ln in log2.splitlines() if "파트 리메시 완료" in ln][:1])



# ── A214 IMPORT_MERGE_K 가져온 곡선 번호 ↔ 기준 덱 원문 곡선류 ──────────────────────────────────────────────────────────
def a214():
    print("[A214] IMPORT_MERGE_K — 가져온 *DEFINE_CURVE 번호가 기준 덱 원문 곡선류(_FUNCTION·TABLE·통과 인클루드 곡선)와 겹치면 ⚠️(출력은 그대로)")
    cfunc = lambda lcid: "*DEFINE_CURVE_FUNCTION\n" + f10(lcid) + "sin(time)\n"
    imp = lambda *ids: R.cube_deck("".join(tcurve(i) for i in ids))
    base = R.cube_deck(tcurve(1) + cfunc(3) + table(5, [0.0, 1.0]) + tcurve(51) + tcurve(52))
    imo = "*Inputfile\nbase.k\n*Mode\nIMPORT_MERGE_K,1\n**ImportMergeK,1\nImportFile,imp.k\n**End\n*End\n"
    d, rc, log = R.run("a214_clash", {"base.k": base, "imp.k": imp(3, 5, 4)}, imo)
    out = R.read(d, "base_imported.k")
    warn = [ln for ln in log.splitlines() if "⚠️" in ln and "IMPORT_MERGE_K" in ln and "곡선류" in ln]
    check("[A214] 가져온 곡선 3·5 가 기준 덱 원문 *DEFINE_CURVE_FUNCTION 3·*DEFINE_TABLE 5 와 겹친다고 ⚠️ 한 줄(4 는 안 겹침)",
          rc == 0 and len(warn) == 1 and "[3, 5]" in warn[0], f"rc {rc} {warn}")
    ids = [n for kw, n in defseq(out) if kw.startswith(("*DEFINE_CURVE", "*DEFINE_TABLE"))]
    check("[A214] 출력은 예전 그대로 — 가져온 곡선도 들어간다(같은 번호 두 벌, 막거나 밀지는 B52 결정 전)", sorted(ids) == [1, 3, 3, 4, 5, 5, 51, 52],
          f"{defseq(out)}")
    d, rc, log = R.run("a214_none", {"base.k": base, "imp.k": imp(4, 6)}, imo)
    check("[A214] 겹치지 않으면 알림 없음", rc == 0 and not any("곡선류" in ln for ln in log.splitlines()), log[-300:])
    # 통과 인클루드(*PreserveIncludes) 안의 곡선 — KMM 이 읽지 않고 *INCLUDE 로 남기는 곡선과도
    base_pt = R.cube_deck("*INCLUDE\nkeep.k\n")
    d, rc, log = R.run("a214_pt", {"base.k": base_pt, "keep.k": "*KEYWORD\n" + tcurve(6, "kept") + "*END\n", "imp.k": imp(6)},
                       imo.replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode"))
    check("[A214] 통과 인클루드 안 곡선 6 과 겹쳐도 ⚠️", rc == 0 and any("⚠️" in ln and "곡선류" in ln and "[6]" in ln for ln in log.splitlines()),
          f"rc {rc} " + log[-300:])



# ── A193 IMPORT_MERGE_K 가져온 *RIGIDWALL_FORCE_TRANSDUCER ──────────────────────────────────────────────────────────
def transducers(t):
    """출력의 *RIGIDWALL_FORCE_TRANSDUCER → [(TID, RWID, 머리글, [NSID…])]."""
    out = []
    for kw, rows in C.blocks_like(t, "*RIGIDWALL_FORCE_TRANSDUCER"):
        if not rows:
            continue
        f = R.try_(lambda: R.ints(rows[0][:20], 10), [None, None]) + [None, None]
        out.append((f[0], f[1], rows[1].strip() if len(rows) > 1 else "", [R.try_(lambda: int(r[:10]), -1) for r in rows[2:]]))
    return out


def a193():
    print("[A193] IMPORT_MERGE_K — 가져온 덱의 *RIGIDWALL_FORCE_TRANSDUCER 를 TID·RWID·NSID 를 밀어 옮긴다(예전 🔴 종료 코드 3)")
    tdr = lambda tid, rwid, nsid: "*RIGIDWALL_FORCE_TRANSDUCER\n" + f10(tid, rwid) + f"transducer {tid}\n" + f10(nsid)
    nset = "*SET_NODE_LIST\n" + f10(1) + f10(1, 2, 3, 4)
    base = R.cube_deck(pw(1, -1) + nset + tdr(1, 1, 1))
    imp = ("*KEYWORD\n" + R.node_block({101 + j: (x, y, z + 5.0) for j, (x, y, z) in enumerate(R.CUBE)}) + "*ELEMENT_SOLID\n"
           + R.hex_row(101, 7, 101) + R.part(7) + R.SOLID1 + R.ELASTIC + "*SET_NODE_LIST\n" + f10(1) + f10(101, 102, 103, 104)
           + pw(3, -3) + tdr(1, 3, 1) + "*END\n")
    imo = "*Inputfile\nbase.k\n*Mode\nIMPORT_MERGE_K,1\n**ImportMergeK,1\nImportFile,imp.k\n**End\n*End\n"
    d, rc, log = R.run("a193", {"base.k": base, "imp.k": imp}, imo)
    out = R.read(d, "base_imported.k")
    td = transducers(out)
    ws = [rid for kw, rid, _ in C.walls(out) if kw == "*RIGIDWALL_PLANAR_ID"]
    nsids = sorted(R.try_(lambda: int(rows[0][:10]), -1) for kw, rows in C.blocks_like(out, "*SET_NODE_LIST") if rows)
    check("[A193] 종료 코드 0·🔴 없음(예전 *RIGIDWALL_FORCE_TRANSDUCER 🔴 종료 코드 3)", rc == 0 and not any(
        "🔴" in ln and "TRANSDUCER" in ln for ln in log.splitlines()), f"rc {rc} " + log[-400:])
    check("[A193] 가져온 벽 RWID 3 → 4(기준 덱 최댓값 1 뒤)", ws == [1, 4], f"{ws}")
    imp_td = [x for x in td if x[2] == "transducer 1" and x[0] != 1]
    check("[A193] 기준 덱 변환기(TID 1·RWID 1·NSID 1)는 그대로, 가져온 변환기는 TID 2·RWID 4·NSID 2(가져온 셋)", len(td) == 2
          and td[0][:2] == (1, 1) and td[0][3] == [1] and len(imp_td) == 1 and imp_td[0][:2] == (2, 4) and imp_td[0][3] == [2]
          and 2 in nsids, f"{td} 셋 {nsids}")
    # 번호 없는 벽(*RIGIDWALL_PLANAR — 정의 차례로 매기는 번호)을 가리키면 새 번호를 정할 수 없어 예전처럼 🔴
    imp2 = imp.replace(pw(3, -3), "*RIGIDWALL_PLANAR\n" + f10(0, 0, 0, 0.0, 0.0, "1.0E+20", 1.0) + f10(0.0, 0.0, -3.0, 0.0, 0.0, -2.0, 0.0, 0.0))
    d, rc, log = R.run("a193_noid", {"base.k": base, "imp.k": imp2.replace(tdr(1, 3, 1), tdr(1, 1, 1))}, imo)
    check("[A193] 번호 없는 벽을 가리키는 가져온 변환기: 예전처럼 옮기지 않고 🔴(종료 코드 3)", rc == 3 and any(
        "🔴" in ln and "TRANSDUCER" in ln for ln in log.splitlines()), f"rc {rc} " + log[-400:])



# ── A195 _ID 꼴 FLAT_DISPLAY 덤프의 DISPLAY 카드 머리 주석 ─────────────────────────────────────────────────────────────
def a195():
    print("[A195] 리더 덤프(_dump.k)의 *RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID DISPLAY 카드 머리 주석이 PID RO E PR")
    wall = ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID\n" + f10(7).rstrip() + "flatwall\n" + f10(0, 0, 0, 0.0, "1.0E+20")
            + f10(0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0) + f10(1.0, 0.0, 0.0, 5.0, 5.0) + f10(90, "7.85E-09", 210000.0, 0.3))
    d, rc, log = R.run("a195", {"model.k": R.cube_deck(wall)})
    dump = R.read(d, "model_dump.k").splitlines()
    i = next((k for k, ln in enumerate(dump) if ln.startswith("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID")), None)
    blk = dump[i + 1:i + 11] if i is not None else []
    hdr = [blk[k - 1] for k, ln in enumerate(blk) if k and ln.split()[:1] == ["90"]]
    check("[A195] DISPLAY 카드(PID 90 …) 바로 위 주석이 'PID RO E PR'", rc == 0 and len(hdr) == 1 and hdr[0].split()[1:] == ["PID", "RO", "E", "PR"],
          f"rc {rc} {blk}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a208)
    for f in (a208, a213, a209, a210, a211, a196, a214, a193, a195):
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
