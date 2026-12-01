# 전처리 미룬 일 묶음 C5(KooChainRun 남은 셋 — 결정적 실패 재시도·part_doe 열 스텝·제출 조절)를 가짜 실행 파일로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c5.py [A135 …]
      (인자를 주면 그 항목만. 실제 sbatch·squeue·scontrol·LS-DYNA 는 부르지 않는다 — LS-DYNA·KMM 은 가짜, 러너 정리 경로는 가짜
      pkill 만, Slurm 명령은 subprocess 가로채기)
      C5_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도).
      러너·Designer 도우미는 tests/test_pre_deferred_t1.py 것을 같은 나무로 쓴다.

  [A135] 러너의 KMM 판 어긋남 검사(_unread_table_keys — 스텝 설정에 EndTimeTable·RigidAngularVelocity 줄이 있는데 KMM 출력에 그
         [표식]이 없음 = 노드 KMM 이 v131 이하)는 같은 노드·같은 KMM 이면 다시 돌려도 같은데, 실패만 돌려줘 단계를 두 번 더 돌렸다
         → A115 의 KmmDeterministicError 길로 한 번만(실패 기록 error 에 까닭). 표식이 있는데 Run 폴더가 없는 것처럼 그 밖의 KMM
         뒤 실패는 예전처럼 재시도
  [A133] part_doe 의 apply_step(기본 1)이 낙하·충격이 아닌 스텝(THERM·VIBRATION·REMAP)이나 스텝 수 밖을 가리키면 러너가 이동을
         어느 스텝 설정에도 넣지 않는데(낙하·충격 스텝 설정만 넣고, 뒤 스텝은 앞 형상을 이어받는다) prepare 알림이 없었다 →
         prepare·validate-scenario 가 ⚠️ 한 줄(넣을 수 있는 스텝 번호). 멈추지 않는다 — 종료 코드·runner_config 그대로(GOLDEN)
  [A101] KooChainRun 의 sbatch 를 부르는 곳(11 — 누적 submit·batch·--sequential, rerun 기본·--sequential·large-scale, large-scale
         submit, 종합 리포트 잡, part_validation·drop_weight_impact submit, 러너 separate_job deep 잡, keeper)을 Runner/SlurmSubmit.py
         submit_sbatch 한 함수로. 키가 없으면 경로 15 곳(성공·실패·sbatch 없음 갈래 포함)의 부른 명령(인자·이름 붙은 인자·차례 —
         sinfo·scontrol·sacct·squeue 까지)·파일·화면·종료 코드가 바꾸기 전과 바이트 같다(GOLDEN), sbatch 가 모두 그 함수를 지난다
         (스택), 소스에 subprocess 로 sbatch 를 바로 부르는 곳이 없다(옛 단독 도구 SlurmSubmitter·DOEParallelOptimizer·
         DirectInputWorkflow 는 KooChainRun 이 부르지 않아 뺀다)
  [A101T] environment.submit_throttle {max_queued, interval_seconds, poll_seconds} — 가짜 큐·시계(squeue 는 내 잡 수, 잠마다 하나
         끝남)로: 끔(enabled false·{}·null)은 15 경로 GOLDEN 그대로, 켜면 sbatch 마다 바로 앞에 squeue·낸 순간 큐 < 상한·차례·인자·
         파일·종료 코드는 끔과 같다(잡 안 deep 잡은 조절 안 함), 간격만이면 squeue 없이 sbatch 사이 잠, 기다리다 Ctrl-C 면 그 잡부터
         FAILED(짧은 까닭)·낸 것만 jobs.json·🔴 종료 1(submit·rerun·rerun --sequential, 리포트 잡은 내지 않음), squeue 실패는 ⚠️ 한
         번 뒤 상한 없이, 틀린 값은 submit·rerun(확인 묻기 전)·part_validation 이 sbatch 전에 ❌ 종료 1, 모르는 키 ⚠️, prepare 는
         켠 설정 한 줄·틀린 값 ❌ 뒤 종료 0, 함수(throttle=False·check=True·bytes)·설정 읽기

      --print-golden : GOLDEN 값을 뽑는다(바꾸기 전 나무 C5_ROOT=/data/koopark/Test_pre_deferred_20261128/c5_base_39eadfc 에서만
      뜻이 있다)
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("C5_ROOT"):
    os.environ["T1_ROOT"] = os.environ["C5_ROOT"]   # T1 도우미(러너·Designer·KMM 감싸개)도 같은 나무로
else:
    os.environ.pop("T1_ROOT", None)
CODE = Path(os.environ.get("C5_ROOT") or ROOT).resolve()   # 시험할 나무 (기본 = 이 파일이 든 나무)
PY = str(ROOT / "venv312" / "bin" / "python")
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_t1 as t1   # noqa: E402 — TMPDIR 검사·SLURM_JOB_ID 빼기·러너 도우미
import Runner  # noqa: E402 — 다른 시험 도우미가 ROOT 를 sys.path 앞에 넣어도 CODE 의 Runner 를 쓰게 묶는다
Runner.__path__ = [str(CODE / "Runner")]   # __init__.py 없는 이름공간 꾸러미

FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 바꾸기 전 나무(c5_base_39eadfc = A135 커밋, Designer·제출 코드는 60aff3f 와 같다)에서 --print-golden 으로 뽑은 sha256
    "a133_therm_drop_rc": "6a6493ecdd6627e9d0f11a0892199a16264ab22c484bcb6432dd2464d6776f97",
    # A101 — 키 없음: 경로마다 부른 명령(인자·이름 붙은 인자·차례)·파일·화면·종료 코드
    "a101_submit": "4ff6036cbc278fe5a716ddcb349c44448ec57c4a645948753d239c5cfb6be136",
    "a101_submit_fail3": "eff15b12f69f6077844447ad29627968a50a8d77aaf1f27a1356bfe37f2cf82e",
    "a101_submit_fail1": "4b731dcdea44595529405a69820fe529a80ba305797d5d7644bf6b902198321e",
    "a101_submit_missing": "3b654610b6389b5cce864eb8dde691f2536030a48fef3c224605e9c0bc93cf1b",
    "a101_sequential": "66426bfbd7bb51464ca301070e0d643b9c116e0e833d144fdcfc569fe5fad598",
    "a101_batch": "9cac8938ad5159bd493c1be74c9a1b34b2301cbbd34c9ebcccf4e62b5d1ce3c3",
    "a101_rerun": "569a15af428bf3e6c3d0e67d0891d16bcf5e1bc7555fce83b3e2aa30fef80226",
    "a101_rerun_missing": "c6d5d4c09a5f812408a85b6401365735953d59ef343e32c9658bfca0d546ba29",
    "a101_rerun_sequential": "e2a87da4a026646262366c6d61a9c1e943f8fc1b27a00388c016f102c11e19de",
    # large-scale 두 경로는 C7 A159 에서 바뀌었다 — 배열 스크립트의 KMM 부르기('--input=' → 옵션 파일 이름)·DTI 단계(앞 단계 Run_1 의
    # KMM DTI 설정)·덱 자리(Run_1/DropSet.k) 줄만. 부른 명령·화면·종료 코드·jobs.json 은 그대로(예전 값 490aee74…·c89e4a47…)
    "a101_large_scale_submit": "60259d4583ed6203d6f7d1c021095b4cea771f12843678e95e5122eaa9f02ad7",
    "a101_large_scale_rerun": "d6dbdcf064a81308cc22263c3aeb2f300fa6421229f4e406fd1fc796abd5acf8",
    "a101_sphere_after": "5d7faed89243e360181a3619847f385cced726f70f1fab578381a49c427ce3c3",
    "a101_part_validation": "eb5bea15a32b6b5c944533d68d3f0584219d005d8c25fe8fff380f89e4e9496a",
    "a101_dwi": "08c367553007023bc01b6b0f5f723c4f8b56a5bce033b45d3bb1ce1f1651f80d",
    "a101_runner_deep": "1bfa010342c4e9ac2ef76555d42f4dd8de8dcee39ee32570c7749dbb0355d830",
}

# ── 안전 장치 — 헤드 노드에서 러너 정리(pkill -u 사용자 squashfuse)가 돌면 다른 세션의 컨테이너가 죽는다(11-17 사고) ──
os.environ.pop("SLURM_JOB_ID", None)
os.environ.pop("SLURM_RESTART_COUNT", None)
import tempfile  # noqa: E402
if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp")
    sys.exit(2)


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


# ── [A135] KMM 판 어긋남 → 재시도 없음 ─────────────────────────────────────
FAKE_KMM = r'''#!{py}
# 가짜 KMM — 부를 때마다 인자를 적고, 정한 출력·종료 코드로 끝난다(Run 폴더는 만들지 않는다)
import json, sys
spec = json.load(open({spec!r}))
with open(spec["calls"], "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
sys.stdout.write(spec["stdout"])
sys.exit(spec["rc"])
'''


def fake_kmm(tag, stdout, rc=0):
    """가짜 KMM 경로와 부른 기록 파일."""
    d = Path(new_tmp(f"c5kmm_{tag}_"))
    calls = d / "calls.txt"
    (d / "spec.json").write_text(json.dumps({"calls": str(calls), "stdout": stdout, "rc": rc}, ensure_ascii=False))
    p = d / "kmm.py"
    p.write_text(FAKE_KMM.format(py=PY, spec=str(d / "spec.json")))
    os.chmod(p, 0o755)
    return str(p), calls


def n_calls(path):
    return len(Path(path).read_text().splitlines()) if Path(path).exists() else 0


def drop_campaign(tag, kmm, table=True):
    """DROP 1 스텝·각도 하나(DOE 하나) → prepare → runner_config 에 종료 시간 표(scenario.endtime_tables)를 넣는다(스텝 설정에
    EndTimeTable 줄이 들어간다) → (runner_config dict, 러너)."""
    t1.runner_env()
    tmp = new_tmp(f"{tag}_")
    user = t1.therm_user(tmp, ["C"], seq=("DROP",), angles=1)
    user["simulation_params"].update(dict(t1.DROP_SIM))
    user["environment_extra"] = {"koomeshmodifier_path": kmm}
    tmp, rcp, rc = t1.kcr_campaign(tag, user)
    if table:
        csv = Path(tmp, "endtime.csv")
        csv.write_text("name,roll,pitch,yaw,endtim\nA,0,0,0,0.001\n", encoding="utf-8")
        rc["scenario"]["endtime_tables"] = [{"template": rc["project"]["model_file"], "table": str(csv),
                                             "source": "table", "angles": 1}]
        Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    return rc, t1.new_runner(rcp)


def test_a135():
    print("[A135] KMM 판 어긋남(스텝 설정의 EndTimeTable 줄을 KMM 이 읽었다는 [표식]이 없음)은 결정적 — 러너가 재시도하지 않는다")
    # (1) 옛 KMM 흉내 — 종료 코드 0, run_id 줄은 있지만 [EndTimeTable] 표식이 없다 → 판 어긋남 → 한 번만
    old = "Start\nImport Option\nDROP_ATTITUDE 1\nKMM_v131 is generated as run_id\n"
    kmm, calls = fake_kmm("skew", old)
    rc, R = drop_campaign("c5_a135_skew", kmm)
    with t1.captured() as cap:
        ok = R.run_all()
    rec = next(iter(t1.runs_of(rc).values()), {})
    check("(1) 판 어긋남(표식 없음) → KMM 1 번만(예전 3 번 — 재시도 둘)·실패·로그 '결정적 실패'·'version skew' 알림 그대로",
          ok is False and n_calls(calls) == 1 and rec.get("status") == "failed" and "결정적 실패" in cap.text()
          and "KMM version skew" in cap.text("ERROR"),
          f"ok={ok} calls={n_calls(calls)} rec={rec} " + cap.text("ERROR")[-600:])
    check("  실패 기록 error 에 까닭(판 어긋남·읽지 않은 키 EndTimeTable)", "판 어긋남" in str(rec.get("error", ""))
          and "EndTimeTable" in str(rec.get("error", "")), str(rec))

    # (2) 표식은 있지만 KMM 이 Run 폴더를 만들지 않았다 — 판 어긋남이 아니다. 예전처럼 재시도(1 + 2 번)
    marked = "Start\n[EndTimeTable] /x/endtime.csv: 표 1줄에서 각도 1개를 모두 찾았다\nKMM_new is generated as run_id\n"
    kmm, calls = fake_kmm("norun", marked)
    rc, R = drop_campaign("c5_a135_norun", kmm)
    with t1.captured() as cap:
        ok = R.run_all()
    rec = next(iter(t1.runs_of(rc).values()), {})
    check("(2) 표식 있음 + Run 폴더 없음 → 판 어긋남 아님 — 예전처럼 재시도(KMM 3 번)·실패 기록에 판 어긋남 없음",
          ok is False and n_calls(calls) == 3 and "판 어긋남" not in str(rec.get("error", ""))
          and "KMM version skew" not in cap.text(), f"ok={ok} calls={n_calls(calls)} rec={rec}")

    # (3) 표가 없는 스텝 설정 — 표식 검사 자체가 없다(예전 그대로). Run 폴더가 없어 재시도(3 번)
    kmm, calls = fake_kmm("notable", old)
    rc, R = drop_campaign("c5_a135_notable", kmm, table=False)
    with t1.captured() as cap:
        ok = R.run_all()
    check("(3) EndTimeTable 줄 없는 스텝 설정 → 검사 없음, Run 폴더 없음으로 예전처럼 재시도(KMM 3 번)",
          ok is False and n_calls(calls) == 3 and "KMM version skew" not in cap.text(), f"ok={ok} calls={n_calls(calls)}")


# ── [A133] part_doe.apply_step 이 낙하·충격이 아닌 스텝 → prepare·validate-scenario ⚠️ ─────────────────
CASES = {"sampling": {"method": "explicit"},
         "cases": [{"name": "MA", "moves": [{"pid": 2, "dx": 1.5}]}, {"name": "MB", "moves": [{"pid": 2, "dx": -2.5}]}]}
A133_MARK = "part_doe.apply_step"


def part_doe_user(tmp, seq, apply_step=None, angles=None):
    """열 조건 하나 + part_doe(이동 둘) 시나리오. apply_step 이 None 이면 키를 쓰지 않는다(기본 1)."""
    user = t1.therm_user(tmp, ["HOT"], seq=seq, angles=angles)
    pd = dict(CASES)
    if apply_step is not None:
        pd["apply_step"] = apply_step
    user["scenarios"][0]["part_doe"] = pd
    return user


def warn_lines(out):
    return [ln for ln in out.splitlines() if A133_MARK in ln and "⚠️" in ln]


def test_a133():
    print("[A133] part_doe.apply_step 이 낙하·충격이 아닌 스텝(THERM 등)·스텝 밖이면 prepare·validate-scenario 가 ⚠️ 한 줄 — "
          "runner_config·종료 코드는 그대로")
    # (1) THERM → DROP, apply_step 기본 1(= THERM 스텝) — 이동이 어느 스텝 설정에도 들어가지 않는다
    tmp = new_tmp("c5_a133_therm1_")
    rc, out, text = t1.designer_prepare(tmp, part_doe_user(tmp, ("THERM", "DROP")))
    w = warn_lines(out)
    check("(1) THERM→DROP + part_doe(apply_step 기본 1 = THERM) → ⚠️ 한 줄(스텝 1 THERM·이동이 안 들어감·낙하 스텝 2 로 줄 것)",
          len(w) == 1 and "apply_step 1" in w[0] and "THERM" in w[0] and "들어가지 않는다" in w[0] and "(2)" in w[0],
          out[-900:])
    moves = rc["scenario"].get("doe_part_moves", {})
    check("  runner_config 는 예전 그대로 — 이동 표는 스텝 1 키(러너 THERM 스텝 설정은 이동을 넣지 않는다)",
          bool(moves) and all(list(v) == ["1"] for v in moves.values()), str(moves)[:300])
    golden("a133_therm_drop_rc", text, "THERM→DROP + part_doe(apply_step 1) — runner_config 바이트 그대로(알림만 더했다)", tmp)
    files = t1.runner_step_configs(rc, structural=False)
    check("  러너 스텝 설정 어디에도 PART_TRANSLATE 가 없다(알림이 맞다는 확인 — 동작은 그대로)",
          files and not any("PART_TRANSLATE" in t for t in files.values()), str(list(files))[:200])

    # (2) validate-scenario·prepare 명령 — 같은 ⚠️, 종료 코드 0
    tmp = new_tmp("c5_a133_cli_")
    sc = Path(tmp, "scenario.json")
    sc.write_text(json.dumps(part_doe_user(tmp, ("THERM", "DROP")), ensure_ascii=False, indent=1), encoding="utf-8")
    code, out = t1.cli(["validate-scenario", str(sc)], cwd=tmp)
    check("(2) validate-scenario → 종료 코드 0 + ⚠️ 한 줄 + 통과 줄", code == 0 and len(warn_lines(out)) == 1 and "✅" in out,
          f"code={code} {out[-700:]}")
    code, out = t1.cli(["prepare", str(sc)], cwd=tmp)
    check("  prepare → 종료 코드 0 + ⚠️ 한 줄 + runner_config", code == 0 and len(warn_lines(out)) == 1
          and Path(tmp, "runner_config.json").exists(), f"code={code} {out[-700:]}")

    # (3) 알리지 않는 경우 — apply_step 이 낙하 스텝(2), DROP 만(기본 1), IMPACT 스텝
    for label, seq, k in (("THERM→DROP + apply_step 2(DROP)", ("THERM", "DROP"), 2), ("DROP 만 + 기본 1", ("DROP",), None),
                          ("DROP→DROP + apply_step 2", ("DROP", "DROP"), 2)):
        tmp = new_tmp("c5_a133_ok_")
        _rc, out, _t = t1.designer_prepare(tmp, part_doe_user(tmp, seq, k, angles=1 if seq[0] == "DROP" else None))
        check(f"(3) {label} → 알림 없음", not warn_lines(out), out[-500:])
        if seq == ("THERM", "DROP"):
            files = t1.runner_step_configs(_rc, structural=False)
            got = sorted(n for n, t in files.items() if "PART_TRANSLATE" in t)
            check("  그때 러너 스텝 설정 — 이동이 낙하 스텝(S002)에만 들어간다(위 (1) 의 '없음' 판정이 헛돌지 않는다는 대조)",
                  got == ["DOE001_S002", "DOE002_S002"], str(got))

    # (4) 그 밖에 알리는 경우 — 스텝 수 밖, DROP→THERM 의 THERM 스텝, THERM 만(낙하·충격 스텝 없음)
    tmp = new_tmp("c5_a133_out_")
    _rc, out, _t = t1.designer_prepare(tmp, part_doe_user(tmp, ("THERM", "DROP"), 3))
    w = warn_lines(out)
    check("(4) apply_step 3 > 스텝 수 2 → ⚠️ 한 줄(스텝 수 밖·낙하 스텝 2 로)", len(w) == 1 and "스텝 수(2) 밖" in w[0] and "(2)" in w[0],
          out[-600:])
    tmp = new_tmp("c5_a133_dt_")
    _rc, out, _t = t1.designer_prepare(tmp, part_doe_user(tmp, ("DROP", "THERM"), 2, angles=1))
    w = warn_lines(out)
    check("  DROP→THERM + apply_step 2(THERM) → ⚠️ 한 줄(낙하 스텝 1 로)", len(w) == 1 and "THERM" in w[0] and "(1)" in w[0],
          out[-600:])
    tmp = new_tmp("c5_a133_tonly_")
    _rc, out, _t = t1.designer_prepare(tmp, part_doe_user(tmp, ("THERM",)))
    w = warn_lines(out)
    check("  THERM 만 + part_doe → ⚠️ 한 줄(낙하·충격 스텝이 없어 이동을 쓸 수 없다)", len(w) == 1 and "낙하·충격 스텝이 없" in w[0],
          out[-600:])


# ── [A101] sbatch 한 함수(SlurmSubmit) + environment.submit_throttle ─────────────────────────────
import argparse  # noqa: E402
import contextlib  # noqa: E402
import hashlib  # noqa: E402
import io  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402

_KCR = []


def load_kcr():
    """CODE 의 KooChainRun 스크립트를 모듈로(한 번)."""
    if not _KCR:
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader("kcr_c5", str(CODE / "KooChainRun"))
        spec = importlib.util.spec_from_loader("kcr_c5", loader)
        mod = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(io.StringIO()):
            loader.exec_module(mod)
        _KCR.append(mod)
    return _KCR[0]


def sched():
    import test_kcr_doe_schedule as T   # v134 시험 — prepare(10 DOE)·가짜 Slurm·batch KMM 가짜
    return T


class Rec:
    """subprocess.run·Popen 가로채기 — 부른 차례대로 [run|Popen, 명령, 인자 이름=값] 을 적고 가짜 Slurm 에 넘긴다(Popen 은 batch
    KMM 가짜). fail 에 든 sbatch 차례(1부터)는 rc 1(stderr '가짜 실패'), missing 이면 sbatch 가 FileNotFoundError."""

    def __init__(self, fake, fail=(), missing=False):
        self.fake, self.fail, self.missing, self.calls, self.n_sbatch = fake, set(fail), missing, [], 0
        self.via = []      # sbatch 마다 Runner/SlurmSubmit.py 를 지나 불렸나(부른 쪽 스택) — GOLDEN 글에는 넣지 않는다
        self.inputs = []   # input() 이 물은 글(rerun 확인 묻기)

    def run(self, cmd, *a, **k):
        self.calls.append(["run", [str(c) for c in cmd], sorted([kk, repr(v)] for kk, v in k.items())])
        if os.path.basename(str(cmd[0])) == "sbatch":
            import traceback
            self.via.append(any(f.filename.endswith(os.sep + "SlurmSubmit.py") for f in traceback.extract_stack()))
            self.n_sbatch += 1
            if self.missing:
                raise FileNotFoundError(2, "No such file or directory", "sbatch")
            if self.n_sbatch in self.fail:
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="sbatch: error: 가짜 실패")
        return self.fake(cmd, *a, **k)

    def popen(self, cmd, *a, **k):
        self.calls.append(["Popen", [str(c) for c in cmd], sorted(k)])
        return sched().FakeKmmProc(cmd, **k)

    def sbatches(self):
        return [c[1] for c in self.calls if c[0] == "run" and os.path.basename(c[1][0]) == "sbatch"]


def kcall(fn, args, rec):
    """fn(args) 를 가로챈 subprocess 로 → (화면 출력, 종료 코드). input() 은 늘 'n'(rerun 은 --force 라 묻지 않는다 — 물은 글은
    rec.inputs). 명령 하나 = 프로세스 하나라 제출 조절 상태(Runner.SlurmSubmit)는 부를 때마다 지운다."""
    import builtins
    try:
        import Runner.SlurmSubmit as SS
        SS.reset()
    except (ImportError, AttributeError):   # 바꾸기 전 나무 — 없다
        pass
    real = (subprocess.run, subprocess.Popen, builtins.input)
    subprocess.run, subprocess.Popen = rec.run, rec.popen
    builtins.input = lambda prompt="": rec.inputs.append(prompt) or "n"
    buf, code = io.StringIO(), 0
    try:
        with contextlib.redirect_stdout(buf):
            fn(args)
    except SystemExit as e:
        code = e.code
    except Exception as e:   # 죽으면 판정이 FAIL 로 남게(바꾸기 전·뒤 나무 어느 쪽이든)
        import traceback
        code = f"예외 {type(e).__name__}: {e} {traceback.format_exc()[-800:]}"
    finally:
        subprocess.run, subprocess.Popen, builtins.input = real
    return buf.getvalue(), code


def norm(text, subs):
    """경로 → 자리표, 제출 시각·rerun --sequential 시각 번호 → 자리표."""
    for a, b in subs:
        if a:
            text = text.replace(a, b)
    text = re.sub(r'"submitted_at": "[^"]*"', '"submitted_at": "<TS>"', text)
    return re.sub(r"rerun_seq_\d+_", "rerun_seq_<T>_", text)


def digest(parts, subs):
    """[(이름, 글), …] → 자리표로 바꾼 뒤 이어 sha256."""
    h = hashlib.sha256()
    for name, text in parts:
        h.update(norm(name, subs).encode("utf-8") + b"\0" + norm(text, subs).encode("utf-8") + b"\0")
    return h.hexdigest()


def submit_args(rc, **kw):
    a = dict(config=rc, mode="cumulative", nodes=8, jobs_per_node=4, ncpu_per_job=None, partition=None, memory=None,
             time_limit=None, data_root="/data", sequential=False, pilot=None, ignore_budget=False)
    a.update(kw)
    return argparse.Namespace(**a)


def rerun_args(tmp, **kw):
    a = dict(test_dir=tmp, dry_run=False, force=True, does=None, exclude_nodes=None, sequential=False, nodes=8,
             cleanup_stale=False)
    a.update(kw)
    return argparse.Namespace(**a)


def cum_files(tmp):
    """누적 캠페인 파일 — output/slurm_scripts/* · jobs.json · output/sphere_report.sbatch."""
    slurm = Path(tmp, "output", "slurm_scripts")
    files = [(str(p), p.read_text(encoding="utf-8")) for p in sorted(slurm.iterdir()) if p.is_file()] if slurm.is_dir() else []
    for extra in (Path(tmp, "jobs.json"), Path(tmp, "output", "sphere_report.sbatch")):
        if extra.exists():
            files.append((str(extra), extra.read_text(encoding="utf-8")))
    return files


def ls_files(tmp):
    """large-scale 캠페인 파일 — 단계 배열 스크립트(slurm_*·rerun_*)·jobs.json."""
    files = [(str(p), p.read_text(encoding="utf-8")) for p in sorted(Path(tmp).glob("*.sh"))]
    if Path(tmp, "jobs.json").exists():
        files.append((str(Path(tmp, "jobs.json")), Path(tmp, "jobs.json").read_text(encoding="utf-8")))
    return files


def set_env(rcp, env):
    """runner_config environment 덮어쓰기(env 가 비면 손대지 않는다 — 키 없음 GOLDEN 은 파일 바이트 그대로)."""
    if env:
        rc = json.loads(Path(rcp).read_text(encoding="utf-8"))
        rc["environment"].update(env)
        Path(rcp).write_text(json.dumps(rc, indent=1), encoding="utf-8")


def cum_campaign(tag, env=None, **kw):
    """v134 시험의 10 DOE 캠페인(표 없음 — 일정 꺼짐) → (폴더, runner_config 경로)."""
    tmp, rcp = sched().prepared(f"c5_{tag}", table=False, **kw)
    set_env(rcp, env)
    return tmp, rcp


def ls_campaign(tag, env=None):
    """육면 6 자세 × 2 스텝(large-scale) → (폴더, runner_config, 데이터 루트)."""
    T = sched()
    tmp = os.path.realpath(T.EPT.new_tmp(f"c5_{tag}_"))
    data = os.path.realpath(T.EPT.new_tmp(f"c5_{tag}_data_"))
    T.EPT.designer_prepare(tmp, T.EPT.scen_faces2(tmp))
    rcp = os.path.join(tmp, "runner_config.json")
    set_env(rcp, env)
    return tmp, rcp, data


LS_STATES = {"1001_0": "COMPLETED", "1001_1": "COMPLETED", "1001_2": "FAILED", "1001_3": "COMPLETED", "1001_4": "COMPLETED",
             "1001_5": "TIMEOUT", **{f"1002_{t}": "CANCELLED by 1000" for t in range(6)}}


def submit_paths(env=None, fake_factory=None, only=None):
    """제출 경로마다 한 번씩 돈다 → {이름: {h: 전체 sha256, files_h: 파일만 sha256, sb: sbatch 명령(자리표), rec, out, code, tmp}}.
    env 는 runner_config environment 덮어쓰기(키 없음 GOLDEN 은 None), only 는 돌릴 경로 이름(없으면 모두). 경로 — 누적 submit(성공·
    셋째 실패·첫째 실패·sbatch 없음)·--sequential·batch·rerun(기본 + --exclude-nodes·sbatch 없음)·rerun --sequential·large-scale
    submit·rerun·종합 리포트 잡(postprocess)·part_validation·drop_weight_impact·러너 separate_job deep 잡."""
    import test_pre_deferred_c1 as C1   # large-scale 가짜 Slurm(sacct 상태)
    T, kcr = sched(), load_kcr()
    kcr_path = str(Path(kcr.__file__).resolve())
    fake = fake_factory or (lambda first, states=None: (C1.FakeSlurmLS(first, states) if states is not None
                                                        else T.FakeSlurm(first)))
    res = {}

    def want(*names):
        return only is None or any(n in only for n in names)

    def record(name, tmp, out, code, rec, files, extra_subs=()):
        subs = [(kcr_path, "<KCR>"), *extra_subs, (tmp, "<TMP>")]
        parts = [("calls", json.dumps(rec.calls, ensure_ascii=False))] + files + [("stdout", out), ("code", str(code))]
        res[name] = {"h": digest(parts, subs), "rec": rec, "out": out, "code": code, "tmp": tmp,
                     "files_h": digest(files, subs), "sb": [norm(json.dumps(c), subs) for c in rec.sbatches()]}

    for name, kw, rkw in (("submit", {}, {}), ("submit_fail3", {}, {"fail": {3}}), ("submit_fail1", {}, {"fail": {1}}),
                          ("submit_missing", {}, {"missing": True}), ("sequential", {"sequential": True, "nodes": 3}, {})):
        if not want(name):
            continue
        tmp, rc = cum_campaign(f"g_{name}", env)
        rec = Rec(fake(1001), **rkw)
        out, code = kcall(kcr.cmd_submit, submit_args(rc, **kw), rec)
        record(name, tmp, out, code, rec, cum_files(tmp))

    if want("batch"):
        tmp, rc = cum_campaign("g_batch", env, batch=True, done=False)
        rec = Rec(fake(1001))
        out, code = kcall(kcr.cmd_submit, submit_args(rc), rec)
        record("batch", tmp, out, code, rec, cum_files(tmp))

    for name, kw, rkw in (("rerun", {"exclude_nodes": "n1,n2"}, {}), ("rerun_missing", {}, {"missing": True}),
                          ("rerun_sequential", {"sequential": True, "nodes": 3}, {})):
        if not want(name):
            continue
        tmp, rc = cum_campaign(f"g_{name}", env)
        kcall(kcr.cmd_submit, submit_args(rc), Rec(fake(1001)))
        rec = Rec(fake(2001), **rkw)
        out, code = kcall(kcr.cmd_rerun, rerun_args(tmp, **kw), rec)
        record(name, tmp, out, code, rec, cum_files(tmp))

    if want("large_scale_submit", "large_scale_rerun"):
        tmp, rc, data = ls_campaign("g_ls", env)
        rec = Rec(fake(1001, {}))   # large-scale 가짜 — sbatch --parsable 이면 번호만
        out, code = kcall(kcr.cmd_submit, submit_args(rc, mode="large-scale", nodes=2, jobs_per_node=3, data_root=data), rec)
        record("large_scale_submit", tmp, out, code, rec, ls_files(tmp), [(data, "<DATA>")])
        for t in (0, 1, 3, 4):
            C1.lock(data, t, 1)
        rec = Rec(fake(2001, LS_STATES))
        out, code = kcall(kcr.cmd_rerun, rerun_args(tmp, exclude_nodes="n9", nodes=None), rec)
        record("large_scale_rerun", tmp, out, code, rec, ls_files(tmp), [(data, "<DATA>")])

    if want("sphere_after"):
        tmp, rc = cum_campaign("g_sphere", env)
        r = json.loads(Path(rc).read_text(encoding="utf-8"))
        r["postprocess"] = {"enabled": True, "sif_path": "/opt/x/SmartTwinPostprocessor.sif"}
        Path(rc).write_text(json.dumps(r, indent=1), encoding="utf-8")
        rec = Rec(fake(1001))
        out, code = kcall(kcr.cmd_submit, submit_args(rc), rec)
        record("sphere_after", tmp, out, code, rec, cum_files(tmp))

    for name, mode in (("part_validation", "part_validation"), ("dwi", "drop_weight_impact")):
        if not want(name):
            continue
        tmp = os.path.realpath(T.EPT.new_tmp(f"c5_g_{name}_"))
        run_sh = Path(tmp, "run.sh")
        run_sh.write_text("#!/bin/bash\necho run\n", encoding="utf-8")
        rcp = Path(tmp, "runner_config.json")
        doc = {"mode": mode, "run_sh": str(run_sh), "project_name": "C5Mode", "environment": dict(env or {})}
        rcp.write_text(json.dumps(doc), encoding="utf-8")
        rec = Rec(fake(5001))
        out, code = kcall(kcr.cmd_submit, submit_args(str(rcp)), rec)
        jf = Path(tmp, "jobs.json")
        record(name, tmp, out, code, rec, [(str(jf), jf.read_text(encoding="utf-8"))] if jf.exists() else [])

    if not want("runner_deep"):
        return res
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner as CSR
    tmp = os.path.realpath(T.EPT.new_tmp("c5_g_deep_"))
    run_dir = Path(tmp, "output", "Run_c5")
    run_dir.mkdir(parents=True)
    Path(run_dir, "deep_report.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    r = CSR.__new__(CSR)
    r.config = {"environment": {"partition": "normal", **(env or {})}}
    rec = Rec(fake(6001))
    out, code = kcall(lambda _a: r._submit_deep_report_sbatch(str(run_dir), str(run_dir / "deep_report.sh"),
                                                               {"enabled": True}), None, rec)
    files = [(str(p), p.read_text(encoding="utf-8")) for p in (run_dir / "deep_report.sbatch",
                                                               Path(tmp, "output", "deep_report_jobs.txt")) if p.exists()]
    record("runner_deep", tmp, out, code, rec, files)
    return res


A101_GOLDEN_KEYS = ("submit", "submit_fail3", "submit_fail1", "submit_missing", "sequential", "batch", "rerun", "rerun_missing",
                    "rerun_sequential", "large_scale_submit", "large_scale_rerun", "sphere_after", "part_validation", "dwi",
                    "runner_deep")
# KooChainRun 명령이 부르지 않는 옛 단독 도구(빌드에 묶여만 있다) — sbatch 한 곳 판정에서 뺀다
A101_LEGACY = ("SlurmSubmitter.py", "DOEParallelOptimizer.py", "DirectInputWorkflow.py")


def direct_sbatch_calls(path):
    """파일 안에서 subprocess.run·Popen·call·check_call·check_output 의 첫 인자가 sbatch 명령(['sbatch', …]·[sbatch_cmd, …]·그런
    목록을 담은 이름·목록 더하기)인 줄 번호."""
    import ast
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))

    def is_sbatch(node, assigns, depth=0):
        if isinstance(node, ast.List) and node.elts:
            e = node.elts[0]
            return (isinstance(e, ast.Constant) and e.value == "sbatch") or (isinstance(e, ast.Name) and e.id == "sbatch_cmd")
        if isinstance(node, ast.BinOp):
            return is_sbatch(node.left, assigns, depth)
        if isinstance(node, ast.Name) and depth < 3:
            return any(is_sbatch(v, assigns, depth + 1) for v in assigns.get(node.id, []))
        return False

    lines = set()
    for scope in [n for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef))]:
        assigns = {}
        for n in ast.walk(scope):
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        assigns.setdefault(t.id, []).append(n.value)
        for n in ast.walk(scope):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr in ("run", "Popen", "call", "check_call", "check_output")
                    and isinstance(n.func.value, ast.Name) and n.func.value.id in ("subprocess", "_sp", "sp")
                    and n.args and is_sbatch(n.args[0], assigns)):
                lines.add(n.lineno)
    return sorted(lines)


def test_a101():
    print("[A101] KooChainRun 의 sbatch 를 한 함수로 — environment.submit_throttle 이 없으면 부른 명령·인자·차례·파일·화면이 바꾸기 전과 같다")
    res = submit_paths()
    for k in A101_GOLDEN_KEYS:
        r = res[k]
        if PRINT_GOLDEN:
            print(f'    "a101_{k}": "{r["h"]}",')
            continue
        check(f"[GOLDEN] {k}: sbatch {len(r['rec'].sbatches())}번·부른 명령 {len(r['rec'].calls)}개·종료 {r['code']} — 바꾸기 전과 같다",
              GOLDEN.get(f"a101_{k}") == r["h"], f"{r['h']} != {GOLDEN.get('a101_' + k)} {r['out'][-400:]}")
    if PRINT_GOLDEN:
        return
    via = {k: res[k]["rec"].via for k in A101_GOLDEN_KEYS}
    check(f"(1) 위 경로 {len(via)} 곳의 sbatch {sum(len(v) for v in via.values())}번이 모두 Runner/SlurmSubmit.py(submit_sbatch)를 "
          "지나 불렸다", all(v and all(v) for v in via.values()), str({k: v.count(False) for k, v in via.items() if not all(v)}))
    files = [CODE / "KooChainRun"] + sorted(p for p in (CODE / "Runner").glob("*.py")
                                             if p.name not in A101_LEGACY + ("SlurmSubmit.py",))
    direct = {str(p.relative_to(CODE)): direct_sbatch_calls(p) for p in files}
    direct = {k: v for k, v in direct.items() if v}
    legacy = {n: direct_sbatch_calls(CODE / "Runner" / n) for n in A101_LEGACY}
    check("(2) KooChainRun·Runner 에 subprocess 로 sbatch 를 바로 부르는 곳이 없다(keeper·러너 deep 잡 포함 — 판정 도구가 옛 단독 도구의 "
          "sbatch 는 찾는다)", not direct and all(legacy.values()), f"바로 부름 {direct} · 옛 도구 {legacy}")


# ── [A101T] environment.submit_throttle ─────────────────────────────
class QueueModel:
    """가짜 큐·시계 — sbatch 가 성공하면 내 잡 n 이 하나 늘고, poll_seconds 만큼 자면 drain 개가 끝난다. 시계(_now)는 잔 만큼만
    간다. 조절 squeue(-h -r -u <나> -o %i)는 n 줄. interrupt_at 번째 잠에서 KeyboardInterrupt(Ctrl-C), squeue_rc 면 squeue 실패."""

    def __init__(self, poll, drain=1, interrupt_at=None, squeue_rc=0, drain_after=0):
        self.n, self.t, self.poll, self.drain = 0, 0.0, float(poll), drain
        self.interrupt_at, self.squeue_rc, self.drain_after = interrupt_at, squeue_rc, drain_after
        self.sleeps, self.at_sbatch, self.squeues = [], [], 0

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(round(float(s), 6))
        if self.interrupt_at is not None and len(self.sleeps) == self.interrupt_at:
            raise KeyboardInterrupt
        self.t += float(s)
        if float(s) == self.poll and self.sleeps.count(self.poll) > self.drain_after:   # 처음 drain_after 번은 끝나는 잡이 없다
            self.n = max(0, self.n - self.drain)

    def wrap(self, fake):
        def call(cmd, *a, **k):
            name = os.path.basename(str(cmd[0]))
            if name == "squeue" and "-r" in cmd and cmd[-1] == "%i":
                self.squeues += 1
                if self.squeue_rc:
                    return subprocess.CompletedProcess(cmd, self.squeue_rc, stdout="", stderr="slurm_load_jobs error: 가짜")
                return subprocess.CompletedProcess(cmd, 0, stdout="".join(f"{9000 + i}\n" for i in range(self.n)), stderr="")
            r = fake(cmd, *a, **k)
            if name == "sbatch" and r.returncode == 0:
                self.at_sbatch.append(self.n)
                self.n += 1
            return r
        call.q = self
        return call


def throttle_paths(throttle, only=None, **qkw):
    """submit_paths 를 environment.submit_throttle = throttle 로 — 명령마다 새 가짜 큐, 잠·시계는 Runner.SlurmSubmit 에 끼운다."""
    import Runner.SlurmSubmit as SS
    import test_pre_deferred_c1 as C1
    T = sched()
    real = (getattr(SS, "_sleep", None), getattr(SS, "_now", None))
    poll = throttle.get("poll_seconds", 60) if isinstance(throttle, dict) else 60

    def factory(first, states=None):
        q = QueueModel(poll, **qkw)
        SS._sleep, SS._now = q.sleep, q.now
        return q.wrap(C1.FakeSlurmLS(first, states) if states is not None else T.FakeSlurm(first))
    try:
        return submit_paths({"submit_throttle": throttle}, fake_factory=factory, only=only)
    finally:
        SS._sleep, SS._now = real


def sbatch_kwargs(rec):
    return [c[2] for c in rec.calls if c[0] == "run" and os.path.basename(c[1][0]) == "sbatch"]


def is_throttle_squeue(c):
    return c[0] == "run" and os.path.basename(c[1][0]) == "squeue" and "-r" in c[1] and c[1][-1] == "%i"


def squeue_before_each_sbatch(rec):
    """sbatch 마다 바로 앞 부름이 조절 squeue 인가."""
    cs = rec.calls
    idx = [i for i, c in enumerate(cs) if c[0] == "run" and os.path.basename(c[1][0]) == "sbatch"]
    return bool(idx) and all(i > 0 and is_throttle_squeue(cs[i - 1]) for i in idx)


def test_a101_throttle():
    print("[A101T] environment.submit_throttle — 큐 상한·간격·Ctrl-C·squeue 실패·틀린 값·끔")
    import Runner.SlurmSubmit as SS
    off = submit_paths()

    # (1) 끔 — enabled false·{}·null 은 키 없음과 바이트 같다(경로 15 곳의 GOLDEN)
    for label, val in (("enabled false", {"enabled": False, "max_queued": 1}), ("빈 객체", {}), ("null", None)):
        got = submit_paths({"submit_throttle": val})
        bad = [k for k in A101_GOLDEN_KEYS if got[k]["h"] != GOLDEN.get(f"a101_{k}")]
        check(f"(1) submit_throttle {label} → 경로 15 곳 부른 명령·파일·화면·종료 코드가 키 없음 GOLDEN 과 같다", not bad, str(bad))

    # (2) 큐 상한 2·간격 1.5 초·squeue 7 초마다 — 큐가 상한 아래일 때만 낸다, 차례·인자·파일·종료 코드는 끔과 같다
    on = throttle_paths({"max_queued": 2, "interval_seconds": 1.5, "poll_seconds": 7})
    for k in A101_GOLDEN_KEYS:
        r, r0 = on[k], off[k]
        q = r["rec"].fake.q
        if k == "runner_deep":
            check("(2) runner_deep: 계산 노드 잡 안 deep 잡은 조절하지 않는다 — squeue·잠 없음, 키 없음과 같은 부름(명령·인자)",
                  q.squeues == 0 and not q.sleeps and len(r["rec"].calls) == len(r0["rec"].calls) and r["sb"] == r0["sb"]
                  and sbatch_kwargs(r["rec"]) == sbatch_kwargs(r0["rec"]), f"{q.squeues} {q.sleeps} {r['sb']} {r0['sb']}")
            continue
        check(f"(2) {k}: sbatch 차례·인자·이름 붙은 인자 = 끔 · 파일 = 끔 · 종료 코드 = 끔({r0['code']})",
              r["sb"] == r0["sb"] and sbatch_kwargs(r["rec"]) == sbatch_kwargs(r0["rec"]) and r["files_h"] == r0["files_h"]
              and r["code"] == r0["code"], f"{r['code']} {r['sb'][:2]} vs {r0['sb'][:2]} {r['out'][-300:]}")
        if r["rec"].sbatches():
            check(f"    {k}: sbatch 마다 바로 앞에 squeue -h -r -u <나> -o %i · 낸 순간 큐 < 2",
                  squeue_before_each_sbatch(r["rec"]) and all(n < 2 for n in q.at_sbatch), f"{q.at_sbatch}")
    q, out = on["submit"]["rec"].fake.q, on["submit"]["out"]
    check("(2) submit 10 DOE — 셋째부터 한 번씩 기다림(7 초 잠 8 번)·간격 잠 1.5 초 한 번(둘째 앞)·squeue 18 번",
          q.sleeps.count(7.0) == 8 and q.sleeps.count(1.5) == 1 and len(q.sleeps) == 9 and q.squeues == 18,
          f"{q.sleeps} {q.squeues}")
    check("    알림 — 켠 설정 한 줄(명령마다 한 번)·기다림마다 한 줄(큐 2/2·스크립트 이름)",
          out.count("[submit_throttle] 큐 상한 2개") == 1 and out.count("큐 2/2") == 8 and "(run_doe_003.sh)" in out,
          out[-1500:])
    check("(2) --sequential 칸 3 — 셋째 칸 앞에서 한 번 기다림", on["sequential"]["rec"].fake.q.sleeps.count(7.0) == 1,
          str(on["sequential"]["rec"].fake.q.sleeps))
    check("(2) 종합 리포트 잡도 같은 상한 — 10 DOE 뒤 리포트 잡 앞에서 한 번 더 기다림(7 초 잠 9 번)",
          on["sphere_after"]["rec"].fake.q.sleeps.count(7.0) == 9, str(on["sphere_after"]["rec"].fake.q.sleeps))
    check("(2) large-scale 단계 배열 둘 — 큐가 상한 아래라 기다림 없음(배열 하나는 나누지 않는다)",
          on["large_scale_submit"]["rec"].fake.q.sleeps.count(7.0) == 0, str(on["large_scale_submit"]["rec"].fake.q.sleeps))

    lw = throttle_paths({"max_queued": 1, "poll_seconds": 7}, only={"submit"}, drain_after=25)
    r, q = lw["submit"], lw["submit"]["rec"].fake.q
    check("(2) 오래 기다림 — 둘째 DOE 앞 squeue 26 번(처음 25 번은 끝나는 잡 없음) 동안 10 번마다 한 줄(아직 큐 1/1) 둘·다 냄",
          r["out"].count("아직 큐 1/1") == 2 and len(r["rec"].sbatches()) == 10 and r["code"] == 0
          and q.sleeps.count(7.0) == 26 + 8, f"{r['out'].count('아직 큐')} {q.sleeps.count(7.0)} {r['out'][-600:]}")

    # (3) 간격만 — squeue 를 부르지 않고 sbatch 사이 1.5 초
    iv = throttle_paths({"interval_seconds": 1.5}, only={"submit"})
    q = iv["submit"]["rec"].fake.q
    check("(3) interval_seconds 1.5 만 — squeue 없음 · 잠 1.5 초 9 번(sbatch 10 번 사이) · 차례 = 끔",
          q.squeues == 0 and q.sleeps == [1.5] * 9 and iv["submit"]["sb"] == off["submit"]["sb"], f"{q.squeues} {q.sleeps}")
    iv = throttle_paths({"interval_seconds": 1.5}, only={"submit"}, interrupt_at=1)
    r = iv["submit"]
    check("    간격 잠에서 Ctrl-C — DOE 1 만 냄·DOE 2~10 FAILED(까닭)·🔴 종료 1", len(r["rec"].sbatches()) == 1 and r["code"] == 1
          and r["out"].count("FAILED - submit_throttle: 기다리다 멈췄다") == 9, f"{r['code']} {r['out'][-400:]}")

    # (4) 기다리다 Ctrl-C — 그 잡부터 내지 않고 예전 실패 길(FAILED 줄·jobs.json·🔴 종료 1)
    st = throttle_paths({"max_queued": 2, "poll_seconds": 7}, only={"submit", "rerun", "rerun_sequential", "sphere_after"},
                        interrupt_at=1)
    r, q = st["submit"], st["submit"]["rec"].fake.q
    jobs = json.loads(Path(r["tmp"], "jobs.json").read_text(encoding="utf-8"))["jobs"]
    check("(4) submit — DOE 1·2 만 냄(sbatch 2 번)·⏹ 한 줄·DOE 3~10 FAILED(까닭)·jobs.json DOE 1·2·🔴 종료 1·그 뒤 squeue 없음",
          len(r["rec"].sbatches()) == 2 and r["out"].count("⏹ submit_throttle: 기다리다 멈췄다") == 1
          and r["out"].count("FAILED - submit_throttle: 기다리다 멈췄다") == 8 and sorted(jobs, key=int) == ["1", "2"]
          and r["code"] == 1 and "가운데 8개를 내지 못했다" in r["out"] and q.squeues == 3,
          f"{r['code']} {len(r['rec'].sbatches())} {sorted(jobs)} {q.squeues} {r['out'][-700:]}")
    r = st["rerun"]
    jobs = json.loads(Path(r["tmp"], "jobs.json").read_text(encoding="utf-8"))["jobs"]
    check("(4) rerun — DOE 1·2 만 다시 냄·jobs.json 에 낸 둘만 resubmitted 로 적힘(끝에 한 번 쓰기 — Ctrl-C 를 실패로 바꿔 끝까지)"
          "·🔴 종료 1", len(r["rec"].sbatches()) == 2 and r["code"] == 1
          and sorted(k for k, v in jobs.items() if v.get("status") == "resubmitted") == ["1", "2"]
          and r["out"].count("재제출 실패 - submit_throttle: 기다리다 멈췄다") == 8, f"{r['code']} {jobs} {r['out'][-500:]}")
    r = st["rerun_sequential"]
    jobs = json.loads(Path(r["tmp"], "jobs.json").read_text(encoding="utf-8"))["jobs"]
    check("(4) rerun --sequential 칸 3 — 칸 0·1 만 냄·칸 2 FAILED(까닭)·jobs.json 에 칸 0·1 DOE(1·4·7·10·2·5·8)만 resubmitted·🔴 종료 1",
          len(r["rec"].sbatches()) == 2 and r["code"] == 1 and "Slot  2: FAILED - submit_throttle: 기다리다 멈췄다" in r["out"]
          and sorted((k for k, v in jobs.items() if v.get("status") == "resubmitted"), key=int) == ["1", "2", "4", "5", "7", "8", "10"],
          f"{r['code']} {jobs} {r['out'][-500:]}")
    r = st["sphere_after"]
    check("(4) 종합 리포트 — DOE 를 내다 멈췄으면 submit 이 종료 1 로 끝나 리포트 잡은 내지 않는다",
          r["code"] == 1 and not any("sphere_report.sbatch" in " ".join(c) for c in r["rec"].sbatches()), r["out"][-300:])

    # (5) squeue 실패 — ⚠️ 한 번 뒤 상한 없이 낸다
    sf = throttle_paths({"max_queued": 2, "poll_seconds": 7}, only={"submit"}, squeue_rc=1)
    r, q = sf["submit"], sf["submit"]["rec"].fake.q
    check("(5) squeue 실패 → ⚠️ 한 줄·10 DOE 모두 냄·기다림 없음·종료 0", r["out"].count("squeue 로 큐를 읽지 못했다") == 1
          and len(r["rec"].sbatches()) == 10 and not q.sleeps and r["code"] == 0, r["out"][-500:])

    # (6) 틀린 값 — submit·rerun·part_validation 은 sbatch 전에 ❌ 종료 1
    kcr = load_kcr()
    for label, val, why in (("max_queued 0", {"max_queued": 0}, "max_queued"), ("max_queued 글", {"max_queued": "10"}, "max_queued"),
                            ("interval 음수", {"interval_seconds": -1}, "interval_seconds"),
                            ("poll 0", {"max_queued": 5, "poll_seconds": 0}, "poll_seconds"),
                            ("객체 아님", 200, "객체"), ("enabled 글", {"enabled": "yes"}, "enabled")):
        tmp, rc = cum_campaign("bad", {"submit_throttle": val})
        rec = Rec(sched().FakeSlurm(1001))
        out, code = kcall(kcr.cmd_submit, submit_args(rc), rec)
        check(f"(6) submit {label} → ❌({why}) 종료 1·sbatch 없음·jobs.json 안 씀", code == 1 and "❌ environment.submit_throttle" in out
              and why in out and not rec.sbatches() and not Path(tmp, "jobs.json").exists(), f"{code} {out[-400:]}")
    tmp, rc = cum_campaign("bad_rr")
    kcall(kcr.cmd_submit, submit_args(rc), Rec(sched().FakeSlurm(1001)))
    set_env(rc, {"submit_throttle": {"max_queued": -3}})
    rec = Rec(sched().FakeSlurm(2001))
    out, code = kcall(kcr.cmd_rerun, rerun_args(tmp, force=False), rec)
    check("(6) rerun max_queued -3 → ❌ 종료 1 — 확인 묻기 전·sbatch 없음", code == 1 and "❌ environment.submit_throttle" in out
          and not rec.inputs and not rec.sbatches(), f"{code} {rec.inputs} {out[-400:]}")
    tmp = os.path.realpath(sched().EPT.new_tmp("c5_bad_pv_"))
    Path(tmp, "run.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    Path(tmp, "runner_config.json").write_text(json.dumps({"mode": "part_validation", "run_sh": str(Path(tmp, "run.sh")),
                                                           "environment": {"submit_throttle": {"max_queued": 0}}}), encoding="utf-8")
    rec = Rec(sched().FakeSlurm(5001))
    out, code = kcall(kcr.cmd_submit, submit_args(str(Path(tmp, "runner_config.json"))), rec)
    check("(6) part_validation submit 틀린 값 → ❌ 종료 1·sbatch 없음", code == 1 and not rec.sbatches(), f"{code} {out[-300:]}")

    # (7) 모르는 키 → ⚠️ 한 줄 뒤 그대로 낸다
    tmp, rc = cum_campaign("unk", {"submit_throttle": {"max_queued": 50, "max_concurent": 3}})
    rec = Rec(sched().FakeSlurm(1001))
    out, code = kcall(kcr.cmd_submit, submit_args(rc), rec)
    check("(7) 모르는 키 max_concurent → ⚠️ 한 줄(키 이름)·10 DOE 냄·종료 0", out.count("모르는 키 ['max_concurent']") == 1
          and len(rec.sbatches()) == 10 and code == 0, out[-500:])

    # (8) prepare 명령 — 켠 설정 한 줄, 틀린 값은 ❌ 뒤 마친다(종료 0), 키 없으면 아무 글도 없다
    for label, val, want in (("켬", {"max_queued": 200, "interval_seconds": 1}, "[submit_throttle] 큐 상한 200개"),
                             ("틀림", {"max_queued": 0}, "❌ environment.submit_throttle.max_queued"), ("없음", None, None)):
        tmp = os.path.realpath(sched().EPT.new_tmp("c5_prep_"))
        user = sched().scen10(tmp)
        if val is not None:
            user["environment"]["submit_throttle"] = val
        Path(tmp, "scenario.json").write_text(json.dumps(user, ensure_ascii=False), encoding="utf-8")
        code, out = t1.cli(["prepare", str(Path(tmp, "scenario.json"))], cwd=tmp)
        ok = code == 0 and Path(tmp, "runner_config.json").exists() and (want in out if want else "submit_throttle" not in out)
        check(f"(8) prepare submit_throttle {label} → 종료 0" + (f" · '{want}'" if want else " · 알림 없음"), ok, f"{code} {out[-500:]}")

    # (9) 함수 — 끈 곳(throttle=False)은 키가 있어도 그대로, 멈춘 뒤 check=True 는 CalledProcessError, text 없으면 bytes
    SS.reset()
    rec = Rec(sched().FakeSlurm(7001))
    real = subprocess.run
    subprocess.run = rec.run
    try:
        SS.submit_sbatch(["sbatch", "x.sh"], {"submit_throttle": {"max_queued": 1}}, throttle=False, capture_output=True,
                         text=True, encoding="utf-8", errors="replace")
        no_q = not any(is_throttle_squeue(c) for c in rec.calls)
        SS._STATE["stopped"] = "submit_throttle: 시험 멈춤"
        try:
            SS.submit_sbatch(["sbatch", "y.sh"], {"submit_throttle": {"max_queued": 1}}, capture_output=True, text=True,
                             check=True, encoding="utf-8", errors="replace")
            cpe = None
        except subprocess.CalledProcessError as e:
            cpe = e
        b = SS.submit_sbatch(["sbatch", "z.sh"], {"submit_throttle": {"max_queued": 1}}, capture_output=True)
    finally:
        subprocess.run = real
        SS.reset()
    check("(9) throttle=False 는 키가 있어도 squeue 없이 그대로 · 멈춘 뒤 check=True → CalledProcessError(까닭) · text 없으면 bytes",
          no_q and cpe is not None and "시험 멈춤" in str(cpe.stderr) and b.returncode == 1 and isinstance(b.stderr, bytes)
          and len(rec.sbatches()) == 1, f"{no_q} {cpe!r} {b!r}")
    ts = SS.throttle_settings
    check("(9) throttle_settings — 없음·false·{}·enabled false → None · 둘 다 없으면 None + ⚠️ · max_queued 만이면 간격 0·squeue 60 초",
          ts({})[0] is None and ts({"submit_throttle": False})[0] is None and ts({"submit_throttle": {}})[0] is None
          and ts({"submit_throttle": {"enabled": False, "max_queued": 3}})[0] is None
          and ts({"submit_throttle": {"poll_seconds": 5}})[0] is None and len(ts({"submit_throttle": {"poll_seconds": 5}})[1]) == 1
          and ts({"submit_throttle": {"max_queued": 3}})[0] == {"max_queued": 3, "interval_seconds": 0.0, "poll_seconds": 60.0})


TESTS = {"A135": test_a135, "A133": test_a133, "A101": test_a101, "A101T": test_a101_throttle}


def main():
    want = [a.upper() for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    for k in want:
        try:
            TESTS[k]()
        except Exception as e:   # 고치기 전 코드로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
    pk = t1.runner_env()["safe"] / "pkill.calls"
    check("가짜 pkill 은 한 번도 불리지 않았다(SLURM_JOB_ID 가 없어 러너 정리 경로가 돌지 않는다)", n_calls(pk) == 0,
          f"{n_calls(pk)}")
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
