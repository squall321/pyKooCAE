# v146 묶음 W3(KMM — 셈한 값의 자릿수, 저밀도 폼 빈 칸, 한 일이 없을 때의 종료 코드, 남긴 인클루드와의 번호 겹침, 거울의 국부 z)을 판정하는 시험
"""
실행: TMPDIR=<NFS 폴더> V131_TMP=<NFS 폴더> venv312/bin/python tests/test_v146_w3.py [B36 B46 …]   (인자를 주면 그 항목만)
      KMM_GEN=<다른 나무의 occProject/Generators> 그 나무의 소스로 · KMM_BIN=<KooMeshModifier 실행 파일> 컴파일본으로 돈다
LS-DYNA 는 부르지 않는다(라이선스 없음) — 옵션 파일로 KMM 을 돌리고, 출력 덱을 이 파일이 R16 규칙·닫힌 식으로 다시 셈해 견준다.

  [B36] *MAT_LOW_DENSITY_FOAM(_TITLE) 의 빈 TC·HU·DAMP·SHAPE 를 0 으로 썼다(인장 절단 응력 0 인 폼) → R16 기본값 1e20·1·0.05·1(Vol II 2-437)
"""
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_v131_review as R        # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN)·덱 조각·출력 읽기
import test_pre_deferred_t2 as T    # noqa: E402 — IGA·FE 덱 조각과 번호 세기(census)

f10 = R.f10
K = "*KEYWORD\n"
FAILS = []


def check(name, cond, detail=""):
    print("  %-118s %s" % (name[:118], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1500]))


def cells(line, n=8, w=10):
    """고정폭 카드 줄 → 칸 글 n 개."""
    return [line[i * w:(i + 1) * w].strip() for i in range(n)]


def rows(text, kw):
    """kw(정확한 이름) 블록들의 데이터 줄을 이어 붙인 목록."""
    return [r for _, rr in R.kw_blocks(text, kw) for r in rr]


# ── [B36] ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def b36():
    print("[B36] *MAT_LOW_DENSITY_FOAM(_TITLE) 의 빈 TC·HU·DAMP·SHAPE — R16 기본값(적은 0 은 0)")
    import test_pre_deferred_r4 as P

    def foam(tag, mat):
        d, rc, log = R.run("b36_" + tag, {"model.k": P.ldf_deck(mat)})
        t = R.read(d, "model_trans.k")
        return rc, [P.mat_blocks(t, m) for m in (1, 2)], t, log
    blank = ("*MAT_LOW_DENSITY_FOAM\n" + f10(1, "3.00E-11", 10.0, 10) + f10("", 1.0)
             + "*MAT_LOW_DENSITY_FOAM_TITLE\ntitled\n" + f10(2, "4.00E-11", 20.0, 10, "", 0.5, 0.0, 0.1))   # 뒤 것은 카드 2 생략
    rc, (m1, m2), t, log = foam("blank", blank)
    check("빈 칸 — TC 1e20·HU 1·DAMP 0.05·SHAPE 1 로 나간다(제목 없는 꼴)", rc == 0 and len(m1) == 1
          and m1[0][0] == [1, 3e-11, 10.0, 10, 1e20, 1.0, 0.0, 0.05] and m1[0][1] == [1.0, 1.0, 0, 0, 0, 0, 0], f"rc={rc} {m1} " + log[-500:])
    check("빈 TC·생략한 카드 2 만 기본값, 적은 HU 0.5·DAMP 0.1 은 그대로(_TITLE)", rc == 0 and len(m2) == 1
          and m2[0][0] == [2, 4e-11, 20.0, 10, 1e20, 0.5, 0.0, 0.1] and m2[0][1] == [1.0, 0, 0, 0, 0, 0, 0], f"rc={rc} {m2}")
    note = [l for l in log.splitlines() if "R16 기본값으로 썼다" in l]
    check("재질마다 무엇을 채웠는지 한 줄", len(note) == 2 and all("1e+20" in l for l in note) and "DAMP 0.05" in note[0]
          and "DAMP" not in note[1], note)
    zero = ("*MAT_LOW_DENSITY_FOAM\n" + f10(1, "3.00E-11", 10.0, 10, 0, "0.0", 0.0, "0.") + f10("0.0", 1.0)
            + "*MAT_LOW_DENSITY_FOAM_TITLE\ntitled\n" + "".join(P.LDF2))
    rc, (m1, m2), t0, log = foam("zero", zero)
    check("덱에 적은 0 은 0 그대로, 알림 없음", rc == 0 and m1 and m1[0][0][4:] == [0.0, 0.0, 0.0, 0.0] and m1[0][1][0] == 0.0
          and "R16 기본값으로 썼다" not in log, f"rc={rc} {m1}")
    line = "         1 3.000e-11 1.000e+01        10 0.000e+00 0.000e+00 0.000e+00 0.000e+00"
    check("모든 칸을 적은 덱의 카드 글은 예전 바이트", line in t0.splitlines()
          and "         2 4.000e-11 2.000e+01        10 2.000e+05 7.500e-01 1.250e-01 1.000e-01" in t0.splitlines(), rows(t0, "*MAT_LOW_DENSITY_FOAM_TITLE"))


SECTIONS = [("B36", b36)]

if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for name, fn in SECTIONS:
        if not want or name in want:
            fn()
    print("실패 %d" % len(FAILS))
    for f in FAILS:
        print("  -", f)
    sys.exit(1 if FAILS else 0)
