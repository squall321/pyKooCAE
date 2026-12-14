#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M14(운영 Pre v143 재시험 12-14 — 기본 출력 자리·덱 DATABASE·ENDTIM 지키기·중복 TIED·충격체 키·VISCOELASTIC 자릿수)를 작은 입력으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M14 — 운영이 Pre v143 을 다시 시험한 보고(12-14)에서 남은 KMM 쪽 고침.
사용자 결정(12-14): 결과 값이 바뀌는 선택은 키로만 고르고(기본 꺼짐) 기본 출력은 바이트 그대로 — A249·A251 은 기본 동작을 바로 고친다.

  [A249] RunDirectoryMode(Run 폴더 덱 모드가 마지막)여도 기본 출력 <모델><접미사>.k·인클루드 사본을 입력 덱 옆에 써, 같은 덱으로 함께 돈
         실행(KCR DOE)이 서로 덮었다 → 이 실행이 마지막으로 쓴 Run 폴더(Run_<id>/)에 쓴다(이름·바이트 그대로, 통과 인클루드의 *INCLUDE 를
         지키는 유일한 출력이라 없애지 않는다 — A186·r2 [A02]·[A87])
  [A250] SetControlandDatabaseExplicit 가 덱의 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·BINARY_INTFOR 를 통째로 바꿨다(NCFORC 는 원문 +
         새 카드 두 장) → 키 KeepDeckDatabase,True(기본 꺼짐)면 덱에 있는 카드는 모든 칸 그대로, 없는 카드만 시나리오 값. DROP(EndTimeTable
         각도별 다시 쓰기 포함)·DWI 셋·THERMAL·WEAK_COUPLING 모두
  [A255] 덱에 *CONTROL_TERMINATION 이 있으면 ENDTIM 을 늘 tFinal 로 바꿨다 → 키 KeepDeckEndTime,True(기본 꺼짐)면 덱 ENDTIM 이 그 모드의
         종료 시간(NPLTC·DWI 응력파 거리·메타 t_final 도 그 값). EndTimeTable 과 함께면 rc 1, 덱에 카드가 없으면 ⚠️ 뒤 tFinal, ENDTIM 0 이하 rc 1
  [A251] 중복 TIED 판정이 정렬한 (SSTYP,SSID)·(MSTYP,MSID) 짝뿐이라 OFFSET 여부·SST/MST·SFS/SFM·BT/DT·선택 카드가 달라도 지웠다 →
         나머지 칸도 모두 같을 때만 지우고(앞뒤 바뀐 짝은 역할별 칸을 맞바꿔 견줌) 다르면 남기고 ⚠️. REMOVE_DUPLICATE_TIED_CONTACTS·
         DROP RobustContact 같은 함수
  [A252] DWI·부분 강체·파트 DWI 충격체가 늘 탄성 재질·ELFORM 1, d3plot 간격이 이력 간격 dt 하나였다 → 키(기본 꺼짐) ImpactorElform(4절점
         사면체 ELFORM 1·4·10·13·60, 충격체 파트 모두)·ImpactorRigidBody(몸통 — 구는 구 전체, 원통은 뒤 단 — *MAT_RIGID, 밀도 같아
         질량 같음)·D3plotDt(d3plot 만 따로). 잘못된 값·MaterialIDImpactor 와 강체 함께는 rc 1
  [A257] 운영의 「VISCOELASTIC 3자리」는 값이 4자리에 꼭 맞는 경우 — 덱 경로는 224755ff(_e10)로 이미 그대로라 시험만 더하고, 남은
         KooDynaKeyword AddMatViscoelasticTitle 의 %10.3e 고정을 _e10 로(맨 *MAT_VISCOELASTIC → _TITLE 은 그대로)
  [KCR]  KooChainRun 이 쓰는 차례(새 키 줄을 tFinal·dt 줄 바로 앞에)로도 dt·tFinal 이 바뀌지 않고, 키를 읽고 적용했다는 [키] 표식이
         로그에 있다(러너 _unread_table_keys 판 어긋남 검사가 본다)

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


PARSE_CHILD = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, sys.argv[1])
os.chdir(sys.argv[2])
with contextlib.redirect_stdout(io.StringIO()):
    import KooMeshModifier as K
    g = K.KooMeshModifier()
    g.SetCurrentDirectory(sys.argv[2])
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        g.ImportOption("opt.txt")
    code = 0
except SystemExit as e:
    code = e.code
print("RESULT " + json.dumps({"code": code, "opts": {str(k): v for k, v in g.modeIDOption.items()}}, default=str))
print(buf.getvalue())
"""


def parse_opt(text, tag):
    """옵션 글을 그 나무(R.GEN)의 KMM ImportOption 으로만 읽는다 → (끝 코드, {모드 ID: 옵션}, 출력)."""
    import json
    import subprocess
    import tempfile
    d = Path(tempfile.mkdtemp(prefix=f"m14_parse_{tag}_", dir=TMP))
    (d / "opt.txt").write_text(text)
    r = subprocess.run([R.PY, "-c", PARSE_CHILD, str(R.GEN), str(d)], capture_output=True, text=True, timeout=300, env=R.ENV)
    got = [json.loads(ln[7:]) for ln in r.stdout.splitlines() if ln.startswith("RESULT ")]
    return (got[0]["code"], got[0]["opts"], r.stdout + r.stderr) if got else (None, {}, r.stdout + r.stderr)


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


# ── A250 KeepDeckDatabase ─────────────────────────────────────────────────────────────────────────────────────
DB_KW = ("*DATABASE_NODOUT", "*DATABASE_ELOUT", "*DATABASE_NCFORC", "*DATABASE_BINARY_D3PLOT", "*DATABASE_BINARY_INTFOR", "*DATABASE_GLSTAT")
DB5 = ("*DATABASE_NODOUT\n" + f10(0.012345, 3) + "*DATABASE_ELOUT\n" + f10(0.023456, 1) + "*DATABASE_NCFORC\n" + f10(0.034567, 2, 0, 1)
       + "*DATABASE_BINARY_D3PLOT\n" + f10(0.045678, "", 0, 7) + "*DATABASE_BINARY_INTFOR\n" + f10(0.056789, 0, 0, 9)
       + "*DATABASE_GLSTAT\n" + f10(0.0678, 1))


def db_cards(t):
    """덱 → {키워드: [(DT 또는 DTCYCL, NPLTC 칸 — 없으면 None)…]} (블록마다)."""
    out = {}
    for kw in DB_KW:
        for h, rows in R.kw_blocks(t, kw):
            r = rows[0] if rows else ""
            npl = r[30:40].strip() if kw.startswith("*DATABASE_BINARY") else None
            out.setdefault(kw, []).append((float(r[:10]) if r[:10].strip() else None, int(npl) if npl else None))
    return out


def one_dropset(d):
    sets = sorted(Path(d).glob("runs/Run_*/DropSet.k"))
    return sets[0].read_text(errors="replace") if len(sets) == 1 else ""


def a250():
    print("[A250] KeepDeckDatabase,True — 덱의 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·BINARY_INTFOR 를 모든 칸 그대로(없는 카드만 시나리오 값)")
    keep = "KeepDeckDatabase,True\n"
    d, rc, log = R.run("m14_a250_keep", {"model.k": R.cube_deck(DB5)}, R.drop([0], "RunID,1\n" + keep))
    c = db_cards(one_dropset(d))
    want = {"*DATABASE_NODOUT": [(0.012345, None)], "*DATABASE_ELOUT": [(0.023456, None)], "*DATABASE_NCFORC": [(0.034567, None)],
            "*DATABASE_BINARY_D3PLOT": [(0.045678, 7)], "*DATABASE_BINARY_INTFOR": [(0.056789, 9)], "*DATABASE_GLSTAT": [(0.0678, None)]}
    check("[A250] 다섯 카드가 덱 값 그대로(DT 0.012345 처럼 4자리 넘는 값도, D3PLOT·INTFOR NPLTC 7·9) · NCFORC 한 장 · GLSTAT 그대로 · 알림 줄",
          rc == 0 and c == want and "[KeepDeckDatabase] 덱의" in log, f"rc {rc} {c} " + log[-300:])
    # 기본(키 없음) — 예전처럼 통째로 바꾼다: DT = dt 1e-6, NPLTC = int(0.001/1e-6), NCFORC 는 원문 + 새 카드 두 장
    d, rc, log = R.run("m14_a250_default", {"model.k": R.cube_deck(DB5)}, R.drop([0], "RunID,1\n"))
    c = db_cards(one_dropset(d))
    check("[A250] 그대로 — 키 없음: 다섯 카드를 dt 1e-6·NPLTC 1000 으로 바꾸고 NCFORC 는 덱 원문 + 새 카드(예전처럼), GLSTAT 그대로",
          rc == 0 and c.get("*DATABASE_NODOUT") == [(1e-06, None)] and c.get("*DATABASE_BINARY_D3PLOT") == [(1e-06, 1000)]
          and c.get("*DATABASE_BINARY_INTFOR") == [(1e-06, 1000)] and sorted(c.get("*DATABASE_NCFORC", [])) == [(1e-06, None), (0.034567, None)]
          and c.get("*DATABASE_GLSTAT") == [(0.0678, None)] and "KeepDeckDatabase" not in log, f"rc {rc} {c}")
    # 덱에 NODOUT 만 — 그것만 지키고 나머지 넷은 시나리오 값으로 만든다
    d, rc, log = R.run("m14_a250_part", {"model.k": R.cube_deck("*DATABASE_NODOUT\n" + f10(0.012345, 3))}, R.drop([0], "RunID,1\n" + keep))
    c = db_cards(one_dropset(d))
    check("[A250] 덱에 NODOUT 만 — NODOUT 덱 값, ELOUT·NCFORC dt, D3PLOT·INTFOR dt·NPLTC 1000 (없는 카드만 만든다)",
          rc == 0 and c.get("*DATABASE_NODOUT") == [(0.012345, None)] and c.get("*DATABASE_ELOUT") == [(1e-06, None)]
          and c.get("*DATABASE_NCFORC") == [(1e-06, None)] and c.get("*DATABASE_BINARY_D3PLOT") == [(1e-06, 1000)]
          and c.get("*DATABASE_BINARY_INTFOR") == [(1e-06, 1000)], f"rc {rc} {c}")
    # EndTimeTable — 각도마다 다시 부를 때도 덱 카드는 그대로, 덱에 없던 INTFOR 는 각도 ENDTIM 으로 NPLTC
    sys.path.insert(0, str(R.GEN))
    from KooCAEManager.KooEndTimeTable import drop_direction, write_endtime_table
    import tempfile
    d = Path(tempfile.mkdtemp(prefix="m14_a250_ett_", dir=TMP))
    (d / "model.k").write_text(R.cube_deck("*DATABASE_BINARY_D3PLOT\n" + f10(0.045678, "", 0, 7)))
    rows =[dict(name=f"A{k}", roll=float(r), pitch=0.0, yaw=0.0, dx=float(v[0]), dy=float(v[1]), dz=float(v[2]), endtim=e)
            for k, (r, e) in enumerate(((0, 0.002), (90, 0.003))) for v in (drop_direction(r, 0, 0),)]
    write_endtime_table(str(d / "t.csv"), rows, {"deck": "model", "units": "mm-t-s", "time_unit": "s"})
    (d / "opt2.txt").write_text(R.drop([0, 90], "RunID,11,12\nEndTimeTable,t.csv\n" + keep))
    import subprocess
    r = subprocess.run(R.KMM_CMD + ["opt2.txt"], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
    got = {p.parent.name: db_cards(p.read_text(errors="replace")) for p in sorted(d.glob("runs/Run_*/DropSet.k"))}
    check("[A250] EndTimeTable 두 각도 — 각도마다 덱 D3PLOT(0.045678·NPLTC 7) 그대로, 덱에 없던 INTFOR 는 그 각도 ENDTIM 으로 NPLTC 2000·3000",
          r.returncode == 0 and sorted(got) == ["Run_11", "Run_12"]
          and all(got[k].get("*DATABASE_BINARY_D3PLOT") == [(0.045678, 7)] for k in got)
          and [got[k].get("*DATABASE_BINARY_INTFOR") for k in ("Run_11", "Run_12")] == [[(1e-06, 2000)], [(1e-06, 3000)]],
          f"rc {r.returncode} {got} " + (r.stdout + r.stderr)[-300:])
    # DWI·THERMAL 도 같은 키
    d, rc, log = R.run("m14_a250_dwi", {"model.k": R.cube_deck(DB5)}, DWI_RUN.replace("OffsetDistance,0.05\n", "OffsetDistance,0.05\n" + keep))
    hits = sorted(Path(d).glob("runs/Run_*/DropWeightImpactTestSet.k"))
    c = db_cards(hits[0].read_text(errors="replace")) if len(hits) == 1 else {}
    check("[A250] DWI(GenerationMode Part) — 덱 NODOUT·D3PLOT 그대로", rc == 0 and c.get("*DATABASE_NODOUT") == [(0.012345, None)]
          and c.get("*DATABASE_BINARY_D3PLOT") == [(0.045678, 7)], f"rc {rc} {c} " + log[-300:])
    th = opt("THERMAL_LOAD", "**ThermalLoad,1\nThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,85\nRampTimeS,0.001\nDT,1e-05\n" + keep
             + "**EndThermalLoad\n")
    d, rc, log = R.run("m14_a250_therm", {"model.k": R.cube_deck(DB5)}, th)
    t = R.read(d, "model_therm.k") or "".join(p.read_text(errors="replace") for p in Path(d).rglob("ThermalSet.k"))
    c = db_cards(t)
    check("[A250] THERMAL_LOAD — 덱 NODOUT·D3PLOT 그대로", rc == 0 and c.get("*DATABASE_NODOUT") == [(0.012345, None)]
          and c.get("*DATABASE_BINARY_D3PLOT") == [(0.045678, 7)], f"rc {rc} {c} " + log[-300:])
    # WEAK_COUPLING 도 같은 키를 읽는다(d3plot 이 있어야 돌아 파싱만 본다) — 'set' 부분 문자열 검사에 걸리지 않는다
    code, opts, out = parse_opt(opt("WEAK_COUPLING", "**WeakCoupling,1\nFilePath,/x/d3plot\nKeepDeckDatabase,True\nSet,NodeSet,101\n**End\n",
                                    inp="local.k"), "a250_wc")
    o = opts.get("1", {})
    check("[A250] WEAK_COUPLING 파싱 — KeepDeckDatabase True, Set(NodeSet 101)·FilePath 그대로", code == 0 and o.get("KeepDeckDatabase") is True
          and o.get("Mode") == "NodeSet" and o.get("SetID") == 101 and o.get("FilePath") == "/x/d3plot", f"{code} {o} " + out[-300:])
    # 값이 True/False 가 아니면 멈춘다
    d, rc, log = R.run("m14_a250_bad", {"model.k": R.cube_deck(DB5)}, R.drop([0], "KeepDeckDatabase,yes\n"))
    check("[A250] KeepDeckDatabase,yes → 🔴 종료 코드 1, 덱 안 씀", rc == 1 and "KeepDeckDatabase 값은 True 나 False" in log and not R.dropsets(d)
          and R.no_tb(log), f"rc {rc} " + log[-300:])


# ── A255 KeepDeckEndTime ──────────────────────────────────────────────────────────────────────────────────────
def term(t):
    """*CONTROL_TERMINATION → (ENDTIM 칸 글, DTMIN 수) — 없으면 (None, None)."""
    rows = [r for _, rs in R.kw_blocks(t, "*CONTROL_TERMINATION") for r in rs[:1]]
    return (rows[0][:10], float(rows[0][20:30])) if rows else (None, None)


def npltc(t, kw):
    return [int(r[30:40]) for _, rs in R.kw_blocks(t, kw) for r in rs[:1]]


TERM = "*CONTROL_TERMINATION\n" + f10("0.0012345", 0, "1.0E-4", 0.0, 1.0e8)


def a255():
    print("[A255] KeepDeckEndTime,True — 덱 *CONTROL_TERMINATION ENDTIM 을 지키고 NPLTC 도 덱 ENDTIM 으로(예전엔 늘 tFinal 로 바꿨다)")
    keep = "KeepDeckEndTime,True\n"
    d, rc, log = R.run("m14_a255_keep", {"model.k": R.cube_deck(TERM)}, R.drop([0], "RunID,1\n" + keep))
    t = one_dropset(d)
    check("[A255] DROP — ENDTIM 덱 글 그대로(0.0012345 — tFinal 0.001 아님) · D3PLOT·INTFOR NPLTC = int(0.0012345/1e-6) = 1234 · "
          "덱 DTMIN 1e-4 그대로 · 알림 줄", rc == 0 and term(t) == (" 0.0012345", 1e-4)
          and npltc(t, "*DATABASE_BINARY_D3PLOT") == [1234] and npltc(t, "*DATABASE_BINARY_INTFOR") == [1234]
          and "[KeepDeckEndTime] DROP_ATTITUDE: 덱 ENDTIM 0.0012345 을 지킨다" in log, f"rc {rc} {term(t)} " + log[-300:])
    d, rc, log = R.run("m14_a255_default", {"model.k": R.cube_deck(TERM)}, R.drop([0], "RunID,1\n"))
    t = one_dropset(d)
    check("[A255] 그대로 — 키 없음: ENDTIM = tFinal 0.001 · NPLTC 1000", rc == 0 and t and float(term(t)[0]) == 0.001
          and npltc(t, "*DATABASE_BINARY_D3PLOT") == [1000], f"rc {rc} {term(t)}")
    # 둘 다 — 덱 D3PLOT 은 그대로, 덱에 없는 INTFOR 는 덱 ENDTIM 으로 NPLTC
    d, rc, log = R.run("m14_a255_both", {"model.k": R.cube_deck(TERM + "*DATABASE_BINARY_D3PLOT\n" + f10(0.045678, "", 0, 7))},
                       R.drop([0], "RunID,1\n" + keep + "KeepDeckDatabase,True\n"))
    t = one_dropset(d)
    check("[A255] KeepDeckDatabase 와 함께 — 덱 D3PLOT NPLTC 7 그대로, 만든 INTFOR 는 덱 ENDTIM 으로 1234", rc == 0
          and npltc(t, "*DATABASE_BINARY_D3PLOT") == [7] and npltc(t, "*DATABASE_BINARY_INTFOR") == [1234], f"rc {rc}")
    # 덱에 *CONTROL_TERMINATION 없음 — ⚠️ 뒤 예전처럼 tFinal
    d, rc, log = R.run("m14_a255_none", {"model.k": R.cube_deck()}, R.drop([0], "RunID,1\n" + keep))
    t = one_dropset(d)
    check("[A255] 덱에 *CONTROL_TERMINATION 없음 — ⚠️ 한 줄 뒤 tFinal 0.001 로 만든다", rc == 0 and t and float(term(t)[0]) == 0.001
          and "지킬 ENDTIM 이 없다" in log, f"rc {rc} {term(t)} " + log[-300:])
    # EndTimeTable 과 함께 — rc 1
    d, rc, log = R.run("m14_a255_ett", {"model.k": R.cube_deck(TERM)}, R.drop([0], "EndTimeTable,t.csv\n" + keep))
    check("[A255] EndTimeTable 과 함께 → 🔴 종료 코드 1(어느 쪽을 지킬지 모호), 덱 안 씀", rc == 1 and "KeepDeckEndTime 과 EndTimeTable" in log
          and not R.dropsets(d) and R.no_tb(log), f"rc {rc} " + log[-300:])
    # 덱 ENDTIM 0 — rc 1
    d, rc, log = R.run("m14_a255_zero", {"model.k": R.cube_deck("*CONTROL_TERMINATION\n" + f10(0.0))}, R.drop([0], keep))
    check("[A255] 덱 ENDTIM 0 → 🔴 종료 코드 1", rc == 1 and "지킬 종료 시간이 없다" in log and R.no_tb(log), f"rc {rc} " + log[-300:])
    # DWI — ENDTIM·NPLTC 가 덱 값
    d, rc, log = R.run("m14_a255_dwi", {"model.k": R.cube_deck(TERM)}, DWI_RUN.replace("OffsetDistance,0.05\n", "OffsetDistance,0.05\n" + keep))
    hits = sorted(Path(d).glob("runs/Run_*/DropWeightImpactTestSet.k"))
    t = hits[0].read_text(errors="replace") if len(hits) == 1 else ""
    check("[A255] DWI — ENDTIM 덱 글 그대로 · NPLTC = int(0.0012345/1e-5) = 123", rc == 0 and term(t)[0] == " 0.0012345"
          and npltc(t, "*DATABASE_BINARY_D3PLOT") == [123], f"rc {rc} {term(t)} {npltc(t, '*DATABASE_BINARY_D3PLOT')} " + log[-300:])
    # THERMAL — ENDTIM·NPLTC·메타 t_final_s
    th = opt("THERMAL_LOAD", "**ThermalLoad,1\nThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,85\nRampTimeS,0.001\nDT,1e-05\n" + keep
             + "**EndThermalLoad\n")
    d, rc, log = R.run("m14_a255_therm", {"model.k": R.cube_deck(TERM)}, th)
    t = R.read(d, "model_therm.k")
    import json
    meta = json.loads(R.read(d, "model_therm.json") or "{}")
    check("[A255] THERMAL_LOAD — ENDTIM 덱 글 그대로 · NPLTC 123 · 메타 thermal.t_final_s 0.0012345", rc == 0 and term(t)[0] == " 0.0012345"
          and npltc(t, "*DATABASE_BINARY_D3PLOT") == [123] and (meta.get("thermal") or {}).get("t_final_s") == 0.0012345,
          f"rc {rc} {term(t)} {(meta.get('thermal') or {}).get('t_final_s')} " + log[-300:])
    # WEAK_COUPLING 파싱(d3plot 이 있어야 돌아 파싱만)
    code, opts, out = parse_opt(opt("WEAK_COUPLING", "**WeakCoupling,1\nFilePath,/x/d3plot\nKeepDeckEndTime,True\nSet,NodeSet,101\n**End\n",
                                    inp="local.k"), "a255_wc")
    check("[A255] WEAK_COUPLING 파싱 — KeepDeckEndTime True", code == 0 and opts.get("1", {}).get("KeepDeckEndTime") is True, f"{code} {opts}")


# ── A251 중복 TIED ────────────────────────────────────────────────────────────────────────────────────────────
def tied(kw, cid, ssid, msid, sfs=1.0, sfm=2.0, bt=0.0, opt_a=None):
    """*CONTACT_TIED_…_ID 한 장(파트 대 파트, 카드 1~3 + 선택 카드 A)."""
    return (f"*CONTACT_TIED_{kw}_ID\n" + f10(cid) + f10(ssid, msid, 3, 3, 0, 0, 0, 0) + f10(0.0, 0.0, 0.0, 0.0, 0.0, 0, bt, 1.0e20)
            + f10(sfs, sfm, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0) + (f10(*opt_a) if opt_a else ""))


def two_parts(extra=""):
    return ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1) + R.part(2)
            + R.SOLID1 + R.ELASTIC + extra + "*END\n")


TIED7 = (tied("SURFACE_TO_SURFACE", 1, 1, 2)                       # 기준
         + tied("SURFACE_TO_SURFACE", 2, 1, 2)                     # 모든 칸 같음 → 지움
         + tied("SURFACE_TO_SURFACE", 3, 2, 1, sfs=2.0, sfm=1.0)   # 앞뒤 바뀜 + SFS·SFM 도 맞바뀜 → 같은 것 → 지움
         + tied("SURFACE_TO_SURFACE_OFFSET", 4, 1, 2)              # OFFSET → 남김
         + tied("SURFACE_TO_SURFACE", 5, 1, 2, bt=0.001)           # BT 다름 → 남김
         + tied("SURFACE_TO_SURFACE", 6, 2, 1)                     # 앞뒤만 바뀜(SFS 1·SFM 2 그대로 — 역할로 보면 맞바뀐 값) → 남김
         + tied("SURFACE_TO_SURFACE", 7, 1, 2, opt_a=(0, 0.1, 0, 1.025, 2, 2, 100, 1)))   # 선택 카드 A → 남김


def tied_cids(t):
    return sorted(int(rows[0][:10]) for kw in ("*CONTACT_TIED_SURFACE_TO_SURFACE_ID", "*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID")
                  for _, rows in R.kw_blocks(t, kw) if rows)


def a251():
    print("[A251] 중복 TIED — 같은 짝이고 나머지 칸도 모두 같을 때만 지운다(앞뒤 바뀐 짝은 역할별 칸을 맞바꿔 견줌), 다르면 남기고 ⚠️")
    o = opt("REMOVE_DUPLICATE_TIED_CONTACTS", "**remove_duplicate_tied_contacts,1\nremove_duplicate_tied_contacts,true\n**End\n")
    d, rc, log = R.run("m14_a251_rdc", {"model.k": two_parts(TIED7)}, o)
    warns = [ln for ln in log.splitlines() if "⚠️ [RemoveDuplicateTiedContacts]" in ln]
    check("[A251] REMOVE_DUPLICATE_TIED_CONTACTS — 남는 TIED CID 1·4·5·6·7(지운 것 2·3 — 같은 것·앞뒤 바뀐 같은 것). 예전엔 1 만 남겼다",
          rc == 0 and tied_cids(R.read(d, "model_rdc.k")) == [1, 4, 5, 6, 7] and "Removed 2 duplicate" in log, f"rc {rc} "
          f"{tied_cids(R.read(d, 'model_rdc.k'))} " + log[-300:])
    want = {4: "종류", 5: "BT", 6: "SFS/SFM", 7: "선택 카드 A"}
    got = {c: next((w for w in warns if f"TIED 접촉(CID {c})" in w), "") for c in want}
    check("[A251] 남긴 넷마다 ⚠️ 한 줄 — 무엇이 다른지(4 종류·5 BT·6 SFS/SFM·7 선택 카드 A)",
          len(warns) == 4 and all(want[c] in got[c] and "먼저 읽은 접촉(CID 1)" in got[c] for c in want), "\n".join(warns))
    # 모두 같은 것만 있으면 예전처럼 하나만 남는다(알림 없음)
    d, rc, log = R.run("m14_a251_same", {"model.k": two_parts(tied("SURFACE_TO_SURFACE", 1, 1, 2) + tied("SURFACE_TO_SURFACE", 2, 1, 2)
                                                                 + tied("SURFACE_TO_SURFACE", 3, 2, 1, sfs=2.0, sfm=1.0))}, o)
    check("[A251] 그대로 — 모든 칸 같은 셋(앞뒤 바뀐 것 포함) → CID 1 만, ⚠️ 없음",
          rc == 0 and tied_cids(R.read(d, "model_rdc.k")) == [1] and "⚠️ [RemoveDuplicateTiedContacts]" not in log, f"rc {rc}")
    # DROP RobustContact 도 같은 규칙(RobustContact 가 중복 TIED 를 먼저 지운다)
    d, rc, log = R.run("m14_a251_drop", {"model.k": two_parts(TIED7)}, R.drop([0], "RunID,1\nRobustContact,True\n"))
    t = one_dropset(d)
    check("[A251] DROP RobustContact,True — 같은 규칙: Run 덱의 TIED CID 1·4·5·6·7, ⚠️ 넷",
          rc == 0 and tied_cids(t) == [1, 4, 5, 6, 7] and log.count("⚠️ [RemoveDuplicateTiedContacts]") == 4, f"rc {rc} {tied_cids(t)} "
          + log[-300:])


# ── A252 DWI 충격체 키 ─────────────────────────────────────────────────────────────────────────────────────────
DWI_T = ("*Inputfile\nmodel.k\n*Mode\nDROP_WEIGHT_IMPACT_TEST,1\n**DropWeightImpactTest,1\nGenerationMode,{gm}\nPartIDs,1\nLocationMode,1X1\n"
         "LocationX,0.5\nLocationY,0.5\nHeight,100\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\nGravity,9810\n{shape}"
         "MeshSize,0.5\nTFinal,0.0001\nDT,1e-05\nOffsetDistance,0.05\n{extra}**EndDropWeightImpactTest\n*End\n")
SPH = "Type,Sphere\nDimension,2.0\n"
CYL3 = "Type,Cylinder\nDimension,1.0,1.5,1.0,1.2,0.5,1.5,1.0\n"


def titled(t, kw):
    """*<kw>_TITLE 블록 → {제목: 첫 데이터 줄}."""
    return {rows[0].strip(): rows[1] for _, rows in R.kw_blocks(t, kw + "_TITLE") if len(rows) >= 2}


def a252():
    print("[A252] DWI 충격체 키 — ImpactorElform(사면체 ELFORM)·ImpactorRigidBody(몸통 *MAT_RIGID, 질량 같음)·D3plotDt(d3plot 간격만 따로)")
    keys = "ImpactorElform,13\nImpactorRigidBody,True\nD3plotDt,5e-05\n"
    for gm in ("DampingSpring", "OutsideRigidPart", "Part"):
        for name, shape, impactor_secs in (("구", SPH, ("ImpactorSection",)),
                                           ("3단 원통", CYL3, ("ImpactorSection", "ImpactorFrontSection", "ImpactorMidSection"))):
            d, rc, log = R.run(f"m14_a252_{gm}", {"model.k": R.cube_deck()}, DWI_T.format(gm=gm, shape=shape, extra=keys))
            t = R.read(d, "model_dwit.k")
            secs = titled(t, "*SECTION_SOLID")
            rig, ela = titled(t, "*MAT_RIGID"), titled(t, "*MAT_ELASTIC")
            body = rig.get("ImpactorMaterial", "")
            front = {k: v for k, v in ela.items() if k.startswith("ImpactorFront") or k.startswith("ImpactorMaterialFront")
                     or k.startswith("ImpactorMid")}
            d3 = [r for _, rows in R.kw_blocks(t, "*DATABASE_BINARY_D3PLOT") for r in rows[:1]]
            nod = [r for _, rows in R.kw_blocks(t, "*DATABASE_NODOUT") for r in rows[:1]]
            ok = (rc == 0 and all(int(secs.get(s, "0" * 20)[10:20]) == 13 for s in impactor_secs)
                  and int(secs.get("Section1", " " * 20)[10:20]) == 1 and body and float(body[10:20]) == 7.8e-09
                  and "ImpactorMaterial" not in ela and (name == "구" or len(front) == 2)
                  and d3 and float(d3[0][:10]) == 5e-05 and int(d3[0][30:40]) == 2 and nod and float(nod[0][:10]) == 1e-05)
            check(f"[A252] {gm} {name} — 충격체 단면 ELFORM 13(시편 단면 1 그대로) · 몸통 *MAT_RIGID 밀도 7.8e-9(탄성일 때와 같음)"
                  f"{'' if name == '구' else ' · 앞·가운데 단 탄성 그대로'} · d3plot 5e-5·NPLTC 2 · NODOUT dt 1e-5",
                  ok, f"rc {rc} {secs} {sorted(rig)} {sorted(ela)} {d3} {nod} " + log[-300:])
    # 키 없음 — 예전 그대로(ELFORM 1·탄성·d3plot = dt)
    d, rc, log = R.run("m14_a252_plain", {"model.k": R.cube_deck()}, DWI_T.format(gm="Part", shape=CYL3, extra=""))
    t = R.read(d, "model_dwit.k")
    secs = titled(t, "*SECTION_SOLID")
    d3 = [r for _, rows in R.kw_blocks(t, "*DATABASE_BINARY_D3PLOT") for r in rows[:1]]
    check("[A252] 그대로 — 키 없음: 충격체 ELFORM 1 · 몸통 *MAT_ELASTIC · d3plot = dt 1e-5·NPLTC 10",
          rc == 0 and int(secs.get("ImpactorSection", "0" * 20)[10:20]) == 1 and "ImpactorMaterial" in titled(t, "*MAT_ELASTIC")
          and d3 and float(d3[0][:10]) == 1e-05 and int(d3[0][30:40]) == 10, f"rc {rc} {secs} {d3}")
    # 잘못된 값 — 종료 코드 1
    for extra, needle in (("ImpactorElform,16\n", "ImpactorElform 은 4절점 사면체에 맞는 ELFORM"),
                          ("ImpactorElform,abc\n", "ImpactorElform 은 4절점 사면체에 맞는 ELFORM"),
                          ("D3plotDt,0\n", "D3plotDt 는 0 보다 큰 수"),
                          ("ImpactorRigidBody,yes\n", "ImpactorRigidBody 값은 True 나 False"),
                          ("ImpactorRigidBody,True\nMaterialIDImpactor,1\n", "ImpactorRigidBody 와 MaterialIDImpactor 를 함께 쓸 수 없다")):
        d, rc, log = R.run("m14_a252_bad", {"model.k": R.cube_deck()}, DWI_T.format(gm="Part", shape=SPH, extra=extra))
        check(f"[A252] {extra.strip().replace(chr(10), ' + ')} → 🔴 종료 코드 1, 덱 안 씀", rc == 1 and needle in log and R.no_tb(log)
              and not (Path(d) / "model_dwit.k").exists(), f"rc {rc} " + log[-300:])
    # 파싱 — D3plotDt 가 DT 를 덮지 않는다(예전엔 부분 문자열 'dt' 로 DT 가 됐다)
    code, opts, out = parse_opt(DWI_T.format(gm="Part", shape=SPH, extra="D3plotDt,5e-05\nImpactorElform,10\n"), "a252")
    o = opts.get("1", {})
    check("[A252] 파싱 — D3plotDt 5e-5 · DT 1e-5 그대로 · ImpactorElform 10", code == 0 and o.get("D3plotDt") == 5e-05 and o.get("DT") == 1e-05
          and o.get("ImpactorElform") == 10, f"{code} {o.get('D3plotDt')} {o.get('DT')} {o.get('ImpactorElform')}")


# ── A257 VISCOELASTIC 자릿수 ──────────────────────────────────────────────────────────────────────────────────
VISCO_CHILD = r"""
import io, sys
sys.path.insert(0, sys.argv[1])
from KooCAEManager.KooDynaKeyword import MatViscoelasticTitle
k = MatViscoelasticTitle()
k.AddMatViscoelasticTitle("v1", 5, 1.2345e-09, 1234.567, 0.12345, 0.012345, 123.456)
k.AddMatViscoelasticTitle("v2", 6, 1.3e-09, 64.4, 48.3, 0.0, 100.0)
s = io.StringIO()
k.write(s)
print(s.getvalue())
"""


def visco_cards(t, kw="*MAT_VISCOELASTIC_TITLE"):
    """→ {MID: [RO, K, G0, GI, BETA 칸 글]}."""
    out = {}
    for _, rows in R.kw_blocks(t, kw):
        data = rows[1:] if kw.endswith("_TITLE") else rows
        if data:
            r = data[0]
            out[int(r[:10])] = [r[10 * k:10 * (k + 1)] for k in range(1, 6)]
    return out


def a257():
    print("[A257] VISCOELASTIC 실수 칸 — 4자리 넘는 값도 그대로(_e10), 4자리에 꼭 맞는 값은 예전 글(1.300e-09) 그대로, 맨 *MAT_VISCOELASTIC 은 _TITLE 로")
    vis = ("*MAT_VISCOELASTIC\n" + f10(5, "1.2345E-9", "1234.567", "0.12345", "0.012345", "123.456")
           + "*MAT_VISCOELASTIC\n" + f10(6, "1.3E-9", "64.4", "48.3", "0.0", "100.0") + "*PART\nfoam\n" + f10(2, 1, 5))
    d, rc, log = R.run("m14_a257", {"model.k": R.cube_deck(vis)})
    t = R.read(d, "model_trans.k")
    c = visco_cards(t)
    vals = {m: [float(x) for x in v] for m, v in c.items()}
    check("[A257] 덱 → 출력: 0.12345·0.012345·1234.567·123.456·1.2345e-9 가 그대로(유효숫자 4자리로 깎이지 않음)",
          rc == 0 and vals.get(5) == [1.2345e-09, 1234.567, 0.12345, 0.012345, 123.456], f"rc {rc} {c} " + log[-300:])
    check("[A257] 4자리에 꼭 맞는 값(1.3e-9·64.4·48.3)은 예전 글 그대로 — ' 1.300e-09'·' 6.440e+01'·' 4.830e+01'",
          c.get(6, [])[:3] == [" 1.300e-09", " 6.440e+01", " 4.830e+01"], f"{c.get(6)}")
    check("[A257] 맨 *MAT_VISCOELASTIC 은 *MAT_VISCOELASTIC_TITLE 로(폼 재질 K12 와 같은 규칙 — 그대로)",
          "*MAT_VISCOELASTIC_TITLE" in t and not visco_cards(t, "*MAT_VISCOELASTIC"), "")
    # 문자열 경로 — KooDynaKeyword MatViscoelasticTitle.AddMatViscoelasticTitle (예전 %10.3e 고정)
    import subprocess
    r = subprocess.run([R.PY, "-c", VISCO_CHILD, str(R.GEN)], capture_output=True, text=True, timeout=120, env=R.ENV)
    c = visco_cards(r.stdout)
    check("[A257] AddMatViscoelasticTitle — 0.12345 등 4자리 넘는 값 그대로(예전 1.234e-01 꼴), 4자리 값은 예전 글 ' 1.300e-09'",
          r.returncode == 0 and [float(x) for x in c.get(5, [])] == [1.2345e-09, 1234.567, 0.12345, 0.012345, 123.456]
          and c.get(6, [])[:3] == [" 1.300e-09", " 6.440e+01", " 4.830e+01"], f"rc {r.returncode} {c} " + r.stderr[-300:])


# ── KCR 이 쓰는 차례 그대로 — 새 키 줄을 tFinal·dt 줄 바로 앞에, 판 어긋남 표식 ───────────────────────────────────────
NEW_DWI_KEYS = ("KeepDeckDatabase,True\nKeepDeckEndTime,True\nMaterialIDImpactorFront,0\nMaterialIDImpactorMid,0\nImpactorRigidBody,True\n"
                "ImpactorElform,13\nD3plotDt,5e-05\n")
MARKS = ("[KeepDeckDatabase]", "[KeepDeckEndTime]", "[ImpactorRigidBody]", "[ImpactorElform]", "[D3plotDt]")


def kcr():
    print("[KCR] 새 키 줄을 tFinal·dt 줄 바로 앞에 써도 dt·tFinal 이 바뀌지 않는다(키 이름 전체 맞춤) · 읽고 적용했다는 [키] 표식이 로그에 있다")
    # DROP — KCR StepConfigBuilder 꼴(…PoissonRatio → 새 키 → tFinal → dt)
    o = R.drop([0], "RunID,1\n").replace("tFinal,0.001\n", "KeepDeckDatabase,True\nKeepDeckEndTime,True\ntFinal,0.001\n")
    code, opts, out = parse_opt(o, "kcr_drop")
    d1 = opts.get("1", {})
    check("[KCR] DROP 파싱 — tFinal 0.001·dt 1e-6 그대로, KeepDeckDatabase·KeepDeckEndTime True",
          code == 0 and d1.get("TFinal") == 0.001 and d1.get("DT") == 1e-06 and d1.get("KeepDeckDatabase") is True
          and d1.get("KeepDeckEndTime") is True, f"{code} {d1.get('TFinal')} {d1.get('DT')} " + out[-300:])
    d, rc, log = R.run("m14_kcr_drop", {"model.k": R.cube_deck(TERM)}, o)
    check("[KCR] DROP 실행 — 종료 0 · 로그에 [KeepDeckDatabase]·[KeepDeckEndTime] 표식",
          rc == 0 and "[KeepDeckDatabase]" in log and "[KeepDeckEndTime]" in log, f"rc {rc} " + log[-300:])
    # DWI — KCR IMPACT 꼴(…WallNumZ → 새 키 → tFinal → dt → OffsetDistance), 소문자 tFinal·dt
    o = DWI_T.format(gm="Part", shape=CYL3, extra="").replace("TFinal,0.0001\nDT,1e-05\n", "").replace(
        "MeshSize,0.5\n", "MeshSize,0.5\n" + NEW_DWI_KEYS + "tFinal,0.0001\ndt,1e-05\n")
    code, opts, out = parse_opt(o, "kcr_dwi")
    d1 = opts.get("1", {})
    check("[KCR] DWI 파싱 — tFinal 1e-4·dt 1e-5 그대로(D3plotDt·KeepDeckEndTime 이 dt 로 읽히지 않는다), 새 키 여섯 모두",
          code == 0 and d1.get("TFinal") == 0.0001 and d1.get("DT") == 1e-05 and d1.get("D3plotDt") == 5e-05
          and d1.get("ImpactorElform") == 13 and d1.get("ImpactorRigidBody") is True and d1.get("KeepDeckDatabase") is True
          and d1.get("KeepDeckEndTime") is True and d1.get("MaterialIDImpactorFront") == 0 and d1.get("MaterialIDImpactorMid") == 0,
          f"{code} {d1} " + out[-300:])
    d, rc, log = R.run("m14_kcr_dwi", {"model.k": R.cube_deck(TERM)}, o)
    check("[KCR] DWI 실행 — 종료 0 · 로그에 다섯 표식 " + "·".join(MARKS), rc == 0 and all(m in log for m in MARKS),
          f"rc {rc} 없는 표식 {[m for m in MARKS if m not in log]} " + log[-300:])
    # THERMAL — TFinal·DT 줄 앞
    th = opt("THERMAL_LOAD", "**ThermalLoad,1\nThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,85\nRampTimeS,0.001\n"
             "KeepDeckDatabase,True\nKeepDeckEndTime,True\nTFinal,0.002\nDT,1e-05\n**EndThermalLoad\n")
    code, opts, out = parse_opt(th, "kcr_therm")
    d1 = opts.get("1", {})
    check("[KCR] THERMAL 파싱 — TFinal 0.002·DT 1e-5 그대로, 두 키 True", code == 0 and d1.get("TFinal") == 0.002 and d1.get("DT") == 1e-05
          and d1.get("KeepDeckDatabase") is True and d1.get("KeepDeckEndTime") is True, f"{code} {d1}")
    d, rc, log = R.run("m14_kcr_therm", {"model.k": R.cube_deck(TERM)}, th)
    check("[KCR] THERMAL 실행 — 종료 0 · 로그에 [KeepDeckDatabase]·[KeepDeckEndTime] 표식",
          rc == 0 and "[KeepDeckDatabase]" in log and "[KeepDeckEndTime]" in log, f"rc {rc} " + log[-300:])
    # 키 없음 — 표식이 없다(러너가 옛 KMM 과 구분하는 근거)
    d, rc, log = R.run("m14_kcr_plain", {"model.k": R.cube_deck(TERM)}, DWI_T.format(gm="Part", shape=SPH, extra=""))
    check("[KCR] 그대로 — 새 키가 없으면 표식도 없다", rc == 0 and not any(m in log for m in MARKS), f"rc {rc}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a249)
    TMP.mkdir(parents=True, exist_ok=True)
    for f in (a249, a250, a255, a251, a252, a257, kcr):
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
