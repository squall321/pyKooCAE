#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R4(KMM — 실수 칸 감사·KooDynaFloat 알림·리더 traceback 셋) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R4 — KMM 실수 칸·알림·리더.

  [A103] 제목 없는 *MAT_LOW_DENSITY_FOAM 가져오기가 리더가 이미 칸으로 나눈 목록을 다시 칸으로 나눠 AttributeError traceback(rc 1)
         → _TITLE 꼴처럼 목록이면 그대로 읽는다. 한 블록 여러 개체는 R16 카드 수(카드 1·2)로 나눈다(A08 표). 빈 TC·HU·DAMP·SHAPE
         는 _TITLE 과 같이 0 으로 쓴다(R16 기본값으로 바꿀지는 사용자 결정 B36) — 그 칸이 비었으면 ⚠️ 한 줄

실행: venv312/bin/python tests/test_pre_deferred_r4.py [a103 …] (KMM 여러 번, 몇 분)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … (기준 나무 /data/koopark/Test_pre_deferred_20261128/gen_r4base)
컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …(함수 단위 판정은 건너뜀)
"""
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
    # 빈 TC·HU·DAMP·SHAPE — _TITLE 처럼 0 으로 쓴다(사용자 결정 B36 전까지 그대로) + ⚠️ 한 줄(무엇이 R16 기본값과 다른지)
    blank = "*MAT_LOW_DENSITY_FOAM\n" + f10(1, "3.00E-11", 10.0, 10, "", "", 0.25, "") + f10("", 1.0) + "\n"
    blank += "*MAT_LOW_DENSITY_FOAM_TITLE\ntitled foam\n" + f10(2, "4.00E-11", 20.0, 10, "", 0.5, 0.0, 0.1) + f10(2.0) + "\n"
    d3, rc3, log3 = R.run("a103_blank", {"model.k": ldf_deck(blank)})
    t3 = R.read(d3, "model_trans.k")
    b1, b2 = mat_blocks(t3, 1), mat_blocks(t3, 2)
    check("[A103] 빈 칸 — rc 0, 빈 TC·HU·DAMP·SHAPE 는 0 그대로(B36), 덱 값 칸은 그대로",
          rc3 == 0 and R.no_tb(log3) and len(b1) == 1 and len(b2) == 1
          and same(b1[0][0], [1, 3.0e-11, 10.0, 10, 0.0, 0.0, 0.25, 0.0]) and same(b1[0][1][:2], [0.0, 1.0])
          and same(b2[0][0], [2, 4.0e-11, 20.0, 10, 0.0, 0.5, 0.0, 0.1]) and same(b2[0][1][:1], [2.0]), f"rc={rc3} {b1} {b2} " + log3[-600:])
    check("[A103] 빈 칸 ⚠️ — 재질마다 한 줄, 빈 칸 이름과 R16 기본값(TC 1e20·HU 1·DAMP 0.05·SHAPE 1), B36",
          "⚠️ *MAT_LOW_DENSITY_FOAM MID 1" in log3 and "TC" in log3 and "SHAPE" in log3 and "B36" in log3
          and "⚠️ *MAT_LOW_DENSITY_FOAM_TITLE MID 2" in log3 and log3.count("B36") == 2, log3[-800:])
    check("[A103] 모든 칸을 적은 덱은 빈 칸 ⚠️ 가 없다", "B36" not in log, log[-300:])
    # 카드 2 생략(R16 부록 V — 칸이 모두 기본값) — 두 꼴 모두 예전엔 리더가 IndexError traceback
    omit = ("*MAT_LOW_DENSITY_FOAM\n" + LDF1[0] + "*MAT_LOW_DENSITY_FOAM_TITLE\ntitled foam\n" + LDF2[0])
    d4, rc4, log4 = R.run("a103_omit", {"model.k": ldf_deck(omit)})
    t4 = R.read(d4, "model_trans.k")
    o1, o2 = mat_blocks(t4, 1), mat_blocks(t4, 2)
    check("[A103] 카드 2 생략(제목 없음·_TITLE) — rc 0·traceback 없음(예전 IndexError), 카드 1 값 그대로, 빈 SHAPE ⚠️",
          rc4 == 0 and R.no_tb(log4) and len(o1) == 1 and len(o2) == 1 and same(o1[0][0], LDF1_WANT[0]) and same(o2[0][0], LDF2_WANT[0])
          and log4.count("SHAPE(R16 기본값 1.0)") == 2, f"rc={rc4} {o1} {o2} " + log4[-600:])


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a103", a103),):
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
