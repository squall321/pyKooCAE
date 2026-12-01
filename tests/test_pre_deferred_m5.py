#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M5(KMM 모드 남은 한계 — 열 곡선·TRANSFORM 재질 방향·MERGE_K·*PART 변형)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M5.

  [A134] THERMAL_LOAD 의 Ambient 블록(환경온도 곡선 TempCurve·h·temp_C·pids)에 숫자가 아닌 값이 있으면 ValueError traceback 으로 죽었다
         → 옵션 파일 줄 번호와 함께 🔴 종료 코드 1(환경 조건이 틀린 채 가지 않게). 칸이 모자란 곡선 줄은 예전처럼 그 점만 빼되
         (예전엔 말없이) 줄 번호와 함께 ⚠️

실행: venv312/bin/python tests/test_pre_deferred_m5.py [a134 …] (KMM 수십 번, 몇 분 — 이름을 주면 그 묶음만)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


# ── A134 THERMAL_LOAD Ambient 블록의 숫자가 아닌 값 ──────────────────────────────────────────────────────────────────
def therm(ambient_lines):
    """UniformChamber + Ambient 블록 — 옵션 파일 줄 번호: Ambient 가 11번째 줄, 그 다음 줄부터 ambient_lines."""
    body = ("ThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,85\nRampTimeS,0.001\nDT,1e-6\n"
            "Ambient\n" + "".join(l + "\n" for l in ambient_lines) + "EndAmbient\n")
    return "*Inputfile\nmodel.k\n*Mode\nTHERMAL_LOAD,1\n**ThermalLoad,1\n" + body + "**EndThermalLoad\n*End\n"


def red_line(log):
    return next((l for l in log.splitlines() if "🔴" in l), "")


def a134():
    print("[A134] THERMAL_LOAD Ambient 의 숫자가 아닌 값 — traceback 대신 줄 번호와 함께 🔴 종료 코드 1, 칸이 모자란 곡선 줄은 ⚠️")
    head = ["mode,convection", "h,0.025", "temp_C,-40"]
    d, rc, log = R.run("m5_a134_curve", {"model.k": R.cube_deck()}, therm(head + ["TempCurve", "0.0,25.0", "0.002,abc", "EndTempCurve"]))
    red = red_line(log)
    check("[A134] TempCurve '0.002,abc': traceback 없이 🔴 'opt.txt 17번째 줄'·그 줄 글자, 종료 코드 1, 열 덱을 쓰지 않는다",
          rc == 1 and R.no_tb(log) and "opt.txt 17번째 줄" in red and "0.002,abc" in red and "(종료 코드 1)" in red
          and not R.read(d, "model_therm.k"), f"rc={rc} red={red!r} " + log[-400:])
    d, rc, log = R.run("m5_a134_h", {"model.k": R.cube_deck()}, therm(["mode,convection", "h,0.o25", "temp_C,-40"]))
    red = red_line(log)
    check("[A134] h,0.o25: traceback 없이 🔴 'opt.txt 13번째 줄'·키 이름 h, 종료 코드 1",
          rc == 1 and R.no_tb(log) and "opt.txt 13번째 줄" in red and "Ambient h " in red, f"rc={rc} red={red!r} " + log[-400:])
    d, rc, log = R.run("m5_a134_pids", {"model.k": R.cube_deck()}, therm(head + ["pids,1,x"]))
    red = red_line(log)
    check("[A134] pids,1,x: traceback 없이 🔴 'opt.txt 15번째 줄', 종료 코드 1",
          rc == 1 and R.no_tb(log) and "opt.txt 15번째 줄" in red, f"rc={rc} red={red!r} " + log[-400:])
    d, rc, log = R.run("m5_a134_short", {"model.k": R.cube_deck()},
                       therm(head + ["TempCurve", "0.0,25.0", "0.004", "0.01,-40.0", "EndTempCurve"]))
    warn = next((l for l in log.splitlines() if "⚠️" in l and "Ambient TempCurve" in l), "")
    check("[A134] 칸이 모자란 곡선 줄 '0.004': 그 점만 빼고 ⚠️ 'opt.txt 17번째 줄', 종료 코드 0(예전엔 말없이 뺐다)",
          rc == 0 and "opt.txt 17번째 줄" in warn and "0.004" in warn and R.read(d, "model_therm.k"), f"rc={rc} warn={warn!r} " + log[-400:])


TESTS = {"a134": a134}


def main():
    only = [a for a in sys.argv[1:] if a in TESTS]
    for name, fn in TESTS.items():
        if not only or name in only:
            fn()
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)}")
        for x in FAILS:
            print("  - " + x[:600])
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
