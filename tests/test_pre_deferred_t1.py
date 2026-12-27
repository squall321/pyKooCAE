# 전처리 미룬 일 묶음 T1(열 — THERM·ICPower·thermal_conditions)을 KMM 덱·Designer runner_config·러너 단계로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_t1.py [A39 …]
      (인자를 주면 그 항목만. 실제 sbatch·LS-DYNA 는 부르지 않는다 — LS-DYNA 는 합성 dynain·d3plot 을 쓰는 가짜)
      T1_ROOT=<다른 나무> : 그 나무의 occProject/Generators·Runner 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도)
      --print-golden : GOLDEN 값을 뽑는다(바꾸기 전 나무 T1_ROOT=/data/koopark/Test_pre_deferred_20261128/t1_base_8c3e7b4 에서만 뜻이 있다)

  [A39] ICPower pass1 열물성이 빠진 파트 — 예전엔 rho·hc·tc 0 인 *MAT_THERMAL_ISOTROPIC 이 말없이 써졌다 → 어느 파트에 무엇이
        빠졌는지 알리고 종료 코드 1. 셸·솔리드 파트만 본다(R16 *PART TMID — 빔·이산 요소는 열해석에 들지 않는다), rho 0 은 TRO 0
        (구조 밀도)이라 알리기만, 못 읽은 Materials 줄 ⚠️, 모델에 없는 PID 는 힌트. pass2·UniformChamber 는 그대로
  [A38] ThermalSet.json — scenario_mode 가 자리표시 '%DROP%' 그대로이고 온도·CTE 가 없었다 → ThermalLoad + thermal 블록
        (UniformChamber 온도·곡선·tb/ts·파트별 CTE·ENDTIM, ICPower pass1 발열·열물성, pass2 CTE). 덱은 바이트 그대로
  [A57] thermal_conditions 조건마다 물리값 — {"name", 열 키…, "steps": {스텝: {…}}} → runner_config scenario.doe_thermals,
        러너 값 차례 = 조건(조건 steps > 조건 공통) > cumulative.step_params > simulation_params.thermal > 기본값. 조건별 ICPower
        이면 2-pass 로. 이름만 준 옛 시나리오(Examples/thermal_shock_drop 넷·조건×각도)는 runner_config·스텝 설정 바이트 그대로(GOLDEN),
        잘못된 조건은 prepare·validate-scenario 가 멈춘다, 모르는 키·phase ⚠️, 조건 공통 키와 step_params 가 겹치면 ⚠️
  [A40] THERM 이월 DR(준정적) — KMM THERMAL_LOAD 의 DynainDynamicRelaxation* → dynaintoinitial.txt *DynamicRelaxation → 실제
        DYNAIN_TO_INITIAL 로 이월 덱에 *CONTROL_DYNAMIC_RELAXATION 한 장(IDRFLG 1), THERM 덱·키 없는 파일은 바이트 그대로, ICPower
        pass1 은 이월 입구 없음. 러너 simulation_params.thermal.dynamic_relaxation(true·객체, 스텝·조건마다) → 스텝 설정 줄(DROP 과
        같은 헬퍼), pass1 은 뺌, 전역 dynamic_relaxation 은 THERM 에 예전처럼 안 걸리고 prepare ⚠️
  [A42] 러너 끝까지(prepare → CumulativeScenarioRunner.run_single_step, 실제 KMM 소스 + 합성 dynain 을 쓰는 가짜 LS-DYNA, 로컬
        스크래치 stage-in/out) — 비최종 THERM 이 degraded 없이 Output/ThermalSet_dti.k, 다음 DROP 이 그것을 입력(열하중 0·초기응력),
        끝난 THERM 은 다시 부르면 건너뜀, DROP→THERM→DROP 가운데 THERM, thermal.dynamic_relaxation 이면 DROP 덱에 DR 카드.
        (THERM 이월 자체는 열 체인 P2 이후 이미 됐다 — 소스 수준 시험이 없던 것을 채움. DR 판정만 A40 전 나무에서 FAIL)
  [A41] ICPower 2-pass 결과를 다음 단계로(T4) — pass2 _dti.k 의 *LOAD_THERMAL_D3PLOT 은 데이터 카드가 없어 다시 읽으면 빈 키워드
        목록에 들어 예전엔 stress_only 로도 낙하 덱·다음 THERM pass1 에 남았다 → 낙하·충격은 정책과 상관없이 지움(hold_temperature
        WARNING), THERM 진입은 앞 단계 열하중(KMM 램프 곡선 *LOAD_THERMAL_VARIABLE·곡선·D3PLOT)을 지움 — THERM(Uni)→THERM(Uni) 덱의
        전 절점 열하중 두 장도 함께 고침, 사용자 원문 열하중은 그대로 + ⚠️. 끝난 ICPower 단계 건너뛰기(resume, C2 발견), _dti.k 가 없어진
        비최종 단계는 pass1 재사용으로 다시. GOLDEN: UniformChamber THERM→DROP·DROP→THERM KMM 덱 바이트 그대로
"""
import contextlib
import copy
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = Path(os.environ.get("T1_ROOT") or ROOT)          # 시험할 나무 (기본 = 이 파일이 든 나무)
GEN = CODE / "occProject" / "Generators"
PY = str(ROOT / "venv312" / "bin" / "python")
sys.path.insert(0, str(CODE))

FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 바꾸기 전 나무(8c3e7b4)에서 --print-golden 으로 뽑은 sha256
    "a39_full_deck": "30f7b3c68e3762c9d0bf53b2b34a069307d20971da7122cd80fc58f51b539815",
    "a39_pass2_deck": "77bcfda5c452519fa42cc0507c6bb05a24ce88a105872d82bb25de3163988536",
    "a39_uniform_deck": "234816518b1069d4b53d7d20923c5fe7737a579e25d5f51b778c4c7fa6dcac90",
    "a38_uni_rundir_deck": "8267391e29943ae57d46573af5bde3349984cf42a859890e3db8908c3651cb74",
    "therm_ex1.rc": "75b253dd94e3652d14314b6531d08a73d0aca19be59b7b7851cbe9df381acfc4",
    "therm_ex1.steps": "800d4962069c4a2a6436bb1ae9c7b836590483d9d76b64900118d035355bf514",
    "therm_ex2.rc": "a8490c2bd88bdcf1744edb5bbdf9aa83035788e682bebc5b8ce285f0bbee015c",
    "therm_ex2.steps": "3ff9a479967386f2a12d157b06b8696c98f2b61ab4cc1e2c11506f201a295809",
    "therm_ex3.rc": "6d5e0ea0333c0b05157b9c681e36a3c1c5650b0a3cbf444d9f48799c61a4e7e3",
    "therm_ex3.steps": "f01f0e7fa414450bc35a7a21192591e902d40697e052e6633725e0eaf1e0e568",
    "therm_ex4.rc": "ec45b59f520429bf9a86d8de3c0b92d973eda0b56d80fef143904a54c39924b3",
    "therm_ex4.steps": "7bca4b0b6d8a283c3110dd9a003206958fc27aaf04b69a61a7a9f29e78bd500d",
    "therm_cross.rc": "4011ae4abe3b077877398d416ffb2832beff7c769ca131362a9f8b237c06d984",
    "therm_cross.steps": "0ac460b5c21b3a2afacbf2b41cf391b5eb2a5c9f4e7cb9a6bcd0f1b537e60c24",
    "a40_nodr_dti_txt": "31b169f6a2ec6f27d33ca1cef60949e0b2a03f7c2270fdb2db6e1db52090d52a",
    # 2026-12-23(B46): *INITIAL_VELOCITY 의 셈한 낙하 속도 한 칸만 다르다 — -9.905e+02 → -990.45444(√(2·9810·50)). 예전 값 a542f26b…
    "a41_uni_then_drop": "6440e262aa0a0d147a264184f82deb76cef00c9998677b022f818083772bc1e5",
    "a41_drop_then_uni": "8cdb8350013bfe7918ced9f08ae6bf92b20f1a2e8b2622acda8f492ab7e30fc6",
}

if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp")
    sys.exit(2)
os.environ.pop("SLURM_JOB_ID", None)          # 러너 정리(pkill squashfuse)는 잡 밖이면 돌지 않는다 — 헤드에서 시험해도 안전하게


def check(name, cond, detail=""):
    print("  %-96s %s" % (name[:96], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


_SESSION = []


def new_tmp(prefix):
    """이번 실행 전용 폴더 아래 새 임시 폴더."""
    if not _SESSION:
        _SESSION.append(os.path.realpath(tempfile.mkdtemp(prefix="t1_run_")))
    return os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=_SESSION[0]))


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def golden(key, text, label):
    """GOLDEN — 바꾸기 전 나무에서 뽑은 sha256 과 같은가(임시 폴더 경로는 <TMP> 로 바꿔 잰다)."""
    h = sha(text)
    if PRINT_GOLDEN:
        print(f'    "{key}": "{h}",')
        return
    check(f"[GOLDEN] {label}", GOLDEN.get(key) == h, f"{key}: {h} != {GOLDEN.get(key)}")


# ── 덱 ────────────────────────────────────────────────────────────────────
def f10(*v):
    return "".join(f"{str(x):>10s}" for x in v) + "\n"


def model_mixed():
    """솔리드 두 덩이(파트 1·2) + 셸(파트 3) + 빔(파트 4), ton-mm-s."""
    pts = [(x, y, z) for z in (0.0, 1.0) for (x, y) in ((0, 0), (1, 0), (1, 1), (0, 1))]
    pts += [(x, y, z) for z in (1.0, 2.0) for (x, y) in ((0, 0), (1, 0), (1, 1), (0, 1))]
    pts += [(2, 0, 0), (3, 0, 0), (3, 1, 0), (2, 1, 0), (5, 0, 0), (6, 0, 0)]
    nodes = "*NODE\n" + "".join(f"{i + 1:8d}{float(x):16.6f}{float(y):16.6f}{float(z):16.6f}\n"
                                for i, (x, y, z) in enumerate(pts))
    els = ("*ELEMENT_SOLID\n" + f"{1:8d}{1:8d}" + "".join(f"{n:8d}" for n in range(1, 9)) + "\n"
           + f"{2:8d}{2:8d}" + "".join(f"{n:8d}" for n in range(9, 17)) + "\n"
           + "*ELEMENT_SHELL\n" + "".join(f"{x:8d}" for x in (3, 3, 17, 18, 19, 20)) + "\n"
           + "*ELEMENT_BEAM\n" + "".join(f"{x:8d}" for x in (4, 4, 21, 22, 0)) + "\n")
    props = ("*PART\nlower\n" + f10(1, 1, 1) + "*PART\nupper\n" + f10(2, 1, 1) + "*PART\nplate\n" + f10(3, 2, 1)
             + "*PART\nwire\n" + f10(4, 3, 1)
             + "*SECTION_SOLID\n" + f10(1, 1)
             + "*SECTION_SHELL\n" + f10(2, 2, 0.8333, 3, 1, 0, 0, 0) + f10(0.5, 0.5, 0.5, 0.5, 0.0, 0, 0, 0)
             + "*SECTION_BEAM\n" + f10(3, 1, 1.0, 2, 1) + f10(0.1, 0.1, 0.0, 0.0, 0.0, 0.0)
             + "*MAT_ELASTIC\n" + f10(1, "7.85E-09", 210000, 0.3))
    return "*KEYWORD\n" + nodes + els + props + "*END\n"


def kmm(name, opt, model=None, files=None):
    """KMM(시험 나무 소스)을 옵션 글로 한 번 → (폴더, 종료 코드, 로그)."""
    d = Path(new_tmp(f"{name}_"))
    (d / "model.k").write_text(model if model is not None else model_mixed())
    for rel, text in (files or {}).items():
        (d / rel).write_text(text)
    (d / "opt.txt").write_text(opt)
    r = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), "opt.txt"], cwd=d, capture_output=True, text=True, timeout=900)
    return d, r.returncode, r.stdout + r.stderr


def therm_opt(body, header=""):
    return ("*Inputfile\nmodel.k\n" + header + "*Mode\nTHERMAL_LOAD,1\n**ThermalLoad,1\n" + body.strip("\n")
            + "\n**EndThermalLoad\n*End\n")


def cards(text):
    out = {}
    for m in re.finditer(r"^\*([A-Z_0-9]+)", text, re.M):
        out[m.group(1)] = out.get(m.group(1), 0) + 1
    return out


IC1_HEAD = """ThermalType,ICPower
Phase,thermal
AnalysisType,transient
UnitSystem,SI
InitialTemperatureC,25
DT,1e-05
DefaultCTE,1.8e-05
"""
HEAT = "HeatSources\n2,2.0,1.0\nEndHeatSources\n"
MAT_FULL = {1: "1,1900,1200,0.3,1.8e-05", 2: "2,2330,700,149.0,2.6e-06", 3: "3,2700,896,167.0"}


def ic1(mat_lines, extra=""):
    return IC1_HEAD + "Materials\n" + "".join(l + "\n" for l in mat_lines) + "EndMaterials\n" + HEAT + extra


# ── [A39] ICPower 열물성 빠진 파트 ─────────────────────────────────────────────
def test_a39():
    print("[A39] ICPower pass1 — 열물성이 빠진 셸·솔리드 파트는 무엇이 빠졌는지 알리고 종료 코드 1")
    out = "model_therm.k"

    d, rc, log = kmm("a39_full", therm_opt(ic1(MAT_FULL.values())))
    t = (d / out).read_text(errors="replace") if (d / out).exists() else ""
    c = cards(t)
    check("셸·솔리드 파트 1·2·3 이 모두 있으면 rc 0 — *MAT_THERMAL_ISOTROPIC 4 장(빔 파트 4 는 예전처럼 0 카드)",
          rc == 0 and c.get("MAT_THERMAL_ISOTROPIC") == 4 and "🔴" not in log, f"rc={rc} {c.get('MAT_THERMAL_ISOTROPIC')} " + log[-400:])
    golden("a39_full_deck", t, "열물성이 다 있는 ICPower pass1 덱 = 바꾸기 전과 바이트 같음")

    cases = [  # (이름, Materials 줄, 로그에 있어야 할 말들)
        ("파트 2 가 Materials 에 없다", [MAT_FULL[1], MAT_FULL[3]], ["PID 2", "Materials"]),
        ("셸 파트 3 이 없다(셸도 열물성이 있어야 한다)", [MAT_FULL[1], MAT_FULL[2]], ["PID 3"]),
        ("파트 1 의 tc 가 0", ["1,1900,1200,0", MAT_FULL[2], MAT_FULL[3]], ["PID 1", "tc"]),
        ("파트 1 의 hc 가 0", ["1,1900,0,0.3", MAT_FULL[2], MAT_FULL[3]], ["PID 1", "hc"]),
        ("파트 2 의 rho 가 음수", [MAT_FULL[1], "2,-5,700,149.0", MAT_FULL[3]], ["PID 2", "rho"]),
        ("Materials 가 통째로 없다", [], ["PID 1", "PID 2", "PID 3"]),
        ("PID 를 틀렸다(2 대신 9) — 모델에 없는 PID 힌트", [MAT_FULL[1], "9,2330,700,149.0", MAT_FULL[3]], ["PID 2", "9"]),
    ]
    for label, mats, words in cases:
        d, rc, log = kmm("a39_miss", therm_opt(ic1(mats)))
        check(f"{label} → rc 1 · 🔴 · 덱 안 씀 · 로그에 {words}",
              rc == 1 and "🔴" in log and not (d / out).exists() and all(w in log for w in words)
              and "Traceback" not in log, f"rc={rc} " + log[-500:])

    d, rc, log = kmm("a39_badline", therm_opt(ic1([MAT_FULL[1], "2,2330,700", MAT_FULL[3]])))
    check("칸이 모자란 Materials 줄(2,2330,700) → 그 줄을 못 읽었다고 ⚠️ + 파트 2 빠짐으로 rc 1",
          rc == 1 and "2,2330,700" in log and "PID 2" in log, f"rc={rc} " + log[-500:])

    d, rc, log = kmm("a39_rho0", therm_opt(ic1(["1,0,1200,0.3", MAT_FULL[2], MAT_FULL[3]])))
    check("파트 1 rho 0 → rc 0(TRO 0 은 R16 구조 밀도), 로그에 '구조 밀도'",
          rc == 0 and (d / out).exists() and "구조 밀도" in log, f"rc={rc} " + log[-400:])

    p2 = "ThermalType,ICPower\nPhase,structural\nUnitSystem,SI\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"
    d, rc, log = kmm("a39_p2", therm_opt(p2))
    t = (d / out).read_text(errors="replace") if (d / out).exists() else ""
    check("pass2(구조)는 Materials 가 없어도 rc 0 (열물성을 쓰지 않는다)", rc == 0 and bool(t), f"rc={rc} " + log[-300:])
    golden("a39_pass2_deck", t, "Materials 없는 ICPower pass2 덱 = 바꾸기 전과 바이트 같음")
    uni = "ThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,-40\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"
    d, rc, log = kmm("a39_uni", therm_opt(uni))
    t = (d / out).read_text(errors="replace") if (d / out).exists() else ""
    check("UniformChamber 는 Materials 없이 rc 0", rc == 0 and bool(t), f"rc={rc} " + log[-300:])
    golden("a39_uniform_deck", t, "UniformChamber 덱 = 바꾸기 전과 바이트 같음")


# ── [A38] ThermalSet.json 메타 ───────────────────────────────────────────────
def run_set(d, name):
    """RunDirectoryMode 산출 Run_*/<name> (하나뿐이어야 한다)."""
    hits = sorted(Path(d).glob(f"out/Run_*/{name}"))
    return hits[0] if len(hits) == 1 else None


def test_a38():
    print("[A38] ThermalSet.json — scenario_mode ThermalLoad·온도·곡선·파트별 CTE 를 남긴다(덱은 그대로)")
    hdr = "*RunDirectoryMode,True,out\n"
    uni = ("ThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,-40\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"
           "PartCTE\n1,1.8e-05\n2,2.6e-06\nEndPartCTE\n")
    d, rc, log = kmm("a38_uni", therm_opt(uni, hdr))
    js = run_set(d, "ThermalSet.json")
    m = json.loads(js.read_text()) if js else {}
    th = m.get("thermal") or {}
    check("UniformChamber: scenario_mode = ThermalLoad (예전 '%DROP%')", rc == 0 and m.get("scenario_mode") == "ThermalLoad",
          f"rc={rc} {m.get('scenario_mode')}")
    check("  온도 25 → -40, 램프 0.002 s, ENDTIM 0.002, 출력 간격 1e-05",
          th.get("thermal_type") == "UniformChamber" and th.get("base_temp_C") == 25.0 and th.get("target_temp_C") == -40.0
          and th.get("ramp_time_s") == 0.002 and th.get("t_final_s") == 0.002 and th.get("output_dt_s") == 1e-05, str(th))
    check("  파트별 CTE — 지정 1·2, 나머지(3·4)는 DefaultCTE",
          th.get("part_cte_1_K") == {"1": 1.8e-05, "2": 2.6e-06, "3": 1.8e-05, "4": 1.8e-05}
          and th.get("default_cte_1_K") == 1.8e-05, str(th.get("part_cte_1_K")))
    check("  덱에 쓴 곡선(factor 0→1)과 T = tb + ts·f(t) 의 tb 25 · ts -65",
          th.get("temp_curve_mode") == "factor" and th.get("temp_curve") == [[0.0, 0.0], [0.002, 1.0]]
          and th.get("load_thermal_variable") == {"tb": 25.0, "ts": -65.0}, str(th))
    deck = run_set(d, "ThermalSet.k")
    golden("a38_uni_rundir_deck", deck.read_text(errors="replace") if deck else "",
           "RunDirectoryMode ThermalSet.k = 바꾸기 전과 바이트 같음")

    prof = uni + ("TFinal,0.01\nTempCurveMode,absolute\nTempCurve\n0.0,25.0\n0.002,-40.0\n0.01,-40.0\nEndTempCurve\n"
                  "Ambient\nmode,convection\nh,0.025\ntemp_C,-40\nEndAmbient\n")
    d, rc, log = kmm("a38_prof", therm_opt(prof, hdr))
    js = run_set(d, "ThermalSet.json")
    th = (json.loads(js.read_text()) if js else {}).get("thermal") or {}
    check("절대온도 곡선 + TFinal + Ambient: 곡선 ℃ 3 점·ENDTIM 0.01·ambient 블록",
          rc == 0 and th.get("temp_curve_mode") == "absolute"
          and th.get("temp_curve") == [[0.0, 25.0], [0.002, -40.0], [0.01, -40.0]] and th.get("t_final_s") == 0.01
          and th.get("load_thermal_variable") == {"tb": 0.0, "ts": 1.0}
          and (th.get("ambient") or {}).get("h") == 0.025, f"rc={rc} {th}")

    d, rc, log = kmm("a38_ic1", therm_opt(ic1(MAT_FULL.values()), hdr))
    js = run_set(d, "ThermalSet.json")
    m = json.loads(js.read_text()) if js else {}
    th = m.get("thermal") or {}
    hs = (th.get("heat_sources") or [{}])[0]
    check("ICPower pass1: phase thermal·초기 온도 25·발열 PID 2 2 W/1 mm³ → q 2000 mW/mm³·열물성(덱 단위)",
          rc == 0 and m.get("scenario_mode") == "ThermalLoad" and th.get("thermal_type") == "ICPower"
          and th.get("phase") == "thermal" and th.get("initial_temperature_C") == 25.0
          and hs.get("part") == 2 and hs.get("q_mW_per_mm3") == 2000.0
          and abs((th.get("materials_deck_units") or {}).get("2", {}).get("tro", 0) - 2.33e-09) < 1e-20, f"rc={rc} {th}")

    p2 = ("ThermalType,ICPower\nPhase,structural\nUnitSystem,SI\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"
          "Materials\n2,2330,700,149.0,2.6e-06\nEndMaterials\nPartCTE\n1,1.5e-05\nEndPartCTE\n")
    d, rc, log = kmm("a38_ic2", therm_opt(p2))
    js = Path(d) / "model_therm.json"
    m = json.loads(js.read_text()) if js.exists() else {}
    th = m.get("thermal") or {}
    check("ICPower pass2(RunDirectoryMode 아님 — model_therm.json): phase structural·CTE 는 Materials > PartCTE > Default",
          rc == 0 and m.get("scenario_mode") == "ThermalLoad" and th.get("phase") == "structural"
          and th.get("part_cte_1_K") == {"1": 1.5e-05, "2": 2.6e-06, "3": 1.8e-05, "4": 1.8e-05}
          and "LOAD_THERMAL_D3PLOT" in (th.get("temperature_source") or ""), f"rc={rc} {th}")


# ── Designer·러너 도우미 ─────────────────────────────────────────────────────
ENV = {"koomeshmodifier_path": "/opt/x/bin/KooMeshModifier", "lsdyna_path": "/opt/x/ls-dyna"}


@contextlib.contextmanager
def quiet():
    import logging
    logging.disable(logging.CRITICAL)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            yield
    finally:
        logging.disable(logging.NOTSET)


def designer_prepare(tmp, user):
    """prepare 의 Designer 부분 → (runner_config dict, 화면 출력, runner_config 글)."""
    from Runner.CumulativeDesigner import CumulativeDesigner
    rc_path = os.path.join(tmp, "runner_config.json")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        des = CumulativeDesigner(copy.deepcopy(user), scenario_dir=tmp)
        des.save_runner_config(des.parse_user_config(), rc_path)
    text = Path(rc_path).read_text(encoding="utf-8")
    return json.loads(text), buf.getvalue(), text


def designer_error(tmp, user):
    """Designer 가 멈추는 경우 → (예외, 화면 출력). 멈추지 않으면 (None, 출력)."""
    from Runner.CumulativeDesigner import CumulativeDesigner
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            des = CumulativeDesigner(copy.deepcopy(user), scenario_dir=tmp)
            des.save_runner_config(des.parse_user_config(), os.path.join(tmp, "runner_config.json"))
    except Exception as e:  # noqa: BLE001
        return e, buf.getvalue()
    return None, buf.getvalue()


def bare_runner(rc):
    """누적 러너 — __new__ 로 만들고 config·output_dir·run_id 만 준다(실행 파일·잡 없이 스텝 설정만 본다)."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    out = rc["project"]["output_dir"]
    os.makedirs(out, exist_ok=True)
    r = CumulativeScenarioRunner.__new__(CumulativeScenarioRunner)
    r.config, r.output_dir, r.run_id, r.input_dir = rc, out, "t", os.path.dirname(out)
    r.skip_koomeshmodifier, r.pregenerated_dir = False, None
    r._get_prev_run_dir = lambda doe, step: None
    return r


def runner_step_configs(rc, structural=True):
    """DOE × 스텝 마다 러너 스텝 설정 글. ICPower THERM 스텝은 2-pass 처럼 phase structural 판도(이름 끝 .p2)."""
    r = bare_runner(rc)
    files = {}
    with quiet():
        for doe in range(1, int(rc["scenario"]["doe_count"]) + 1):
            for st in rc["scenario"]["steps"]:
                variants = [("", st)]
                if structural and st["mode"] == "THERM":
                    st2 = copy.deepcopy(st)
                    st2.setdefault("params", {})["phase"] = "structural"
                    variants.append((".p2", st2))
                for tag, sc in variants:
                    p = r._create_step_config(doe, sc)
                    files[f"DOE{doe:03d}_S{st['step']:03d}{tag}"] = Path(p).read_text(encoding="utf-8")
                    os.unlink(p)
    return files


def digest(tmp, texts):
    """{이름: 글} → 임시 경로를 <TMP> 로 바꾼 뒤 이름 순으로 이어 sha256."""
    h = hashlib.sha256()
    for k in sorted(texts):
        h.update(k.encode("utf-8") + b"\0" + texts[k].replace(tmp, "<TMP>").encode("utf-8") + b"\0")
    return h.hexdigest()


def cli(args, cwd, timeout=300):
    """KooChainRun(시험 나무) 을 실제 명령으로 → (종료 코드, 출력)."""
    r = subprocess.run([PY, str(CODE / "KooChainRun")] + list(args), cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=timeout, input="")
    return r.returncode, r.stdout + r.stderr


def example(tmp, name):
    """Examples/thermal_shock_drop/<name> 을 임시 폴더로 (base_dir·template 만 바꾼다)."""
    user = json.loads((ROOT / "Examples" / "thermal_shock_drop" / name).read_text(encoding="utf-8"))
    user["base_dir"] = tmp
    user["scenarios"][0]["template"] = "model.k"
    return user


def therm_user(tmp, conditions, seq=("THERM",), step_params=None, thermal=None, angles=None):
    sc = {"scenario_name": "T", "template": "model.k", "thermal_conditions": conditions,
          "cumulative": {"num_steps": len(seq), "mode_sequence": list(seq)}}
    if step_params is not None:
        sc["cumulative"]["step_params"] = step_params
    if angles:
        sc["angle_source"] = {"source_type": "fibonacci_lattice", "fibonacci_lattice": {"num_points": angles}}
    return {"project_name": "ThermT1", "base_dir": tmp, "environment": dict(ENV),
            "simulation_params": {"height": 100, "tFinal": 0.001, "dt": 1e-6,
                                  "thermal": thermal or {"thermal_type": "UniformChamber", "base_temp_C": 25,
                                                         "target_temp_C": 85, "ramp_time_s": 0.002}},
            "scenarios": [sc]}


def kv(text, key):
    """스텝 설정 글에서 'Key,값' 의 값 (없으면 None)."""
    m = re.search(rf"^{re.escape(key)},(.*)$", text, re.M)
    return m.group(1).strip() if m else None


# ── [A57] thermal_conditions 조건마다 물리값 ─────────────────────────────────────
def test_a57():
    print("[A57] thermal_conditions — 조건마다 물리값(온도 등), 이름만 준 옛 시나리오는 바이트 그대로")
    # GOLDEN — 이름만 준 옛 시나리오: runner_config·러너 스텝 설정(THERM 은 pass2 판까지)이 바꾸기 전과 같다
    for key, name in (("ex1", "scenario_1_chamber_only.json"), ("ex2", "scenario_2_icpower_only.json"),
                      ("ex3", "scenario_3_shock_then_drop.json"), ("ex4", "scenario_4_chipheat_ambient_drop.json")):
        tmp = new_tmp(f"a57g_{key}_")
        Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
        rc, out, text = designer_prepare(tmp, example(tmp, name))
        golden(f"therm_{key}.rc", text.replace(tmp, "<TMP>"), f"Examples {name} runner_config = 바꾸기 전과 같음")
        golden(f"therm_{key}.steps", digest(tmp, runner_step_configs(rc)), f"Examples {name} 러너 스텝 설정 = 바꾸기 전과 같음")
    tmp = new_tmp("a57g_cross_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
    rc, out, text = designer_prepare(tmp, therm_user(tmp, ["COLD", "HOT"], seq=("THERM", "DROP"), angles=3))
    golden("therm_cross.rc", text.replace(tmp, "<TMP>"), "조건 2 × 각도 3 (THERM→DROP) runner_config = 바꾸기 전과 같음")
    golden("therm_cross.steps", digest(tmp, runner_step_configs(rc)), "조건 2 × 각도 3 러너 스텝 설정 = 바꾸기 전과 같음")
    if PRINT_GOLDEN:
        return

    # 조건마다 값 — 문자열(옛 꼴)·조건 공통 값
    tmp = new_tmp("a57_vals_")
    Path(tmp, "model.k").write_text(model_mixed())
    conds = ["HOT85", {"name": "COLD", "target_temp_C": -40, "part_cte": {"1": 2e-05}},
             {"name": "CYC", "base_temp_C": -55, "target_temp_C": 150, "ramp_time_s": 0.004}]
    rc, out, text = designer_prepare(tmp, therm_user(tmp, conds))
    sc = rc["scenario"]
    names = [sc["doe_angles"][d]["1"]["angle_name"] for d in ("1", "2", "3")]
    check("문자열 1 + 값 있는 조건 2 → DOE 3, 이름 HOT85·COLD·CYC", sc["doe_count"] == 3 and names == ["HOT85", "COLD", "CYC"],
          f"{sc['doe_count']} {names}")
    check("  runner_config scenario.doe_thermals — 값 있는 DOE 2·3 의 THERM 스텝만 (DOE 1 없음)",
          sc.get("doe_thermals") == {"2": {"1": {"target_temp_C": -40, "part_cte": {"1": 2e-05}}},
                                     "3": {"1": {"base_temp_C": -55, "target_temp_C": 150, "ramp_time_s": 0.004}}},
          str(sc.get("doe_thermals")))
    st = runner_step_configs(rc, structural=False)
    s1, s2, s3 = st["DOE001_S001"], st["DOE002_S001"], st["DOE003_S001"]
    check("  러너 스텝 설정: DOE 1 = 전역(25 → 85), DOE 2 = -40 + PartCTE 1, DOE 3 = -55 → 150 · 램프 0.004",
          (kv(s1, "BaseTempC"), kv(s1, "TargetTempC")) == ("25", "85")
          and kv(s2, "TargetTempC") == "-40" and "PartCTE\n1,2e-05\nEndPartCTE" in s2
          and (kv(s3, "BaseTempC"), kv(s3, "TargetTempC"), kv(s3, "RampTimeS")) == ("-55", "150", "0.004")
          and "T=150C" in s3, f"{s1}\n{s2}\n{s3}")
    # KMM 까지 — DOE 2 스텝 설정을 실제 KMM 으로 돌리면 열하중이 -40 ℃ (tb 25 · ts -65)
    cfg = Path(tmp, "doe2_step.txt")
    cfg.write_text(s2)
    r = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), str(cfg)], cwd=tmp, capture_output=True, text=True, timeout=900)
    js = sorted(Path(rc["project"]["output_dir"]).glob("Run_*/ThermalSet.json"))
    th = (json.loads(js[0].read_text()) if js else {}).get("thermal") or {}
    check("  KMM 까지: DOE 2 덱의 열하중 T = 25 + (-65)·f(t), PID 1 CTE 2e-05",
          r.returncode == 0 and th.get("load_thermal_variable") == {"tb": 25.0, "ts": -65.0}
          and (th.get("part_cte_1_K") or {}).get("1") == 2e-05, f"rc={r.returncode} {th} " + (r.stdout + r.stderr)[-300:])

    # 여러 THERM 스텝 — 조건의 steps 로 반쪽 사이클 진폭을 조건마다 (-40/125 와 -55/150 을 한 시나리오로)
    tmp = new_tmp("a57_steps_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
    sp = {"1": {"tFinal": 0.01}, "2": {"tFinal": 0.01, "target_temp_C": 99}}
    conds = [{"name": "A", "steps": {"1": {"target_temp_C": -40}, "2": {"base_temp_C": -40, "target_temp_C": 125}}},
             {"name": "B", "steps": {"1": {"target_temp_C": -55}, "2": {"base_temp_C": -55, "target_temp_C": 150}}}]
    rc, out, text = designer_prepare(tmp, therm_user(tmp, conds, seq=("THERM", "THERM", "DROP"), step_params=sp, angles=2))
    st = runner_step_configs(rc, structural=False)
    got = {k: (kv(v, "BaseTempC"), kv(v, "TargetTempC"), kv(v, "TFinal")) for k, v in st.items() if "_S003" not in k}
    want = {"DOE001_S001": ("25", "-40", "0.01"), "DOE001_S002": ("-40", "125", "0.01"),
            "DOE002_S001": ("25", "-40", "0.01"), "DOE002_S002": ("-40", "125", "0.01"),
            "DOE003_S001": ("25", "-55", "0.01"), "DOE003_S002": ("-55", "150", "0.01"),
            "DOE004_S001": ("25", "-55", "0.01"), "DOE004_S002": ("-55", "150", "0.01")}
    check("조건 2 × 각도 2, THERM·THERM·DROP: 조건 steps 가 스텝마다(조건 steps > step_params 99), tFinal 은 step_params",
          rc["scenario"]["doe_count"] == 4 and got == want, f"{rc['scenario']['doe_count']} {got}")
    drops = [v for k, v in st.items() if k.endswith("_S003")]
    dts = rc["scenario"].get("doe_thermals") or {}
    check("  낙하 스텝(3)은 조건 값과 무관 — doe_thermals 는 DOE 4 개의 스텝 1·2 만, 낙하 스텝 설정은 DROP_ATTITUDE",
          len(drops) == 4 and all("DROP_ATTITUDE" in v for v in drops)
          and sorted(dts) == ["1", "2", "3", "4"] and all(sorted(d) == ["1", "2"] for d in dts.values()), str(dts))

    # 조건 공통 키가 step_params 와 겹치면 ⚠️ — 조건 값이 이긴다
    tmp = new_tmp("a57_clash_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
    rc, out, text = designer_prepare(tmp, therm_user(tmp, [{"name": "HOT", "target_temp_C": 125}],
                                                     step_params={"1": {"target_temp_C": -40}}))
    st = runner_step_configs(rc, structural=False)
    check("조건 공통 target_temp_C 와 step_params 1 이 겹침 → ⚠️(키·스텝·조건 이름) 한 번, 조건 값 125 를 쓴다",
          "⚠️" in out and "target_temp_C" in out and "HOT" in out and kv(st["DOE001_S001"], "TargetTempC") == "125",
          out[-400:] + str(st))

    # 모르는 키·phase → ⚠️ 하고 runner_config 에 쓰지 않는다
    tmp = new_tmp("a57_unknown_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
    rc, out, text = designer_prepare(tmp, therm_user(tmp, [{"name": "X", "target_tmp_C": 9, "phase": "structural",
                                                            "_memo": "주석", "target_temp_C": 60}]))
    check("모르는 키 target_tmp_C·phase → ⚠️ 둘, '_' 키는 주석(조용), runner_config 에는 target_temp_C 만",
          "target_tmp_C" in out and "phase" in out and "_memo" not in out
          and rc["scenario"].get("doe_thermals") == {"1": {"1": {"target_temp_C": 60}}}, out[-500:])

    # 잘못된 조건 — Designer 가 멈춘다
    for label, conds, seq, word in (
            ("이름 없는 조건", [{"target_temp_C": 1}], ("THERM",), "name"),
            ("steps 가 THERM 이 아닌 스텝(2 = DROP)", [{"name": "A", "steps": {"2": {"target_temp_C": 1}}}], ("THERM", "DROP"), "2"),
            ("steps 가 없는 스텝(5)", [{"name": "A", "steps": {"5": {"target_temp_C": 1}}}], ("THERM",), "5"),
            ("thermal_conditions 가 배열이 아님", {"name": "A"}, ("THERM",), "thermal_conditions")):
        tmp = new_tmp("a57_bad_")
        Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
        err, out = designer_error(tmp, therm_user(tmp, conds, seq=seq))
        check(f"{label} → Designer 오류(까닭에 '{word}')", err is not None and word in str(err), f"{err!r} {out[-200:]}")
    tmp = new_tmp("a57_num_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
    rc, out, text = designer_prepare(tmp, therm_user(tmp, [85, "COLD"]))
    check("숫자 조건 이름 85 → 예전처럼 DOE 이름 '85'(str), doe_thermals 없음",
          [rc["scenario"]["doe_angles"][d]["1"]["angle_name"] for d in ("1", "2")] == ["85", "COLD"]
          and "doe_thermals" not in rc["scenario"], str(rc["scenario"].get("doe_angles")))
    tmp = new_tmp("a57_cli_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
    Path(tmp, "scenario.json").write_text(json.dumps(therm_user(tmp, [{"target_temp_C": 1}]), ensure_ascii=False))
    code, out = cli(["validate-scenario", "scenario.json"], tmp)
    check("validate-scenario: 이름 없는 조건 → 종료 1 · ❌ · traceback 없음", code == 1 and "❌" in out and "Traceback" not in out,
          f"{code} {out[-300:]}")

    # 조건별 ICPower — 그 DOE 만 2-pass 로 간다(나머지는 UniformChamber 한 번)
    tmp = new_tmp("a57_ic_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
    ic = {"name": "CHIP", "thermal_type": "ICPower", "materials": {"1": {"rho": 1900, "hc": 1200, "tc": 0.3}},
          "heat_sources": [{"part": 1, "power_W": 2.0, "volume_mm3": 8.0}]}
    rc, out, text = designer_prepare(tmp, therm_user(tmp, ["CHAMBER", ic]))
    st = runner_step_configs(rc)
    check("조건별 thermal_type: DOE 1 UniformChamber, DOE 2 ICPower(Phase thermal·Materials·HeatSources, pass2 판 structural)",
          kv(st["DOE001_S001"], "ThermalType") == "UniformChamber" and kv(st["DOE002_S001"], "ThermalType") == "ICPower"
          and kv(st["DOE002_S001"], "Phase") == "thermal" and "Materials\n1,1900,1200,0.3," in st["DOE002_S001"]
          and kv(st["DOE002_S001.p2"], "Phase") == "structural", str({k: kv(v, "ThermalType") for k, v in st.items()}))

    class _Single(Exception):
        pass
    r = bare_runner(rc)
    r.index = {"scenarios": [{"runs": {}}]}
    seen = []
    r._run_thermal_2pass = lambda doe, sc, alias, cond, step: seen.append(doe) or True

    def _single(*a, **k):
        raise _Single()
    r._create_step_config = _single
    paths = {}
    for doe in (1, 2):
        try:
            with quiet():
                r.run_single_step(doe, rc["scenario"]["steps"][0])
            paths[doe] = "2pass"
        except _Single:
            paths[doe] = "single"
    check("  run_single_step: DOE 1 은 한 번(단일 pass), DOE 2 는 2-pass 로", paths == {1: "single", 2: "2pass"} and seen == [2],
          f"{paths} {seen}")


# ── [A40] THERM 이월 DR(준정적 안정화) ─────────────────────────────────────────
def dr_card(text):
    """*CONTROL_DYNAMIC_RELAXATION 카드 → [NRCYCK, DRTOL, DRFCRT, DRTERM, …, IDRFLG] (없으면 None, 여럿이면 개수 표시)."""
    lines = text.splitlines()
    hits = [i for i, l in enumerate(lines) if l.upper().startswith("*CONTROL_DYNAMIC_RELAXATION")]
    if len(hits) != 1:
        return None if not hits else f"{len(hits)}장"
    data = [l for l in lines[hits[0] + 1:hits[0] + 4] if l.strip() and not l.startswith("$")][0]
    return [data[i:i + 10].strip() for i in range(0, 80, 10)]


def dti_run(run):
    """Run 폴더에 합성 dynain 을 두고 그 dynaintoinitial.txt 로 KMM DYNAIN_TO_INITIAL → (_dti.k 글, 로그)."""
    sys.path.insert(0, str(ROOT / "tests"))
    from thermal_chain_sim import synth_dynain
    run = Path(run)
    deck = next(p for p in run.glob("*Set.k"))
    synth_dynain(deck, run / "Output" / "dynain")
    r = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), "dynaintoinitial.txt"], cwd=run / "DynamicRelaxation",
                       capture_output=True, text=True, timeout=900)
    hits = sorted(run.glob("Output/*_dti.k"))
    return (hits[0].read_text(errors="replace") if hits else ""), r.stdout + r.stderr


def test_a40():
    print("[A40] THERM 이월 DR — DynainDynamicRelaxation 이 다음 단계 덱에 *CONTROL_DYNAMIC_RELAXATION 을 싣는다(키 없으면 그대로)")
    hdr = "*RunDirectoryMode,True,out\n"
    uni = ("ThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,-40\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"
           "PartCTE\n1,1.8e-05\n2,2.6e-06\nEndPartCTE\n")
    d0, rc0, log0 = kmm("a40_nodr", therm_opt(uni, hdr))
    dti0 = run_set(d0, "DynamicRelaxation/dynaintoinitial.txt")
    golden("a40_nodr_dti_txt", dti0.read_text().replace(str(dti0.parent.parent), "<RUN>") if dti0 else "",
           "키 없음: THERM dynaintoinitial.txt = 바꾸기 전과 바이트 같음(Run 폴더 경로는 <RUN>)")
    if PRINT_GOLDEN:
        return
    text0, _ = dti_run(dti0.parent.parent) if dti0 else ("", "")
    check("키 없음: 이월 덱(_dti.k)에 *CONTROL_DYNAMIC_RELAXATION 없음 (예전 그대로)", rc0 == 0 and text0 and dr_card(text0) is None,
          str(dr_card(text0)))

    drk = ("DynainDynamicRelaxation,True\nDynainDynamicRelaxationNrcyck,300\nDynainDynamicRelaxationTol,0.02\n"
           "DynainDynamicRelaxationFctr,0.99\nDynainDynamicRelaxationTerm,0.005\n")
    d, rc, log = kmm("a40_dr", therm_opt(uni + drk, hdr))
    dti = run_set(d, "DynamicRelaxation/dynaintoinitial.txt")
    body = dti.read_text() if dti else ""
    check("DynainDynamicRelaxation 키 → dynaintoinitial.txt 에 *DynamicRelaxation,True·Nrcyck 300·Tol 0.02·Fctr 0.99·Term 0.005",
          rc == 0 and "unknown ThermalLoad option" not in log
          and all(s in body for s in ("*DynamicRelaxation,True", "*DynamicRelaxationNrcyck,300", "*DynamicRelaxationTol,0.02",
                                      "*DynamicRelaxationFctr,0.99", "*DynamicRelaxationTerm,0.005")), f"rc={rc} {body} " + log[-300:])
    deck = run_set(d, "ThermalSet.k")
    golden("a38_uni_rundir_deck", deck.read_text(errors="replace") if deck else "",
           "  THERM 덱(ThermalSet.k)은 DR 키가 있어도 키 없는 덱과 바이트 같음(DR 은 다음 단계 덱에)")
    text, dlog = dti_run(dti.parent.parent) if dti else ("", "")
    card = dr_card(text)
    check("  KMM DYNAIN_TO_INITIAL 까지: 이월 덱에 *CONTROL_DYNAMIC_RELAXATION 한 장 — NRCYCK 300·DRTERM 0.005·IDRFLG 1",
          isinstance(card, list) and card[0] == "300" and abs(float(card[3]) - 0.005) < 1e-12 and card[7] == "1"
          and "INITIAL_STRESS_SOLID" in text, f"{card} " + dlog[-300:])

    ic1dr = ic1(MAT_FULL.values(), extra=drk)
    d, rc, log = kmm("a40_ic1", therm_opt(ic1dr, hdr))
    check("ICPower pass1(열해석)은 DR 키가 있어도 dynaintoinitial.txt 를 쓰지 않는다(예전처럼 이월 입구 없음)",
          rc == 0 and run_set(d, "ThermalSet.k") is not None and run_set(d, "DynamicRelaxation/dynaintoinitial.txt") is None,
          f"rc={rc} " + log[-300:])
    p2 = "ThermalType,ICPower\nPhase,structural\nUnitSystem,SI\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n" + drk
    d, rc, log = kmm("a40_ic2", therm_opt(p2, hdr))
    dti = run_set(d, "DynamicRelaxation/dynaintoinitial.txt")
    check("ICPower pass2(구조)는 dynaintoinitial.txt 에 *DynamicRelaxation,True", rc == 0 and dti is not None
          and "*DynamicRelaxation,True" in dti.read_text(), f"rc={rc} " + log[-300:])

    # 러너 — simulation_params.thermal.dynamic_relaxation → THERM 스텝 설정 DynainDynamicRelaxation 줄(DROP 과 같은 헬퍼)
    def therm_cfgs(thermal, conds=("HOT",), seq=("THERM", "DROP"), sim_extra=None):
        tmp = new_tmp("a40_rc_")
        Path(tmp, "model.k").write_text("*KEYWORD\n*END\n")
        user = therm_user(tmp, list(conds), seq=seq, thermal=thermal)
        user["simulation_params"].update(sim_extra or {})
        rc_, out_, _ = designer_prepare(tmp, user)
        return runner_step_configs(rc_), out_
    base_th = {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": 85, "ramp_time_s": 0.002}
    st, _ = therm_cfgs(dict(base_th, dynamic_relaxation=True))
    s1 = st["DOE001_S001"]
    check("thermal.dynamic_relaxation true → DynainDynamicRelaxation True·Nrcyck 250·Tol 0.01·Fctr 0.995·Term = ENDTIM(램프 0.002)",
          (kv(s1, "DynainDynamicRelaxation"), kv(s1, "DynainDynamicRelaxationNrcyck"), kv(s1, "DynainDynamicRelaxationTol"),
           kv(s1, "DynainDynamicRelaxationFctr"), kv(s1, "DynainDynamicRelaxationTerm")) == ("True", "250", "0.01", "0.995", "0.002"),
          s1)
    st, _ = therm_cfgs(dict(base_th, tFinal=0.01, dynamic_relaxation={"nrcyck": 500, "drtol": 0.005, "drterm": 0.004}))
    s1 = st["DOE001_S001"]
    check("  객체형 {nrcyck 500, drtol 0.005, drterm 0.004} → 그 값(Fctr 은 기본 0.995)",
          (kv(s1, "DynainDynamicRelaxationNrcyck"), kv(s1, "DynainDynamicRelaxationTol"), kv(s1, "DynainDynamicRelaxationFctr"),
           kv(s1, "DynainDynamicRelaxationTerm")) == ("500", "0.005", "0.995", "0.004"), s1)
    st, _ = therm_cfgs(dict(base_th, tFinal=0.01, dynamic_relaxation=True))
    check("  drterm 없으면 Term = tFinal(0.01 — dwell 포함 ENDTIM)", kv(st["DOE001_S001"], "DynainDynamicRelaxationTerm") == "0.01",
          st["DOE001_S001"])
    ic_th = {"thermal_type": "ICPower", "materials": {"1": {"rho": 1900, "hc": 1200, "tc": 0.3}}, "dynamic_relaxation": True}
    st, _ = therm_cfgs(ic_th)
    check("  ICPower: pass1 스텝 설정엔 DR 줄 없음, pass2 판엔 있음",
          "DynainDynamicRelaxation" not in st["DOE001_S001"] and kv(st["DOE001_S001.p2"], "DynainDynamicRelaxation") == "True",
          str({k: kv(v, "DynainDynamicRelaxation") for k, v in st.items()}))
    st, out = therm_cfgs(dict(base_th), sim_extra={"dynamic_relaxation": True})
    check("전역 dynamic_relaxation 만 → THERM 스텝 설정은 예전처럼 DR 줄 없음 + prepare ⚠️(thermal.dynamic_relaxation 안내), DROP 은 예전처럼 DR",
          "DynainDynamicRelaxation" not in st["DOE001_S001"] and kv(st["DOE001_S002"], "DynainDynamicRelaxation") == "True"
          and "thermal.dynamic_relaxation" in out and "⚠️" in out, out[-400:])
    st, out = therm_cfgs(dict(base_th), sim_extra={"dynamic_relaxation": True}, seq=("DROP", "THERM"))
    check("  THERM 이 마지막 단계면(넘길 다음 단계 없음) 안내 없음", "thermal.dynamic_relaxation" not in out, out[-300:])
    st, _ = therm_cfgs(dict(base_th), conds=("PLAIN", {"name": "QS", "dynamic_relaxation": True}))
    check("조건별 dynamic_relaxation(A57) — QS 조건 DOE 만 DR 줄", "DynainDynamicRelaxation" not in st["DOE001_S001"]
          and kv(st["DOE002_S001"], "DynainDynamicRelaxation") == "True", str({k: kv(v, "DynainDynamicRelaxation") for k, v in st.items()}))


# ── 러너 끝까지(실제 KMM 소스 + 가짜 LS-DYNA) ─────────────────────────────────
FAKE_DYNA = r'''#!{py}
# 가짜 LS-DYNA — 받은 인자를 적고, 입력 덱이 ICPower 열해석(pass1)이면 온도 d3plot 흉내, 아니면 합성 dynain(변형 좌표 + 초기응력)
import os, sys
sys.path.insert(0, {tests!r})
from thermal_chain_sim import synth_dynain
args = sys.argv[1:]
inp = next(a[2:] for a in args if a.startswith("i="))
deck = open(inp, errors="replace").read()
with open(os.environ["T1_DYNA_LOG"], "a") as f:
    f.write(os.path.basename(inp) + " " + " ".join(a for a in args if a.startswith("T=")) + "\n")
open("d3hsp", "w").write(" N o r m a l    t e r m i n a t i o n\n")
if "*MAT_THERMAL_ISOTROPIC" in deck:
    open("d3plot", "wb").write(bytes(512))
else:
    synth_dynain(inp, "dynain")
'''
_RUNNER = {}


def runner_env():
    """러너 시험 준비(한 번) — 가짜 LS-DYNA·KMM 감싸개·가짜 pkill(러너 정리 경로는 가짜로만)·KCR_HEALTH off·로그 NullHandler."""
    if _RUNNER:
        return _RUNNER
    import logging
    logging.basicConfig(level=logging.INFO, handlers=[logging.NullHandler()])   # 러너의 basicConfig 가 화면에 쏟지 않게
    base = Path(new_tmp("kcr_bin_"))
    safe = base / "safe_bin"
    safe.mkdir()
    for n in ("pkill", "fusermount", "findmnt"):
        (safe / n).write_text(f'#!/bin/bash\necho "$@" >> "{safe}/{n}.calls"\nexit 0\n')
        os.chmod(safe / n, 0o755)
    os.environ["PATH"] = f"{safe}:{os.environ['PATH']}"
    os.environ["KCR_HEALTH"] = "off"
    os.environ["T1_DYNA_LOG"] = str(base / "dyna_calls.txt")
    dyna = base / "fake_lsdyna.py"
    dyna.write_text(FAKE_DYNA.format(py=PY, tests=str(ROOT / "tests")))
    os.chmod(dyna, 0o755)
    kmm_wrap = base / "kmm.sh"
    kmm_wrap.write_text(f'#!/bin/bash\nexec "{PY}" "{GEN / "KooMeshModifier.py"}" "$@"\n')
    os.chmod(kmm_wrap, 0o755)
    _RUNNER.update(dyna=str(dyna), kmm=str(kmm_wrap), safe=safe, log=base / "dyna_calls.txt")
    return _RUNNER


def model_stack():
    """보드(PID 1) + 칩(PID 2) 2층 솔리드, ton-mm-s (test_thermal_chain 과 같은 꼴)."""
    nx, ny, cell, zs = 6, 4, 5.0, [0.0, 1.0, 1.5]
    idx, nodes, nid = {}, [], 0
    for k, z in enumerate(zs):
        for j in range(ny + 1):
            for i in range(nx + 1):
                nid += 1
                idx[(i, j, k)] = nid
                nodes.append(f"{nid:8d}{i * cell:16.6f}{j * cell:16.6f}{z:16.6f}")
    elems, eid = [], 0
    for k in range(2):
        for j in range(ny):
            for i in range(nx):
                if k == 1 and not (2 <= i <= 3 and 1 <= j <= 2):
                    continue
                eid += 1
                c = [idx[(i, j, k)], idx[(i + 1, j, k)], idx[(i + 1, j + 1, k)], idx[(i, j + 1, k)],
                     idx[(i, j, k + 1)], idx[(i + 1, j, k + 1)], idx[(i + 1, j + 1, k + 1)], idx[(i, j + 1, k + 1)]]
                elems.append(f"{eid:8d}{1 if k == 0 else 2:8d}" + "".join(f"{v:8d}" for v in c))
    return "\n".join(["*KEYWORD", "*PART", "Board_FR4", f10(1, 1, 1).rstrip("\n"), "*PART", "Chip_Si", f10(2, 1, 2).rstrip("\n"),
                      "*SECTION_SOLID", f10(1, 1).rstrip("\n"), "*MAT_ELASTIC", f10(1, "1.9e-9", "24000.0", "0.15").rstrip("\n"),
                      "*MAT_ELASTIC", f10(2, "2.33e-9", "169000.0", "0.28").rstrip("\n"), "*NODE"]
                     + nodes + ["*ELEMENT_SOLID"] + elems + ["*END"]) + "\n"


def kcr_campaign(tag, user):
    """시나리오 → prepare(Designer) → runner_config(가짜 LS-DYNA·KMM 소스). → (폴더, runner_config 경로, dict)."""
    env = runner_env()
    tmp = user["base_dir"]
    Path(tmp, "model.k").write_text(model_stack())
    user["environment"] = {"koomeshmodifier_path": env["kmm"], "lsdyna_path": env["dyna"], "ncpu": 1,
                           "apptainer_tmpdir": os.path.join(tmp, "apptmp"), "timeout_dynain_seconds": 20,
                           "timeout_per_step_seconds": 600, "timeout_koomeshmodifier_seconds": 900,
                           **user.get("environment_extra", {})}
    user.pop("environment_extra", None)
    rc, out, text = designer_prepare(tmp, user)
    return tmp, os.path.join(tmp, "runner_config.json"), rc


class Cap:
    """러너 로그(logging) 받기."""
    def __init__(self):
        import logging

        class _H(logging.Handler):
            def __init__(s):
                super().__init__()
                s.recs = []

            def emit(s, r):
                s.recs.append((r.levelname, r.getMessage()))
        self.h = _H()

    def text(self, level=None):
        return "\n".join(m for lv, m in self.h.recs if level is None or lv == level)


@contextlib.contextmanager
def captured():
    import logging
    c = Cap()
    root = logging.getLogger()
    level = root.level
    root.setLevel(logging.INFO)   # 앞 항목이 부른 모듈이 basicConfig 로 WARNING 을 걸어 두었어도 INFO 를 받는다
    root.addHandler(c.h)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            yield c
    finally:
        root.removeHandler(c.h)
        root.setLevel(level)


def new_runner(rc_path):
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    with contextlib.redirect_stdout(io.StringIO()):
        return CumulativeScenarioRunner(str(rc_path))


def runs_of(rc):
    return json.loads(Path(rc["project"]["index_file"]).read_text(encoding="utf-8"))["scenarios"][0]["runs"]


def alias_of(rc, doe, step):
    st = rc["scenario"]["steps"][step - 1]
    cond = rc["scenario"]["doe_angles"][str(doe)][str(step)]["angle_name"]
    return f"{rc['project']['name']}_CUM{rc['scenario']['total_steps']:03d}_DOE{doe:03d}_S{step:03d}_{st['mode']}_{cond}"


def run_folder(rc, rec):
    return Path(rc["project"]["output_dir"]) / (rec.get("folder") or "_none_")


# ── [A42] 러너 비최종 THERM 스텝 → _dti.k ─────────────────────────────────────
def test_a42():
    print("[A42] 러너 — 비최종 THERM 스텝이 degraded 없이 _dti.k 를 만들고 다음 DROP 이 그것을 입력으로 쓴다(실제 KMM + 가짜 LS-DYNA)")
    for label, thermal_extra, want_dr in (("UniformChamber", {}, False),
                                           ("UniformChamber + thermal.dynamic_relaxation(A40)", {"dynamic_relaxation": True}, True)):
        tmp = new_tmp("a42_")
        th = {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": -40, "ramp_time_s": 0.002,
              "default_cte_1_K": 1.8e-05, "part_cte": {"1": 1.8e-05, "2": 2.6e-06}, **thermal_extra}
        user = therm_user(tmp, ["COLD"], seq=("THERM", "DROP"), thermal=th)
        user["simulation_params"].update({"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 1.9e-09,
                                          "youngs_modulus": 24000.0, "poisson_ratio": 0.15})
        tmp, rcp, rc = kcr_campaign("a42", user)
        R = new_runner(rcp)
        with captured() as cap1:
            ok1 = R.run_single_step(1, rc["scenario"]["steps"][0])
        rec1 = runs_of(rc).get(alias_of(rc, 1, 1), {})
        run1 = run_folder(rc, rec1)
        dti = sorted(run1.glob("Output/*_dti.k"))
        dtxt = dti[0].read_text(errors="replace") if dti else ""
        check(f"{label}: 비최종 THERM → completed · degraded 없음 · Output/ThermalSet_dti.k(초기응력·열하중 원문 그대로)",
              ok1 and rec1.get("status") == "completed" and "degraded" not in rec1 and bool(dti)
              and dti[0].name == "ThermalSet_dti.k" and "*INITIAL_STRESS_SOLID" in dtxt and "*LOAD_THERMAL_VARIABLE" in dtxt,
              f"{ok1} {rec1} {[p.name for p in dti]} " + cap1.text("WARNING")[-300:] + cap1.text("ERROR")[-300:])
        check(f"  {label}: 이월 덱의 *CONTROL_DYNAMIC_RELAXATION — {'한 장' if want_dr else '없음'}",
              (dr_card(dtxt) is not None and isinstance(dr_card(dtxt), list)) == want_dr, str(dr_card(dtxt)))
        with captured() as cap2:
            ok2 = R.run_single_step(1, rc["scenario"]["steps"][1])
        rec2 = runs_of(rc).get(alias_of(rc, 1, 2), {})
        drop = run_folder(rc, rec2) / "DropSet.k"
        t2 = drop.read_text(errors="replace") if drop.exists() else ""
        c2 = cards(t2)
        check(f"  {label}: 다음 DROP 이 _dti.k 를 입력으로 — 초기응력 있음·열하중 0(stress_only)·degraded_input 없음",
              ok2 and rec2.get("status") == "completed" and "degraded_input" not in rec2 and c2.get("INITIAL_STRESS_SOLID", 0) >= 1
              and c2.get("LOAD_THERMAL_VARIABLE", 0) == 0 and c2.get("INITIAL_VELOCITY", 0) == 1,
              f"{ok2} {rec2} {c2} " + cap2.text("WARNING")[-300:])
        if want_dr:
            check(f"  {label}: DROP 덱이 넘겨받은 DR 카드 한 장을 싣는다(본 해석 전 DR 안정화)", isinstance(dr_card(t2), list),
                  str(dr_card(t2)))
        else:
            with captured() as cap3:
                ok3 = R.run_single_step(1, rc["scenario"]["steps"][0])
            rec3 = runs_of(rc).get(alias_of(rc, 1, 1), {})
            check(f"  {label}: 끝난 비최종 THERM(dynain·_dti.k 있음)을 다시 부르면 건너뛴다 — 같은 폴더·'이미 완료된 step 스킵'",
                  ok3 and rec3.get("folder") == rec1.get("folder") and "이미 완료된 step 스킵" in cap3.text(), f"{ok3} {rec3}")

    # DROP → THERM → DROP — 가운데 THERM 이 앞 DROP 의 _dti.k 를 받아(초기속도 정리) 자기 _dti.k 를 넘긴다
    tmp = new_tmp("a42m_")
    th = {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": 85, "ramp_time_s": 0.002}
    user = therm_user(tmp, ["HOT"], seq=("DROP", "THERM", "DROP"), thermal=th)
    user["simulation_params"].update({"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 1.9e-09,
                                      "youngs_modulus": 24000.0, "poisson_ratio": 0.15})
    tmp, rcp, rc = kcr_campaign("a42m", user)
    R = new_runner(rcp)
    oks = []
    with captured() as cap:
        for st in rc["scenario"]["steps"]:
            oks.append(R.run_single_step(1, st))
    recs = [runs_of(rc).get(alias_of(rc, 1, s), {}) for s in (1, 2, 3)]
    therm_deck = run_folder(rc, recs[1]) / "ThermalSet.k"
    tt = cards(therm_deck.read_text(errors="replace")) if therm_deck.exists() else {}
    last = run_folder(rc, recs[2]) / "DropSet.k"
    tl = cards(last.read_text(errors="replace")) if last.exists() else {}
    check("DROP→THERM→DROP: 세 단계 completed·degraded 없음, 가운데 THERM 덱 = 앞 DROP 초기응력 + 초기속도 정리 + 열하중",
          oks == [True, True, True] and all(r.get("status") == "completed" and "degraded" not in r and "degraded_input" not in r
                                            for r in recs)
          and tt.get("INITIAL_STRESS_SOLID", 0) >= 1 and tt.get("INITIAL_VELOCITY", 0) == 0 and tt.get("LOAD_THERMAL_VARIABLE") == 1,
          f"{oks} {recs} {tt} " + cap.text("WARNING")[-300:])
    check("  마지막 DROP 덱: 가운데 THERM 의 _dti.k(초기응력)를 받고 열하중은 0(stress_only)",
          tl.get("INITIAL_STRESS_SOLID", 0) >= 1 and tl.get("LOAD_THERMAL_VARIABLE", 0) == 0 and tl.get("INITIAL_VELOCITY", 0) == 1,
          str(tl))


# ── [A41] ICPower 2-pass 결과를 다음 단계로(T4) + 2-pass 건너뛰기 ─────────────────
IC_TH = {"thermal_type": "ICPower", "analysis_type": "transient", "unit_system": "SI", "initial_temperature_C": 25,
         "ramp_time_s": 0.002,
         "materials": {"1": {"rho": 1900, "hc": 1200, "tc": 0.3, "cte": 1.8e-05},
                       "2": {"rho": 2330, "hc": 700, "tc": 149.0, "cte": 2.6e-06}},
         "heat_sources": [{"part": 2, "power_W": 2.0, "volume_mm3": 50.0}]}
DROP_SIM = {"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 1.9e-09, "youngs_modulus": 24000.0, "poisson_ratio": 0.15}


def therm_chain(tag, seq, thermal, sim_extra=None, step_params=None):
    tmp = new_tmp(f"{tag}_")
    user = therm_user(tmp, ["C"], seq=seq, thermal=thermal, step_params=step_params)
    user["simulation_params"].update(dict(DROP_SIM, **(sim_extra or {})))
    tmp, rcp, rc = kcr_campaign(tag, user)
    return tmp, rcp, rc, new_runner(rcp)


def deck_of(rc, rec, name):
    p = run_folder(rc, rec) / name
    return p.read_text(errors="replace") if p.exists() else ""


def pass1_deck(rc, rec):
    p = Path(rc["project"]["output_dir"]) / (rec.get("thermal_pass1_folder") or "_none_") / "ThermalSet.k"
    return p.read_text(errors="replace") if p.exists() else ""


def dyna_calls():
    p = _RUNNER.get("log")
    return len(Path(p).read_text().splitlines()) if p and Path(p).exists() else 0


def test_a41():
    print("[A41] ICPower 2-pass 결과를 다음 단계로 — 이월 덱의 *LOAD_THERMAL_D3PLOT·앞 단계 열하중 정리, 2-pass 끝난 단계 건너뛰기")
    hdr = ""
    # KMM 직접 — 대조용 GOLDEN: UniformChamber 열 덱 → DROP(stress_only) / DROP → UniformChamber 열 덱 (바뀌면 안 된다)
    uni = "ThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,-40\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"
    drop_opt = ("*Inputfile\n{m}\n*Mode\nDROP_ATTITUDE,1\n**DropAttitude,1\nEulerRolling,0\nEulerPitching,0\nEulerYawing,0\n"
                "Height,50\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\nInitialAngularVelocityX,0\n"
                "InitialAngularVelocityY,0\nInitialAngularVelocityZ,0\nOffsetDistance,0.05\nDensity,1.9e-09\n"
                "YoungsModulus,24000.0\nPoissonRatio,0.15\ntFinal,0.001\ndt,0.0001{x}\nContactOutput,False\n**EndDropAttitude\n*End\n")
    d, rc_, log = kmm("a41g1", therm_opt(uni, hdr), model=model_stack())
    (d / "opt2.txt").write_text(drop_opt.format(m="model_therm.k", x=""))
    r = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), "opt2.txt"], cwd=d, capture_output=True, text=True, timeout=900)
    t = (d / "model_therm_drop.k").read_text(errors="replace") if (d / "model_therm_drop.k").exists() else ""
    golden("a41_uni_then_drop", t, "UniformChamber 열 덱 → DROP(stress_only) 덱 = 바꾸기 전과 바이트 같음")
    d, rc_, log = kmm("a41g2", drop_opt.format(m="model.k", x=""), model=model_stack())
    (d / "opt2.txt").write_text(therm_opt(uni).replace("model.k", "model_drop.k"))
    r = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), "opt2.txt"], cwd=d, capture_output=True, text=True, timeout=900)
    t = (d / "model_drop_therm.k").read_text(errors="replace") if (d / "model_drop_therm.k").exists() else ""
    golden("a41_drop_then_uni", t, "DROP 덱 → UniformChamber 열 덱 = 바꾸기 전과 바이트 같음")
    if PRINT_GOLDEN:
        return

    # KMM 직접 — 데이터 카드 없는 *LOAD_THERMAL_D3PLOT 이 든 이월 덱(ICPower pass2 _dti.k 꼴)을 DROP 이 받으면
    p2 = "ThermalType,ICPower\nPhase,structural\nUnitSystem,SI\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"
    for label, extra, warn in (("stress_only(기본)", "", False), ("hold_temperature", "\nThermalCarry,hold_temperature", True)):
        d, rc_, log = kmm("a41_k", therm_opt(p2), model=model_stack())
        (d / "opt2.txt").write_text(drop_opt.format(m="model_therm.k", x=extra))
        r = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), "opt2.txt"], cwd=d, capture_output=True, text=True, timeout=900)
        t = (d / "model_therm_drop.k").read_text(errors="replace") if (d / "model_therm_drop.k").exists() else ""
        c = cards(t)
        out = r.stdout + r.stderr
        check(f"KMM: ICPower pass2 덱 → DROP {label}: *LOAD_THERMAL_D3PLOT 0(예전 1 — 다음 단계 실행 줄엔 T= 가 없다)"
              + (" + ⚠️(온도장은 유지할 수 없다)" if warn else ""),
              r.returncode == 0 and c.get("LOAD_THERMAL_D3PLOT", 0) == 0 and c.get("MAT_ADD_THERMAL_EXPANSION") == 2
              and (not warn or ("hold_temperature" in out and "LOAD_THERMAL_D3PLOT" in out and "WARNING" in out)),
              f"rc={r.returncode} {c} " + out[-400:])

    # KMM 직접 — 첫 단계 입력 덱에 사용자 *LOAD_THERMAL_VARIABLE(KMM 램프 곡선 아님)이 있으면 THERM 이 지우지 않고 알린다
    user_lt = model_stack().replace("*END\n", "*DEFINE_CURVE\n" + f10(77) + f"{0.0:>20}{1.0:>20}\n{1.0:>20}{1.0:>20}\n"
                                    + "*LOAD_THERMAL_VARIABLE\n" + f10(0, 0, 0) + f10("1.0", "20.0", 77) + "*END\n")
    d, rc_, log = kmm("a41_user", therm_opt(uni), model=user_lt)
    t = (d / "model_therm.k").read_text(errors="replace") if (d / "model_therm.k").exists() else ""
    check("KMM: 사용자 *LOAD_THERMAL_VARIABLE(곡선 77)은 THERM 이 지우지 않는다(예전처럼 둘) + ⚠️ 한 줄",
          rc_ == 0 and cards(t).get("LOAD_THERMAL_VARIABLE") == 2 and "⚠️" in log and "LOAD_THERMAL_VARIABLE" in log, log[-400:])

    # 러너 끝까지 — THERM(ICPower)→DROP
    tmp, rcp, rc, R = therm_chain("a41_icdrop", ("THERM", "DROP"), IC_TH)
    with captured() as cap:
        oks = [R.run_single_step(1, st) for st in rc["scenario"]["steps"]]
    recs = [runs_of(rc).get(alias_of(rc, 1, s), {}) for s in (1, 2)]
    c1 = cards(deck_of(rc, recs[0], "Output/ThermalSet_dti.k"))
    c2 = cards(deck_of(rc, recs[1], "DropSet.k"))
    check("러너 THERM(ICPower)→DROP: 2-pass completed·degraded 없음, pass2 _dti.k(초기응력) → DROP 덱 초기응력 있음·"
          "*LOAD_THERMAL_D3PLOT 0(예전 1)·열하중 0",
          oks == [True, True] and all(r.get("status") == "completed" and "degraded" not in r for r in recs)
          and c1.get("INITIAL_STRESS_SOLID", 0) >= 1 and c2.get("INITIAL_STRESS_SOLID", 0) >= 1
          and c2.get("LOAD_THERMAL_D3PLOT", 0) == 0 and c2.get("LOAD_THERMAL_VARIABLE", 0) == 0,
          f"{oks} {recs} dti={c1} drop={c2} " + cap.text("WARNING")[-300:])
    # 2-pass 끝난 단계 건너뛰기(resume) — 예전엔 pass2 를 다시 돌렸다(pass1 만 재사용)
    n0 = dyna_calls()
    with captured() as cap:
        ok = R.run_single_step(1, rc["scenario"]["steps"][0])
    rec = runs_of(rc).get(alias_of(rc, 1, 1), {})
    check("  끝난 ICPower THERM(pass2 dynain·_dti.k 있음)을 다시 부르면 건너뛴다 — LS-DYNA 0 번·같은 폴더·'이미 완료된 step 스킵'",
          ok and dyna_calls() == n0 and rec.get("folder") == recs[0].get("folder") and "이미 완료된 step 스킵" in cap.text(),
          f"{ok} calls+{dyna_calls() - n0} {rec.get('folder')} vs {recs[0].get('folder')}")
    for p in run_folder(rc, recs[0]).glob("Output/*_dti.k"):
        p.unlink()
    n0 = dyna_calls()
    with captured() as cap:
        ok = R.run_single_step(1, rc["scenario"]["steps"][0])
    rec = runs_of(rc).get(alias_of(rc, 1, 1), {})
    check("  _dti.k 가 없어진 비최종 ICPower THERM 은 경고하고 다시 돈다(pass1 재사용 — LS-DYNA 1 번, pass2 새 폴더)",
          ok and dyna_calls() == n0 + 1 and rec.get("folder") != recs[0].get("folder") and "_dti.k" in cap.text("WARNING")
          and rec.get("thermal_pass1_folder") == recs[0].get("thermal_pass1_folder"),
          f"{ok} calls+{dyna_calls() - n0} {rec} " + cap.text("WARNING")[-300:])

    # THERM(ICPower)→THERM(ICPower)→DROP — 앞 THERM 의 온도 하중이 다음 THERM pass1·pass2 에 새지 않는다
    tmp, rcp, rc, R = therm_chain("a41_icic", ("THERM", "THERM", "DROP"), IC_TH)
    with captured() as cap:
        oks = [R.run_single_step(1, st) for st in rc["scenario"]["steps"]]
    recs = [runs_of(rc).get(alias_of(rc, 1, s), {}) for s in (1, 2, 3)]
    p1 = cards(pass1_deck(rc, recs[1]))
    p2c = cards(deck_of(rc, recs[1], "ThermalSet.k"))
    c3 = cards(deck_of(rc, recs[2], "DropSet.k"))
    check("러너 THERM(IC)→THERM(IC)→DROP: 둘째 THERM pass1 덱 *LOAD_THERMAL_D3PLOT 0(예전 1 — 열해석에 앞 단계 온도 파일 카드),"
          " pass2 덱 1 장(자기 것), DROP 덱 0",
          oks == [True, True, True] and p1.get("LOAD_THERMAL_D3PLOT", 0) == 0 and p1.get("MAT_THERMAL_ISOTROPIC") == 2
          and p2c.get("LOAD_THERMAL_D3PLOT", 0) == 1 and c3.get("LOAD_THERMAL_D3PLOT", 0) == 0
          and c3.get("INITIAL_STRESS_SOLID", 0) >= 1, f"{oks} pass1={p1} pass2={p2c} drop={c3}")

    # THERM(UniformChamber)→THERM(UniformChamber)→DROP — 앞 THERM 의 열하중·램프 곡선이 다음 THERM 덱에 겹쳐 남지 않는다
    sp = {"1": {"target_temp_C": -40}, "2": {"base_temp_C": -40, "target_temp_C": 125}}
    th = {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": -40, "ramp_time_s": 0.002}
    tmp, rcp, rc, R = therm_chain("a41_uu", ("THERM", "THERM", "DROP"), th, step_params=sp)
    with captured() as cap:
        oks = [R.run_single_step(1, st) for st in rc["scenario"]["steps"]]
    recs = [runs_of(rc).get(alias_of(rc, 1, s), {}) for s in (1, 2, 3)]
    t2 = deck_of(rc, recs[1], "ThermalSet.k")
    c2 = cards(t2)
    check("러너 THERM(Uni)→THERM(Uni)→DROP: 둘째 THERM 덱 *LOAD_THERMAL_VARIABLE 1 장(예전 2 — 앞 단계 25→-40 램프가 겹쳤다)·"
          "램프 곡선 1 개, tb -40",
          oks == [True, True, True] and c2.get("LOAD_THERMAL_VARIABLE") == 1 and t2.count("ThermLoad_temp_curve") == 1
          and "-4.000e+01" in t2.split("*LOAD_THERMAL_VARIABLE", 1)[-1][:200],
          f"{oks} {c2.get('LOAD_THERMAL_VARIABLE')} curves={t2.count('ThermLoad_temp_curve')} "
          + t2.split("*LOAD_THERMAL_VARIABLE", 1)[-1][:200])
    c3 = cards(deck_of(rc, recs[2], "DropSet.k"))
    check("  DROP 덱: 초기응력 있음·열하중 0 (예전 그대로)", c3.get("INITIAL_STRESS_SOLID", 0) >= 1
          and c3.get("LOAD_THERMAL_VARIABLE", 0) == 0, str(c3))


TESTS = {"A39": test_a39, "A38": test_a38, "A57": test_a57, "A40": test_a40, "A42": test_a42, "A41": test_a41}


def main():
    want = [a for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    for k in want:
        TESTS[k]()
    print()
    if PRINT_GOLDEN:
        return
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
