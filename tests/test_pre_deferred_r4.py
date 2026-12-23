#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R4(KMM — 실수 칸 감사·KooDynaFloat 알림·리더 traceback 셋) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R4 — KMM 실수 칸·알림·리더.

  [A103] 제목 없는 *MAT_LOW_DENSITY_FOAM 가져오기가 리더가 이미 칸으로 나눈 목록을 다시 칸으로 나눠 AttributeError traceback(rc 1)
         → _TITLE 꼴처럼 목록이면 그대로 읽는다. 한 블록 여러 개체는 R16 카드 수(카드 1·2)로 나눈다(A08 표). 빈 TC·HU·DAMP·SHAPE
         는 R16 기본값으로 쓴다(사용자 결정 B36 — v146 전에는 0 + ⚠️) — 그 칸이 비었으면 알림 한 줄
  [A126] *PART 계열 밖 해석 키워드의 long('+') 블록 — _check_long_blocks 가 가져오기 끝에서만 봐, 10칸으로 읽다 죽는 가져오기
         (*SET_NODE_LIST·*DEFINE_CURVE·*ELEMENT_SHELL·*INITIAL_VELOCITY)·리더 파싱(*INITIAL_STRESS_SOLID·*CONTROL_IMPLICIT_AUTO)은 🔴
         알림 전에 traceback 으로 멈췄고, 끝 검사도 🔴 뒤에 ValueError traceback 이 붙었다 → 해석 표시를 세우는 순간(읽기 바로 앞)
         알아보고, 리더 파싱에서 죽으면 long 블록 탓으로 알린 뒤 🔴 종료 코드 1(traceback 없이). *KEYWORD LONG=Y 도 같은 꼴.
         해석하지 않는 키워드의 long 블록은 예전처럼 원문 그대로
  [A82]  (사용자 결정 B17 「알림」) KooDynaFloat 가 숫자 칸의 숫자 아닌 글('abc'·'1.0x')을 말없이 기본값으로 읽었다 → 읽기·출력은
         그대로 두고 덱을 다 읽은 뒤 키워드별로 ⚠️ 한 줄(칸 번호·글·쓴 기본값·덱 줄). 같은 키워드·글은 한 번, 한 줄에 글 셋까지, 키워드
         줄 20 까지. 틀 글({{…}})·빈 칸은 알리지 않는다. 덱 칸에서 자리를 찾지 못한 글(옵션 파일 값 등)은 한 줄로 모은다
  [A128] 얇은 셸 *PART_COMPOSITE — 흐름 기록기가 층 두께를 >10.3e 로 다시 써 깎고(0.123456 → 1.235e-01), 카드 2(OPTCARD·IRPL —
         R16 「제목 다음 줄 첫 칸이 OPTCARD 면 카드 2」)는 리더가 카드 3a 로 읽어 int('OPTCARD') traceback → 리더가 카드 2 를 알아보고
         파트에 원문 줄로 붙여 기록기가 제목 다음에 그대로, 층 두께는 _keep10(A13 규칙)
  [A13]  남은 >10.3f·>10.3e(와 같은 계열 >10.4e·>10.4f·감쇠 _fmt_dyna_float) 실수 칸 — 덱 값이 오는 칸만 KooDefine._keep10 으로:
         예전 꼴이 값을 담으면 예전 바이트, 아니면 10칸에 값이 정확히 담기는 표기(덱 값은 늘 담긴다), 그래도 안 담기는 값(KMM 이 셈한
         값)은 예전 꼴 — DROP·DWI·VIB 의 셈한 출력은 바이트 그대로. 🔴 v146 부터는 셈한 값도 10칸이 담는 만큼 쓴다(사용자 결정 B46 —
         tests/test_v146_w3.py, 아래 표에서 VIB BODY_PARTS·THERMAL_VARIABLE TS·HEAT_GENERATION MULT 도). 칸 표(읽은 길 → 덱 값이 오는가 → 결정):
           감쇠 GLOBAL·PART_MASS(_SET)·PART_STIFFNESS(_SET) ST·SR·VALDMP·SF·COEF ......... 덱 + DROP COEF 0.01 ............. 고침
           제어 OUTPUT·SHELL·SOLID·BULK_VISCOSITY·TERMINATION·TIMESTEP·HOURGLASS·DR·CONTACT, DB ASCII(RBDOUT 포함)·NODOUT·BINARY
             DT·OPTION1·DTCYCL ... 덱(안 바뀐 칸은 덱 글 되살리기 KooDeckEcho — 남은 결함 A1 — 가 덱 글 그대로 쓴다) + DROP 옵션
             (tFinal·dt·DTMIN·ControlTimestep·QH)·상수 ... 둔다: 기록기 꼴을 바꾸면 되살리던 덱 글(1.2345E+7)이 같은 값의 다른
             표기(12345000)로 바뀐다. 모드가 옵션 값으로 쓰는 칸의 잘림(tFinal 0.0012345 → ENDTIM 1.234e-03)은 남는다(보고).
             다만 정밀도 없이 repr 로 쓰던 *CONTROL_TIMESTEP DT2MSF·*CONTROL_CONTACT SHLTRW 는 10자를 넘치면 다음 칸을 밀어
             (되살리기가 첫 10자만 덮어 DT2MSLC 칸에 글자가 남는다) _keep10(v, '>10') — 10자에 드는 글은 예전 바이트 ......... 고침
           제어 THERMAL_SOLVER·THERMAL_TIMESTEP ....... 덱에서 읽지 않음(THERMAL_LOAD 옵션·상수) ................... 둔다
           초기 STRESS_SOLID(_SET) LARGE=0·VELOCITY(_NODE)·VELOCITY_GENERATION ... 덱 + DROP·DWI·RIGID_DROP_ENDTIME·잔류응력·
             TRANSFORM 이 셈한·돌린 값(10칸에 정확히 안 담겨 예전 꼴) ......................................... 고침
           초기 TEMPERATURE_SET ......................... THERMAL_LOAD 만 ........................................ 둔다
           구속 NODE_SET TF·INTERPOLATION 가중치·JOINT_SPHERICAL(_ID) RPS·DAMP ... 덱만 ......................... 고침
           *HOURGLASS QM·Q1·Q2·QB·QW ........................ 덱만(기본값 0.1·1.5·0.06 은 예전 글이 담음) ...... 고침
           접촉 ADD_WEAR P1~P6·*BOUNDARY_PZEPOT SF ..... 덱에서 읽고 해석 표시를 세우지만 출력에 쓰지 않는다(rc 0 소실 — 새로
             찾은 것, 실제 덱 3450 개에 없음) — 칸 꼴은 손대지 않았다 ................................... 둔다
           셋 *SET_NODE DA1~4(>10.4e) · *SET_SEGMENT DA1~4·A1~A4 ... 덱(KMM 이 만드는 셋은 0) ................... 고침
           하중 LOAD_SEGMENT(_SET) SF·AT ...... 흐름 기록기는 이미 _e10(남은 결함 A9). 문자열 기록기는 KMM 출력에 쓰이지 않는다
             (옛 ExportDynaString — 카드 짜임도 옛 꼴) ........................................................ 둔다
           경계 CONVECTION_SET·TEMPERATURE_SET, 하중 BODY_PARTS·THERMAL_VARIABLE·HEAT_GENERATION·LoadNodes ... VIB·THERMAL·
             KAM 이 셈한 값만 ........................................................................... 둔다
           KMM 이 만드는 D2R(_d2r_num)·NON_REFLECTING, MATERIAL_EXCHANGE(DOE 값 — 출력 파일 이름에도), Mat*Title.Add*(KMM 출력
             길 아님), KooIGAPart·KooPartValidator(셈한 값) ................................................... 둔다
           얇은 셸 *PART_COMPOSITE THICKi ............. 덱 + 모드가 만드는 복합재(셈한 값은 예전 꼴) ...... 고침(A128)
         「0.000 잘림에 기대던 코드 상수」: 고친 칸에 들어가는 코드 상수는 모두 예전 꼴이 값을 그대로 담는다(0·0.01·0.06·0.1·1·1.5·
         1e20) — 바뀌는 출력은 덱 값이 예전 꼴로 잘리던 칸뿐이다

실행: venv312/bin/python tests/test_pre_deferred_r4.py [a103 …] (KMM 여러 번, 몇 분)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … (기준 나무 /data/koopark/Test_pre_deferred_20261128/gen_r4base)
컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …(함수 단위 판정은 건너뜀)
"""
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R           # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_pre_deferred_r5 as P5      # noqa: E402 — 블록 읽기(rows)·10칸 실수 읽기(fl)를 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def mat_blocks(text, mid):
    """MID 가 mid 인 *MAT_LOW_DENSITY_FOAM(_TITLE) 블록의 (카드 1 실수, 카드 2 실수) — 제목 꼴은 제목 줄을 뗀다."""
    out = []
    for kw in ("*MAT_LOW_DENSITY_FOAM", "*MAT_LOW_DENSITY_FOAM_TITLE"):
        for b in P5.rows(text, kw):
            cards = b[1:] if kw.endswith("_TITLE") else b
            if cards and R.try_(lambda: int(cards[0][:10]), None) == mid:
                out.append((P5.fl(cards[0]), P5.fl(cards[1], 7) if len(cards) > 1 else []))
    return out


# ── A103 제목 없는 *MAT_LOW_DENSITY_FOAM ─────────────────────────────────────────────────────────────────
CURVE10 = "*DEFINE_CURVE\n" + f10(10) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{1.0:>20}\n"
LDF1 = [f10(1, "3.00E-11", 10.0, 10, "1.0E+20", 0.5, 0.25, 0.05), f10(3.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)]
LDF1_WANT = ([1, 3.0e-11, 10.0, 10, 1.0e20, 0.5, 0.25, 0.05], [3.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0])
LDF2 = [f10(2, "4.00E-11", 20.0, 10, "2.0E+05", 0.75, 0.125, 0.1), f10(2.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0)]
LDF2_WANT = ([2, 4.0e-11, 20.0, 10, 2.0e5, 0.75, 0.125, 0.1], [2.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0])


def ldf_deck(mat):
    """육면체 둘(파트 1 → MID 1, 파트 2 → MID 2) + 곡선 10 + mat."""
    return ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9)
            + R.part(1, 1, 1) + R.part(2, 1, 2) + R.SOLID1 + mat + CURVE10 + "*END\n")


def same(got, want):
    return len(got) == len(want) and all(R.near(float(a), float(b)) for a, b in zip(got, want))


def a103():
    print("[A103] 제목 없는 *MAT_LOW_DENSITY_FOAM — 가져오기 traceback 대신 읽고 쓴다, 한 블록 개체 둘도")
    two = "*MAT_LOW_DENSITY_FOAM\n" + "".join(LDF1) + "*MAT_LOW_DENSITY_FOAM\n" + "".join(LDF2)
    d, rc, log = R.run("a103_two_kw", {"model.k": ldf_deck(two)})
    t = R.read(d, "model_trans.k")
    m1, m2 = mat_blocks(t, 1), mat_blocks(t, 2)
    check("[A103] 키워드 둘 — rc 0·traceback 없음(예전 AttributeError rc 1), MID 1·2 카드 1·2 값이 덱 그대로",
          rc == 0 and R.no_tb(log) and len(m1) == 1 and len(m2) == 1 and same(m1[0][0], LDF1_WANT[0]) and same(m1[0][1], LDF1_WANT[1])
          and same(m2[0][0], LDF2_WANT[0]) and same(m2[0][1], LDF2_WANT[1]), f"rc={rc} {m1} {m2} " + log[-600:])
    one = "*MAT_LOW_DENSITY_FOAM\n" + "".join(LDF1) + "".join(LDF2)
    d2, rc2, log2 = R.run("a103_one_block", {"model.k": ldf_deck(one)})
    t2 = R.read(d2, "model_trans.k")
    check("[A103] 한 블록 개체 둘(R16 카드 1·2 씩) — rc 0, 출력 = 키워드 둘 출력(둘째 개체가 말없이 빠지지 않는다)",
          rc2 == 0 and R.no_tb(log2) and mat_blocks(t2, 1) == m1 and mat_blocks(t2, 2) == m2, f"rc={rc2} " + log2[-600:])
    # 빈 TC·HU·DAMP·SHAPE — R16 기본값(1e20·1·0.05·1)으로 쓰고 한 줄 알린다(사용자 결정 B36, v146 전에는 0)
    blank = "*MAT_LOW_DENSITY_FOAM\n" + f10(1, "3.00E-11", 10.0, 10, "", "", 0.25, "") + f10("", 1.0) + "\n"
    blank += "*MAT_LOW_DENSITY_FOAM_TITLE\ntitled foam\n" + f10(2, "4.00E-11", 20.0, 10, "", 0.5, 0.0, 0.1) + f10(2.0) + "\n"
    d3, rc3, log3 = R.run("a103_blank", {"model.k": ldf_deck(blank)})
    t3 = R.read(d3, "model_trans.k")
    b1, b2 = mat_blocks(t3, 1), mat_blocks(t3, 2)
    check("[A103] 빈 칸 — rc 0, 빈 TC·HU·DAMP·SHAPE 는 R16 기본값(B36), 덱 값 칸은 그대로",
          rc3 == 0 and R.no_tb(log3) and len(b1) == 1 and len(b2) == 1
          and same(b1[0][0], [1, 3.0e-11, 10.0, 10, 1.0e20, 1.0, 0.25, 0.05]) and same(b1[0][1][:2], [1.0, 1.0])
          and same(b2[0][0], [2, 4.0e-11, 20.0, 10, 1.0e20, 0.5, 0.0, 0.1]) and same(b2[0][1][:1], [2.0]), f"rc={rc3} {b1} {b2} " + log3[-600:])
    check("[A103] 빈 칸 알림 — 재질마다 한 줄, 채운 칸 이름과 R16 기본값(TC 1e20·HU 1·DAMP 0.05·SHAPE 1)",
          "*MAT_LOW_DENSITY_FOAM MID 1: 빈 칸을 R16 기본값으로 썼다 — TC 1e+20 · HU 1 · DAMP 0.05 · SHAPE 1" in log3
          and "*MAT_LOW_DENSITY_FOAM_TITLE MID 2: 빈 칸을 R16 기본값으로 썼다 — TC 1e+20" in log3, log3[-800:])
    check("[A103] 모든 칸을 적은 덱은 빈 칸 알림이 없다", "R16 기본값으로 썼다" not in log, log[-300:])
    # 카드 2 생략(R16 부록 V — 칸이 모두 기본값) — 두 꼴 모두 예전엔 리더가 IndexError traceback
    omit = ("*MAT_LOW_DENSITY_FOAM\n" + LDF1[0] + "*MAT_LOW_DENSITY_FOAM_TITLE\ntitled foam\n" + LDF2[0])
    d4, rc4, log4 = R.run("a103_omit", {"model.k": ldf_deck(omit)})
    t4 = R.read(d4, "model_trans.k")
    o1, o2 = mat_blocks(t4, 1), mat_blocks(t4, 2)
    check("[A103] 카드 2 생략(제목 없음·_TITLE) — rc 0·traceback 없음(예전 IndexError), 카드 1 값 그대로, 빈 SHAPE 는 1",
          rc4 == 0 and R.no_tb(log4) and len(o1) == 1 and len(o2) == 1 and same(o1[0][0], LDF1_WANT[0]) and same(o2[0][0], LDF2_WANT[0])
          and o1[0][1][0] == o2[0][1][0] == 1.0, f"rc={rc4} {o1} {o2} " + log4[-600:])


# ── A126 *PART 계열 밖 long('+') 블록 ──────────────────────────────────────────────────────────────────────
def f20(*v):
    return "".join(f"{x:>20}" for x in v) + "\n"


CURVE7 = "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{1.0:>20}\n"
# 해석 키워드의 long 블록 — (덱 조각, 예전에 멈추던 자리). 가져오기·리더 파싱에서 죽던 것은 🔴 알림 없이 traceback 이었다
A126_STOP = {
    "SET_NODE_LIST": ("*SET_NODE_LIST +\n" + f20(5) + f20(1, 2) + "\n", "가져오기"),
    "DEFINE_CURVE": ("*DEFINE_CURVE +\n" + f20(7) + f20(0.0, 0.0) + f20(1.0, 1.0), "가져오기"),
    "ELEMENT_SHELL": ("*ELEMENT_SHELL +\n" + f20(5, 1, 1, 2, 3, 4), "가져오기"),
    "INITIAL_VELOCITY": ("*SET_NODE_LIST\n" + f10(11) + f10(1, 2) + "*INITIAL_VELOCITY +\n" + f20(11, 0, 0) + f20(0.0, 0.0, -1.0), "가져오기"),
    "INITIAL_STRESS_SOLID": ("*INITIAL_STRESS_SOLID +\n" + f20(1, 1, 0, 0, 0) + f20(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0), "리더 파싱"),
    "CONTROL_IMPLICIT_AUTO": ("*CONTROL_IMPLICIT_AUTO +\n" + f20(1, 11, 5, 0.0, 0.0), "리더 파싱"),
    "MAT_ELASTIC": ("*MAT_ELASTIC +\n" + f20(5, "7.85E-09", 210000.0, 0.3), "끝 검사(🔴 뒤 traceback)"),
    "LOAD_NODE_POINT": ("*LOAD_NODE_POINT +\n" + f20(1, 3, 7, 1.0) + CURVE7, "끝 검사(🔴 뒤 traceback)"),
}
# 해석하지 않는 키워드의 long 블록은 예전처럼 원문 그대로('+' 표시와 함께) 나간다
A126_PASS = {"DEFINE_BOX": "*DEFINE_BOX +\n" + f20(5, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0),
             "CONTROL_IMPLICIT_GENERAL": "*CONTROL_IMPLICIT_GENERAL +\n" + f20(1, 0.001)}


def a126():
    print("[A126] *PART 계열 밖 long('+') 블록 — 해석 키워드는 읽기 전에 알아보고 🔴 종료 코드 1(traceback 없이), 해석 안 하면 원문 그대로")
    for kw, (extra, was) in A126_STOP.items():
        d, rc, log = R.run("a126_" + kw.lower(), {"model.k": R.cube_deck(extra)})
        check(f"[A126] *{kw} + — rc 1·🔴 long('+') 알림에 키워드 이름·traceback 없음·출력 없음(예전: {was})",
              rc == 1 and "🔴 long('+')" in log and f"*{kw}" in log and R.no_tb(log) and not (d / "model_trans.k").exists(),
              f"rc={rc} " + log[-500:])
    for kw, extra in A126_PASS.items():
        d, rc, log = R.run("a126_pass_" + kw.lower(), {"model.k": R.cube_deck(extra)})
        t = R.read(d, "model_trans.k")
        check(f"[A126] 지킴: 해석하지 않는 *{kw} + 는 예전처럼 rc 0, 원문 블록이 '+' 표시·20칸 글 그대로",
              rc == 0 and f"*{kw} +" in t and extra.split("\n", 1)[1].rstrip("\n") in t and "🔴" not in log, f"rc={rc} " + log[-300:])
    # 해석 표시를 세웠다가 일부 줄을 원문으로 돌리는 키워드 — *LOAD_NODE_POINT(DOF 4~8 줄)는 DOF 1~3 줄이 10칸으로 읽혀 NID 0 하중이
    # rc 0 으로 나갔다 → 이제 멈춘다. *ELEMENT_TSHELL_BETA 는 리더가 20칸을 읽는다(표 _LONG_OK 에 빠져 있었다) → 모두·일부 rc 0
    lnp = "*LOAD_NODE_POINT +\n" + f20(1, 3, 7, 2.5) + f20(2, 5, 7, 1.0) + CURVE7
    d, rc, log = R.run("a126_lnp_partial", {"model.k": R.cube_deck(lnp)})
    check("[A126] *LOAD_NODE_POINT + (DOF 3·5 줄) — rc 1·🔴(예전엔 DOF 3 줄을 10칸으로 읽어 NID 0 하중, rc 0)",
          rc == 1 and "🔴 long('+')" in log and "*LOAD_NODE_POINT" in log and R.no_tb(log), f"rc={rc} " + log[-300:])
    sec = "*SECTION_TSHELL\n" + f10(5, 1) + "*PART\ntshell\n" + f10(5, 5, 1)
    tsb = "*ELEMENT_TSHELL_BETA +\n" + f20(11, 5, *range(9, 17)) + f20(*([""] * 8), 30.0)
    base3 = "*KEYWORD\n" + R.node_block(R.cubes(3)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + R.SOLID1 + R.ELASTIC + sec
    for tag, extra in (("all", ""), ("partial", f20(12, 6, *range(17, 25)) + f20(*([""] * 8), 45.0))):
        d, rc, log = R.run("a126_tsb_" + tag, {"model.k": base3 + tsb + extra + "*END\n"})
        t = R.read(d, "model_trans.k")
        blk = [b for b in P5.rows(t, "*ELEMENT_TSHELL_BETA") if b and b[0].split()[:1] == ["11"]]
        ok = (rc == 0 and blk and [int(x) for x in blk[0][0].split()] == [11, 5, *range(9, 17)] and len(blk[0]) > 1
              and blk[0][1].split() == ["30.0"] and (tag == "all" or "*ELEMENT_TSHELL_BETA +" in t))
        check(f"[A126] *ELEMENT_TSHELL_BETA + ({'모든' if tag == 'all' else '일부'} 요소의 파트가 있음) — rc 0, 요소 11 이 20칸 덱 값 그대로·BETA 30.0"
              f"{'(예전엔 🔴 rc 1)' if tag == 'all' else ', 파트 없는 요소 12 는 원문 long 블록(예전과 같음)'}", ok, f"rc={rc} {blk} " + log[-300:])
    # 덱 전체 long(*KEYWORD LONG=Y)도 같은 규칙 — 🔴 종료 코드 1, traceback 없이
    d, rc, log = R.run("a126_longy", {"model.k": R.cube_deck().replace("*KEYWORD\n", "*KEYWORD LONG=Y\n")})
    check("[A126] *KEYWORD LONG=Y — rc 1·🔴 알림·traceback 없음", rc == 1 and "🔴 *KEYWORD LONG=Y" in log and R.no_tb(log), f"rc={rc} " + log[-300:])


# ── A82 KooDynaFloat 의 숫자 아닌 글 알림 ───────────────────────────────────────────────────────────────────
def nn_lines(log, kw=None):
    """'숫자 칸의 글을 기본값으로' ⚠️ 줄(kw 가 있으면 그 키워드 줄만)."""
    return [l for l in log.splitlines() if "⚠️" in l and "기본값으로 읽었다" in l and (kw is None or f"*{kw}:" in l)]


def a82():
    print("[A82] KooDynaFloat 가 숫자 칸의 숫자 아닌 글을 기본값으로 읽을 때 — 읽기·출력은 그대로, 키워드별 ⚠️ 한 줄(칸·글·덱 줄)")
    mats = ("*MAT_ELASTIC\n" + f10(1, "7.85E-09", 210000.0, "abc") + "*MAT_ELASTIC\n" + f10(2, "7.85E-09", 210000.0, "abc")
            + "*MAT_ELASTIC\n" + f10(3, "{{RO}}", 210000.0, 0.3) + "*MAT_ELASTIC\n" + f10(4, "7.85E-09", "", 0.3))
    deck = ("*KEYWORD\n*CONTROL_TERMINATION\n" + f10("1.0x") + R.node_block(R.cubes(4)) + "*ELEMENT_SOLID\n"
            + "".join(R.hex_row(p, p, 8 * (p - 1) + 1) for p in range(1, 5)) + "".join(R.part(p, 1, p) for p in range(1, 5))
            + R.SOLID1 + mats + "*END\n")
    d, rc, log = R.run("a82_deck", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    me, ct = nn_lines(log, "MAT_ELASTIC"), nn_lines(log, "CONTROL_TERMINATION")
    check("[A82] rc 0 — *MAT_ELASTIC ⚠️ 한 줄(같은 글 'abc' 두 재질 → 한 번): 칸 4·글·기본값 0.0·덱 줄",
          rc == 0 and len(me) == 1 and "칸 4 'abc'" in me[0] and "0.0" in me[0] and "210000.0       abc" in me[0], f"rc={rc} {me} " + log[-500:])
    check("[A82] *CONTROL_TERMINATION ⚠️ 한 줄(칸 1 '1.0x')", len(ct) == 1 and "칸 1 '1.0x'" in ct[0], f"{ct}")
    check("[A82] 틀 글 '{{RO}}'·빈 칸은 알리지 않는다", "{{RO}}" not in "".join(nn_lines(log)) and len(nn_lines(log)) == 2, f"{nn_lines(log)}")
    pr = {b[0][:10].strip(): P5.fl(b[0]) for b in P5.rows(t, "*MAT_ELASTIC_TITLE") + P5.rows(t, "*MAT_ELASTIC") if b}
    titled = {b[1][:10].strip(): P5.fl(b[1]) for b in P5.rows(t, "*MAT_ELASTIC_TITLE") if len(b) > 1}
    got = titled or pr
    check("[A82] 읽기·출력 그대로 — 'abc' 칸은 예전처럼 기본값 0 으로 나간다(MID 1·2 PR 0)",
          got.get("1", [0, 0, 0, 1])[3] == 0.0 and got.get("2", [0, 0, 0, 1])[3] == 0.0, f"{got}")
    # 한 키워드에 글이 많으면 셋까지 적고 나머지는 개수
    many = "".join("*MAT_ELASTIC\n" + f10(p, "7.85E-09", 210000.0, f"x{p}") for p in range(1, 6))
    deck5 = ("*KEYWORD\n" + R.node_block(R.cubes(5)) + "*ELEMENT_SOLID\n" + "".join(R.hex_row(p, p, 8 * (p - 1) + 1) for p in range(1, 6))
             + "".join(R.part(p, 1, p) for p in range(1, 6)) + R.SOLID1 + many + "*END\n")
    d, rc, log = R.run("a82_many", {"model.k": deck5})
    me = nn_lines(log, "MAT_ELASTIC")
    check("[A82] 한 키워드 글 다섯 — ⚠️ 한 줄에 셋 + '외 2개'", rc == 0 and len(me) == 1 and me[0].count("칸 4 'x") == 3 and "외 2개" in me[0],
          f"rc={rc} {me}")
    # 숫자 덱은 알림이 없다
    d, rc, log = R.run("a82_clean", {"model.k": R.cube_deck()})
    check("[A82] 숫자만 든 덱 — 알림 없음", rc == 0 and not nn_lines(log), f"{nn_lines(log)}")
    # 덱 칸에서 자리를 찾지 못한 글(옵션 파일 값 등)은 한 줄로 — 함수 단위(덱을 읽은 뒤 KooDynaFloat 로 옵션 글 둘)
    code = ("from KooCAEManager.KooOperator import KooDynaFloat\n"
            "from KooCAEManager.KooMeshImporter import report_nonnumeric\n"
            "OUT['v'] = [KooDynaFloat('1.5q'), KooDynaFloat('{{H}}', 2.0), KooDynaFloat('x', 3.0)]\n"
            "import io as _io, contextlib as _cl\n"
            "_b = _io.StringIO()\n"
            "with _cl.redirect_stdout(_b):\n"
            "    report_nonnumeric(imp.dynaManager, '모드 처리')\n"
            "OUT['log'] = _b.getvalue()\n")
    out, plog = P5.probe("a82_rest", {"model.k": R.cube_deck()}, code)
    if not os.environ.get("KMM_BIN"):   # 컴파일본은 함수 단위 판정을 건너뛴다 — 고치기 전 소스는 함수가 없어 FAIL
        o = out or {}
        check("[A82] 덱 밖 글 — 값은 예전처럼 기본값(0.0·2.0·3.0), ⚠️ 한 줄에 '1.5q'·'x'(틀 글 '{{H}}' 는 뺀다)",
              o.get("v") == [0.0, 2.0, 3.0] and o.get("log", "").count("⚠️") == 1 and "덱 칸에서 자리를 찾지 못한 글" in o.get("log", "")
              and "'1.5q' → 0.0" in o.get("log", "") and "'x' → 3.0" in o.get("log", "") and "{{H}}" not in o.get("log", ""),
              f"{out} " + plog[-300:])


# ── A13 실수 칸 감사 — 덱 값이 오는 칸은 덱 값 그대로 ─────────────────────────────────────────────────────────────
def cells(line, w=10):
    """데이터 줄 → 칸 글 목록(앞뒤 공백 뺌)."""
    return [line[k:k + w].strip() for k in range(0, len(line), w)]


def a13_run(tag, extra, expect, opt=None):
    """덱(육면체 + extra)을 돌려(기본 TRANSFORM 0) expect = [(키워드, 블록 차례, 데이터 줄 차례, 칸 차례, 덱 값, 칸 폭)] 칸이 덱 값과
    수치로 같은지 — 다른 칸 목록(키워드·줄·칸·나온 글)을 돌려준다. 제목 꼴(_TITLE·*SET_SEGMENT_TITLE)은 제목 줄을 뗀다."""
    d, rc, log = R.run(tag, {"model.k": R.cube_deck(extra)}, *(() if opt is None else (opt,)))
    t = R.read(d, "model_trans.k")
    bad = [] if rc == 0 and R.no_tb(log) else [f"rc={rc} " + log[-300:]]
    for kw, bi, ri, fi, want, w in expect:
        blocks = P5.rows(t, kw)
        try:
            rows = blocks[bi][1:] if kw.endswith("_TITLE") else blocks[bi]
            got = cells(rows[ri], w)[fi]
            ok = R.near(float(got), float(want), 0.0)
        except (IndexError, ValueError):
            got, ok = "(없음)", False
        if not ok:
            bad.append(f"{kw}[{bi}] 줄 {ri} 칸 {fi}: {got!r} ≠ 덱 {want}")
    return bad, t, log


def a13_damping():
    print("[A13] 감쇠 — *DAMPING_GLOBAL·_PART_MASS·_PART_STIFFNESS 의 VALDMP·ST·SR·SF·COEF 가 덱 값 그대로")
    extra = ("*DAMPING_GLOBAL\n" + f10(0, "0.12345", "0.0005", "1.0", "1.0", "1.0", "1.0", "1.0")
             + "*DAMPING_PART_MASS\n" + f10(1, 7, "12.34567", 1) + f10("0.0005", "1.0", "0.25", "1.0", "1.0", "1.0")
             + "*DAMPING_PART_STIFFNESS\n" + f10(1, "1.2345E-5") + CURVE7)
    expect = [("*DAMPING_GLOBAL", 0, 0, 1, 0.12345, 10), ("*DAMPING_GLOBAL", 0, 0, 2, 0.0005, 10),
              ("*DAMPING_PART_MASS", 0, 0, 2, 12.34567, 10), ("*DAMPING_PART_MASS", 0, 1, 0, 0.0005, 10),
              ("*DAMPING_PART_MASS", 0, 1, 2, 0.25, 10), ("*DAMPING_PART_STIFFNESS", 0, 0, 1, 1.2345e-5, 10)]
    bad, t, log = a13_run("a13_damping", extra, expect)
    check("[A13] 감쇠 칸 — 덱 값 그대로(예전 0.1235·0.001·12.3457·1.23E-05)", not bad, f"{bad}")
    st = [b for b in P5.rows(t, "*DAMPING_GLOBAL")]
    check("[A13] 지킴: 예전 꼴이 값을 담던 칸은 예전 글 그대로(STY 1.0 → '     1.000')", st and cells(st[0][0])[3] == "1.000"
          and st[0][0][30:40] == "     1.000", f"{st}")


def drop_opt(tfinal="0.001", dt="1e-6", extra=""):
    """한 각도 DROP(롤 0) 옵션 — tFinal·dt 를 바꾸고 extra 줄을 더한다."""
    return R.drop([0], extra + "RunID,101\n").replace("tFinal,0.001\ndt,1e-6\n", f"tFinal,{tfinal}\ndt,{dt}\n")


def a13_control():
    print("[A13] 제어·DB — 덱 칸은 덱 글 되살리기(KooDeckEcho, 남은 결함 A1)가 덱 글 그대로 쓴다 — 기록기 꼴은 두었다(지킴)")
    extra = ("*CONTROL_TERMINATION\n" + f10("0.0012345", 0, "1.2345E-8", "0.12345", "1.2345E+7", 0)
             + "*CONTROL_TIMESTEP\n" + f10("0.0", "0.66667", 0, "0.0", "-1.2345E-6", 0, 0, 0)
             + "*DATABASE_RBDOUT\n" + f10("2.2222E-5", 1) + "*DATABASE_GLSTAT\n" + f10("1.2345E-5", 1))
    d, rc, log = R.run("a13_ctrl_echo", {"model.k": R.cube_deck(extra)})
    t = R.read(d, "model_trans.k")
    got = {kw: [cells(r) for r in (P5.rows(t, kw) or [[]])[0]] for kw in
           ("*CONTROL_TERMINATION", "*CONTROL_TIMESTEP", "*DATABASE_RBDOUT", "*DATABASE_GLSTAT")}
    ok = (got["*CONTROL_TERMINATION"][:1] == [["0.0012345", "0", "1.2345E-8", "0.12345", "1.2345E+7", "0"]]
          and got["*CONTROL_TIMESTEP"][:1] and got["*CONTROL_TIMESTEP"][0][1] == "0.66667" and got["*CONTROL_TIMESTEP"][0][4] == "-1.2345E-6"
          and got["*DATABASE_RBDOUT"][:1] and got["*DATABASE_RBDOUT"][0][0] == "2.2222E-5"
          and got["*DATABASE_GLSTAT"][:1] and got["*DATABASE_GLSTAT"][0][0] == "1.2345E-5")
    check("[A13] 지킴: *CONTROL_TERMINATION·_TIMESTEP·*DATABASE_RBDOUT·_GLSTAT 의 덱 칸 글(예전 꼴이 깎는 값)이 덱 글 그대로", rc == 0 and ok,
          f"rc={rc} {got}")
    # 정밀도 없이 repr 로 쓰던 실수 칸(*CONTROL_TIMESTEP 카드 2 DT2MSF·*CONTROL_CONTACT 카드 6 SHLTRW) — 글이 10자를 넘으면(1.23457e-06)
    # 다음 칸을 밀었다: 덱 글 되살리기가 첫 10자만 덮어 DT2MSLC 칸에 '6' 이 남는 꼴(LS-DYNA 가 곡선 6 으로 읽는다)
    extra = ("*CONTROL_TIMESTEP\n" + f10("0.0", "0.9", 0, "0.0", "0.0", 0, 0, 0) + f10("1.23457E-6", "", 0, "", "", "0.25", "", 0)
             + "*CONTROL_CONTACT\n" + f10("0.1", "0.0", 1, 0, 1, 0, 1, 0) + f10(0, 0, 100, 0, "4.0", 0, 0, 0) + f10(*(["0.0"] * 7), "1.0")
             + f10(0, 0, 0, 0, 0, 0, "0.0") + f10(0, 0, 0, "0.0", "1.0", 0, "0.0", 0) + f10(0, 0, 0, 0, 0, "", "1.23457E-6", 0))
    d, rc, log = R.run("a13_ctrl_repr", {"model.k": R.cube_deck(extra)})
    t = R.read(d, "model_trans.k")
    ts, cc = P5.rows(t, "*CONTROL_TIMESTEP"), P5.rows(t, "*CONTROL_CONTACT")
    c2 = cells(ts[0][1]) if ts and len(ts[0]) > 1 else []
    c6 = cells(cc[0][5]) if cc and len(cc[0]) > 5 else []   # 카드 6(SHLEDG … SHLTRW IGACTC)
    check("[A13] DT2MSF·SHLTRW 1.23457E-6 — 10칸 안에 값 그대로, 다음 칸(DT2MSLC·IGACTC)이 밀리지 않는다(예전 DT2MSLC 칸에 '6')",
          rc == 0 and c2[:2] and R.near(float(c2[0]), 1.23457e-6, 0.0) and c2[1] in ("", "0") and len(c6) > 7
          and R.near(float(c6[6]), 1.23457e-6, 0.0) and c6[7] == "0", f"rc={rc} {ts} {cc}")


def a13_initial():
    print("[A13] 초기 조건 — *INITIAL_VELOCITY(_NODE·_GENERATION)·*INITIAL_STRESS_SOLID(LARGE=0) 실수 칸이 덱 값 그대로")
    extra = ("*SET_NODE_LIST\n" + f10(11) + f10(1, 2, 3, 4)
             + "*INITIAL_VELOCITY\n" + f10(11, 0, 0, 0, 0) + f10("-1234.567", "0.0", "12.34567", "0.0", "0.25", "-0.0012345")
             + "*INITIAL_VELOCITY_NODE\n" + f10(5, "123.4567", "0.0", "-0.0012345", "0.0", "0.0", "0.0", 0)
             + "*INITIAL_STRESS_SOLID\n" + f10(1, 1, 0, 0, 0, 0, 0, 0) + f10("123.4567", "-0.0012345", "0.0", "0.0", "0.0", "0.0", "0.0")
             + "*INITIAL_VELOCITY_GENERATION\n" + f10(1, 2, "12.34567", "0.0", "0.0", "-1234.567", 0, 0)
             + f10("1.23456789", "0.5", "0.5", "0.57735", "0.57735", "0.57735", 0, 0))
    expect = [("*INITIAL_VELOCITY", 0, 1, 0, -1234.567, 10), ("*INITIAL_VELOCITY", 0, 1, 2, 12.34567, 10),
              ("*INITIAL_VELOCITY", 0, 1, 5, -0.0012345, 10), ("*INITIAL_VELOCITY_NODE", 0, 0, 1, 123.4567, 10),
              ("*INITIAL_VELOCITY_NODE", 0, 0, 3, -0.0012345, 10), ("*INITIAL_STRESS_SOLID", 0, 1, 0, 123.4567, 10),
              ("*INITIAL_STRESS_SOLID", 0, 1, 1, -0.0012345, 10), ("*INITIAL_VELOCITY_GENERATION", 0, 0, 2, 12.34567, 10),
              ("*INITIAL_VELOCITY_GENERATION", 0, 0, 5, -1234.567, 10), ("*INITIAL_VELOCITY_GENERATION", 0, 1, 0, 1.23456789, 10),
              ("*INITIAL_VELOCITY_GENERATION", 0, 1, 3, 0.57735, 10)]
    bad, t, log = a13_run("a13_initial", extra, expect)
    check("[A13] 초기 조건 칸 — 덱 값 그대로(예전 -1.235e+03·1.235e+01·1.2346·0.577 …)", not bad, f"{bad}")
    # KMM 이 셈한 값(DROP 의 √(2gh) 낙하 속도)도 10칸이 담는 만큼 — v145 까지는 예전 꼴(>10.3e, 유효숫자 4자리)이었다(사용자 결정 B46)
    d, rc, log = R.run("a13_initial_drop", {"model.k": R.cube_deck()}, drop_opt())
    ds = R.dropsets(d)
    iv = P5.rows(ds[0], "*INITIAL_VELOCITY") if ds else []
    vel = cells(iv[0][1]) if iv and len(iv[0]) > 1 else []
    check("[A13] DROP 의 셈한 낙하 속도는 10칸이 담는 만큼(√(2·9810·100) = 1400.7141, 예전 1.401e+03 — B46)",
          rc == 0 and len(vel) >= 3 and abs(math.hypot(*(float(v) for v in vel[:3])) / math.sqrt(2 * 9810.0 * 100) - 1) < 1e-7,
          f"rc={rc} {iv} " + log[-300:])


def a13_constrained():
    print("[A13] 구속 — *CONSTRAINED_NODE_SET TF·*CONSTRAINED_JOINT_SPHERICAL RPS·DAMP·*CONSTRAINED_INTERPOLATION 가중치가 덱 값 그대로")
    extra = ("*SET_NODE_LIST\n" + f10(11) + f10(1, 2) + "*CONSTRAINED_NODE_SET\n" + f10(11, 7, "0.0012345")
             + "*CONSTRAINED_JOINT_SPHERICAL\n" + f10(1, 2, 3, 4, 5, 6, "1.23456", "0.12345")
             + "*CONSTRAINED_INTERPOLATION\n" + f10(1, 8, 123456, 0, 1, 0, 0) + f10(1, 123456, "0.333333", "0.333333", "0.333333", "0.0", "0.0", "0.0"))
    expect = [("*CONSTRAINED_NODE_SET_ID", 0, 1, 2, 0.0012345, 10), ("*CONSTRAINED_JOINT_SPHERICAL", 0, 0, 6, 1.23456, 10),
              ("*CONSTRAINED_JOINT_SPHERICAL", 0, 0, 7, 0.12345, 10), ("*CONSTRAINED_INTERPOLATION", 0, 1, 2, 0.333333, 10)]
    bad, t, log = a13_run("a13_constrained", extra, expect)
    check("[A13] 구속 칸 — 덱 값 그대로(예전 1.234e-03·1.235e+00·1.235e-01·3.333e-01)", not bad, f"{bad}")


def a13_hourglass():
    print("[A13] *HOURGLASS — QM·Q1·Q2·QB·QW 가 덱 값 그대로")
    extra = "*HOURGLASS\n" + f10(3, 4, "0.0125", 0, "1.55555", "0.0625", "0.0125", "0.0125")
    expect = [("*HOURGLASS", 0, 0, 2, 0.0125, 10), ("*HOURGLASS", 0, 0, 4, 1.55555, 10), ("*HOURGLASS", 0, 0, 5, 0.0625, 10),
              ("*HOURGLASS", 0, 0, 6, 0.0125, 10), ("*HOURGLASS", 0, 0, 7, 0.0125, 10)]
    bad, t, log = a13_run("a13_hourglass", extra, expect)
    check("[A13] *HOURGLASS 칸 — 덱 값 그대로(예전 0.013·1.556·0.062)", not bad, f"{bad}")
    h = P5.rows(t, "*HOURGLASS")
    d, rc, log = R.run("a13_hourglass_def", {"model.k": R.cube_deck("*HOURGLASS\n" + f10(3, 4, "0.1", 0, "1.5", "0.06"))})
    h2 = P5.rows(R.read(d, "model_trans.k"), "*HOURGLASS")
    check("[A13] 지킴: 예전 꼴이 담는 값(0.1·1.5·0.06)은 예전 글 그대로('     0.100'·'     1.500'·'     0.060')",
          rc == 0 and h2 and h2[0][0][20:30] == "     0.100" and h2[0][0][40:60] == "     1.500     0.060", f"{h2}")


def a13_sets():
    print("[A13] 셋 — *SET_NODE_LIST DA1~4·*SET_SEGMENT DA1~4·세그먼트 A1~A4 가 덱 값 그대로")
    extra = ("*SET_NODE_LIST\n" + f10(11, "1.234567", "0.0", "0.0", "0.0") + f10(1, 2, 3, 4)
             + "*SET_SEGMENT\n" + f10(21, "0.12345", "0.0", "0.0", "0.0") + f10(1, 2, 3, 4, "0.0005", "0.0", "0.0", "0.0"))
    expect = [("*SET_NODE_LIST", 0, 0, 1, 1.234567, 10), ("*SET_SEGMENT_TITLE", 0, 0, 1, 0.12345, 10),
              ("*SET_SEGMENT_TITLE", 0, 1, 4, 0.0005, 10)]
    bad, t, log = a13_run("a13_sets", extra, expect)
    check("[A13] 셋 칸 — 덱 값 그대로(예전 1.2346e+00·0.123·0.001)", not bad, f"{bad}")
    ns = P5.rows(t, "*SET_NODE_LIST")
    check("[A13] 지킴: 0 인 DA 는 예전 글 그대로('0.0000e+00', '     0.000')", ns and ns[0][0][20:30] == "0.0000e+00", f"{ns}")


# ── A128 얇은 셸 *PART_COMPOSITE ──────────────────────────────────────────────────────────────────────────────────
def composite_deck(card2=""):
    """셸 한 장(PID 7) + 얇은 셸 *PART_COMPOSITE(층 셋 — 두께 0.123456·0.0012345·1.5) — card2 는 제목 다음 카드 2(OPTCARD)."""
    pts = {1: (0, 0, 0), 2: (1, 0, 0), 3: (1, 1, 0), 4: (0, 1, 0)}
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SHELL\n" + f"{1:8d}{7:8d}{1:8d}{2:8d}{3:8d}{4:8d}\n" + R.ELASTIC
            + "*PART_COMPOSITE\ncomp\n" + card2 + f10(7, 2, 0.833, "", "", "", "", "")
            + f10(1, "0.123456", "45.0", "", 1, "0.0012345", "-45.0", "") + f10(1, "1.5", "0.0", "") + "*END\n")


def a128():
    print("[A128] 얇은 셸 *PART_COMPOSITE — 층 두께는 덱 값 그대로, 카드 2(OPTCARD)를 읽고 그대로 쓴다")
    opt = f10("OPTCARD", 1).rstrip()
    for tag, c2 in (("plain", ""), ("optcard", opt + "\n")):
        d, rc, log = R.run("a128_" + tag, {"model.k": composite_deck(c2)})
        t = R.read(d, "model_trans.k")
        blk = P5.rows(t, "*PART_COMPOSITE")
        b = blk[0] if blk else []
        k = 2 if c2 else 1                       # 제목(·OPTCARD) 다음이 카드 3a
        card3 = cells(b[k]) if len(b) > k else []
        thick = [float(c[j]) for c in (cells(l) for l in b[k + 1:]) for j in (1, 5) if len(c) > j and c[j]]
        ok = (rc == 0 and R.no_tb(log) and card3[:3] == ["7", "2", "0.833"] and thick == [0.123456, 0.0012345, 1.5]
              and (not c2 or b[1] == opt) and R.elements(t, "*ELEMENT_SHELL").get(1, [(None,)])[0][0] == 7)
        check(f"[A128] {'OPTCARD 카드 2 가 든 덱 — rc 0(예전 int(OPTCARD) ValueError traceback), 카드 2 원문 그대로, ' if c2 else ''}"
              f"층 두께 0.123456·0.0012345·1.5 덱 값 그대로(예전 1.235e-01·1.234e-03)", ok, f"rc={rc} {b} " + log[-400:])


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a103", a103), ("a126", a126), ("a82", a82), ("a13d", a13_damping), ("a13c", a13_control),
                     ("a13i", a13_initial), ("a13k", a13_constrained), ("a13h", a13_hourglass),
                     ("a13s", a13_sets), ("a128", a128)):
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
