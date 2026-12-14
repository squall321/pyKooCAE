#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M14(운영 Pre v143 재시험 12-14 — 기본 출력 자리·덱 DATABASE·ENDTIM 지키기·중복 TIED·충격체 키·VISCOELASTIC 자릿수)를 작은 입력으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M14 — 운영이 Pre v143 을 다시 시험한 보고(12-14)에서 남은 KMM 쪽 고침.
사용자 결정(12-14): 결과 값이 바뀌는 선택은 키로만 고르고(기본 꺼짐) 기본 출력은 바이트 그대로 — A249·A251 은 기본 동작을 바로 고친다.

  [A249] RunDirectoryMode(Run 폴더 덱 모드가 마지막)여도 기본 출력 <모델><접미사>.k·인클루드 사본을 입력 덱 옆에 써, 같은 덱으로 함께 돈
         실행(KCR DOE)이 서로 덮었다 → 이 실행이 마지막으로 쓴 Run 폴더(Run_<id>/)에 쓴다(이름·바이트 그대로, 통과 인클루드의 *INCLUDE 를
         지키는 유일한 출력이라 없애지 않는다 — A186·r2 [A02]·[A87])

실행: venv312/bin/python tests/test_pre_deferred_m14.py [항목…]   (항목 없으면 모두 — 예: a249)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> …
임시 폴더는 M14_TMP(기본 /data/koopark/Test_pre_deferred_20261128/m14/runs). LS-DYNA 없이 판정한다.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("V131_TMP", os.environ.get("M14_TMP", "/data/koopark/Test_pre_deferred_20261128/m14/runs"))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10
TMP = Path(os.environ["V131_TMP"])


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def opt(mode, block, inp="model.k", head=""):
    return f"*Inputfile\n{inp}\n{head}*Mode\n{mode},1\n{block}*End\n"


def run_mains(d, name):
    """runs/Run_*/ 아래 기본 출력 → {Run 폴더 이름: 글}."""
    return {p.parent.name: p.read_text(errors="replace") for p in sorted(Path(d).glob(f"runs/Run_*/{name}"))}


# ── A249 RunDirectoryMode 기본 출력 자리 ─────────────────────────────────────────────────────────────────────────
DWI_RUN = ("*Inputfile\nmodel.k\n*RunDirectoryMode,True,runs\n*Mode\nDROP_WEIGHT_IMPACT_TEST,1\n**DropWeightImpactTest,1\n"
           "GenerationMode,Part\nPartIDs,1\nLocationMode,1X1\nHeight,100\nInitialVelocityX,0\nInitialVelocityY,0\n"
           "InitialVelocityZ,0\nGravity,9810\nType,Sphere\nDimension,2.0\nMeshSize,1.0\nTFinal,0.0001\nDT,1e-05\nOffsetDistance,0.05\n"
           "**EndDropWeightImpactTest\n*End\n")


def a249():
    print("[A249] RunDirectoryMode 기본 출력·인클루드 사본 — 입력 덱 옆이 아니라 이 실행이 마지막으로 쓴 Run 폴더에(이름·내용 그대로)")
    # (1) 같은 덱·같은 RunDirectoryMode 폴더를 두 실행(KCR 누적 러너 DOE 둘 꼴 — RunID 만 다름, 각도 다름)이 차례로 쓴다
    d = Path(R.run("m14_a249_two", {"model.k": R.cube_deck()}, R.drop([0], "RunID,1\n"))[0])
    o2 = R.drop([90], "RunID,2\n")
    (d / "opt2.txt").write_text(o2)
    import subprocess
    r2 = subprocess.run(R.KMM_CMD + ["opt2.txt"], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
    mains = run_mains(d, "model_drop.k")
    sets = {p.parent.name: p.read_text(errors="replace") for p in sorted(d.glob("runs/Run_*/DropSet.k"))}
    check("[A249] 두 실행 → Run_1·Run_2 에 model_drop.k 하나씩, 입력 옆엔 없다(예전엔 입력 옆 하나 — 둘째가 첫째를 덮었다)",
          r2.returncode == 0 and sorted(mains) == ["Run_1", "Run_2"] and not (d / "model_drop.k").exists(),
          f"rc {r2.returncode} {sorted(mains)} {sorted(p.name for p in d.iterdir())}")
    same = all(R.nodes(mains.get(k, "")) == R.nodes(sets.get(k, "")) and R.nodes(mains.get(k, "")) for k in ("Run_1", "Run_2"))
    check("[A249] 각 Run 폴더의 model_drop.k 는 그 실행의 덱(DropSet.k)과 절점이 같다 · 두 실행 것은 서로 다르다(각도 0·90 바닥판)",
          same and R.nodes(mains.get("Run_1", "")) != R.nodes(mains.get("Run_2", "")), f"{sorted(mains)}")
    # (2) 여러 각도 한 실행 — 마지막 Run 폴더에만 하나
    d, rc, log = R.run("m14_a249_multi", {"model.k": R.cube_deck()}, R.drop([0, 90], "RunID,101,102\n"))
    mains = run_mains(d, "model_drop.k")
    check("[A249] 여러 각도(Run_101·Run_102) → 마지막 Run_102 에만 model_drop.k, 입력 옆엔 없다 · 로그에 자리 한 줄",
          rc == 0 and sorted(mains) == ["Run_102"] and not (Path(d) / "model_drop.k").exists()
          and "기본 출력은 Run 폴더에 쓴다" in log, f"rc {rc} {sorted(mains)} " + log[-300:])
    # (3) 통과 인클루드(IGA) — 기본 출력이 *INCLUDE 를 지키고, 인클루드 사본이 그 옆(Run 폴더)에
    import test_pre_deferred_r2 as R2
    d, rc, log = R.run("m14_a249_iga", {"model.k": R.cube_deck("*INCLUDE\niga.k\n"), "iga.k": R2.INC_IGA}, R.drop([0], "RunID,5\n"))
    run5 = Path(d) / "runs" / "Run_5"
    main = R.read(run5, "model_drop.k")
    check("[A249] IGA 통과 인클루드 — Run_5/model_drop.k 에 *INCLUDE iga.k · iga.k 사본이 그 옆 · DropSet.k 엔 *INCLUDE 없음(A87 그대로)",
          rc == 0 and "*INCLUDE\n iga.k" in main and (run5 / "iga.k").is_file() and "*INCLUDE" not in R.read(run5, "DropSet.k")
          and not (Path(d) / "model_drop.k").exists(), f"rc {rc} {sorted(p.name for p in run5.iterdir()) if run5.exists() else '-'}")
    # (4) 하위 폴더 인클루드 — 사본(parts.k)이 입력 옆이 아니라 Run 폴더에
    head, rest = R.cube_deck().split("*NODE", 1)
    body, tail = rest.split("*PART", 1)
    files = {"model.k": "*KEYWORD\n*INCLUDE\nsub/parts.k\n*NODE" + body + "*END\n",
             "sub/parts.k": "*KEYWORD\n*PART" + tail}
    d = Path(TMP / "m14_a249_sub")
    import shutil
    shutil.rmtree(d, ignore_errors=True)
    (d / "sub").mkdir(parents=True)
    for k, v in files.items():
        (d / k).write_text(v)
    (d / "opt.txt").write_text(R.drop([0], "RunID,7\n"))
    r = subprocess.run(R.KMM_CMD + ["opt.txt"], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
    run7 = d / "runs" / "Run_7"
    check("[A249] 하위 폴더 인클루드(sub/parts.k) — 사본 parts.k·model_drop.k 가 Run_7 에, 입력 옆 새 파일 없음",
          r.returncode == 0 and (run7 / "parts.k").is_file() and (run7 / "model_drop.k").is_file()
          and sorted(p.name for p in d.iterdir() if p.is_file()) == ["model.k", "opt.log", "opt.txt"],
          f"rc {r.returncode} {sorted(p.name for p in d.iterdir())} " + (r.stdout + r.stderr)[-300:])
    # (5) DWI RunDirectoryMode — model_dwit.k 도 Run 폴더에
    d, rc, log = R.run("m14_a249_dwi", {"model.k": R.cube_deck()}, DWI_RUN)
    hits = sorted(Path(d).glob("runs/Run_*/model_dwit.k"))
    check("[A249] DWI RunDirectoryMode — Run 폴더(DropWeightImpactTestSet.k 옆)에 model_dwit.k 하나 · 입력 옆엔 없다",
          rc == 0 and len(hits) == 1 and (hits[0].parent / "DropWeightImpactTestSet.k").is_file()
          and not (Path(d) / "model_dwit.k").exists(), f"rc {rc} {hits} " + log[-300:])
    # (6) 그대로 — RunDirectoryMode 없음·마지막 모드가 Run 폴더 모드가 아님(DROP 뒤 TRANSFORM)이면 입력 옆
    d, rc, log = R.run("m14_a249_plain", {"model.k": R.cube_deck()}, R.drop([0]).replace("*RunDirectoryMode,True,runs\n", ""))
    check("[A249] 그대로 — RunDirectoryMode 없는 DROP 은 입력 옆 model_drop.k", rc == 0 and (Path(d) / "model_drop.k").is_file(), f"rc {rc}")
    o = R.drop([0], "RunID,9\n").replace("DROP_ATTITUDE,1\n", "DROP_ATTITUDE,1\nTRANSFORM,2\n").replace(
        "*End\n", "**Transform,2\nTranslation,0,0,0\n**EndTransform\n*End\n")
    d, rc, log = R.run("m14_a249_then", {"model.k": R.cube_deck()}, o)
    check("[A249] 그대로 — DROP 뒤 TRANSFORM(마지막이 Run 폴더 모드 아님)은 입력 옆 model_drop_trans.k, Run_9 엔 DropSet.k 만",
          rc == 0 and (Path(d) / "model_drop_trans.k").is_file() and not list(Path(d).glob("runs/Run_9/model_*.k")),
          f"rc {rc} {sorted(p.name for p in Path(d).iterdir())} " + log[-300:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a249)
    TMP.mkdir(parents=True, exist_ok=True)
    for f in (a249,):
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
