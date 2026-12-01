# 전처리 미룬 일 묶음 T1(열 — THERM·ICPower·thermal_conditions)을 KMM 덱·Designer runner_config·러너 단계로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_t1.py [A39 …]
      (인자를 주면 그 항목만. 실제 sbatch·LS-DYNA 는 부르지 않는다 — LS-DYNA 는 합성 dynain·d3plot 을 쓰는 가짜)
      T1_ROOT=<다른 나무> : 그 나무의 occProject/Generators·Runner 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도)
      --print-golden : GOLDEN 값을 뽑는다(바꾸기 전 나무 T1_ROOT=/data/koopark/Test_pre_deferred_20261128/t1_base_8c3e7b4 에서만 뜻이 있다)

  [A39] ICPower pass1 열물성이 빠진 파트 — 예전엔 rho·hc·tc 0 인 *MAT_THERMAL_ISOTROPIC 이 말없이 써졌다 → 어느 파트에 무엇이
        빠졌는지 알리고 종료 코드 1. 셸·솔리드 파트만 본다(R16 *PART TMID — 빔·이산 요소는 열해석에 들지 않는다), rho 0 은 TRO 0
        (구조 밀도)이라 알리기만, 못 읽은 Materials 줄 ⚠️, 모델에 없는 PID 는 힌트. pass2·UniformChamber 는 그대로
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


TESTS = {"A39": test_a39, "A38": test_a38}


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
