#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M4(KMM — 강체 묶음 구속 소실·MIRROR 응집 꼴·TRANSFORM 방향 칸)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M4.

  [A105] 덱의 *CONSTRAINED_RIGID_BODIES(_SET) 이 모든 KMM 출력에서 rc 0 으로 빠졌다 — 구속 매니저가 이름을 'RIGID_BODY' 부분
         문자열로 견줘 BODIES 와 맞지 않았고, 해석 표시만 세워 원문으로도 나가지 않았다 → 읽은 이름 그대로 읽고 쓴다(PIDL·PIDC·
         IFLAG, _SET 은 PIDC 가 파트 셋). IMPORT_MERGE_K 는 PID(_SET 의 PIDC 는 파트 셋 번호) 오프셋으로 옮기고, 모드가 지운 파트·
         파트 셋이나 강체가 아닌 파트를 가리키는 줄은 빼고 알린다. ELASTIC_TO_RIGID 는 모든 강체 파트를 한 몸체로 묶으므로(KMM 의
         *CONSTRAINED_RIGID_BODY) 덱 줄은 예전처럼 빼되 알린다. 다른 구속 이름은 그대로 제 종류로 읽힌다(같은 꼴의 결함 없음)
         — 이어서: 번호 없는 *CONSTRAINED_NODE_SET 의 자동 번호가 덱 *CONSTRAINED_NODE_SET_ID 번호와 겹쳐 하나가 빠지던 것
  [A102] MIRROR 가 원문 솔리드 블록·원문 *ELEMENT_TSHELL 줄의 셸·응집 꼴 오면체(N1 N2 N3 N3 N4 N5 N6 N6)를 육면체 차례로 뒤집어
         XY·XZ 거울에서 그 꼴이 깨졌다 → R3 판정(penta_shape)으로 꼴을 가려 그 꼴 그대로(N2 N1 N3 N3 N5 N4 N6 N6) 뒤집는다
  [A90 중 발견] *LOAD_BODY_RX/RY/RZ 가 매니저 판·원문 판 두 번 나갔고, *LOAD_NODE_POINT 의 DOF 4~8(팔로워 힘·모멘트) 줄이 rc 0 으로
         빠졌다 → 회전 몸체 하중은 해석 표시, DOF 4~8 줄은 원문 블록에 남긴다
  [A90] TRANSFORM 회전·거울이 방향 칸을 바꾸지 않았고 알리지도 않았다 → 벡터 칸(초기 속도·절점 힘·몸체 하중 벡터·일반 몸체 하중·ORTHO
         a·d·빔 방향·오프셋)은 돌리고, DOF 꼴 칸(SPC 고정 플래그·처방 운동·절점 하중 DOF·*LOAD_BODY_X…RZ)은 그 축이 다시 전역 축으로 갈 때만
         축·SF 부호를 바꾸고 아니면 그대로 + ⚠️(종료 코드 0). MIRROR 는 원문 ORTHO 솔리드의 절점 차례도 뒤집는다
         — 이어서: 원문 처방 운동 SET 의 카드 3(DOF 9·10·11 회전축 점)이 파트 이동 모드(PART_TRANSLATE·TRANSLATION_DOE·
         PART_LOCATION_DOE)와 DROP 원점 이동을 따라가지 않았다 → 셋 절점이 모두 그 파트에 들면 같이 옮긴다(걸치면 ⚠️)

실행: venv312/bin/python tests/test_pre_deferred_m4.py [a105 …] (KMM 수십 번, 몇 분 — 이름을 주면 그 묶음만)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_pre_deferred_m3 as M3   # noqa: E402 — 블록 읽기·A34 가져올 덱

FAILS = []
f10 = R.f10
blocks, rows_of = M3.blocks, M3.rows_of


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def crb_rows(t, kw="*CONSTRAINED_RIGID_BODIES"):
    """정확히 kw 인 블록마다 [(PIDL, PIDC, IFLAG)] — 덱 차례대로(빈 칸은 0)."""
    return [[tuple(0 if x == "" else x for x in M3.int_fields(r, 3)) for r in rows] for rows in rows_of(t, kw)]


# ── A105 *CONSTRAINED_RIGID_BODIES(_SET) ────────────────────────────────────────────────────────────────────────────
RIG2 = "*MAT_RIGID\n" + f10(2, "7.85E-09", 210000.0, 0.3) + "\n\n"


def rb_deck(extra, n=4):
    """파트 1(탄성 MID 1) + 파트 2~n(강체 MID 2) 정육면체 n 개 + extra."""
    return ("*KEYWORD\n" + R.node_block(R.cubes(n)) + "*ELEMENT_SOLID\n" + "".join(R.hex_row(k + 1, k + 1, 8 * k + 1) for k in range(n))
            + R.part(1) + "".join(R.part(k, mid=2) for k in range(2, n + 1)) + R.SOLID1 + R.ELASTIC + RIG2 + extra + "*END\n")


CRB = "*CONSTRAINED_RIGID_BODIES\n" + f10(2, 3, 1) + f10(2, 4)
CRBS = "*SET_PART_LIST\n" + f10(7) + f10(3, 4) + "*CONSTRAINED_RIGID_BODIES_SET\n" + f10(2, 7)
TRANS123 = R.TRANS.replace("Translation,0,0,0", "Translation,1,2,3")
OTHER_CONS = ("*SET_NODE_LIST\n" + f10(11) + f10(1, 2) + "*SET_NODE_LIST\n" + f10(12) + f10(9, 10)
              + "*CONSTRAINED_NODE_SET\n" + f10(11, 7) + "*CONSTRAINED_NODE_SET_ID\n" + f10(5) + f10(12, 3)
              + "*CONSTRAINED_NODAL_RIGID_BODY\n" + f10(50, 0, 11) + "*CONSTRAINED_NODAL_RIGID_BODY_TITLE\n" + "cnrb51\n" + f10(51, 0, 12)
              + "*CONSTRAINED_INTERPOLATION\n" + f10(4, 17, 123456) + f10(18, 123) + f10(19, 123)
              + "*CONSTRAINED_EXTRA_NODES_NODE\n" + f10(2, 25) + "*CONSTRAINED_EXTRA_NODES_SET\n" + f10(3, 12)
              + "*CONSTRAINED_JOINT_SPHERICAL\n" + f10(26, 27) + "*CONSTRAINED_JOINT_SPHERICAL_ID\n" + f"{3:10d}joint3\n" + f10(28, 29))


def a105():
    print("[A105] *CONSTRAINED_RIGID_BODIES(_SET) 을 읽은 이름 그대로 읽고 쓴다 (예전엔 모든 출력에서 rc 0 으로 빠짐)")
    d, rc, log = R.run("m4_a105_tr", {"model.k": rb_deck(CRB)}, TRANS123)
    t = R.read(d, "model_trans.k")
    check("[A105] TRANSFORM 이동: *CONSTRAINED_RIGID_BODIES 두 줄(2←3 IFLAG 1, 2←4 IFLAG 0)이 그대로 남는다",
          rc == 0 and R.no_tb(log) and crb_rows(t) == [[(2, 3, 1), (2, 4, 0)]], f"rc={rc} {crb_rows(t)} " + log[-300:])
    d, rc, log = R.run("m4_a105_set", {"model.k": rb_deck(CRBS)}, TRANS123)
    t = R.read(d, "model_trans.k")
    check("[A105] TRANSFORM 이동: *CONSTRAINED_RIGID_BODIES_SET(PIDL 2, PIDC = 파트 셋 7)이 그 이름 그대로 남고 셋 7(3·4)도 있다",
          rc == 0 and crb_rows(t, "*CONSTRAINED_RIGID_BODIES_SET") == [[(2, 7, 0)]] and M3.part_set(t, 7) == [3, 4]
          and not crb_rows(t), f"rc={rc} {crb_rows(t, '*CONSTRAINED_RIGID_BODIES_SET')} set7={M3.part_set(t, 7)} " + log[-300:])
    # 콤마 줄·빈 줄(빈 카드는 0 줄로 쓰지 않는다)·블록 둘
    two = "*CONSTRAINED_RIGID_BODIES\n2,3\n\n*CONSTRAINED_RIGID_BODIES\n" + f10(4, 2, 1)
    d, rc, log = R.run("m4_a105_comma", {"model.k": rb_deck(two)}, R.TRANS)
    t = R.read(d, "model_trans.k")
    check("[A105] 콤마 줄 '2,3'·빈 줄·블록 둘: 블록 둘이 차례대로 [(2,3,0)]·[(4,2,1)] — 빈 줄은 0 카드로 쓰지 않는다",
          rc == 0 and crb_rows(t) == [[(2, 3, 0)], [(4, 2, 1)]], f"rc={rc} {crb_rows(t)} " + log[-300:])
    # 다른 구속 이름은 제 종류로 읽힌다 — 이름 견주기 결함이 없다(*CONSTRAINED_NODE_SET 은 예전부터 _ID 꼴로, *CONSTRAINED_NODAL_RIGID_BODY
    # 는 _TITLE 꼴로 쓴다)
    d, rc, log = R.run("m4_a105_other", {"model.k": rb_deck(OTHER_CONS + CRB)}, R.TRANS)
    t = R.read(d, "model_trans.k")
    got = {kw: len(rows_of(t, kw)) for kw in ("*CONSTRAINED_NODE_SET", "*CONSTRAINED_NODE_SET_ID", "*CONSTRAINED_NODAL_RIGID_BODY_TITLE",
                                              "*CONSTRAINED_INTERPOLATION", "*CONSTRAINED_EXTRA_NODES_NODE", "*CONSTRAINED_EXTRA_NODES_SET",
                                              "*CONSTRAINED_JOINT_SPHERICAL", "*CONSTRAINED_JOINT_SPHERICAL_ID", "*CONSTRAINED_RIGID_BODIES")}
    want = {"*CONSTRAINED_NODE_SET": 0, "*CONSTRAINED_NODE_SET_ID": 2, "*CONSTRAINED_NODAL_RIGID_BODY_TITLE": 2, "*CONSTRAINED_INTERPOLATION": 1,
            "*CONSTRAINED_EXTRA_NODES_NODE": 1, "*CONSTRAINED_EXTRA_NODES_SET": 1, "*CONSTRAINED_JOINT_SPHERICAL": 1,
            "*CONSTRAINED_JOINT_SPHERICAL_ID": 1, "*CONSTRAINED_RIGID_BODIES": 1}
    check("[A105] 구속 열한 이름이 한 덱에: 모두 제 종류 블록으로 나온다(다른 이름엔 부분 문자열 견주기 결함 없음)",
          rc == 0 and got == want, f"rc={rc} {got} " + log[-300:])
    # DROP 한 각도 — 모델 덱에 남는다
    d, rc, log = R.run("m4_a105_drop", {"model.k": rb_deck(CRB)}, R.drop([0], "RunID,101\n"))
    t = M3.run_deck(d, 101)
    check("[A105] DROP 한 각도: 각도 덱에 *CONSTRAINED_RIGID_BODIES 두 줄", rc == 0 and crb_rows(t) == [[(2, 3, 1), (2, 4, 0)]],
          f"rc={rc} {crb_rows(t)} " + log[-300:])
    # IMPORT_MERGE_K — 가져온 덱의 강체 묶음을 PID(셋 꼴의 PIDC 는 파트 셋 번호) 오프셋으로 옮긴다(M3 A34 에선 🔴 rc 3)
    rb = "*CONSTRAINED_RIGID_BODIES\n" + f10(2, 3, 1) + "*SET_PART_LIST\n" + f10(5) + f10(3) + "*CONSTRAINED_RIGID_BODIES_SET\n" + f10(2, 5)
    d, rc, log = R.run("m4_a105_imo", {"base.k": M3.BASE34 + "*END\n", "imp.k": M3.imp34(rb=rb)}, R.IMO)
    t = R.read(d, "base_imported.k")
    check("[A105] IMPORT_MERGE_K: 가져온 *CONSTRAINED_RIGID_BODIES 2←3 → 3←4, _SET 2←셋 5 → 3←셋 6(셋 6 = 파트 4), 🔴 없이 rc 0",
          rc == 0 and crb_rows(t) == [[(3, 4, 1)]] and crb_rows(t, "*CONSTRAINED_RIGID_BODIES_SET") == [[(3, 6, 0)]]
          and M3.part_set(t, 6) == [4] and "RIGID_BODIES" not in "".join(l for l in log.splitlines() if "🔴" in l),
          f"rc={rc} {crb_rows(t)} {crb_rows(t, '*CONSTRAINED_RIGID_BODIES_SET')} set6={M3.part_set(t, 6)} " + log[-400:])
    # 모드가 지운 파트 — DTI *RemovePartbyID 3: 3 을 가리키는 줄과 셋 7(3 뿐)이 비어 그 _SET 줄을 뺀다, 알린다
    dyn = ("*KEYWORD\n" + R.node_block({k: (x, y, z + 0.01) for k, (x, y, z) in R.cubes(4).items()}) + "*ELEMENT_SOLID\n"
           + "".join(R.hex_row(k + 1, k + 1, 8 * k + 1) for k in range(4)) + "*END\n")
    dti = ("*Inputfile\nmodel.k\n*Mode\nDYNAIN_TO_INITIAL,1\n**DynainToInitial,1\n*DynainPath,dynain\n*IncludeStress,False\n"
           "*RemovePartbyID,3\n**EndDynainToInitial\n*End\n")
    rm = "*CONSTRAINED_RIGID_BODIES\n" + f10(2, 3, 1) + f10(2, 4) + "*SET_PART_LIST\n" + f10(7) + f10(3) + "*CONSTRAINED_RIGID_BODIES_SET\n" + f10(4, 7)
    d, rc, log = R.run("m4_a105_dti", {"model.k": rb_deck(rm), "dynain": dyn}, dti)
    t = R.read(d, "model_dti.k")
    check("[A105] DTI *RemovePartbyID,3: 2←3 줄과 빈 셋 7 의 _SET 줄은 빼고(⚠️) 2←4 는 남는다",
          rc == 0 and crb_rows(t) == [[(2, 4, 0)]] and not crb_rows(t, "*CONSTRAINED_RIGID_BODIES_SET") and "⚠️" in log
          and "RIGID_BODIES" in log, f"rc={rc} {crb_rows(t)} {crb_rows(t, '*CONSTRAINED_RIGID_BODIES_SET')} " + log[-400:])
    # 강체가 아닌 파트를 묶는 줄(LS-DYNA 는 강체 파트만 묶는다) — 빼고 알린다
    bad = "*CONSTRAINED_RIGID_BODIES\n" + f10(2, 1) + f10(2, 3)
    d, rc, log = R.run("m4_a105_nonrigid", {"model.k": rb_deck(bad)}, R.TRANS)
    t = R.read(d, "model_trans.k")
    check("[A105] 탄성 파트 1 을 묶는 줄(2←1): 빼고 ⚠️, 2←3 은 남는다", rc == 0 and crb_rows(t) == [[(2, 3, 0)]] and "⚠️" in log,
          f"rc={rc} {crb_rows(t)} " + log[-300:])
    # ELASTIC_TO_RIGID — 모든 강체 파트를 KMM 의 *CONSTRAINED_RIGID_BODY 하나로 묶는다. 덱 줄은 그 묶음에 들어 예전처럼 빼되 알린다
    d, rc, log = R.run("m4_a105_e2r", {"model.k": rb_deck(CRB)}, M3.e2r_opt())
    t = R.read(d, "model_etor.k")
    allm = [r for rows in rows_of(t, "*CONSTRAINED_RIGID_BODY") for r in rows]
    check("[A105] ELASTIC_TO_RIGID: KMM 의 *CONSTRAINED_RIGID_BODY 하나(파트 1~4)만, 덱 *CONSTRAINED_RIGID_BODIES 는 빼고 ⚠️ 로 알린다",
          rc == 0 and not crb_rows(t) and sorted({x for r in allm for x in M3.int_fields(r, 2)}) == [1, 2, 3, 4]
          and "CONSTRAINED_RIGID_BODIES" in log and "⚠️" in log, f"rc={rc} {allm} {crb_rows(t)} " + log[-400:])
    # (이어서) 번호 없는 *CONSTRAINED_NODE_SET 은 자동 번호(1, 2, …)로 _ID 꼴로 쓰는데, 덱의 *CONSTRAINED_NODE_SET_ID 번호가 같으면 그 구속을
    # 덮어써 하나가 rc 0 으로 빠졌다 → 자동 번호 쪽을 빈 번호로 옮긴다
    cns = ("*SET_NODE_LIST\n" + f10(11) + f10(1, 2) + "*SET_NODE_LIST\n" + f10(12) + f10(9, 10)
           + "*CONSTRAINED_NODE_SET\n" + f10(11, 7) + "*CONSTRAINED_NODE_SET_ID\n" + f10(1) + f10(12, 3))
    d, rc, log = R.run("m4_a105_cnsid", {"model.k": rb_deck(cns)}, R.TRANS)
    t = R.read(d, "model_trans.k")
    got = sorted((M3.int_fields(rows[0], 1)[0], tuple(M3.int_fields(rows[1], 2))) for rows in rows_of(t, "*CONSTRAINED_NODE_SET_ID") if len(rows) > 1)
    check("[A105] 번호 없는 *CONSTRAINED_NODE_SET(셋 11·DOF 7) + *CONSTRAINED_NODE_SET_ID 1(셋 12·DOF 3): 둘 다 남는다(번호 1 은 덱 것, "
          "자동 번호는 2)", rc == 0 and got == [(1, (12, 3)), (2, (11, 7))], f"rc={rc} {got} " + log[-300:])


# ── A102 MIRROR 가 원문 블록의 셸·응집 꼴 오면체를 꼴을 지키며 뒤집는다 ─────────────────────────────────────────────────────
def a102():
    import test_pre_deferred_m1 as T1   # 부피 부호·원문 줄 읽기
    print("[A102] MIRROR — 원문 솔리드·TSHELL 줄의 셸·응집 꼴 오면체(N1 N2 N3 N3 N4 N5 N6 N6)를 그 꼴 그대로 뒤집는다 (예전엔 육면체 차례로)")
    # 파트 1 육면체(절점 1~8) 옆에 원문 *ELEMENT_SOLID_TET4TOTET10(PID 2) — R16 꼴 오면체 102, 셸·응집 꼴 오면체 105(아래 삼각형 50·51·52
    # 위에 53·54·55, 짝 50-53·51-54·52-55). 원문 *ELEMENT_TSHELL(PID 5 *PART_COMPOSITE_TSHELL — KMM 이 파트로 읽지 않는다) — 셸 꼴 오면체
    # 501(70~75), 육면체 502(80~87)
    pts = dict(R.cubes(1))
    pts.update({30: (6.0, 0.0, 0.0), 31: (7.0, 0.0, 0.0), 32: (7.0, 1.0, 0.0), 33: (6.0, 1.0, 0.0), 34: (6.0, 0.0, 1.0), 35: (6.0, 1.0, 1.0)})
    tri = lambda b, x0, y0: {b: (x0, y0, 0.0), b + 1: (x0 + 1, y0, 0.0), b + 2: (x0, y0 + 1, 0.0),
                             b + 3: (x0, y0, 1.0), b + 4: (x0 + 1, y0, 1.0), b + 5: (x0, y0 + 1, 1.0)}
    pts.update(tri(50, 6.0, 3.0))
    pts.update(tri(70, 9.0, 3.0))
    pts.update({80 + k: (12.0 + x, 3.0 + y, z) for k, (x, y, z) in enumerate(R.CUBE)})
    row8 = lambda e, p, ns: f"{e:8d}{p:8d}" + "".join(f"{n:8d}" for n in ns) + "\n"
    deck = ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + R.SOLID1 + R.ELASTIC
            + R.part(2, 2, 1) + "*SECTION_SOLID\n" + f10(2, 10)
            + "*ELEMENT_SOLID_TET4TOTET10\n" + row8(102, 2, (30, 31, 32, 33, 34, 34, 35, 35)) + row8(105, 2, (50, 51, 52, 52, 53, 54, 55, 55))
            + "*ELEMENT_TSHELL\n" + row8(501, 5, (70, 71, 72, 72, 73, 74, 75, 75)) + row8(502, 5, tuple(range(80, 88)))
            + "*PART_COMPOSITE_TSHELL\nlaminate\n" + f10(5, 1, 0.8333, 0, 0, 0, 0, 0) + f10(1, 0.5, 0.0, "", 1, 0.5, 90.0, "") + "*END\n")
    pair = {50: 53, 51: 54, 52: 55, 70: 73, 71: 74, 72: 75}   # 아래 절점 → 그 위 절점(응집 짝·두께 방향)
    for plane in ("XY", "YZ", "XZ"):
        d, rc, log = R.run("m4_a102_" + plane, {"model.k": deck}, T1.trans(f"Mirror,{plane}"))
        t = R.read(d, "model_trans.k")
        nd = R.nodes(t)
        sol = {r[0]: r[2:10] for r in T1.raw_rows(t, "*ELEMENT_SOLID_TET4TOTET10") if len(r) >= 10}
        tsh = {r[0]: r[2:10] for r in T1.raw_rows(t, "*ELEMENT_TSHELL") if len(r) >= 10}
        vol = lambda ns: R.try_(lambda: T1.hex_volume([nd[n] for n in ns]), None)

        def shell_form(ns):   # N3 = N4, N7 = N8, 여섯 절점이 다르고, 아래 칸 k 의 위 짝이 칸 4+k
            return (len(ns) == 8 and ns[2] == ns[3] and ns[6] == ns[7] and len({ns[0], ns[1], ns[2], ns[4], ns[5], ns[6]}) == 6
                    and all(pair.get(ns[k]) == ns[4 + k] for k in range(3)))
        e105, e501 = sol.get(105, []), tsh.get(501, [])
        check(f"[A102] MIRROR {plane}: 원문 솔리드 셸·응집 꼴 오면체 105 가 그 꼴(N3 = N4·N7 = N8, 짝 그대로)이고 부피 양수",
              rc == 0 and R.no_tb(log) and shell_form(e105) and (vol(e105) or 0) > 0, f"rc={rc} 105={e105} vol={vol(e105)} " + log[-300:])
        check(f"[A102] MIRROR {plane}: 원문 *ELEMENT_TSHELL 셸 꼴 오면체 501 도 그 꼴·부피 양수, 육면체 502 부피 양수",
              shell_form(e501) and (vol(e501) or 0) > 0 and (vol(tsh.get(502, [])) or 0) > 0,
              f"501={e501} vol={vol(e501)} 502={tsh.get(502)} vol={vol(tsh.get(502, []))}")
        e102 = sol.get(102, [])
        check(f"[A102] MIRROR {plane}: R16 꼴 오면체 102 는 예전처럼 N2 N1 N4 N3 N5 N5 N6 N6(R16 꼴·부피 양수)",
              e102 == [31, 30, 33, 32, 34, 34, 35, 35] and (vol(e102) or 0) > 0, f"102={e102} vol={vol(e102)}")


# ── A90 TRANSFORM 회전·거울이 방향 칸을 옮긴다 ─────────────────────────────────────────────────────────────────────────────
CURVE7 = "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{1.0:>20}\n{1.0:>20}{1.0:>20}\n"


def nums(row, w=10, n=8):
    """고정폭 칸 수(빈 칸 0) — 정수·실수 모두 float."""
    return [R.try_(lambda k=k: float(row[k:k + w]) if row[k:k + w].strip() else 0.0, None) for k in range(0, w * n, w)]


def close(a, b, tol=2e-3):
    return a is not None and b is not None and len(a) == len(b) and all(x is not None and abs(x - y) <= tol * max(1.0, abs(y)) for x, y in zip(a, b))


def a90pre():
    """A90 중 찾은 하중 읽기 결함 둘 — 방향 칸을 옮기기 전에 덱 그대로 남아야 한다."""
    print("[A90 중 발견] *LOAD_BODY_RX/RY/RZ 가 두 번 나가고, *LOAD_NODE_POINT 의 DOF 4~8(팔로워 힘·모멘트) 줄이 rc 0 으로 빠졌다")
    extra = ("*LOAD_BODY_RX\n" + f10(7, 2.0, "", 0.5, 0.5, 0.5) + "*LOAD_BODY_RZ\n" + f10(7, 3.0)
             + "*LOAD_NODE_POINT\n" + f10(5, 5, 7, 3.0) + f10(6, 1, 7, 4.0) + f10(7, 4, 7, 1.0, 0, 1, 2, 3) + f10(8, 8, 7, 2.0, 0, 1, 2, 3)
             + CURVE7)
    d, rc, log = R.run("m4_a90pre", {"model.k": R.cube_deck(extra)})
    t = R.read(d, "model_trans.k")
    rx, rz = rows_of(t, "*LOAD_BODY_RX"), rows_of(t, "*LOAD_BODY_RZ")
    check("[A90 중 발견] *LOAD_BODY_RX·_RZ 가 한 번씩(SF 2·3, RX 회전 중심 0.5) — 예전엔 매니저 판과 원문 판이 둘 다 나갔다",
          rc == 0 and len(rx) == 1 and len(rz) == 1 and close(nums(rx[0][0])[1:6], [2.0, 0.0, 0.5, 0.5, 0.5]) and close(nums(rz[0][0])[1:2], [3.0]),
          f"rc={rc} rx={rx} rz={rz}")
    lnp = sorted((int(v[0]), int(v[1]), v[3], tuple(int(x) for x in v[5:8])) for rows in rows_of(t, "*LOAD_NODE_POINT") for v in map(nums, rows)
                 if None not in v[:4])
    check("[A90 중 발견] *LOAD_NODE_POINT 네 줄이 모두 남는다 — DOF 5(모멘트)·4·8(팔로워, M1~M3 절점) 줄을 덱 글 그대로",
          rc == 0 and lnp == [(5, 5, 3.0, (0, 0, 0)), (6, 1, 4.0, (0, 0, 0)), (7, 4, 1.0, (1, 2, 3)), (8, 8, 2.0, (1, 2, 3))], f"rc={rc} {lnp}")
C30, S30 = 3 ** 0.5 / 2, 0.5


def a90_deck():
    """파트 1 육면체(절점 1~8) + 해석하는 방향 칸(초기 속도·절점 힘·몸체 하중·SPC·처방 운동)과 원문 방향 칸(ORTHO 솔리드 a·d, 빔 방향·
    오프셋, 일반 몸체 하중, 처방 운동 SET·절점 셋 힘의 DOF)."""
    pts = dict(R.cubes(1))
    pts.update({30 + k: (3.0 + x, y, z) for k, (x, y, z) in enumerate(R.CUBE)})
    pts.update({40: (0.0, 3.0, 0.0), 41: (1.0, 3.0, 0.0)})
    i8 = lambda *v: "".join(f"{x:8d}" for x in v) + "\n"
    e16 = lambda *v: "".join(f"{x:16.6f}" for x in v) + "\n"
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + R.SOLID1 + R.ELASTIC
            + R.part(2, 2, 1) + "*SECTION_SOLID\n" + f10(2, 1) + R.part(3, 3, 1) + "*SECTION_BEAM\n" + f10(3, 1) + f10(0.1, 0.1)
            + "*SET_NODE_LIST\n" + f10(11) + f10(1, 2, 3, 4) + "*SET_NODE_LIST\n" + f10(12) + f10(5, 6, 7, 8)
            + "*SET_PART_LIST\n" + f10(9) + f10(1)
            + "*INITIAL_VELOCITY\n" + f10(11, 0, 0, 0, 0) + f10(1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
            + "*INITIAL_VELOCITY_NODE\n" + f10(5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 0)
            + "*LOAD_BODY_VECTOR\n" + f10(7, 1.0) + f10(1.0, 2.0, 3.0)
            + "*LOAD_BODY_X\n" + f10(7, 9.81) + "*LOAD_BODY_Z\n" + f10(7, 4.0)
            + "*LOAD_NODE_POINT\n" + f10(6, 1, 7, 10.0)
            + "*BOUNDARY_SPC_NODE\n" + f10(1, 0, 1, 0, 0, 0, 1, 0) + f10(2, 0, 1, 1, 1, 1, 1, 1)
            + "*BOUNDARY_PRESCRIBED_MOTION_NODE\n" + f10(7, 1, 0, 7, 2.0) + f10(8, 5, 0, 7, 1.0)
            + "*BOUNDARY_PRESCRIBED_MOTION_SET\n" + f10(12, 2, 0, 7, 3.0)
            + "*LOAD_NODE_SET\n" + f10(12, 1, 7, 5.0)
            + "*ELEMENT_SOLID_ORTHO\n" + i8(201, 2, *range(30, 38)) + e16(1.0, 0.0, 0.0) + e16(0.0, 1.0, 1.0)
            + "*ELEMENT_BEAM_ORIENTATION\n" + i8(301, 3, 40, 41, 0) + f10(0.0, 1.0, 1.0)
            + "*ELEMENT_BEAM_OFFSET\n" + i8(302, 3, 40, 41, 0) + f10(0.1, 0.0, 0.2, 0.0, 0.3, 0.0)
            + "*LOAD_BODY_GENERALIZED_SET_PART\n" + f10(9, 0, 7, 0, 0.5, 0.5, 0.5) + f10(1.0, 2.0, 3.0, 0.1, 0.2, 0.3, 0)
            + CURVE7 + "*END\n")


def a90_read(t):
    """출력에서 방향 칸을 읽는다 → 이름 → 값."""
    out = {}
    r = rows_of(t, "*INITIAL_VELOCITY")
    out["iv"] = nums(r[0][1])[:6] if r and len(r[0]) > 1 else None
    r = rows_of(t, "*INITIAL_VELOCITY_NODE")
    out["ivn"] = nums(r[0][0])[1:7] if r and r[0] else None
    r = rows_of(t, "*LOAD_BODY_VECTOR")
    out["lbv"] = nums(r[0][1])[:3] if r and len(r[0]) > 1 else None
    out["lnp"] = {int(v[1]): v[3] for rows in rows_of(t, "*LOAD_NODE_POINT") for v in map(nums, rows) if v[0] == 6}
    out["lb"] = {kw[-1]: [nums(rr[0])[1] for rr in rows_of(t, "*LOAD_BODY_" + kw[-1]) if rr] for kw in ("X", "Y", "Z")}
    data = lambda kw: [r for rows in rows_of(t, kw + "_ID") for r in rows[1:]] + [r for rows in rows_of(t, kw) for r in rows]   # _ID 는 ID 카드 뒤
    spc = {}
    for row in data("*BOUNDARY_SPC_NODE"):
        v = nums(row)
        if v[0] in (1, 2) and None not in v[:8]:
            spc[int(v[0])] = [int(x) for x in v[2:8]]
    out["spc"] = spc
    pm = {}
    for row in data("*BOUNDARY_PRESCRIBED_MOTION_NODE"):
        v = nums(row)
        if v[0] in (7, 8) and None not in v[:5]:
            pm[int(v[0])] = (int(v[1]), v[4])
    out["pm"] = pm
    r = rows_of(t, "*BOUNDARY_PRESCRIBED_MOTION_SET")
    out["pms"] = (int(nums(r[0][0])[1]), nums(r[0][0])[4]) if r and r[0] else None
    r = rows_of(t, "*LOAD_NODE_SET")
    out["lns"] = (int(nums(r[0][0])[1]), nums(r[0][0])[3]) if r and r[0] else None
    r = rows_of(t, "*ELEMENT_SOLID_ORTHO")
    out["ortho"] = (nums(r[0][1], 16, 3), nums(r[0][2], 16, 3), [int(x) for x in nums(r[0][0], 8, 10)[2:10]]) if r and len(r[0]) > 2 else None
    r = rows_of(t, "*ELEMENT_BEAM_ORIENTATION")
    out["bo"] = nums(r[0][1])[:3] if r and len(r[0]) > 1 else None
    r = rows_of(t, "*ELEMENT_BEAM_OFFSET")
    out["boff"] = nums(r[0][1])[:6] if r and len(r[0]) > 1 else None
    r = rows_of(t, "*LOAD_BODY_GENERALIZED_SET_PART")
    out["lbg"] = (nums(r[0][0])[4:7], nums(r[0][1])[:6]) if r and len(r[0]) > 1 else None
    return out


def a90():
    import test_pre_deferred_m1 as T1
    print("[A90] TRANSFORM 회전·거울 — 방향 벡터 칸은 돌리고, DOF 꼴 칸(축 번호·고정 플래그)은 전역 축으로 갈 때만 바꾸고 아니면 ⚠️")
    deck = a90_deck()
    rot = lambda v, c, s: [c * v[0] - s * v[1], s * v[0] + c * v[1], v[2]]   # z 축 회전
    cases = {
        "r90": ("Rotation,0,0,90", lambda v: rot(v, 0.0, 1.0), lambda w: rot(w, 0.0, 1.0), lambda p: rot(p, 0.0, 1.0)),
        "r30": ("Rotation,0,0,30", lambda v: rot(v, C30, S30), lambda w: rot(w, C30, S30), lambda p: rot(p, C30, S30)),
        "mxy": ("Mirror,XY", lambda v: [v[0], v[1], -v[2]], lambda w: [-w[0], -w[1], w[2]], lambda p: [p[0], p[1], -p[2]]),
    }
    for tag, (line, V, W, P) in cases.items():
        d, rc, log = R.run("m4_a90_" + tag, {"model.k": deck}, T1.trans(line))
        o = a90_read(R.read(d, "model_trans.k"))
        warn = " ".join(l for l in log.splitlines() if "⚠️" in l and "TRANSFORM" in l)
        check(f"[A90] {line}: rc 0, *INITIAL_VELOCITY·_NODE 병진 Q·v·돌림 det(Q)·Q·ω, *LOAD_BODY_VECTOR Q·v",
              rc == 0 and R.no_tb(log) and close(o["iv"], V([1, 2, 3]) + W([4, 5, 6])) and close(o["ivn"], V([1, 2, 3]) + W([4, 5, 6]))
              and close(o["lbv"], V([1, 2, 3])), f"rc={rc} iv={o['iv']} ivn={o['ivn']} lbv={o['lbv']} " + log[-300:])
        f = V([10.0, 0.0, 0.0])
        want_lnp = {k + 1: x for k, x in enumerate(f) if abs(x) > 1e-9}
        check(f"[A90] {line}: *LOAD_NODE_POINT 힘 벡터 Q·f — 성분마다 DOF 1·2·3 줄(같은 곡선)",
              sorted(o["lnp"]) == sorted(want_lnp) and all(abs(o["lnp"][k] - want_lnp[k]) <= 2e-3 * 10 for k in want_lnp), f"{o['lnp']} want {want_lnp}")
        check(f"[A90] {line}: 원문 ORTHO a·d(Q), 빔 방향 벡터(Q), 빔 오프셋(A·w), *LOAD_BODY_GENERALIZED 가속도(Q)·돌림(det·Q)·중심(점)",
              o["ortho"] is not None and close(o["ortho"][0], V([1, 0, 0])) and close(o["ortho"][1], V([0, 1, 1]))
              and close(o["bo"], V([0, 1, 1])) and close(o["boff"], V([0.1, 0, 0.2]) + V([0, 0.3, 0]))
              and o["lbg"] is not None and close(o["lbg"][1], V([1, 2, 3]) + W([0.1, 0.2, 0.3])) and close(o["lbg"][0], P([0.5, 0.5, 0.5])),
              f"ortho={o['ortho']} bo={o['bo']} boff={o['boff']} lbg={o['lbg']}")
        if tag == "r30":   # DOF 꼴 칸은 그대로 + ⚠️ — 단 z 축 몸체 하중은 z 축 회전에서 그대로 맞다(알리지 않는다), 모두 고정 SPC 도
            check("[A90] Rotation,0,0,30: SPC 플래그·처방 운동 DOF·*LOAD_BODY_X·원문 SET 처방 운동·*LOAD_NODE_SET DOF 는 그대로 + ⚠️, "
                  "*LOAD_BODY_Z·모두 고정 SPC 는 그대로(알림 없음), rc 0",
                  o["spc"] == {1: [1, 0, 0, 0, 1, 0], 2: [1] * 6} and o["pm"] == {7: (1, 2.0), 8: (5, 1.0)} and o["lb"] == {"X": [9.81], "Y": [], "Z": [4.0]}
                  and o["pms"] == (2, 3.0) and o["lns"] == (1, 5.0) and all(k in warn for k in ("BOUNDARY_SPC", "PRESCRIBED_MOTION", "LOAD_BODY_X",
                                                                                               "LOAD_NODE_SET"))
                  and "LOAD_BODY_Z" not in warn, f"spc={o['spc']} pm={o['pm']} lb={o['lb']} pms={o['pms']} lns={o['lns']} warn={warn}")
        elif tag == "r90":   # x → y, y → −x
            check("[A90] Rotation,0,0,90: SPC x·ry → y·rx, 처방 운동 DOF 1 → 2·5 → 6, *LOAD_BODY_X → _Y, SET 처방 운동 DOF 2 → 1(SF −3), "
                  "*LOAD_NODE_SET DOF 1 → 2, ⚠️ 없음",
                  o["spc"] == {1: [0, 1, 0, 1, 0, 0], 2: [1] * 6} and o["pm"] == {7: (2, 2.0), 8: (6, 1.0)}
                  and o["lb"] == {"X": [], "Y": [9.81], "Z": [4.0]} and o["pms"] == (1, -3.0) and o["lns"] == (2, 5.0) and not warn,
                  f"spc={o['spc']} pm={o['pm']} lb={o['lb']} pms={o['pms']} lns={o['lns']} warn={warn}")
        else:   # 거울 XY — z 가 뒤집힌다: 돌림 DOF 5(x 축 돌림)는 SF 부호, *LOAD_BODY_Z 는 SF 부호
            check("[A90] Mirror,XY: SPC 그대로, 처방 운동 DOF 5 SF −1, *LOAD_BODY_Z SF −4, 원문 ORTHO 요소 부피 양수(절점 차례도 뒤집는다), ⚠️ 없음",
                  o["spc"] == {1: [1, 0, 0, 0, 1, 0], 2: [1] * 6} and o["pm"] == {7: (1, 2.0), 8: (5, -1.0)}
                  and o["lb"] == {"X": [9.81], "Y": [], "Z": [-4.0]} and o["pms"] == (2, 3.0) and o["lns"] == (1, 5.0) and not warn
                  and (R.try_(lambda: T1.hex_volume([R.nodes(R.read(d, "model_trans.k"))[n] for n in o["ortho"][2]]), 0) or 0) > 0,
                  f"spc={o['spc']} pm={o['pm']} lb={o['lb']} warn={warn} ortho={o['ortho']}")
    # 축마다 다른 배율 — 벡터 칸은 그대로 + ⚠️(빔 방향은 가상 셋째 절점이라 A·v 방향, 오프셋은 A·w), DOF 꼴 칸은 축이 그대로라 그대로
    d, rc, log = R.run("m4_a90_scale", {"model.k": deck}, T1.trans("Scale,1,2,3"))
    o = a90_read(R.read(d, "model_trans.k"))
    warn = " ".join(l for l in log.splitlines() if "⚠️" in l and "TRANSFORM" in l)
    bo = [0.0, 2.0, 3.0]
    bo = [x * 2 ** 0.5 / 13 ** 0.5 for x in bo]
    check("[A90] Scale,1,2,3: 속도·힘·몸체 하중·ORTHO 벡터는 그대로 + ⚠️, 빔 방향 A·v(크기 그대로)·오프셋 A·w, DOF 꼴 칸 그대로, rc 0",
          rc == 0 and close(o["iv"], [1, 2, 3, 4, 5, 6]) and close(o["lbv"], [1, 2, 3]) and o["lnp"] == {1: 10.0}
          and close(o["ortho"][1], [0, 1, 1]) and close(o["bo"], bo) and close(o["boff"], [0.1, 0, 0.6, 0, 0.6, 0])
          and o["spc"] == {1: [1, 0, 0, 0, 1, 0], 2: [1] * 6} and o["pm"] == {7: (1, 2.0), 8: (5, 1.0)}
          and all(k in warn for k in ("INITIAL_VELOCITY", "LOAD_BODY_VECTOR", "ELEMENT_SOLID_ORTHO")) and "BOUNDARY_SPC" not in warn,
          f"rc={rc} {o} warn={warn}")
    # 항등 변환·평행 이동만 — 방향 칸은 그대로(평행 이동은 일반 몸체 하중의 회전 중심만 옮긴다)
    d, rc, log = R.run("m4_a90_t", {"model.k": deck}, T1.trans("Translation,1,2,3"))
    o = a90_read(R.read(d, "model_trans.k"))
    check("[A90] Translation,1,2,3: 방향 칸 그대로, *LOAD_BODY_GENERALIZED 회전 중심만 (1.5, 2.5, 3.5)",
          rc == 0 and close(o["iv"], [1, 2, 3, 4, 5, 6]) and o["lnp"] == {1: 10.0} and o["spc"] == {1: [1, 0, 0, 0, 1, 0], 2: [1] * 6}
          and close(o["bo"], [0, 1, 1]) and close(o["lbg"][0], [1.5, 2.5, 3.5]) and close(o["lbg"][1], [1, 2, 3, 0.1, 0.2, 0.3]),
          f"rc={rc} {o}")


def pm_set_axes(t):
    """원문 *BOUNDARY_PRESCRIBED_MOTION_SET 의 {셋 번호: (DOF, OFFSET1, OFFSET2)} — 카드 1 + 카드 3(DOF 9·10·11) 짝."""
    out = {}
    for rows in rows_of(t, "*BOUNDARY_PRESCRIBED_MOTION_SET"):
        k = 0
        while k + 1 < len(rows):
            v, c3 = nums(rows[k]), nums(rows[k + 1])
            out[int(v[0])] = (int(v[1]), c3[0], c3[1])
            k += 2
    return out


def a90b():
    print("[A90] 원문 처방 운동 SET 의 카드 3(DOF 9·10·11 회전축 점)이 파트 이동 모드·DROP 원점 이동을 따라간다 (예전엔 해석한 꼴만)")
    # 파트 1(절점 1~8)·파트 2(9~16) — 셋 11(파트 1) DOF 11 축 (x, y) = (0.5, 0.5), 셋 12(파트 2) DOF 9 (y, z) = (0.25, 0.75),
    # 셋 13(절점 1·9 — 두 파트에 걸친다) DOF 10 (z, x) = (0.1, 0.2)
    two = ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1) + R.part(2)
           + R.SOLID1 + R.ELASTIC + "*SET_NODE_LIST\n" + f10(11) + f10(*range(1, 9)) + "*SET_NODE_LIST\n" + f10(12) + f10(*range(9, 17))
           + "*SET_NODE_LIST\n" + f10(13) + f10(1, 9)
           + "*BOUNDARY_PRESCRIBED_MOTION_SET\n" + f10(11, 11, 0, 7, 1.0) + f10(0.5, 0.5) + f10(12, 9, 0, 7, 1.0) + f10(0.25, 0.75)
           + f10(13, 10, 0, 7, 1.0) + f10(0.1, 0.2) + CURVE7 + "*END\n")
    same = lambda a, b: a is not None and a[0] == b[0] and close(list(a[1:]), list(b[1:]), 1e-6)
    opt = lambda mode, block: f"*Inputfile\nmodel.k\n*Mode\n{mode},1\n{block}*End\n"
    d, rc, log = R.run("m4_a90b_pt", {"model.k": two}, opt("PART_TRANSLATE", "**PartTranslate,1\nTranslate,1,30,100,7\n**EndPartTranslate\n"))
    got = pm_set_axes(R.read(d, "model_trans.k") or R.read(d, "model_pt.k"))
    check("[A90] PART_TRANSLATE 파트 1 (30,100,7): 셋 11 카드 3 = (30.5, 100.5), 파트 2 셋 12 그대로, 두 파트에 걸친 셋 13 은 그대로 + ⚠️, rc 0",
          rc == 0 and same(got.get(11), (11, 30.5, 100.5)) and same(got.get(12), (9, 0.25, 0.75)) and same(got.get(13), (10, 0.1, 0.2))
          and "⚠️" in log and "13" in " ".join(l for l in log.splitlines() if "⚠️" in l), f"rc={rc} {got} " + log[-400:])
    tdoe = opt("TRANSLATION_DOE", "**Translation_DOE,1\nTranslationX,1,0.0,30.0\nTranslationY,1,0.0,100.0\nTranslationZ,1,0.0,7.0\n**End\n")
    d, rc, log = R.run("m4_a90b_tdoe", {"model.k": two}, tdoe)
    got = [pm_set_axes(R.read(d, f"model_TranslationDOE_{i}.k")).get(11) for i in (0, 1)]
    check("[A90] TRANSLATION_DOE 두 표본: 셋 11 카드 3 = 표본 0 (0.5, 0.5)·표본 1 (30.5, 100.5)(앞 표본 이동이 쌓이지 않는다)",
          rc == 0 and same(got[0], (11, 0.5, 0.5)) and same(got[1], (11, 30.5, 100.5)), f"rc={rc} {got} " + log[-300:])
    pld = opt("PART_LOCATION_DOE", "**PartLocationDOE,1\n*PIDs,1\n*dx,0.5\n*dy,0.5\n*nx,10\n*ny,10\n*MaskPID,0\n*Dilation,1\n"
              "*Sampling,LatinHypercube,2\n**EndPartLocationDOE\n")
    d, rc, log = R.run("m4_a90b_pld", {"model.k": two}, pld)
    outs = [p.read_text(errors="replace") for p in sorted(Path(d).glob("model_DX_*.k"))]
    det, ok = [], len(outs) == 2
    for t in outs:
        n7, c = R.nodes(t).get(7), pm_set_axes(t).get(11)
        det.append((n7, c))
        ok = ok and n7 is not None and same(c, (11, 0.5 + n7[0] - 1.0, 0.5 + n7[1] - 1.0)) and (n7[0], n7[1]) != (1.0, 1.0)
    check("[A90] PART_LOCATION_DOE 두 표본: 셋 11 카드 3 = (0.5, 0.5) + 절점 7 이동", rc == 0 and ok, f"rc={rc} {det} " + log[-300:])
    d, rc, log = R.run("m4_a90b_drop", {"model.k": two}, R.drop([0], "RunID,101\n"))
    t = M3.run_deck(d, 101)
    n1 = R.nodes(t).get(1)
    got = pm_set_axes(t)
    s = n1 if n1 else (0.0, 0.0, 0.0)   # 절점 1 은 (0,0,0) 이었다 — DROP 원점 이동량
    check("[A90] DROP 한 각도: 원점 이동만큼 세 셋의 카드 3 이 같이(셋 11 (x,y)·12 (y,z)·13 (z,x))",
          rc == 0 and n1 is not None and same(got.get(11), (11, 0.5 + s[0], 0.5 + s[1])) and same(got.get(12), (9, 0.25 + s[1], 0.75 + s[2]))
          and same(got.get(13), (10, 0.1 + s[2], 0.2 + s[0])) and any(abs(x) > 1e-9 for x in s), f"rc={rc} n1={n1} {got} " + log[-300:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a105)
    for f in (a105, a102, a90pre, a90, a90b):
        if only and f.__name__ not in only:
            continue
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:600])
    sys.exit(1 if FAILS else 0)
