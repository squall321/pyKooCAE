# 전처리 미룬 일 묶음 C8(KooChainRun large-scale 뒤끝·1 단계 부산물 경쟁)을 가짜 Slurm·실제 KMM·가짜 LS-DYNA 로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c8.py [A184 …]
      (인자를 주면 그 항목만. 실제 sbatch·scancel·scontrol·LS-DYNA 는 부르지 않는다 — Slurm 명령은 subprocess 가로채기와 기록만
      하는 가짜 실행 파일, LS-DYNA 는 합성 dynain 을 쓰는 가짜, 러너 정리 경로(pkill)는 가짜만 PATH 앞에 둔다)
      C8_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도).
      가짜 Slurm·명령 가로채기는 tests/test_pre_deferred_c5.py, 배열 작업 bash 실행은 tests/test_pre_deferred_c7.py, 러너·Designer
      도우미는 tests/test_pre_deferred_t1.py 것을 같은 나무로.

  [A184] large-scale(배열 %N)은 배열 스크립트가 DROP 설정(build_drop_attitude_config)·DROP 덱(Run_1/DropSet.k)만 만드는데, 시나리오의
         THERM·IMPACT·VIBRATION·REMAP 스텝도 말없이 그 DROP 설정으로 냈다(종료 0) → submit --mode large-scale·LargeScaleDOEManager 홀로
         ·validate-scenario --mode large-scale 이 🔴 한 줄(어느 스텝·일반 submit --mode cumulative 로)·종료 1, sbatch·스크립트·
         runid 폴더·jobs.json 없음. DROP 만 든 large-scale·누적 submit·--mode 없는 validate-scenario 는 그대로
  [A186] 1 단계 KMM(RunDirectoryMode)이 원래 모델 옆에 <모델>_dump.k(리더 덤프)·<모델>_drop.k(기본 출력)를 썼다 — 읽는 곳은 없다(strace:
         KMM·DTI·LS-DYNA 모두 Run 폴더 덱을 읽는다). DOE 들이 같은 두 파일을 함께 썼고(덱은 흐트러지지 않았다 — 동시·차례 덱 같음),
         모델 폴더가 읽기 전용이면 그 쓰기에서 PermissionError 로 1 단계 KMM 이 종료 1(DOE 모두 실패) → KMM 은 RunDirectoryMode 로 Run
         폴더에 덱을 쓰는 모드(DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST·THERMAL_LOAD·VIBRATION_LOAD)가 마지막이면 둘 다 쓰지 않는다.
         기본 출력이 하위 폴더 인클루드를 모델 폴더에 베끼던 것(sub/parts.k → parts.k)도 함께. 판정: large-scale 배열 작업·누적 러너
         동시 실행에 부산물 없음·덱 같음, 읽기 전용 모델 폴더에서 1 단계가 돈다, 인클루드 모델의 모델 폴더가 그대로(덱은 인클루드를
         풀어 담는다), RunDirectoryMode 없는 KMM(·Run 폴더에 쓰지 않는 TRANSFORM)은 예전처럼 입력 옆에 쓴다
  [A185] large-scale 단계 설정이 누적 러너가 같은 runner_config 로 넘기는 키 셋을 빠뜨렸다 — part_doe 이동(scenario.doe_part_moves
         [DOE][apply_step])·runner_config preserve_includes·cumulative.step_params 의 thermal_carry. part_doe DOE 들이 이동 없이 같은
         덱으로 돌았다(조용한 중복) → 같은 키를 넘긴다. 판정: DOE·스텝마다 step_config.txt = 누적 러너 단계 설정(경로·RunDirectoryMode·
         *Info·*Description·RunID 줄 빼고), 배열 작업(실제 KMM)의 덱·DTI 설정 = 누적 러너 것, DOE 둘 덱이 다르다(이동이 실렸다).
         상대 *INCLUDE 는 KMM 이 덱에 풀어 담아(Run_1/DropSet.k 에 *INCLUDE 줄이 없다 — [A186] (4)) 옮길 것이 없다
  [A188] KooChainRun health 가 large-scale 단계 폴더의 덱을 단계 마무리(finish-step)가 남긴 provenance.json 에서만 찾아, 그 기록이 없는
         캠페인(health 블록·postprocess.enabled 없음)은 덱 없이 판정했다(목표 시각 d3hsp·단위 모름) → provenance 덱, 없으면 Run_1/DropSet.k.
         health <runner_config>·health <단계 폴더> 둘 다. 판정 규칙(invalid 종료 1 · 그 밖 0)은 그대로, provenance 덱이 있으면 그것이 먼저
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("C8_ROOT"):
    os.environ["C7_ROOT"] = os.environ["C8_ROOT"]   # C7·C5 도우미(가짜 Slurm·가로채기)·T1 도우미(러너·KMM 감싸개)도 같은 나무로
else:
    os.environ.pop("C7_ROOT", None)
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_c7 as c7   # noqa: E402 — 배열 작업 bash 실행·가짜 실행 파일·누적 러너 대조
import test_pre_deferred_c1 as C1   # noqa: E402 — large-scale 가짜 Slurm

c5, t1 = c7.c5, c7.t1
CODE = c5.CODE
PY = c5.PY
GEN = CODE / "occProject" / "Generators"
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


def red_lines(out):
    return [ln for ln in out.splitlines() if ln.startswith("🔴")]


# ── [A184] large-scale 은 DROP 스텝만 — 다른 모드 스텝은 submit·validate-scenario 가 막는다 ─────────────────────────
CURVE = {"kind": "inline", "points": [[0, 0], [0.0005, 500], [0.001, 0]]}


def user_of(kind, tmp):
    """보드·칩 모델(t1.model_stack — kcr_campaign 이 쓴다) 시나리오: therm(THERM→DROP·각도 둘)·impact(IMPACT·위치 둘)·
    vib(VIBRATION·진동 explicit)·drop(DROP×2·각도 하나)."""
    if kind == "therm":
        user = t1.therm_user(tmp, ["HOT"], seq=("THERM", "DROP"), angles=2)
        user["simulation_params"].update(dict(t1.DROP_SIM))
        return user
    if kind == "impact":
        return {"project_name": "C8Imp", "base_dir": tmp,
                "simulation_params": {"impact": {"type": "Sphere", "dimension": 2, "height": 50, "mesh_size": 1,
                                                 "dimension_damper": [1, 1, 1], "density": 7.85e-09, "youngs_modulus": 201000.0,
                                                 "poisson_ratio": 0.3, "tFinal": 0.001, "dt": 1e-05, "offset_distance": 0.01},
                                      "wall": {"density": 1e-09, "youngs_modulus": 10000.0, "poisson_ratio": 0.3}},
                "scenarios": [{"scenario_name": "Imp", "template": "model.k",
                               "position_source": {"source_type": "grid_nxm",
                                                   "grid_nxm": {"nx": 2, "ny": 1, "bbox": [5, 5, 25, 15]}},
                               "cumulative": {"num_steps": 1, "mode_sequence": ["IMPACT"]}}]}
    if kind == "vib":
        return {"project_name": "C8Vib", "base_dir": tmp, "simulation_params": {"tFinal": 0.001, "dt": 1e-06},
                "scenarios": [{"scenario_name": "Vib", "template": "model.k",
                               "vibration_source": {"source_type": "explicit_factors", "direction": "Z", "load_type": "Force",
                                                    "relative_mode": "Explicit", "base_curve": CURVE,
                                                    "explicit_factors": [[1, 1.0], [2, 0.5]]},
                               "cumulative": {"num_steps": 1, "mode_sequence": ["VIBRATION"]}}]}
    return {"project_name": "C8Drop", "base_dir": tmp, "simulation_params": dict(t1.DROP_SIM),
            "scenarios": [{"scenario_name": "Drop", "template": "model.k",
                           "angle_source": {"source_type": "explicit",
                                            "explicit": {"angles": [{"name": "A", "roll": 15, "pitch": 10, "yaw": 0}]}},
                           "cumulative": {"num_steps": 2, "mode_sequence": ["DROP", "DROP"]}}]}


def campaign(kind, tag):
    """kind 시나리오 → prepare(Designer) → (폴더, runner_config 경로, dict)."""
    tmp = new_tmp(f"c8_{tag}_")
    return t1.kcr_campaign(tag, user_of(kind, tmp))


def ls_submit(rcp, data, rec):
    """submit --mode large-scale(노드 1 × 1 → %1)을 가로챈 subprocess 로 → (화면, 종료 코드)."""
    return c5.kcall(c5.load_kcr().cmd_submit, c5.submit_args(rcp, mode="large-scale", nodes=1, jobs_per_node=1, data_root=data), rec)


def blocked(label, tmp, data, out, code, rec, want_modes):
    """막힌 large-scale 공통 판정 — 종료 1·🔴 한 줄(모드·일반 submit)·sbatch·배열 스크립트·jobs.json·데이터 폴더 없음."""
    reds = red_lines(out)
    check(f"{label} → 종료 1 · 🔴 한 줄({'·'.join(want_modes)} 스텝·DROP 만·'--mode cumulative' 로) · sbatch 없음",
          code == 1 and len(reds) == 1 and all(m in reds[0] for m in want_modes) and "DROP" in reds[0]
          and "--mode cumulative" in reds[0] and "(종료 코드 1)" in reds[0] and not rec.sbatches(),
          f"code={code} reds={reds} sbatch={rec.sbatches()} {out[-600:]}")
    check(f"  {label}: 배열 스크립트(slurm_*_Array.sh)·jobs.json·데이터 루트 아래 폴더(runid 단계 폴더)를 만들지 않는다",
          not list(Path(tmp).glob("slurm_*_Array.sh")) and not Path(tmp, "jobs.json").exists() and not os.listdir(data),
          f"{[p.name for p in Path(tmp).glob('slurm_*')]} jobs={Path(tmp, 'jobs.json').exists()} data={os.listdir(data)}")


def test_a184():
    print("[A184] large-scale 은 DROP 스텝만 돈다 — THERM·IMPACT·VIBRATION 스텝이 든 runner_config 는 submit·validate-scenario 가 🔴 종료 1")
    # (1)~(3) submit --mode large-scale — 예전엔 종료 0 으로 그 스텝도 DROP 설정(step_config)·DROP 배열 스크립트로 냈다
    for i, (kind, modes) in enumerate((("therm", ["THERM"]), ("impact", ["IMPACT"]), ("vib", ["VIBRATION"])), 1):
        tmp, rcp, rc = campaign(kind, f"a184_{kind}")
        step_modes = sorted({s.get("mode") for sc in rc.get("scenarios", []) for s in sc.get("steps", [])})
        data = new_tmp(f"c8_a184_{kind}_data_")
        rec = c5.Rec(C1.FakeSlurmLS(1001))
        out, code = ls_submit(rcp, data, rec)
        blocked(f"({i}) {kind} 시나리오(runner_config 스텝 모드 {step_modes}) submit --mode large-scale", tmp, data, out, code,
                rec, modes)

    # (4) LargeScaleDOEManager 홀로(python -m Runner.LargeScaleDOEManager …) — 같은 막음
    from Runner import LargeScaleDOEManager as LSM
    tmp, rcp, rc = campaign("therm", "a184_main")
    data = new_tmp("c8_a184_main_data_")
    rec = c5.Rec(C1.FakeSlurmLS(1001))
    argv = sys.argv
    sys.argv = ["LargeScaleDOEManager.py", rcp, "--data-root", data, "--nodes", "1", "--jobs-per-node", "1"]
    try:
        out, code = c5.kcall(lambda _a: LSM.main(), None, rec)
    finally:
        sys.argv = argv
    blocked("(4) LargeScaleDOEManager 홀로 — THERM→DROP", tmp, data, out, code, rec, ["THERM"])

    # (5) 대조 — DROP 만 든 large-scale 은 예전 그대로 낸다(바이트는 C5 15 경로 GOLDEN 이 본다), 누적 submit 은 THERM 도 낸다
    tmp, rcp, rc = campaign("drop", "a184_drop")
    data = new_tmp("c8_a184_drop_data_")
    rec = c5.Rec(C1.FakeSlurmLS(1001))
    out, code = ls_submit(rcp, data, rec)
    check("(5) DROP×2 large-scale → 종료 0 · 🔴 없음 · 단계 배열 sbatch 2 번",
          code == 0 and not red_lines(out) and len(rec.sbatches()) == 2, f"code={code} {red_lines(out)} {out[-400:]}")
    tmp, rcp, rc = campaign("therm", "a184_cum")
    rec = c5.Rec(c5.sched().FakeSlurm(1001))
    out, code = c5.kcall(c5.load_kcr().cmd_submit, c5.submit_args(rcp), rec)
    check("  (5) THERM→DROP 누적 submit(--mode cumulative, 기본) → 종료 0 · 🔴 없음 · DOE 2 잡",
          code == 0 and not red_lines(out) and len(rec.sbatches()) == 2, f"code={code} {red_lines(out)} {out[-400:]}")

    # (6) validate-scenario --mode large-scale — 같은 판정(runner_config 를 쓰지 않는다). --mode 없으면 예전 그대로
    tmp = new_tmp("c8_a184_vs_")
    Path(tmp, "model.k").write_text(t1.model_stack())
    for kind in ("therm", "drop"):
        Path(tmp, f"{kind}.json").write_text(json.dumps(user_of(kind, tmp), ensure_ascii=False, indent=1), encoding="utf-8")
    code, out = t1.cli(["validate-scenario", "therm.json", "--mode", "large-scale"], cwd=tmp)
    reds = red_lines(out)
    check("(6) validate-scenario THERM→DROP --mode large-scale → 종료 1 · 🔴 한 줄(THERM·'--mode cumulative') · 통과 줄 없음",
          code == 1 and len(reds) == 1 and "THERM" in reds[0] and "--mode cumulative" in reds[0] and "✅" not in out,
          f"code={code} {out[-600:]}")
    code0, out0 = t1.cli(["validate-scenario", "therm.json"], cwd=tmp)
    check("  (6) --mode 없음(누적) → 종료 0 · 통과 줄 · 🔴 없음(예전 그대로)", code0 == 0 and "✅" in out0 and not red_lines(out0),
          f"code={code0} {out0[-400:]}")
    codea, outa = t1.cli(["validate-scenario", "drop.json", "--mode", "large-scale"], cwd=tmp)
    codeb, outb = t1.cli(["validate-scenario", "drop.json"], cwd=tmp)
    check("  (6) DROP×2 --mode large-scale → 종료 0 · 화면이 --mode 없을 때와 같다",
          codea == 0 and codeb == 0 and outa == outb and "✅" in outa, f"{codea} {codeb} {outa[-300:]} | {outb[-300:]}")


# ── [A186] 1 단계 KMM DROP 이 원래 모델 옆에 <모델>_dump.k·_drop.k 를 쓰던 것 ─────────────────────────
ANG2 = [{"name": "A", "roll": 15, "pitch": 10, "yaw": 0}, {"name": "B", "roll": 40, "pitch": 5, "yaw": 0}]
DROP_SIM = {"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 1.9e-09, "youngs_modulus": 24000.0, "poisson_ratio": 0.15,
            "drop_surface": {"type": "Plane", "size": [60, 60, 5], "mesh": [6, 6, 1]}}


def two_doe_campaign(tag, steps=1):
    """보드·칩 모델 · 각도 둘(DOE 둘) · DROP × steps — KMM·mpirun 은 C7 가짜 실행 파일 → (폴더, rc 경로, dict)."""
    b = c7.fake_bin()
    tmp = new_tmp(f"c8_{tag}_")
    user = {"project_name": "C8Two", "base_dir": tmp, "simulation_params": json.loads(json.dumps(DROP_SIM)),
            "scenarios": [{"scenario_name": "Two", "template": "model.k",
                           "angle_source": {"source_type": "explicit", "explicit": {"angles": ANG2}},
                           "cumulative": {"num_steps": steps, "mode_sequence": ["DROP"] * steps}}]}
    tmp, rcp, rc = t1.kcr_campaign(tag, user)
    rc["environment"].update(koomeshmodifier_path=b["kmm"], mpi_path=b["mpi"])
    Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    return tmp, rcp, rc


def side_files(tmp):
    """모델 폴더에 KMM 이 쓴 부산물(<모델>_*.k — model_dump.k·model_drop.k 등) 이름들."""
    return sorted(p.name for p in Path(tmp).glob("model_*.k"))


def split_model(tmp):
    """보드·칩 모델을 본 파일(노드·요소) + 하위 폴더 인클루드 sub/parts.k(*PART·*SECTION·*MAT) 로 — 본 파일이 상대 *INCLUDE sub/parts.k."""
    head, rest = t1.model_stack().split("*NODE", 1)
    Path(tmp, "sub").mkdir(exist_ok=True)
    Path(tmp, "sub", "parts.k").write_text("*KEYWORD\n" + head.replace("*KEYWORD\n", "") + "*END\n")
    Path(tmp, "model.k").write_text("*KEYWORD\n*INCLUDE\nsub/parts.k\n*NODE" + rest)


def array_env():
    b = c7.fake_bin()
    env = dict(os.environ, PATH=f"{b['safe']}:{os.environ['PATH']}", SLURM_ARRAY_JOB_ID="1001", PYTHONDONTWRITEBYTECODE="1",
               MPLBACKEND="Agg")
    env.pop("SLURM_JOB_ID", None)
    return env


def at_once(cmds):
    """명령 여럿을 동시에 → [종료 코드]. 출력은 파이프가 아니라 파일로(파이프가 차면 앞 프로세스를 기다리느라 차례로 돌게 된다)."""
    logs = Path(new_tmp("c8_logs_"))
    procs = []
    for i, (cmd, cwd, env) in enumerate(cmds):
        with open(logs / f"{i}.out", "w") as f:
            procs.append(subprocess.Popen(cmd, cwd=str(cwd), stdout=f, stderr=subprocess.STDOUT, env=env))
    return [p.wait(timeout=1800) for p in procs]


def run_tasks_at_once(script, tasks):
    """배열 작업 여럿을 동시에 bash 로 → [종료 코드]."""
    return at_once([(["bash", str(script)], Path(script).parent, dict(array_env(), SLURM_ARRAY_TASK_ID=str(t))) for t in tasks])


def kcr_run_at_once(rcp, does, cwd):
    """누적 러너(KooChainRun run <rc> --doe N)를 DOE 여럿 동시에 → [종료 코드]."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg")
    env.pop("SLURM_JOB_ID", None)
    return at_once([([PY, str(CODE / "KooChainRun"), "run", str(rcp), "--doe", str(d)], cwd, env) for d in does])


def statuses(rc):
    try:
        return sorted(v.get("status") for v in t1.runs_of(rc).values())
    except (OSError, ValueError, KeyError):
        return []


def test_a186():
    print("[A186] 1 단계 KMM DROP(RunDirectoryMode) 이 원래 모델 옆에 <모델>_dump.k·_drop.k 를 쓰지 않는다 — DOE 동시 쓰기·읽기 전용 모델 폴더")
    # (1) large-scale — Step 1 배열 작업 둘을 동시에. 덱은 차례로 돈 것과 같다
    tmp, rcp, rc = two_doe_campaign("a186_ls")
    data = new_tmp("c8_a186_ls_data_")
    out, code = ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    proj, sh = Path(data, "C8Two"), c7.ls_scripts(tmp)[0]
    rcs = run_tasks_at_once(sh, (0, 1))
    conc = {t: c7.deck_body(c7.read(c7.step_dir(proj, 1, t) / "Run_1" / "DropSet.k")) for t in (0, 1)}
    check("(1) large-scale Step 1 배열 작업 둘 동시 → 둘 다 종료 0 · .lock · 모델 폴더에 KMM 부산물(<모델>_*.k) 없음"
          "(예전 model_dump.k·model_drop.k 를 DOE 가 함께 썼다)",
          rcs == [0, 0] and all((c7.step_dir(proj, 1, t) / ".lock").is_file() for t in (0, 1)) and side_files(tmp) == [],
          f"rc={rcs} 부산물={side_files(tmp)}")
    data2 = new_tmp("c8_a186_ls2_data_")
    ls_submit(rcp, data2, c5.Rec(C1.FakeSlurmLS(2001)))
    seq = {t: (c7.run_array_task(sh, t).returncode, c7.deck_body(c7.read(c7.step_dir(Path(data2, "C8Two"), 1, t) / "Run_1"
                                                                           / "DropSet.k"))) for t in (0, 1)}
    check("  (1) 동시에 돈 덱(Run_1/DropSet.k) = 차례로 돈 덱 · DOE 둘 덱은 서로 다르다(각도)",
          all(seq[t][0] == 0 and conc[t] and conc[t] == seq[t][1] for t in (0, 1)) and conc[0] != conc[1],
          f"{[seq[t][0] for t in (0, 1)]} {[len(conc[t]) for t in (0, 1)]}")

    # (2) 누적 러너 — KooChainRun run --doe 1·2 동시
    tmp, rcp, rc = two_doe_campaign("a186_cum")
    rcs = kcr_run_at_once(rcp, (1, 2), tmp)
    check("(2) 누적 러너 run --doe 1·2 동시 → 둘 다 종료 0·completed · 모델 폴더에 KMM 부산물 없음",
          rcs == [0, 0] and statuses(rc) == ["completed", "completed"] and side_files(tmp) == [],
          f"rc={rcs} {statuses(rc)} 부산물={side_files(tmp)}")

    # (3) 모델 폴더 읽기 전용(0555 — 모델 파일 0444) — 예전엔 부산물을 못 써 1 단계 KMM 이 종료 1(DOE 모두 실패)
    tmp, rcp, rc = two_doe_campaign("a186_ro")
    data = new_tmp("c8_a186_ro_data_")
    ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    proj, sh = Path(data, "C8Two"), c7.ls_scripts(tmp)[0]
    os.makedirs(rc["project"]["output_dir"], exist_ok=True)          # 누적 러너 결과·로컬 실행 폴더는 쓸 수 있게(모델 폴더만 읽기 전용)
    os.makedirs(rc["environment"]["apptainer_tmpdir"], exist_ok=True)
    os.chmod(Path(tmp, "model.k"), 0o444)
    os.chmod(tmp, 0o555)
    try:
        r = c7.run_array_task(sh, 0)
        rcs = kcr_run_at_once(rcp, (1,), rc["project"]["output_dir"])
        why = [ln for ln in r.stdout.splitlines() if "Permission" in ln or "❌" in ln][-2:]
    finally:
        os.chmod(tmp, 0o755)
    check("(3) 읽기 전용 모델 폴더 — large-scale Step 1 배열 작업 종료 0·.lock · 누적 러너 run --doe 1 종료 0·completed",
          r.returncode == 0 and (c7.step_dir(proj, 1, 0) / ".lock").is_file() and rcs == [0] and statuses(rc) == ["completed"],
          f"배열 rc={r.returncode} {why} · 누적 rc={rcs} {statuses(rc)}")

    # (4) 상대 *INCLUDE(하위 폴더)가 든 모델 — 예전엔 기본 출력이 인클루드를 모델 폴더에 베꼈다(sub/parts.k → parts.k). 이제 모델 폴더에
    #     아무것도 쓰지 않는다. 덱은 인클루드를 풀어 담는다(*INCLUDE 줄 없음 — Run 폴더 덱만으로 돈다)
    tmp, rcp, rc = two_doe_campaign("a186_inc")
    split_model(tmp)
    data = new_tmp("c8_a186_inc_data_")
    ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    before = sorted(p.name for p in Path(tmp).iterdir())
    r = c7.run_array_task(c7.ls_scripts(tmp)[0], 0)
    # 시험 캠페인은 apptainer_tmpdir 을 모델 폴더 안 apptmp 로 둔다(배열 스크립트가 만드는 잡 임시 폴더) — 그것은 빼고 본다
    new = sorted({p.name for p in Path(tmp).iterdir()} - set(before) - {"apptmp"})
    deck = c7.read(c7.step_dir(Path(data, "C8Two"), 1, 0) / "Run_1" / "DropSet.k")
    check("(4) 하위 폴더 인클루드 모델 — 배열 작업 종료 0 · 모델 폴더에 새 파일 없음(예전 parts.k·model_dump.k·model_drop.k) · 덱에 "
          "*INCLUDE 없이 두 파트",
          r.returncode == 0 and not new and "*INCLUDE" not in deck.upper() and "Board_FR4" in deck and "Chip_Si" in deck,
          f"rc={r.returncode} 새 파일={new}")

    # (5) 대조 — 결과를 Run 폴더에 쓰지 않는 KMM 은 예전 그대로 입력 옆에 쓴다
    d = Path(new_tmp("c8_a186_plain_"))
    (d / "model.k").write_text(t1.model_stack())
    drop_opt = ("*Inputfile\nmodel.k\n*Mode\nDROP_ATTITUDE,1\n**DropAttitude,1\nEulerRolling,15\nEulerPitching,10\nEulerYawing,0\n"
                "Height,50\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\nInitialAngularVelocityX,0\n"
                "InitialAngularVelocityY,0\nInitialAngularVelocityZ,0\nOffsetDistance,0.05\nDensity,1.9e-09\n"
                "YoungsModulus,24000.0\nPoissonRatio,0.15\ntFinal,0.001\ndt,0.0001\nDropSurface,Plane,60,60,5,6,6,1\n"
                "**EndDropAttitude\n*End\n")
    (d / "opt.txt").write_text(drop_opt)
    r1 = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), "opt.txt"], cwd=str(d), capture_output=True, text=True,
                        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg"))
    (d / "opt2.txt").write_text("*Inputfile\nmodel.k\n*RunDirectoryMode,True,runs\n*Mode\nTRANSFORM,1\n**Transform,1\n"
                                "Translation,1,0,0\n**EndTransform\n*End\n")
    r2 = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), "opt2.txt"], cwd=str(d), capture_output=True, text=True,
                        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg"))
    check("(5) RunDirectoryMode 없는 DROP_ATTITUDE → 예전처럼 model_drop.k·model_dump.k · RunDirectoryMode 라도 Run 폴더에 쓰지 않는 "
          "TRANSFORM → model_trans.k",
          r1.returncode == 0 and r2.returncode == 0 and {"model_drop.k", "model_dump.k", "model_trans.k"} <= set(side_files(d)),
          f"{r1.returncode} {r2.returncode} {side_files(d)}")


# ── [A185] large-scale 단계 설정 = 누적 러너 단계 설정 — part_doe 이동·preserve_includes·스텝 thermal_carry ─────────────────────────
PD_CASES = {"sampling": {"method": "explicit"},
            "cases": [{"name": "MA", "moves": [{"pid": 2, "dx": 2.0}]}, {"name": "MB", "moves": [{"pid": 2, "dx": -2.0, "dy": 1.0}]}]}


def move_campaign(tag):
    """보드·칩 모델 · 각도 하나 × part_doe 이동 둘(칩 PID 2 — DOE 둘) · DROP × 2 · 스텝 2 thermal_carry · runner_config preserve_includes
    (누적 러너가 runner_config 에서 읽는 키 — Designer 는 쓰지 않아 손으로 넣는다. 모델에 맞는 인클루드는 없다) → (폴더, rc 경로, dict)."""
    b = c7.fake_bin()
    tmp = new_tmp(f"c8_{tag}_")
    user = {"project_name": "C8Move", "base_dir": tmp,
            "simulation_params": {"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 1.9e-09, "youngs_modulus": 24000.0,
                                  "poisson_ratio": 0.15, "drop_surface": {"type": "Plane", "size": [60, 60, 5], "mesh": [6, 6, 1]}},
            "scenarios": [{"scenario_name": "Move", "template": "model.k",
                           "angle_source": {"source_type": "explicit",
                                            "explicit": {"angles": [{"name": "A", "roll": 15, "pitch": 10, "yaw": 0}]}},
                           "part_doe": json.loads(json.dumps(PD_CASES)),
                           "cumulative": {"num_steps": 2, "mode_sequence": ["DROP", "DROP"],
                                          "step_params": {"2": {"thermal_carry": "hold_temperature"}}}}]}
    tmp, rcp, rc = t1.kcr_campaign(tag, user)
    rc["environment"].update(koomeshmodifier_path=b["kmm"], mpi_path=b["mpi"])
    rc["preserve_includes"] = ["nothing_*.k"]
    Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    return tmp, rcp, rc


def norm_cfg(text):
    """단계 설정 비교용 — 자리마다 다른 줄(*Inputfile 경로·*RunDirectoryMode·*Info·*Description 메타·RunID)을 뺀 줄들."""
    out, lines = [], text.splitlines()
    for i, ln in enumerate(lines):
        if (i > 0 and lines[i - 1] == "*Inputfile") or ln.startswith(("*RunDirectoryMode", "*Info,", "*Description,", "RunID,")):
            continue
        out.append(ln)
    return out


def test_a185():
    print("[A185] large-scale 단계 설정이 누적 러너 단계 설정과 같은 키를 받는다 — part_doe 이동·preserve_includes·스텝 thermal_carry")
    tmp, rcp, rc = move_campaign("a185")
    data = new_tmp("c8_a185_data_")
    rec = c5.Rec(C1.FakeSlurmLS(1001))
    out, code = ls_submit(rcp, data, rec)
    proj = Path(data, "C8Move")
    n_doe = int(rc["scenario"]["doe_count"])
    check(f"(0) prepare — DOE {n_doe}(각도 1 × 이동 2) · submit --mode large-scale 종료 0",
          n_doe == 2 and code == 0, f"{n_doe} code={code} {out[-300:]}")
    R = t1.bare_runner(rc)
    same, cfgs = [], {}
    with t1.quiet():
        for doe in range(1, n_doe + 1):
            for st in rc["scenario"]["steps"]:
                p = R._create_step_config(doe, st)
                runner_txt = Path(p).read_text(encoding="utf-8")
                os.unlink(p)
                ls_txt = c7.read(c7.step_dir(proj, st["step"], doe - 1) / "step_config.txt")
                cfgs[(doe, st["step"])] = ls_txt
                same.append((doe, st["step"], bool(ls_txt) and norm_cfg(ls_txt) == norm_cfg(runner_txt)))
    check("(1) DOE·스텝마다 large-scale step_config.txt = 누적 러너 단계 설정(경로·RunDirectoryMode·*Info·*Description·RunID 빼고)",
          all(s for _, _, s in same), str([x for x in same if not x[2]]))
    moves = {d: [ln for ln in cfgs[(d, 1)].splitlines() if ln.startswith("Translate,")] for d in (1, 2)}
    check("  (1) Step 1 은 DOE 마다 제 이동(PART_TRANSLATE — MA: 칩 dx 2 · MB: dx -2·dy 1), Step 2 는 이동 없음(앞 단계 형상을 잇는다)",
          sorted(moves.values()) == [["Translate,2,-2.0,1.0,0.0"], ["Translate,2,2.0,0.0,0.0"]]
          and all("PART_TRANSLATE" not in cfgs[(d, 2)] for d in (1, 2)), str(moves))
    check("  (1) 모든 단계 설정에 *PreserveIncludes(runner_config preserve_includes) · Step 2 에 ThermalCarry,hold_temperature",
          all("*PreserveIncludes\nnothing_*.k\n" in t for t in cfgs.values())
          and all(("ThermalCarry,hold_temperature" in cfgs[(d, s)]) == (s == 2) for d in (1, 2) for s in (1, 2)),
          str({k: [ln for ln in v.splitlines() if ln.startswith(("ThermalCarry", "*Preserve"))] for k, v in cfgs.items()}))

    # (2) 끝까지 — 배열 작업(실제 KMM·가짜 LS-DYNA)과 같은 runner_config 의 누적 러너가 만든 단계 덱·DTI 설정이 같다
    c7.reset_calls()
    rcs = []
    for s, sh in enumerate(c7.ls_scripts(tmp), 1):
        for t in range(n_doe):
            r = c7.run_array_task(sh, t)
            rcs.append((s, t, r.returncode, r.stdout[-300:] if r.returncode else ""))
    check("(2) 배열 작업 Step 1·2 × DOE 둘 모두 종료 0", all(x[2] == 0 for x in rcs), str([x for x in rcs if x[2]]))
    Rn = t1.new_runner(rcp)
    norm = {}
    with t1.captured():
        for doe in range(1, n_doe + 1):
            for st in rc["scenario"]["steps"]:
                ok = Rn.run_single_step(doe, st)
                rr = t1.runs_of(rc).get(t1.alias_of(rc, doe, st["step"]), {})
                run = t1.run_folder(rc, rr)
                norm[(doe, st["step"])] = (rr.get("status"), c7.read(run / "DropSet.k"),
                                           c7.read(run / "DynamicRelaxation" / "dynaintoinitial.txt"))
    check("  (2) 누적 러너(대조) — DOE 둘 × 스텝 둘 completed", [v[0] for v in norm.values()] == ["completed"] * 4,
          str({k: v[0] for k, v in norm.items()}))
    eq = []
    for (doe, s), (_st, n_deck, n_dti) in sorted(norm.items()):
        sd = c7.step_dir(proj, s, doe - 1) / "Run_1"
        ls_deck, ls_dti = c7.read(sd / "DropSet.k"), c7.read(sd / "DynamicRelaxation" / "dynaintoinitial.txt")
        eq.append((doe, s, bool(ls_deck) and c7.deck_body(ls_deck) == c7.deck_body(n_deck),
                   bool(ls_dti) and c7.dti_body(ls_dti) == c7.dti_body(n_dti)))
    check("  (2) DOE·스텝마다 large-scale 덱(Run_1/DropSet.k)·KMM DTI 설정 = 누적 러너 것(주석·DynainPath 경로 빼고)",
          all(a and b for _, _, a, b in eq), str([x for x in eq if not (x[2] and x[3])]))
    d1 = c7.deck_body(c7.read(c7.step_dir(proj, 1, 0) / "Run_1" / "DropSet.k"))
    d2 = c7.deck_body(c7.read(c7.step_dir(proj, 1, 1) / "Run_1" / "DropSet.k"))
    check("  (2) DOE 1·2 의 Step 1 덱이 서로 다르다 — 이동이 덱에 실렸다(예전엔 이동 없이 같은 덱 둘)", bool(d1) and d1 != d2,
          f"{len(d1)} {len(d2)}")


# ── [A188] large-scale health — finish-step 기록이 없어도 Run_1/DropSet.k 로 덱을 잡는다 ─────────────────────────
REAL_RUN = Path("/data/koopark/Test_005_Fibonacci_100/output/Run_20260602_200105_01cc5f")   # 실제 정상 런(C4 A88 시험과 같은 것)


def ls_step(proj, t, normal=True):
    """C7 뒤 large-scale 단계 폴더 하나(runid_XXXXX/Step001) — 실제 정상 런의 d3hsp·mes0000·glstat·step_config 를 단계 폴더에 바로,
    덱은 KMM Run 폴더 Run_1/DropSet.k(링크 — 배열 작업이 LS-DYNA 에 넘기는 자리), provenance.json 없음(health 블록·postprocess 가
    없어 finish-step 이 돌지 않은 캠페인). normal=False 면 정상 종료 문구를 지운다."""
    step = Path(proj) / f"runid_{t:05d}" / "Step001"
    (step / "Run_1").mkdir(parents=True)
    for n in ("d3hsp", "mes0000", "glstat"):
        text = (REAL_RUN / "Output" / n).read_text(encoding="utf-8", errors="replace")
        if not normal:
            text = text.replace("N o r m a l    t e r m i n a t i o n", " " * 36)
        (step / n).write_text(text, encoding="utf-8")
    (step / "step_config.txt").write_text((REAL_RUN / "step_config.txt").read_text(encoding="utf-8"), encoding="utf-8")
    os.symlink(REAL_RUN / "DropSet.k", step / "Run_1" / "DropSet.k")
    return step


def health_call(kcr, target):
    """KooChainRun health <target> (binout 없이) → (화면, 종료 코드)."""
    import argparse
    import contextlib
    import io
    args = argparse.Namespace(target=str(target), thresholds=None, no_binout=True, no_write=False, json=False, config=None, deck=None)
    buf, code = io.StringIO(), 0
    try:
        with contextlib.redirect_stdout(buf):
            kcr.cmd_health(args)
    except SystemExit as e:
        code = e.code
    return buf.getvalue(), code


def hjson(step):
    p = Path(step, "health.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def test_a188():
    print("[A188] large-scale 캠페인 health — finish-step 기록(provenance.json)이 없으면 Run_1/DropSet.k 로 덱을 잡는다(판정 규칙은 그대로)")
    kcr = c5.load_kcr()
    root = Path(new_tmp("c8_a188_"))
    proj = root / "data" / "LsC8"
    s_ok, s_bad = ls_step(proj, 0), ls_step(proj, 1, normal=False)
    (root / "output").mkdir()
    rcp = root / "runner_config.json"
    rcp.write_text(json.dumps({"project": {"name": "LsC8", "output_dir": str(root / "output"),
                                           "model_file": str(REAL_RUN / "DropSet.k")},
                               "environment": {"ncpu": 1}, "health": {"binout": False}}, indent=1), encoding="utf-8")
    (root / "jobs.json").write_text(json.dumps({"mode": "large-scale", "project_dir": str(proj), "jobs": {}}), encoding="utf-8")
    out, code = health_call(kcr, rcp)
    h_ok, h_bad = hjson(s_ok), hjson(s_bad)
    table = (root / "output" / "health_table.csv")
    check("(1) health <runner_config>(large-scale, provenance 없음) — 단계 폴더 둘을 덱 ENDTIM 기준으로(예전엔 '생성 덱 없음'·d3hsp 기준)",
          [h.get("target_end_time_source") for h in (h_ok, h_bad)] == ["덱 ENDTIM", "덱 ENDTIM"]
          and not any("생성 덱 없음" in (h.get("missing") or []) for h in (h_ok, h_bad))
          and table.is_file() and str(s_ok) in table.read_text(encoding="utf-8"),
          f"{[(h.get('target_end_time_source'), h.get('missing')) for h in (h_ok, h_bad)]} {out[-300:]}")
    check("  (1) 판정 규칙은 그대로 — 정상 종료 문구 없는 단계는 invalid, 정상은 invalid 아님 · 단위(덱)를 안다",
          h_bad.get("verdict") == "invalid" and h_ok.get("verdict") in ("valid", "warn") and h_ok.get("units"),
          f"{h_ok.get('verdict')} {h_bad.get('verdict')} {h_ok.get('units')} {h_ok.get('reasons')}")

    # (2) 단계 폴더 하나(health runid_XXXXX/StepYYY) — 같은 덱, 끝 코드 규칙(invalid 1 · 그 밖 0) 그대로
    for p in (s_ok, s_bad):
        Path(p, "health.json").unlink()
    o1, c1 = health_call(kcr, s_ok)
    o2, c2 = health_call(kcr, s_bad)
    check("(2) health <단계 폴더> — 덱 ENDTIM 기준 · 정상 단계 종료 0 · 정상 종료 문구 없는 단계 invalid 종료 1",
          hjson(s_ok).get("target_end_time_source") == "덱 ENDTIM" and hjson(s_bad).get("target_end_time_source") == "덱 ENDTIM"
          and c1 == 0 and c2 == 1, f"{c1} {c2} {o1[-200:]} {o2[-200:]}")

    # (3) finish-step 기록이 있으면 그 덱이 먼저(예전 그대로) — ENDTIM 을 바꾼 사본을 provenance.json 의 덱으로
    alt = root / "alt_DA.k"
    alt.write_text((REAL_RUN / "DropSet.k").read_text(encoding="utf-8").replace(" 5.000e-03  10000000", " 2.500e-03  10000000", 1),
                   encoding="utf-8")
    Path(s_ok, "provenance.json").write_text(json.dumps({"deck": {"path": str(alt)}}), encoding="utf-8")
    Path(s_ok, "health.json").unlink()
    health_call(kcr, rcp)
    check("(3) provenance.json 의 덱이 있으면 그것(ENDTIM 0.0025)이 먼저 — Run_1/DropSet.k(0.005)가 아니다",
          abs((hjson(s_ok).get("target_end_time") or 0) - 0.0025) < 1e-12, str(hjson(s_ok).get("target_end_time")))


TESTS = {"A184": test_a184, "A186": test_a186, "A185": test_a185, "A188": test_a188}


def main():
    want = [a.upper() for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    for k in want:
        try:
            TESTS[k]()
        except Exception as e:   # 고치기 전 코드로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
    safe = t1.runner_env()["safe"]
    real = {n: c5.n_calls(safe / f"{n}.calls") for n in ("pkill", "sbatch", "scancel", "scontrol", "srun")}
    check(f"가짜 pkill·sbatch·scancel·scontrol·srun 은 한 번도 불리지 않았다: {real}", not any(real.values()), str(real))
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
