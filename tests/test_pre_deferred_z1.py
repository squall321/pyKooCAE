# 전처리 미룬 일 묶음 Z1(열·진동·KCR 후속 작은 것들)을 러너·Designer·KMM 덱으로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_z1.py [A115 …]
      (인자를 주면 그 항목만. 실제 sbatch·LS-DYNA 는 부르지 않는다 — LS-DYNA 는 합성 dynain·d3plot 을 쓰는 가짜, 러너 정리 경로는
      가짜 pkill 만)
      Z1_ROOT=<다른 나무> : 그 나무의 occProject/Generators·Runner 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도 — 기준 나무
      /data/koopark/Test_pre_deferred_20261128/z1_base_cb52a60). 러너·Designer 도우미는 tests/test_pre_deferred_t1.py 것을 같은
      나무로 쓴다.

  [A115] KMM 이 결정적 오류로 멈춰도(🔴 알림 끝 줄 '(종료 코드 1)' — 예: ICPower 열물성 없음, 요소 소실 '(종료 코드 3)') 러너가
         재시도 대상으로 봐 같은 KMM 을 두 번 더 돌렸다(DTI strict 면 LS-DYNA 까지) → 종료 코드와 표식이 같으면 결정적 실패로 멈춘다.
         보수적으로 — 표식 없는 종료 코드 1·traceback·OS 오류([Errno …])는 예전처럼 재시도
  [A111] THERM + part_doe + angle_source — Designer 가 파트 이동 표(doe_part_moves)를 늘린 조건(조건__이동) 번호로 써, DOE =
         조건 × 이동 × 각도일 때 DOE 1~(조건×이동)에만 엇갈린 이동이 들어가고 나머지는 이동이 없었다 → 실제 DOE 번호로. 각도축이
         없으면 runner_config 바이트 그대로(GOLDEN)
  [A112] VIBRATION 이 THERM 뒤 — 넘겨받은 열하중(KMM 램프 *LOAD_THERMAL_VARIABLE·곡선·ICPower *LOAD_THERMAL_D3PLOT)이 진동 덱에
         남았다 → THERM 진입(A41)과 같은 규칙으로 지움(잔류응력만), 사용자 원문 열하중은 그대로 + ⚠️. VibrationSet.json scenario_mode
         가 '%DROP%' 그대로 → VibrationLoad. 열하중 없는 VIB 덱은 바이트 그대로(GOLDEN)
  [A113] THERMAL_LOAD 하위 블록 HeatSources·PartCTE·TempCurve 의 칸 모자람·숫자 아닌 줄을 말없이 버렸다 → 옵션 파일 이름·줄 번호와
         함께 ⚠️(T1 Materials 알림 꼴 — Materials 에도 줄 번호), 그 줄만 뺀다
  [A114] 열 키 작은 셋 — (a) thermal_carry 가 전역 키만이고 IMPACT 스텝 설정엔 줄이 없었다(도움말과 달리) → step_params.<n>.thermal_carry
         가 앞서고 IMPACT 도 받는다, 다른 모드 스텝이면 prepare ⚠️ (b) THERM 뒤 THERM 의 CTE 가 다르면 앞 단계 CTE 카드(원문으로 넘어온
         KMM 꼴 카드)와 새 카드가 PID 마다 두 장 → 앞 카드를 지운다, 사용자 원문 카드는 그대로 + ⚠️ (c) thermal.dynamic_relaxation 이
         THERM DTMIN 자동값 0.01 을 켜지 않았다 → DROP 의 DR 게이팅처럼 켠다(명시 dtmin·ICPower pass1 규칙은 그대로)
  [A116] 진동 질량 _face_area 가 TRI6 셸의 앞 4 절점(가운데 절점 N4 포함)을 사각형으로 재 넓이가 컸다(꼭짓점 넓이 2 → 3) → 꼭짓점 셋
  [A119] 진동 질량이 *ELEMENT_MASS_PART(_SET)·셸 MAREA·빔을 세지 않았다(빔만인 파트는 질량 0 → Force SF 0) → KooRigidBodyProperties
         와 같은 규칙으로 더한다(부피 비 VolumeProportional 에는 예전처럼 빔을 넣지 않는다)
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("Z1_ROOT"):
    os.environ["T1_ROOT"] = os.environ["Z1_ROOT"]   # T1 도우미(러너·Designer·KMM 감싸개)도 같은 나무로
else:
    os.environ.pop("T1_ROOT", None)
CODE = Path(os.environ.get("Z1_ROOT") or ROOT)       # 시험할 나무 (기본 = 이 파일이 든 나무)
GEN = CODE / "occProject" / "Generators"
PY = str(ROOT / "venv312" / "bin" / "python")
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_t1 as t1   # noqa: E402 — TMPDIR 검사·SLURM_JOB_ID 빼기·러너 도우미

FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 바꾸기 전 나무(cb52a60)에서 --print-golden 으로 뽑은 sha256
    "a111_no_angles_rc": "da78dea5432657683c853201163165cdeba4597ac9cfee8e5400a26bd25dfb16",
    # 2026-12-23(B46): *LOAD_BODY_GENERALIZED_SET_PART 의 셈한 AZ 두 칸만 다르다 — 8.7719e+05 → 877192.982, 4.2918e+06 → 4291845.49. 예전 값 e9c7a175…
    "a112_vib_plain": "990a3f0a65d73186e7a44f7035609c44a838fe2e6a0a32d202da8f6c96ebd4c7",
    "a114b_same_cte": "bbc1a8efa94c75c33920ea26761eb69a411b30eef20a030d7244e8ba9e407407",
}


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


def golden(key, text, label, tmp=None):
    """GOLDEN — 바꾸기 전 나무에서 뽑은 sha256 과 같은가(tmp 를 주면 그 경로를 <TMP> 로 바꿔 잰다)."""
    h = t1.sha(text.replace(tmp, "<TMP>") if tmp else text)
    if PRINT_GOLDEN:
        print(f'    "{key}": "{h}",')
        return
    check(f"[GOLDEN] {label}", GOLDEN.get(key) == h, f"{key}: {h} != {GOLDEN.get(key)}")


# ── [A115] KMM 결정적 실패 → 재시도 없음 ─────────────────────────────────────
FAKE_KMM = r'''#!{py}
# 가짜 KMM 감싸개 — 부를 때마다 인자를 적고, 정한 꼴(fail_on: step·dti)이면 정한 출력·종료 코드로 끝난다. 아니면 실제 KMM 소스
import json, os, sys
spec = json.load(open({spec!r}))
with open(spec["calls"], "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
kind = "dti" if os.path.basename(sys.argv[1]) == "dynaintoinitial.txt" else "step"
if spec.get("fail_on") == kind:
    sys.stdout.write(spec.get("stdout", ""))
    sys.stderr.write(spec.get("stderr", ""))
    sys.exit(spec["rc"])
os.execv({py!r}, [{py!r}, {kmm!r}] + sys.argv[1:])
'''


def fake_kmm(tag, fail_on=None, rc=1, stdout="", stderr=""):
    """가짜 KMM 감싸개 경로와 부른 기록 파일."""
    d = Path(new_tmp(f"z1kmm_{tag}_"))
    calls = d / "calls.txt"
    (d / "spec.json").write_text(json.dumps({"calls": str(calls), "fail_on": fail_on, "rc": rc,
                                             "stdout": stdout, "stderr": stderr}, ensure_ascii=False))
    p = d / "kmm.py"
    p.write_text(FAKE_KMM.format(py=PY, spec=str(d / "spec.json"), kmm=str(GEN / "KooMeshModifier.py")))
    os.chmod(p, 0o755)
    return str(p), calls


def n_calls(path, kind=None):
    if not Path(path).exists():
        return 0
    lines = Path(path).read_text().splitlines()
    if kind == "dti":
        return sum(1 for l in lines if l.split()[0].endswith("dynaintoinitial.txt"))
    if kind == "step":
        return sum(1 for l in lines if not l.split()[0].endswith("dynaintoinitial.txt"))
    return len(lines)


def chain(tag, seq, thermal=None, kmm=None, env_extra=None, model=None):
    """시나리오 → prepare → runner_config(가짜 LS-DYNA·KMM 감싸개) → (runner_config dict, 러너)."""
    t1.runner_env()
    tmp = new_tmp(f"{tag}_")
    # 낙하 스텝이 있으면 각도 하나(DOE 하나) — 없으면 기본 직육면체 26 방향이 DOE 26 개가 된다
    user = t1.therm_user(tmp, ["C"], seq=seq, thermal=thermal, angles=1 if "DROP" in seq else None)
    user["simulation_params"].update(dict(t1.DROP_SIM))
    extra = dict(env_extra or {})
    if kmm:
        extra["koomeshmodifier_path"] = kmm
    user["environment_extra"] = extra
    tmp, rcp, rc = t1.kcr_campaign(tag, user)
    if model is not None:   # prepare 뒤 모델을 바꾼다(러너가 단계마다 읽는다)
        Path(rc["project"]["model_file"]).write_text(model)
    return rc, t1.new_runner(rcp)


def lossy_model():
    """보드·칩 2층 솔리드 + *PART 가 없는 PID 9 를 가리키는 솔리드 하나 — KMM 이 요소 소실로 종료 코드 3."""
    m = t1.model_stack()
    nodes = m.split("*NODE\n", 1)[1].split("*ELEMENT_SOLID", 1)[0].strip().splitlines()
    n0 = len(nodes)
    extra = [f"{n0 + i + 1:8d}{x:16.6f}{y:16.6f}{z:16.6f}" for i, (x, y, z) in
             enumerate([(40, 0, 0), (41, 0, 0), (41, 1, 0), (40, 1, 0), (40, 0, 1), (41, 0, 1), (41, 1, 1), (40, 1, 1)])]
    el = f"{9001:8d}{9:8d}" + "".join(f"{n0 + i + 1:8d}" for i in range(8))
    return m.replace("*ELEMENT_SOLID\n", "\n".join(extra) + "\n*ELEMENT_SOLID\n" + el + "\n", 1)


def test_a115():
    print("[A115] KMM 결정적 실패(표식 '(종료 코드 1)'·'(종료 코드 3)')는 러너가 재시도하지 않는다 — 모르는 종료 코드 1 은 예전처럼 재시도")
    # (0) 표식 판정 — 종료 코드와 표식 숫자가 같고 출력 끝에 있을 때만
    try:
        from Runner.CumulativeScenarioRunner import kmm_deterministic_failure as kdf
    except ImportError:
        kdf = None
    msg = "Start\n🔴 [THERMAL_LOAD] 열물성이 빠진 파트가 있다\n   PID 2: 열물성 없음\n   Materials 줄을 넣을 것 (종료 코드 1)\n"
    got = [kdf(1, msg), kdf(3, msg), kdf(1, msg + "a\nb\nc\n"), kdf(1, msg, "Traceback (most recent call last):\n"),
           kdf(-9, msg), kdf(1, "Invalid mode\n")] if kdf else []
    check("(0) 표식 판정: 종료 코드 1 + 끝 줄 '(종료 코드 1)' → 까닭(🔴 첫 줄 … 표식 줄), 숫자 다름·표식이 끝에 없음·traceback·신호·표식 없음 → None",
          bool(got) and "🔴" in str(got[0]) and "(종료 코드 1)" in str(got[0]) and got[1:] == [None] * 5, str(got))
    # (1) 실제 KMM — ICPower 열해석(pass1)에서 칩(PID 2) 열물성이 없다(미룬 일 A39) → KMM 종료 코드 1 + 🔴 … (종료 코드 1)
    kmm, calls = fake_kmm("a39")
    th = dict(t1.IC_TH, materials={"1": t1.IC_TH["materials"]["1"]})
    rc, R = chain("z1_a115_ic", ("THERM",), thermal=th, kmm=kmm)
    with t1.captured() as cap:
        ok = R.run_all()
    rec = next(iter(t1.runs_of(rc).values()), {})
    check("(1) ICPower 열물성 없음(KMM 종료 코드 1·표식) → KMM 1 번만(예전 3 번 — 재시도 둘)·실패·로그 '결정적 실패'",
          ok is False and n_calls(calls) == 1 and rec.get("status") == "failed" and "결정적 실패" in cap.text(),
          f"ok={ok} calls={n_calls(calls)} rec={rec} " + cap.text("ERROR")[-500:])
    check("  실패 기록 error 에 KMM 이 남긴 까닭(종료 코드 1 표식 줄)", "종료 코드 1" in str(rec.get("error", "")), str(rec))

    # (2) 실제 KMM — DROP 단계 입력 덱에 *PART 없는 PID 9 요소 → KMM 요소 소실 종료 코드 3 + '(종료 코드 3)'
    kmm, calls = fake_kmm("loss")
    rc, R = chain("z1_a115_loss", ("DROP",), kmm=kmm, model=lossy_model())
    with t1.captured() as cap:
        ok = R.run_all()
    rec = next(iter(t1.runs_of(rc).values()), {})
    check("(2) 요소 소실(KMM 종료 코드 3·표식) → KMM 1 번만(예전 3 번)·실패", ok is False and n_calls(calls) == 1
          and rec.get("status") == "failed" and "종료 코드 3" in str(rec.get("error", "")),
          f"ok={ok} calls={n_calls(calls)} rec={rec} " + cap.text("ERROR")[-400:])

    # (3) 가짜 KMM — 표식 없는 종료 코드 1(예외 traceback) → 예전처럼 재시도(1 + 2 번)
    kmm, calls = fake_kmm("tb", fail_on="step", rc=1, stdout="Start\nImport Option\n",
                          stderr="Traceback (most recent call last):\n  File \"x\", line 1\nMemoryError\n")
    rc, R = chain("z1_a115_tb", ("DROP",), kmm=kmm)
    with t1.captured() as cap:
        ok = R.run_all()
    check("(3) 표식 없는 종료 코드 1(traceback·MemoryError) → 예전처럼 재시도 — KMM 3 번", ok is False and n_calls(calls) == 3,
          f"ok={ok} calls={n_calls(calls)} " + cap.text("ERROR")[-300:])
    kmm, calls = fake_kmm("tb2", fail_on="step", rc=1,
                          stdout="🔴 [THERMAL_LOAD] 시험 (종료 코드 1)\n",
                          stderr="Traceback (most recent call last):\n  File \"x\", line 1\nOSError: boom\n")
    rc, R = chain("z1_a115_tb2", ("DROP",), kmm=kmm)
    with t1.captured():
        ok = R.run_all()
    check("  표식이 있어도 traceback 이 붙으면 모르는 실패 — 재시도(KMM 3 번)", ok is False and n_calls(calls) == 3,
          f"ok={ok} calls={n_calls(calls)}")

    # (4) 가짜 KMM — 표식이 있지만 OS 오류([Errno 5] — NFS 순간 오류일 수 있다) → 재시도
    kmm, calls = fake_kmm("errno", fail_on="step", rc=1,
                          stdout="🔴 [EndTimeTable] 표를 읽지 못했다 — [Errno 5] Input/output error: 't.csv' (종료 코드 1)\n")
    rc, R = chain("z1_a115_errno", ("DROP",), kmm=kmm)
    with t1.captured():
        ok = R.run_all()
    check("(4) 표식 + OS 오류([Errno 5]) → 순간 오류일 수 있어 예전처럼 재시도(KMM 3 번)", ok is False and n_calls(calls) == 3,
          f"ok={ok} calls={n_calls(calls)}")

    # (5) 가짜 KMM — 종료 코드와 표식 숫자가 다르다(종료 코드 1 인데 '(종료 코드 3)') → 모르는 실패, 재시도
    kmm, calls = fake_kmm("mismatch", fail_on="step", rc=1, stdout="   출력 .k 를 해석에 쓰지 말 것 (종료 코드 3)\n")
    rc, R = chain("z1_a115_mis", ("DROP",), kmm=kmm)
    with t1.captured():
        ok = R.run_all()
    check("(5) 종료 코드 1 인데 표식은 '(종료 코드 3)' → 재시도(KMM 3 번)", ok is False and n_calls(calls) == 3,
          f"ok={ok} calls={n_calls(calls)}")

    # (6) DROP→DROP, strict_accumulation — 단계 1 의 DYNAIN_TO_INITIAL(KMM)이 표식과 함께 종료 코드 1 → 예전엔 단계 1 을 통째로
    #     두 번 더(KMM·LS-DYNA·DTI) 돌렸다 → 한 번
    dti_msg = "🔴 DYNAIN_TO_INITIAL: 앞 단계 충격이 시편을 바꿨다(시험) — 바뀐 시편은 다음 단계로 이어 갈 수 없다 (종료 코드 1)\n"
    kmm, calls = fake_kmm("dti", fail_on="dti", rc=1, stdout=dti_msg)
    rc, R = chain("z1_a115_dti", ("DROP", "DROP"), kmm=kmm, env_extra={"strict_accumulation": True})
    n0 = t1.dyna_calls()
    with t1.captured() as cap:
        ok = R.run_all()
    rec = t1.runs_of(rc).get(t1.alias_of(rc, 1, 1), {})
    check("(6) strict_accumulation + DTI(KMM) 결정적 실패 → 단계 1 한 번만(LS-DYNA 1·DTI 1, 예전 3·3)·실패",
          ok is False and t1.dyna_calls() - n0 == 1 and n_calls(calls, "dti") == 1 and rec.get("status") == "failed",
          f"ok={ok} dyna+{t1.dyna_calls() - n0} dti={n_calls(calls, 'dti')} rec={rec} " + cap.text("ERROR")[-300:])
    kmm, calls = fake_kmm("dti_ns", fail_on="dti", rc=1, stdout=dti_msg)
    rc, R = chain("z1_a115_dtins", ("DROP", "DROP"), kmm=kmm)
    with t1.captured():
        ok = R.run_all()
    recs = [t1.runs_of(rc).get(t1.alias_of(rc, 1, s), {}) for s in (1, 2)]
    check("  strict 아니면 예전 그대로 — 단계 1 completed + degraded, 단계 2 는 원본 모델로(degraded_input)",
          ok is True and recs[0].get("status") == "completed" and "DYNAIN_TO_INITIAL" in str(recs[0].get("degraded", ""))
          and recs[1].get("status") == "completed" and "degraded_input" in recs[1], f"ok={ok} {recs}")


# ── [A111] THERM + part_doe + angle_source — 파트 이동 표의 DOE 번호 ─────────────────
PART_DOE = {"apply_step": 2, "sampling": {"method": "explicit"},
            "cases": [{"name": "MA", "moves": [{"pid": 2, "dx": 1.5}]}, {"name": "MB", "moves": [{"pid": 2, "dx": -2.5}]}]}


def test_a111():
    print("[A111] THERM + part_doe + angle_source — 파트 이동 표(doe_part_moves)가 실제 DOE(조건 × 이동 × 각도) 번호를 따른다")
    # GOLDEN — 각도축이 없으면(조건 × 이동만) runner_config 가 바꾸기 전과 같다
    tmp = new_tmp("z1_a111g_")
    user = t1.therm_user(tmp, ["HOT", "COLD"], seq=("THERM", "DROP"))
    user["scenarios"][0]["part_doe"] = PART_DOE
    _rc, _out, text = t1.designer_prepare(tmp, user)
    golden("a111_no_angles_rc", text, "THERM+DROP + part_doe, 각도축 없음 — runner_config 바이트 그대로", tmp)
    if PRINT_GOLDEN:
        return

    tmp = new_tmp("z1_a111_")
    user = t1.therm_user(tmp, ["HOT", "COLD"], seq=("THERM", "DROP"), angles=3)
    user["scenarios"][0]["part_doe"] = PART_DOE
    rc, out, text = t1.designer_prepare(tmp, user)
    sc = rc["scenario"]
    n = int(sc["doe_count"])
    moves = sc.get("doe_part_moves", {})
    want = {str(d): sc["doe_angles"][str(d)]["2"]["angle_name"].split("__")[1] for d in range(1, n + 1)}
    got = {d: ((moves.get(d) or {}).get("2") or {}).get("move_name") for d in want}
    check("조건 2 × 이동 2 × 각도 3 = DOE 12 — DOE 마다 이동이 있고, 그 이름이 그 DOE 단계 이름의 이동(조건__이동__각도)과 같다"
          "(예전엔 DOE 1~4 에만 조건 단위 번호로 들어가 어긋났다)", n == 12 and got == want, f"n={n} got={got} want={want}")
    files = t1.runner_step_configs(rc, structural=False)
    dx = {"MA": "1.5", "MB": "-2.5"}
    tr = {d: (t1.kv(files.get(f"DOE{int(d):03d}_S002", ""), "Translate") or "") for d in want}
    check("  러너 DROP 단계(apply_step 2) 스텝 설정의 Translate 줄 = 그 DOE 이동 값(PID 2 dx)",
          all(tr[d] == f"2,{dx[want[d]]},0.0,0.0" for d in want), str(tr))


# ── [A112] VIBRATION 이 THERM 뒤 — 넘겨받은 열하중 정리·VibrationSet.json scenario_mode ──────────
VIB_BODY = ("Direction,Z\nLoadType,Force\nRelativeMode,Explicit\nLoadCurve\n0.0,0.0\n0.0005,500.0\n0.001,0.0\nEndLoadCurve\n"
            "PartFactors\n1,1.0\n2,0.5\nEndPartFactors\n")
UNI = "ThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,-40\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"


def vib_opt(model, header=""):
    return f"*Inputfile\n{model}\n{header}*Mode\nVIBRATION_LOAD,1\n**VibrationLoad,1\n{VIB_BODY}**EndVibrationLoad\n*End\n"


def kmm_again(d, opt, name="opt2.txt"):
    """같은 작업 폴더에서 KMM 을 한 번 더(앞 단계 출력 덱을 입력으로) → (종료 코드, 로그)."""
    (Path(d) / name).write_text(opt)
    r = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), name], cwd=d, capture_output=True, text=True, timeout=900)
    return r.returncode, r.stdout + r.stderr


def read(p):
    p = Path(p)
    return p.read_text(errors="replace") if p.exists() else ""


def test_a112():
    print("[A112] VIBRATION 이 THERM 뒤 — 넘겨받은 열하중(*LOAD_THERMAL_*·램프 곡선)을 정리, VibrationSet.json scenario_mode VibrationLoad")
    # GOLDEN — 열하중이 없는 덱의 VIB 덱은 바꾸기 전과 같다
    d, rc, log = t1.kmm("z1_a112g", vib_opt("model.k"), model=t1.model_stack())
    golden("a112_vib_plain", read(Path(d) / "model_vib.k"), "열하중 없는 덱 → VIB 덱 = 바꾸기 전과 바이트 같음")
    if PRINT_GOLDEN:
        return

    # (1) THERM(UniformChamber) 덱 → VIB
    d, rc0, _ = t1.kmm("z1_a112_u", t1.therm_opt(UNI), model=t1.model_stack())
    rc, log = kmm_again(d, vib_opt("model_therm.k"))
    t = read(Path(d) / "model_therm_vib.k")
    c = t1.cards(t)
    check("(1) THERM(UniformChamber) 덱 → VIB: *LOAD_THERMAL_VARIABLE 0(예전 1 — 진동 단계 t=0 부터 온도 램프가 다시 돌았다)·램프 곡선 "
          "없음·CTE 카드 그대로·정리 한 줄",
          rc0 == 0 and rc == 0 and c.get("LOAD_THERMAL_VARIABLE", 0) == 0 and "ThermLoad_temp_curve" not in t
          and "VibLoad_Z_curve" in t and c.get("MAT_ADD_THERMAL_EXPANSION", 0) == 2 and "VIBRATION_LOAD" in log
          and "열하중 제거" in log, f"rc={rc0}/{rc} {c} " + log[-500:])

    # (2) ICPower pass2(구조) 덱 → VIB — 온도 파일 하중 *LOAD_THERMAL_D3PLOT(데이터 카드 없음)
    p2 = "ThermalType,ICPower\nPhase,structural\nUnitSystem,SI\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n"
    d, rc0, _ = t1.kmm("z1_a112_p2", t1.therm_opt(p2), model=t1.model_stack())
    c0 = t1.cards(read(Path(d) / "model_therm.k"))
    rc, log = kmm_again(d, vib_opt("model_therm.k"))
    c = t1.cards(read(Path(d) / "model_therm_vib.k"))
    check("(2) ICPower pass2 덱(*LOAD_THERMAL_D3PLOT 1) → VIB: 0 (예전 1 — 진동 실행 줄엔 온도 파일 T= 가 없다)",
          rc0 == 0 and rc == 0 and c0.get("LOAD_THERMAL_D3PLOT") == 1 and c.get("LOAD_THERMAL_D3PLOT", 0) == 0,
          f"{c0.get('LOAD_THERMAL_D3PLOT')} → {c.get('LOAD_THERMAL_D3PLOT')} " + log[-300:])

    # (3) 입력 덱의 사용자 *LOAD_THERMAL_VARIABLE(KMM 램프 곡선 아님)은 그대로 두고 알린다
    user_lt = t1.model_stack().replace("*END\n", "*DEFINE_CURVE\n" + t1.f10(77) + f"{0.0:>20}{1.0:>20}\n{1.0:>20}{1.0:>20}\n"
                                       + "*LOAD_THERMAL_VARIABLE\n" + t1.f10(0, 0, 0) + t1.f10("1.0", "20.0", 77) + "*END\n")
    d, rc, log = t1.kmm("z1_a112_user", vib_opt("model.k"), model=user_lt)
    c = t1.cards(read(Path(d) / "model_vib.k"))
    check("(3) 사용자 *LOAD_THERMAL_VARIABLE(곡선 77)은 지우지 않는다(예전처럼 1) + ⚠️ 한 줄(진동에도 그 온도 하중이 걸린다)",
          rc == 0 and c.get("LOAD_THERMAL_VARIABLE") == 1 and "⚠️" in log and "LOAD_THERMAL_VARIABLE" in log, f"rc={rc} {c} " + log[-400:])

    # (4) RunDirectoryMode 산출 메타 VibrationSet.json — scenario_mode
    d, rc, log = t1.kmm("z1_a112_meta", vib_opt("model.k", "*RunDirectoryMode,True,out\n"), model=t1.model_stack())
    js = sorted(Path(d).glob("out/Run_*/VibrationSet.json"))
    m = json.loads(js[0].read_text()) if js else {}
    check("(4) VibrationSet.json scenario_mode = VibrationLoad (예전 자리표시 '%DROP%')",
          rc == 0 and m.get("scenario_mode") == "VibrationLoad", f"rc={rc} {m.get('scenario_mode')} {[p.name for p in js]}")


# ── [A113] THERMAL_LOAD 하위 블록의 잘못된 줄 — 줄 번호와 함께 ⚠️ ─────────────────────────
def line_no(opt, text):
    """옵션 글에서 그 줄(앞뒤 공백 무시)이 처음 나오는 줄 번호(1 부터)."""
    return next(i + 1 for i, ln in enumerate(opt.splitlines()) if ln.strip() == text)


def warned(log, block, text, n):
    """그 블록의 ⚠️ 한 줄에 원문 줄 글과 'opt.txt N번째 줄'이 함께 있나."""
    return any("⚠️" in ln and block in ln and text in ln and f"opt.txt {n}번째 줄" in ln for ln in log.splitlines())


def test_a113():
    print("[A113] THERMAL_LOAD HeatSources·PartCTE·TempCurve·Materials 의 읽지 못한 줄 — 말없이 버리던 것을 옵션 파일 줄 번호와 함께 ⚠️")
    ic = (t1.IC1_HEAD + "Materials\n" + "".join(v + "\n" for v in t1.MAT_FULL.values()) + "2,2330,700\nEndMaterials\n"
          + "HeatSources\n2,2.0,1.0\n1,3.0\n3,abc,1.0\nEndHeatSources\n")
    opt = t1.therm_opt(ic)
    d, rc, log = t1.kmm("z1_a113_ic", opt)
    deck = read(Path(d) / "model_therm.k")
    check("(1) HeatSources 칸 모자람(1,3.0)·숫자 아님(3,abc,1.0) → 줄마다 ⚠️ + 그 줄 번호(예전엔 말없이 버려 발열원이 빠졌다)",
          rc == 0 and warned(log, "HeatSources", "1,3.0", line_no(opt, "1,3.0"))
          and warned(log, "HeatSources", "3,abc,1.0", line_no(opt, "3,abc,1.0")), f"rc={rc} " + log[-700:])
    check("  읽은 발열원(2,2.0,1.0)은 그대로 — 덱의 *LOAD_HEAT_GENERATION_SET_SOLID 1 장",
          t1.cards(deck).get("LOAD_HEAT_GENERATION_SET_SOLID", 0) == 1, str(t1.cards(deck)))
    check("  Materials 의 읽지 못한 줄(2,2330,700)도 줄 번호 — 예전 알림(T1 A39)에 번호를 붙인다",
          warned(log, "Materials", "2,2330,700", line_no(opt, "2,2330,700")), log[-500:])

    uni = (UNI + "PartCTE\n1,2.0e-05\n2\nx,1e-05\nEndPartCTE\nTFinal,0.004\nTempCurve\n0.0,0.0\n0.002\n0.002,1.0\nq,1\n"
           "0.004,1.0\nEndTempCurve\n")
    opt = t1.therm_opt(uni)
    d, rc, log = t1.kmm("z1_a113_uni", opt)
    js = Path(d) / "model_therm.json"
    th = (json.loads(js.read_text()) if js.exists() else {}).get("thermal") or {}
    check("(2) PartCTE 칸 모자람(2)·숫자 아님(x,1e-05) → ⚠️ + 줄 번호, 그 파트는 DefaultCTE(예전엔 말없이)",
          rc == 0 and warned(log, "PartCTE", "x,1e-05", line_no(opt, "x,1e-05"))
          and any("⚠️" in ln and "PartCTE" in ln and f"opt.txt {line_no(opt, '2')}번째 줄" in ln for ln in log.splitlines())
          and th.get("part_cte_1_K", {}).get("1") == 2e-05 and th.get("part_cte_1_K", {}).get("2") == 1.8e-05,
          f"rc={rc} {th.get('part_cte_1_K')} " + log[-600:])
    check("(3) TempCurve 칸 모자람(0.002)·숫자 아님(q,1) → ⚠️ + 줄 번호, 읽은 점 셋은 그대로",
          warned(log, "TempCurve", "q,1", line_no(opt, "q,1"))
          and any("⚠️" in ln and "TempCurve" in ln and f"opt.txt {line_no(opt, '0.002')}번째 줄" in ln for ln in log.splitlines())
          and th.get("temp_curve") == [[0.0, 0.0], [0.002, 1.0], [0.004, 1.0]], f"{th.get('temp_curve')} " + log[-600:])


# ── [A114] 열 키 작은 셋 ───────────────────────────────────────────────────────
def therm_steps(tag, seq, thermal=None, sim_extra=None, step_params=None, conds=("C",)):
    """시나리오 → prepare → 러너 스텝 설정 글(ICPower 는 pass2 판 .p2 도) → (스텝 설정 사전, prepare 화면 출력)."""
    tmp = new_tmp(f"{tag}_")
    Path(tmp, "model.k").write_text(t1.model_stack())
    user = t1.therm_user(tmp, list(conds), seq=seq, thermal=thermal, step_params=step_params)
    user["simulation_params"].update(dict(t1.DROP_SIM, **(sim_extra or {})))
    rc, out, _ = t1.designer_prepare(tmp, user)
    return t1.runner_step_configs(rc), out


def test_a114a():
    print("[A114a] thermal_carry 를 스텝마다 — cumulative.step_params.<n>.thermal_carry > simulation_params.thermal_carry, 충격 단계에도")
    st, out = therm_steps("z1_a114a1", ("THERM", "DROP", "DROP"), sim_extra={"thermal_carry": "hold_temperature"},
                          step_params={"3": {"thermal_carry": "stress_only"}})
    got = [t1.kv(st[f"DOE001_S00{s}"], "ThermalCarry") for s in (2, 3)]
    check("(1) 전역 hold_temperature + 스텝 3 stress_only → 스텝 2 hold_temperature·스텝 3 stress_only (예전엔 둘 다 전역 값)",
          got == ["hold_temperature", "stress_only"], str(got))
    st, out = therm_steps("z1_a114a2", ("THERM", "DROP", "DROP"), step_params={"2": {"thermal_carry": "hold_temperature"}})
    got = [t1.kv(st[f"DOE001_S00{s}"], "ThermalCarry") for s in (2, 3)]
    check("(2) 스텝 2 만 hold_temperature(전역 없음) → 스텝 2 줄·스텝 3 줄 없음(KMM 기본 stress_only)", got == ["hold_temperature", None],
          str(got))
    st, out = therm_steps("z1_a114a3", ("THERM", "IMPACT"), sim_extra={"thermal_carry": "hold_temperature"})
    check("(3) THERM 뒤 충격(IMPACT) 단계도 thermal_carry 를 받는다 — 도움말·매뉴얼대로(예전엔 IMPACT 스텝 설정에 줄이 없어 늘 stress_only)",
          t1.kv(st["DOE001_S002"], "ThermalCarry") == "hold_temperature", st["DOE001_S002"][-400:])
    st, out = therm_steps("z1_a114a4", ("THERM", "IMPACT"))
    check("  thermal_carry 가 없으면 IMPACT 스텝 설정에 줄이 없다(예전 그대로)", "ThermalCarry" not in st["DOE001_S002"],
          st["DOE001_S002"][-300:])
    st, out = therm_steps("z1_a114a5", ("THERM", "DROP"), step_params={"1": {"thermal_carry": "hold_temperature"}})
    check("(4) 낙하·충격이 아닌 스텝(THERM)의 thermal_carry → prepare ⚠️(쓰지 않는다), 스텝 설정은 그대로",
          "⚠️" in out and "thermal_carry" in out and "ThermalCarry" not in st["DOE001_S001"] + st["DOE001_S002"], out[-500:])


def cte_rows(text):
    """*MAT_ADD_THERMAL_EXPANSION 블록마다 (PID, MULT)."""
    out, cur = [], False
    for ln in text.splitlines():
        if ln.startswith("*"):
            cur = ln.strip().upper() == "*MAT_ADD_THERMAL_EXPANSION"
            continue
        if cur and ln.strip() and not ln.startswith("$"):
            f = ln.split(",") if "," in ln else [ln[i:i + 10] for i in range(0, 30, 10)]
            out.append((int(float(f[0])), float(f[2])))
            cur = False
    return out


def test_a114b():
    print("[A114b] THERM 뒤 THERM 의 CTE 가 다르면 — 앞 단계 CTE 카드(원문으로 넘어온 KMM 카드)를 이 단계 값으로 바꾼다(예전엔 PID 마다 두 장)")
    uni1 = UNI   # DefaultCTE 1.8e-05
    uni_same = UNI
    # GOLDEN — CTE 가 같은 THERM→THERM 덱은 바꾸기 전과 같다(같은 카드는 예전에도 하나로 썼다)
    d, rc0, _ = t1.kmm("z1_a114bg", t1.therm_opt(uni1), model=t1.model_stack())
    rc, log = kmm_again(d, t1.therm_opt(uni_same).replace("model.k", "model_therm.k"))
    golden("a114b_same_cte", read(Path(d) / "model_therm_therm.k"), "CTE 같은 THERM→THERM 덱 = 바꾸기 전과 바이트 같음")
    if PRINT_GOLDEN:
        return
    uni2 = UNI.replace("DefaultCTE,1.8e-05", "DefaultCTE,2.3e-05") + "PartCTE\n1,3.0e-05\nEndPartCTE\n"
    d, rc0, _ = t1.kmm("z1_a114b", t1.therm_opt(uni1), model=t1.model_stack())
    rc, log = kmm_again(d, t1.therm_opt(uni2).replace("model.k", "model_therm.k"))
    rows = cte_rows(read(Path(d) / "model_therm_therm.k"))
    check("(1) THERM(CTE 1.8e-5)→THERM(파트 1 3.0e-5·기본 2.3e-5): PID 마다 CTE 카드 한 장·새 값(예전엔 앞 단계 카드와 두 장)",
          rc0 == 0 and rc == 0 and sorted(rows) == [(1, 3.0e-05), (2, 2.3e-05)] and "CTE" in log, f"{rows} " + log[-400:])
    # THERM → DROP → THERM — 낙하 덱을 지나온(원문 그대로) 앞 THERM 카드도
    drop = ("*Inputfile\nmodel_therm.k\n*Mode\nDROP_ATTITUDE,1\n**DropAttitude,1\nEulerRolling,0\nEulerPitching,0\nEulerYawing,0\n"
            "Height,50\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\nInitialAngularVelocityX,0\n"
            "InitialAngularVelocityY,0\nInitialAngularVelocityZ,0\nOffsetDistance,0.05\nDensity,1.9e-09\nYoungsModulus,24000.0\n"
            "PoissonRatio,0.15\ntFinal,0.001\ndt,0.0001\n**EndDropAttitude\n*End\n")
    d, rc0, _ = t1.kmm("z1_a114b_d", t1.therm_opt(uni1), model=t1.model_stack())
    rc1, _ = kmm_again(d, drop)
    rc2, log = kmm_again(d, t1.therm_opt(uni2).replace("model.k", "model_therm_drop.k"), name="opt3.txt")
    rows = cte_rows(read(Path(d) / "model_therm_drop_therm.k"))
    check("(2) THERM→DROP→THERM(다른 CTE): 낙하 덱을 지나온 앞 CTE 카드도 바꾼다 — PID 마다 한 장",
          (rc0, rc1, rc2) == (0, 0, 0) and sorted(rows) == [(1, 3.0e-05), (2, 2.3e-05), (3, 2.3e-05)],   # 3 = 낙하 바닥판
          f"rc={rc0}/{rc1}/{rc2} {rows} " + log[-300:])
    # 사용자 원문 CTE 카드(KMM 꼴이 아닌 3 칸) — 예전처럼 두고 알린다
    user = t1.model_stack().replace("*END\n", "*MAT_ADD_THERMAL_EXPANSION\n" + t1.f10(1, 0, "1.1e-05") + "*END\n")
    d, rc, log = t1.kmm("z1_a114b_u", t1.therm_opt(uni2), model=user)
    rows = cte_rows(read(Path(d) / "model_therm.k"))
    check("(3) 입력 덱의 사용자 CTE 카드(PID 1, KMM 꼴 아님)는 예전처럼 그대로(두 장) + ⚠️(겹친다 — 덱 확인)",
          rc == 0 and sorted(rows) == [(1, 1.1e-05), (1, 3.0e-05), (2, 2.3e-05)] and "⚠️" in log
          and "MAT_ADD_THERMAL_EXPANSION" in log, f"{rows} " + log[-400:])


def test_a114c():
    print("[A114c] thermal.dynamic_relaxation 이 THERM 스텝 DTMIN 자동값 0.01 을 켠다 — DROP 의 DR 게이팅과 같게(명시 dtmin 이 앞선다)")
    base = {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": 85, "ramp_time_s": 0.002}
    st, _ = therm_steps("z1_a114c1", ("THERM", "DROP"), thermal=dict(base, dynamic_relaxation=True))
    check("(1) thermal.dynamic_relaxation true → THERM 스텝 설정 DTMIN,0.01 (예전엔 없음 — 전역 dynamic_relaxation 만 켰다)",
          t1.kv(st["DOE001_S001"], "DTMIN") == "0.01" and t1.kv(st["DOE001_S001"], "DynainDynamicRelaxation") == "True",
          st["DOE001_S001"][-400:])
    st, _ = therm_steps("z1_a114c2", ("THERM", "DROP"), thermal=dict(base, dynamic_relaxation=True, dtmin=0.05))
    check("  명시 thermal.dtmin 0.05 가 앞선다", t1.kv(st["DOE001_S001"], "DTMIN") == "0.05", st["DOE001_S001"][-300:])
    st, _ = therm_steps("z1_a114c3", ("THERM", "DROP"), thermal=dict(base))
    check("  DR 이 없으면 DTMIN 줄 없음(예전 그대로)", t1.kv(st["DOE001_S001"], "DTMIN") is None, st["DOE001_S001"][-300:])
    st, _ = therm_steps("z1_a114c4", ("THERM", "DROP"), thermal=dict(base), sim_extra={"dynamic_relaxation": True})
    check("  전역 dynamic_relaxation 만 → 예전처럼 THERM DTMIN 0.01·DR 줄 없음", t1.kv(st["DOE001_S001"], "DTMIN") == "0.01"
          and "DynainDynamicRelaxation" not in st["DOE001_S001"], st["DOE001_S001"][-300:])
    ic = dict(t1.IC_TH, dynamic_relaxation=True)
    st, _ = therm_steps("z1_a114c5", ("THERM", "DROP"), thermal=ic)
    check("(2) ICPower: 열해석 pass1 은 DTMIN 없음(예전 규칙), 구조 pass2 판은 DTMIN 0.01",
          t1.kv(st["DOE001_S001"], "DTMIN") is None and t1.kv(st["DOE001_S001.p2"], "DTMIN") == "0.01",
          str({k: t1.kv(v, "DTMIN") for k, v in st.items()}))
    st, _ = therm_steps("z1_a114c6", ("THERM", "DROP"), thermal=dict(base),
                        step_params={"1": {"dynamic_relaxation": True}})
    check("  스텝(step_params)마다 준 dynamic_relaxation 도 그 스텝 DTMIN 을 켠다", t1.kv(st["DOE001_S001"], "DTMIN") == "0.01",
          st["DOE001_S001"][-300:])


# ── [A116] 진동 질량 — TRI6 셸 넓이를 꼭짓점 셋으로 ─────────────────────────────────
def shell_deck():
    """셸 셋, ton-mm-s — 파트 1 TRI6(꼭짓점 (0,0)(2,0)(0,2) 넓이 2), 파트 2 QUAD8(2×2 넓이 4), 파트 3 TRI3(넓이 2). 두께 0.5."""
    pts = {1: (0, 0), 2: (2, 0), 3: (0, 2), 4: (1, 0), 5: (1, 1), 6: (0, 1),                              # TRI6
           11: (10, 0), 12: (12, 0), 13: (12, 2), 14: (10, 2), 15: (11, 0), 16: (12, 1), 17: (11, 2), 18: (10, 1),   # QUAD8
           21: (20, 0), 22: (22, 0), 23: (20, 2)}                                                         # TRI3
    nodes = "*NODE\n" + "".join(f"{n:8d}{float(x):16.6f}{float(y):16.6f}{0.0:16.6f}\n" for n, (x, y) in pts.items())
    els = ("*ELEMENT_SHELL\n" + "".join(f"{v:8d}" for v in (1, 1, 1, 2, 3, 4, 5, 6, 0, 0)) + "\n"
           + "".join(f"{v:8d}" for v in (2, 2, 11, 12, 13, 14, 15, 16, 17, 18)) + "\n"
           + "".join(f"{v:8d}" for v in (3, 3, 21, 22, 23, 23)) + "\n")
    props = ("".join(f"*PART\nshell{p}\n" + t1.f10(p, p, 1) for p in (1, 2, 3))
             + "".join(f"*SECTION_SHELL\n" + t1.f10(p, el, 0.8333, 3) + t1.f10(0.5, 0.5, 0.5, 0.5) for p, el in ((1, 24), (2, 23), (3, 2)))
             + "*MAT_ELASTIC\n" + t1.f10(1, "7.85E-09", 210000, 0.3))
    return "*KEYWORD\n" + nodes + els + props + "*END\n"


def vib_volumes(log):
    """KMM VIBRATION_LOAD 로그의 'PID n: volume=…, mass=…' → {PID: (부피, 질량)}."""
    import re
    return {int(m.group(1)): (float(m.group(2)), float(m.group(3)))
            for m in re.finditer(r"PID (\d+): volume=([-0-9.e+]+), mass=([-0-9.e+]+)", log)}


def test_a116():
    print("[A116] 진동 질량 — TRI6 셸 넓이를 꼭짓점 셋으로(예전엔 앞 4 절점을 사각형으로 봐 가운데 절점이 꼭짓점으로 들어갔다)")
    opt = ("*Inputfile\nmodel.k\n*Mode\nVIBRATION_LOAD,1\n**VibrationLoad,1\nDirection,Z\nLoadType,Force\nRelativeMode,Explicit\n"
           "LoadCurve\n0.0,0.0\n0.001,100.0\nEndLoadCurve\nPartFactors\n1,1.0\n2,1.0\n3,1.0\nEndPartFactors\n**EndVibrationLoad\n*End\n")
    d, rc, log = t1.kmm("z1_a116", opt, model=shell_deck())
    v = vib_volumes(log)
    near = lambda a, b: abs(a - b) <= 1e-9 * max(1.0, abs(b))
    check("(1) TRI6 셸(넓이 2·두께 0.5) 부피 1.0·질량 7.85e-9 (예전 1.5 — 앞 4 절점 사각형으로 넓이 3)",
          rc == 0 and 1 in v and near(v[1][0], 1.0) and near(v[1][1], 7.85e-9), f"rc={rc} {v} " + log[-400:])
    check("  QUAD8(꼭짓점 앞 4, 넓이 4) 부피 2.0·TRI3(넓이 2) 부피 1.0 — 예전 그대로",
          2 in v and 3 in v and near(v[2][0], 2.0) and near(v[3][0], 1.0), str(v))


# ── [A119] 진동 질량 — *ELEMENT_MASS_PART(_SET)·MAREA·빔 ──────────────────────────────
def mass_deck(extra=""):
    """솔리드(파트 1, 부피 1) + 셸(파트 2, 2×2·두께 0.5·MAREA 1e-9) + 빔(파트 3, 길이 2·ELFORM 1 사각 1×1 → 단면적 1), ton-mm-s
    밀도 7.85e-9. extra 는 *END 앞에 넣는 카드."""
    pts = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
    pts += [(0, 0, 5), (2, 0, 5), (2, 2, 5), (0, 2, 5)] + [(0, 0, 10), (2, 0, 10), (0, 1, 10)]
    nodes = "*NODE\n" + "".join(f"{i + 1:8d}{float(x):16.6f}{float(y):16.6f}{float(z):16.6f}\n" for i, (x, y, z) in enumerate(pts))
    els = ("*ELEMENT_SOLID\n" + "".join(f"{v:8d}" for v in (1, 1, 1, 2, 3, 4, 5, 6, 7, 8)) + "\n"
           + "*ELEMENT_SHELL\n" + "".join(f"{v:8d}" for v in (2, 2, 9, 10, 11, 12)) + "\n"
           + "*ELEMENT_BEAM\n" + "".join(f"{v:8d}" for v in (3, 3, 13, 14, 15)) + "\n")
    props = ("*PART\nsolid\n" + t1.f10(1, 1, 1) + "*PART\nshell\n" + t1.f10(2, 2, 1) + "*PART\nbeam\n" + t1.f10(3, 3, 1)
             + "*SECTION_SOLID\n" + t1.f10(1, 1)
             + "*SECTION_SHELL\n" + t1.f10(2, 2, 0.8333, 3) + t1.f10(0.5, 0.5, 0.5, 0.5, 0.0, "1.0e-9")
             + "*SECTION_BEAM\n" + t1.f10(3, 1, 1.0, 2, 0) + t1.f10(1.0, 1.0, 1.0, 1.0, 0.0, 0.0)
             + "*MAT_ELASTIC\n" + t1.f10(1, "7.85E-09", 210000, 0.3))
    return "*KEYWORD\n" + nodes + els + props + extra + "*END\n"


def test_a119():
    print("[A119] 진동 질량에 *ELEMENT_MASS_PART(_SET)·셸 MAREA·빔 — KooRigidBodyProperties 와 같은 규칙(예전엔 세지 않았다)")
    opt = ("*Inputfile\nmodel.k\n*Mode\nVIBRATION_LOAD,1\n**VibrationLoad,1\nDirection,Z\nLoadType,Force\nRelativeMode,Explicit\n"
           "LoadCurve\n0.0,0.0\n0.001,100.0\nEndLoadCurve\nPartFactors\n1,1.0\n2,1.0\n3,1.0\nEndPartFactors\n**EndVibrationLoad\n*End\n")
    near = lambda a, b: abs(a - b) <= 1e-4 * abs(b)   # 로그 'mass=' 는 유효 숫자 다섯(.4e)
    mp = ("*ELEMENT_MASS_PART\n" + f"{1:8d}{2.0e-9:16.6e}{0.0:16.6e}{0:8d}\n"
          + "*SET_PART_LIST\n" + t1.f10(1) + t1.f10(1, 2)
          + "*ELEMENT_MASS_PART_SET\n" + f"{1:8d}{1.0e-8:16.6e}{0.0:16.6e}{0:8d}{0:8d}\n")
    d, rc, log = t1.kmm("z1_a119", opt, model=mass_deck(mp))
    v = vib_volumes(log)
    check("(1) 파트 1(솔리드 7.85e-9) + *ELEMENT_MASS_PART 2e-9 + _SET 1e-8 의 넓이·부피 몫 1/5 → 1.185e-8 (예전 7.85e-9)",
          rc == 0 and 1 in v and near(v[1][1], 1.185e-8), f"rc={rc} {v} " + log[-500:])
    check("  파트 2(셸 1.57e-8) + MAREA 1e-9 × 넓이 4 + _SET 몫 4/5(8e-9) → 2.77e-8 (예전 1.57e-8)",
          2 in v and near(v[2][1], 2.77e-8), str(v))
    check("  파트 3(빔 단면적 1 × 길이 2 × 밀도) → 질량 1.57e-8 (예전 0 — Force SF 0 으로 하중이 빠졌다), 부피는 예전처럼 빔을 빼고 0",
          3 in v and near(v[3][1], 1.57e-8) and v[3][0] == 0.0, str(v))
    sf3 = [ln for ln in log.splitlines() if "PSID=" in ln and "(PID=3)" in ln]
    check("  파트 3 SF = 1 ÷ 질량(예전 0)", bool(sf3) and "SF=0.0000e+00" not in sf3[0], str(sf3))
    fin = "*ELEMENT_MASS_PART\n" + f"{1:8d}{0.0:16.6e}{1.0e-8:16.6e}{0:8d}\n"
    d, rc, log = t1.kmm("z1_a119f", opt, model=mass_deck(fin))
    v = vib_volumes(log)
    check("(2) FINMASS 1e-8(파트 1) → 그 파트 질량 1e-8 (더할 질량 = FINMASS − 요소 질량)", rc == 0 and 1 in v and near(v[1][1], 1.0e-8),
          f"rc={rc} {v} " + log[-300:])
    mwd = ("*SET_PART_LIST\n" + t1.f10(1) + t1.f10(1, 2)
           + "*ELEMENT_MASS_PART_SET\n" + f"{1:8d}{1.0e-8:16.6e}{0.0:16.6e}{0:8d}{1:8d}\n")
    d, rc, log = t1.kmm("z1_a119m", opt, model=mass_deck(mwd))
    v = vib_volumes(log)
    e1, e2 = 7.85e-9, 1.57e-8 + 4e-9
    check("(3) _SET MWD 1 → 요소 질량 비례(파트 1 몫 e1/(e1+e2))", rc == 0 and 1 in v and near(v[1][1], e1 + 1e-8 * e1 / (e1 + e2))
          and near(v[2][1], e2 + 1e-8 * e2 / (e1 + e2)), f"rc={rc} {v}")


TESTS = {"A115": test_a115, "A111": test_a111, "A112": test_a112, "A113": test_a113,
         "A114A": test_a114a, "A114B": test_a114b, "A114C": test_a114c, "A116": test_a116, "A119": test_a119}


def main():
    want = [a.upper() for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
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
