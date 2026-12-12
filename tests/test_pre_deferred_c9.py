# 전처리 미룬 일 묶음 C9(KooChainRun 둘째 차례 적대 리뷰가 찾은 결함)를 가짜 Slurm·실제 KMM·가짜 LS-DYNA 로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c9.py [A197 …]
      (인자를 주면 그 항목만. 실제 sbatch·scancel·scontrol·squeue·LS-DYNA 는 부르지 않는다 — Slurm 명령은 subprocess 가로채기나
      기록만 하는 가짜 실행 파일, LS-DYNA 는 합성 dynain 을 쓰는 가짜, 러너 정리 경로(pkill)는 가짜만 PATH 앞에 둔다)
      C9_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 나무
      /data/koopark/Test_pre_deferred_20261128/c9_base 에서 FAIL 이 나는지 보는 용도). 가짜 Slurm·가로채기는
      tests/test_pre_deferred_c5.py, 배열 작업 bash 실행은 tests/test_pre_deferred_c7.py, 러너·Designer 도우미는
      tests/test_pre_deferred_t1.py 것을 같은 나무로. 리뷰 재현 스크립트는 /data/koopark/Test_pre_deferred_20261128/review2_kcr/rNN_*.py.

  [A197] (리뷰 r03) large-scale 시나리오가 둘이면 runid 단계 폴더(<data_root>/<project_name>/runid_<배열 번호>/StepNNN)가 겹쳐 둘째
         시나리오가 첫째의 step_config.txt 를 덮었다 — 첫째 시나리오 배열이 둘째 설정(자세)으로 돌았고 ⚠️ 한 줄·종료 0 이었다 →
         submit --mode large-scale·validate-scenario --mode large-scale 이 🔴 한 줄(시나리오 id·나눠 내라)·종료 1, sbatch·배열
         스크립트·runid 폴더·jobs.json 없음. 시나리오마다 다른 폴더는 jobs.json DOE 기록·rerun·status·health·종합 리포트가 한 시나리오만
         보아 둘째 시나리오가 조용히 빠지므로 쓰지 않았다. 한 시나리오 large-scale·누적 submit·--mode 없는 validate-scenario 는 그대로
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("C9_ROOT"):
    os.environ["C7_ROOT"] = os.environ["C9_ROOT"]   # C7·C5 도우미(가짜 Slurm·가로채기)·T1 도우미(러너·KMM 감싸개)도 같은 나무로
else:
    os.environ.pop("C7_ROOT", None)
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_c7 as c7   # noqa: E402 — 배열 작업 bash 실행·가짜 실행 파일
import test_pre_deferred_c1 as C1   # noqa: E402 — large-scale 가짜 Slurm

c5, t1 = c7.c5, c7.t1
CODE = c5.CODE
PY = c5.PY
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


def red_lines(out):
    return [ln for ln in out.splitlines() if ln.startswith("🔴")]


def read(p):
    p = Path(p)
    return p.read_text(errors="replace") if p.is_file() else ""


def ls_submit(rcp, data, rec, nodes=1, jobs_per_node=1):
    """submit --mode large-scale(노드 × 노드당 → %N)을 가로챈 subprocess 로 → (화면, 종료 코드)."""
    return c5.kcall(c5.load_kcr().cmd_submit, c5.submit_args(rcp, mode="large-scale", nodes=nodes, jobs_per_node=jobs_per_node,
                                                               data_root=data), rec)


# ── [A197] large-scale 은 시나리오 하나만 — 둘이면 submit·validate-scenario 가 막는다 ─────────────────────────
def angle_scenario(name, roll, pitch, steps=1):
    return {"scenario_name": name, "template": "model.k",
            "angle_source": {"source_type": "explicit", "explicit": {"angles": [{"name": name, "roll": roll, "pitch": pitch, "yaw": 0}]}},
            "cumulative": {"num_steps": steps, "mode_sequence": ["DROP"] * steps}}


def two_scenario_user(tmp, project="C9Two"):
    """리뷰 r03 의 꼴 — 시나리오 SA(roll 15·pitch 10)·SB(roll 40·pitch 5) × DROP 1, 보드·칩 모델(t1)."""
    sim = dict(t1.DROP_SIM, drop_surface={"type": "Plane", "size": [60, 60, 5], "mesh": [6, 6, 1]})
    return {"project_name": project, "base_dir": tmp, "simulation_params": sim,
            "scenarios": [angle_scenario("SA", 15, 10), angle_scenario("SB", 40, 5)]}


def test_a197():
    print("[A197] large-scale 은 시나리오 하나만 낸다 — 둘이면 runid 단계 폴더가 겹쳐 앞 시나리오 step_config 를 덮었다(⚠️·종료 0)")
    b = c7.fake_bin()
    tmp, rcp, rc = t1.kcr_campaign("c9_a197", two_scenario_user(new_tmp("c9_a197_")))
    rc["environment"].update(koomeshmodifier_path=b["kmm"], mpi_path=b["mpi"])
    Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    sids = [s["scenario_id"] for s in rc["scenarios"]]
    data = new_tmp("c9_a197_data_")
    rec = c5.Rec(C1.FakeSlurmLS(1001))
    out, code = ls_submit(rcp, data, rec)
    reds = red_lines(out)
    check(f"(1) 시나리오 둘 {sids} submit --mode large-scale → 종료 1 · 🔴 한 줄(시나리오 id 둘·runid 단계 폴더·project_name 을 달리해 "
          "나눠 낼 것) · sbatch 없음 — 예전엔 종료 0·sbatch 2 번(첫째 배열이 둘째 자세로 돌았다)",
          code == 1 and len(reds) == 1 and all(s in reds[0] for s in sids) and "runid" in reds[0] and "project_name" in reds[0]
          and "(종료 코드 1)" in reds[0] and not rec.sbatches(), f"code={code} reds={reds} sbatch={rec.sbatches()} {out[-600:]}")
    check("  (1) 배열 스크립트(slurm_*_Array.sh)·jobs.json·데이터 루트 아래 폴더(runid 단계 폴더)를 만들지 않는다",
          not list(Path(tmp).glob("slurm_*_Array.sh")) and not Path(tmp, "jobs.json").exists() and not os.listdir(data),
          f"{[p.name for p in Path(tmp).glob('slurm_*')]} jobs={Path(tmp, 'jobs.json').exists()} data={os.listdir(data)}")

    # (2) validate-scenario --mode large-scale — 같은 판정(runner_config 를 쓰지 않는다). --mode 없으면 예전 그대로
    vs = Path(tmp, "two.json")
    vs.write_text(json.dumps(two_scenario_user(tmp), ensure_ascii=False, indent=1), encoding="utf-8")
    code2, out2 = t1.cli(["validate-scenario", vs.name, "--mode", "large-scale"], cwd=tmp)
    reds2 = red_lines(out2)
    check("(2) validate-scenario 시나리오 둘 --mode large-scale → 종료 1 · 🔴 한 줄(시나리오 id 둘) · 통과 줄 없음",
          code2 == 1 and len(reds2) == 1 and all(s in reds2[0] for s in sids) and "✅" not in out2, f"code={code2} {out2[-600:]}")
    code3, out3 = t1.cli(["validate-scenario", vs.name], cwd=tmp)
    check("  (2) --mode 없음(누적) → 종료 0 · 통과 줄 · 🔴 없음(예전 그대로)", code3 == 0 and "✅" in out3 and not red_lines(out3),
          f"code={code3} {out3[-400:]}")

    # (3) 대조 — 한 시나리오 large-scale 은 예전 그대로 낸다(배열 스크립트·jobs.json 바이트는 C5 15 경로·C1 a45 GOLDEN 이 본다)
    one = two_scenario_user(new_tmp("c9_a197_one_"), project="C9One")
    one["scenarios"] = one["scenarios"][:1]
    tmp1, rcp1, rc1 = t1.kcr_campaign("c9_a197_one", one)
    data1 = new_tmp("c9_a197_one_data_")
    rec1 = c5.Rec(C1.FakeSlurmLS(1001))
    out1, code1 = ls_submit(rcp1, data1, rec1)
    check("(3) 한 시나리오 large-scale → 종료 0 · 🔴·⚠️ 시나리오 알림 없음 · 단계 배열 sbatch 1 번 · jobs.json",
          code1 == 0 and not red_lines(out1) and "시나리오가" not in out1 and len(rec1.sbatches()) == 1
          and Path(tmp1, "jobs.json").exists(), f"code={code1} {red_lines(out1)} {out1[-400:]}")
    # (4) 대조 — 누적 submit(--mode cumulative, 기본)은 시나리오 둘이어도 예전 그대로(러너는 첫 시나리오 — 예전부터)
    rec4 = c5.Rec(c5.sched().FakeSlurm(1001))
    out4, code4 = c5.kcall(c5.load_kcr().cmd_submit, c5.submit_args(rcp), rec4)
    check("(4) 시나리오 둘 누적 submit → 종료 0 · 🔴 없음 · DOE 잡 sbatch", code4 == 0 and not red_lines(out4) and rec4.sbatches(),
          f"code={code4} {red_lines(out4)} {out4[-400:]}")


TESTS = {"A197": test_a197}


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
