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


TESTS = {"A184": test_a184}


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
