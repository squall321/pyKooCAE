# 전처리 미룬 일 묶음 C1(KooChainRun 명령·DOE — A55·A56·A45·A44)을 가짜 Slurm·가짜 KMM 으로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c1.py [A55 …]
      (인자를 주면 그 항목만. 실제 sbatch·scontrol·LS-DYNA 는 부르지 않는다 — subprocess.run 을 가짜로 가로챈다)

  [A55] DOE schedule 작은 셋 (docs/doe_schedule_v134_20261108/context-notes.md 27·43·44)
      ① 칸별 --time — v134 계획으로 짠 --sequential 칸(submit·rerun)은 칸마다 기준 × 그 칸 F_d 합(파티션 최대에서 자름).
         예전엔 가장 큰 칸 값을 모든 칸에 줬다. 표 없음·일정 끔은 예전 그대로(가장 큰 칸 값)
      ② rerun --sequential 을 --nodes 없이(노드 자동 감지) 내면 [schedule] 요약·알림·모르는 키 경고가 한 번만 나온다
         (예전엔 노드 없이 짠 계획과 감지한 노드로 다시 짠 계획을 두 번 찍었다). 틀린 값은 여전히 확인 묻기 전에 ❌ 종료 1
      ③ rerun --does 의 캠페인 밖 DOE(1~doe_count 밖) — 내지 않고 ⚠️ 한 줄, 나머지만 낸 뒤 종료 1. 예전엔 맨 뒤에 그대로
         냈다 — 그 번호의 옛 run_doe_NNN.sh 를 내거나, 칸 스크립트가 러너가 모르는 DOE 를 조건 코드 각도로 돌렸다
         (--doe 0 은 러너가 모든 DOE 를 돈다). 일정 켬·끔·표 없음 모두
"""
import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import test_kcr_doe_schedule as T  # noqa: E402  (prepare·가짜 Slurm·KCR 불러오기 도우미 — v134 시험)
import Runner.DoeSchedule as S  # noqa: E402
from Runner.EndTimePresim import doe_time_factors  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("  %-70s %s" % (name[:70], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


class FakeSlurmPM(T.FakeSlurm):
    """v134 시험의 가짜 Slurm 에 파티션 최대(sinfo %l)만 바꾼 것."""

    def __init__(self, first, pmax="7-00:00:00"):
        super().__init__(first)
        self.pmax = pmax

    def __call__(self, cmd, *a, **k):
        if cmd[0] == "sinfo" and "%l" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout=self.pmax + "\n", stderr="")
        return super().__call__(cmd, *a, **k)


def call(fn, args, tmp, first, pmax="7-00:00:00", answers=None):
    """T.call 과 같다 — 파티션 최대와 input() 답(answers 목록, 물은 글은 asked 에)을 정할 수 있다."""
    import builtins
    fake = FakeSlurmPM(first, pmax)
    real, real_input, buf, code, asked = subprocess.run, builtins.input, io.StringIO(), 0, []
    subprocess.run = fake
    if answers is not None:
        builtins.input = lambda prompt="": asked.append(prompt) or (answers.pop(0) if answers else "n")
    try:
        with contextlib.redirect_stdout(buf):
            fn(args)
    except SystemExit as e:
        code = e.code
    finally:
        subprocess.run, builtins.input = real, real_input
    slurm = os.path.join(tmp, "output", "slurm_scripts")
    files = {n: Path(slurm, n).read_text(encoding="utf-8") for n in sorted(os.listdir(slurm))
             if n.endswith(".sh") or n in (S.SCHEDULE_FILE, S.RERUN_SCHEDULE_FILE)} if os.path.isdir(slurm) else {}
    if os.path.exists(os.path.join(tmp, "jobs.json")):
        files["jobs.json"] = Path(tmp, "jobs.json").read_text(encoding="utf-8")
    return {"order": fake.sbatch, "files": files, "out": buf.getvalue(), "code": code, "asked": asked}


def submit(kcr, rc_path, sequential=False, nodes=8, first=1001, pmax="7-00:00:00"):
    args = argparse.Namespace(config=rc_path, mode="cumulative", nodes=nodes, jobs_per_node=4, ncpu_per_job=None,
                              partition=None, memory=None, time_limit=None, data_root="/data", sequential=sequential)
    return call(lambda a: kcr._submit_cumulative(a, Path(rc_path)), args, os.path.dirname(rc_path), first, pmax)


def rerun(kcr, tmp, sequential=False, nodes=8, does=None, first=2001, force=True, dry_run=False, pmax="7-00:00:00",
          answers=None):
    args = argparse.Namespace(test_dir=tmp, dry_run=dry_run, force=force, does=does, exclude_nodes=None,
                              sequential=sequential, nodes=nodes, cleanup_stale=False)
    return call(kcr.cmd_rerun, args, tmp, first, pmax, answers)


def set_env(rc_path, **kv):
    with open(rc_path, encoding="utf-8") as f:
        rc = json.load(f)
    rc["environment"].update(kv)
    with open(rc_path, "w", encoding="utf-8") as f:
        json.dump(rc, f, indent=1)


def lane_times(res, prefix):
    """칸 스크립트(이름 순) → [(DOE 목록, --time 글)]."""
    return [(T.script_does(v), T.sbatch_time(v)) for k, v in sorted(res["files"].items()) if k.startswith(prefix)]


def factors(rc_path):
    with open(rc_path, encoding="utf-8") as f:
        return doe_time_factors(json.load(f))


def stale_script(tmp, doe):
    """다시 prepare 하기 전 캠페인이 남긴 것 같은 옛 DOE 스크립트."""
    Path(tmp, "output", "slurm_scripts", f"run_doe_{doe:03d}.sh").write_text(
        f"#!/bin/bash\n# 옛 캠페인의 DOE {doe} 스크립트(시험용)\n", encoding="utf-8")


# ── [A55] DOE schedule 작은 셋 ─────────────────────────────────
def test_a55(kcr):
    print("[A55] ① 칸별 --time — 칸마다 01:00:00 × 그 칸 F_d 합(파티션 최대에서 자름)")
    tmp, rc = T.prepared("c1_a55_lane")
    fd = factors(rc)
    res = submit(kcr, rc, sequential=True, nodes=10)
    lanes = S.lpt_lanes(T.COSTS, S.knee_n(T.COSTS, 10, T.TOL))
    got = lane_times(res, "run_seq_")
    want = [(lane, [f"#SBATCH --time={sum(fd[d] for d in lane)}:00:00"]) for lane in lanes]
    check(f"submit --sequential --nodes 10: 칸 {len(lanes)}개 — 칸마다 --time = 01:00:00 × 그 칸 F_d 합",
          got == want, f"{got} != {want}")
    check("칸 --time 이 서로 다르다(가장 긴 칸 5:00:00 · 가장 짧은 칸 1:00:00) — 시험이 뜻이 있다",
          {t[0] for _, t in got} >= {"#SBATCH --time=5:00:00", "#SBATCH --time=1:00:00"}, str(got))
    check("화면 — 칸별 --time 알림 한 줄(가장 짧은 칸·가장 긴 칸)",
          "칸별 --time" in res["out"] and "1:00:00" in res["out"] and res["code"] == 0, res["out"][-600:])

    tmp_p, rc_p = T.prepared("c1_a55_lane_pmax")
    res_p = submit(kcr, rc_p, sequential=True, nodes=10, pmax="3:00:00")
    got_p = lane_times(res_p, "run_seq_")
    want_p = [(lane, [f"#SBATCH --time={min(3, sum(fd[d] for d in lane))}:00:00"]) for lane in lanes]
    check("파티션 최대 3:00:00 — 넘는 칸만 3:00:00, 나머지는 자기 값(1·2 시간) · 🔴 잘림 알림",
          got_p == want_p and "time limit capped below need" in res_p["out"], f"{got_p} != {want_p}")

    tmp_r, rc_r = T.prepared("c1_a55_lane_rerun")
    T.run_submit(kcr, rc_r)
    res_r = rerun(kcr, tmp_r, sequential=True, nodes=10)
    got_r = lane_times(res_r, "rerun_seq_")
    check("rerun --sequential --nodes 10: 칸마다 --time = 01:00:00 × 그 칸 F_d 합",
          got_r == want and res_r["code"] == 0, f"{got_r} != {want}")

    tmp_o, rc_o = T.prepared("c1_a55_lane_off", schedule=False)
    res_o = submit(kcr, rc_o, sequential=True, nodes=8)
    rr = [(d - 1) % 8 for d in range(1, 11)]
    slot_f = max(sum(fd[d] for d in range(1, 11) if rr[d - 1] == n) for n in range(8))
    check(f"일정 끔(표 있음): 라운드로빈 칸 모두 가장 큰 칸 값 {slot_f}:00:00 — 예전 그대로, 칸별 알림 없음",
          {t[0] for _, t in lane_times(res_o, "run_seq_")} == {f"#SBATCH --time={slot_f}:00:00"}
          and "칸별 --time" not in res_o["out"], str(lane_times(res_o, "run_seq_")))

    print("[A55] ② rerun --sequential(노드 자동 감지) — 요약·알림·모르는 키 경고가 한 번")
    tmp2, rc2 = T.prepared("c1_a55_once", schedule={"bogus_key": 1})
    T.run_submit(kcr, rc2)
    res2 = rerun(kcr, tmp2, sequential=True, nodes=None)
    p2 = T.plan_of(res2, S.RERUN_SCHEDULE_FILE)
    check("[schedule] 한 번 = 감지한 노드(1)로 짠 계획(상한 nodes 1)의 요약 줄",
          p2 is not None and res2["out"].count("[schedule]") == 1 and S.summary_line(p2) in res2["out"]
          and p2["cap_from"] == {"nodes": 1, "doe_count": 10} and res2["code"] == 0, res2["out"][-800:])
    check("알림(시간 단위 짐작)·모르는 키 경고도 한 번",
          p2 is not None and res2["out"].count(f"    · {p2['notes'][0]}") == 1 and res2["out"].count("모르는 키") == 1,
          res2["out"][-800:])
    res3 = rerun(kcr, tmp2, sequential=True, nodes=None, dry_run=True, first=3001)
    check("--dry-run --sequential(노드 없음): [schedule] 한 번(노드 없이 짠 계획)·sbatch 없음",
          res3["out"].count("[schedule]") == 1 and "[DRY-RUN]" in res3["out"] and not res3["order"], res3["out"][-400:])
    set_env(rc2, schedule={"seconds_per_ms": 0})
    res4 = rerun(kcr, tmp2, sequential=True, nodes=None, force=False, answers=["y"], first=4001)
    check("틀린 값 + --sequential(노드 없음) + 확인 묻기 → 묻기 전에 ❌ 종료 1·sbatch 없음",
          res4["code"] == 1 and "(bad value)" in res4["out"] and not res4["asked"] and not res4["order"],
          f"{res4['code']} {res4['asked']} {res4['out'][-300:]}")

    print("[A55] ③ rerun --does 의 캠페인 밖 DOE — 내지 않고 ⚠️, 나머지만 내고 종료 1")
    tmp5, rc5 = T.prepared("c1_a55_out")
    T.run_submit(kcr, rc5)
    stale_script(tmp5, 11)
    res5 = rerun(kcr, tmp5, does="11,5,3")
    j5 = json.loads(res5["files"]["jobs.json"])["jobs"]
    check("켬: --does 11,5,3 → sbatch 3, 5(긴 것부터)만 — 옛 run_doe_011.sh 를 내지 않는다",
          [T.doe_of(s) for s in res5["order"]] == [3, 5] and "11" not in j5, f"{res5['order']} {sorted(j5)}")
    check("켬: ⚠️ 'DOE [11] 는 이 캠페인(DOE 1~10) 밖' 한 줄·🔴 끝 줄·종료 1·계획은 3·5",
          "⚠️  --does 의 DOE [11] 는 이 캠페인(DOE 1~10) 밖이라 내지 않는다" in res5["out"] and res5["code"] == 1
          and "🔴" in res5["out"] and (T.plan_of(res5, S.RERUN_SCHEDULE_FILE) or {}).get("order") == [3, 5]
          and "표 밖 DOE" not in res5["out"], f"{res5['code']} {res5['out'][-500:]}")
    res6 = rerun(kcr, tmp5, sequential=True, nodes=2, does="3,11", first=5001)
    seq6 = [v for k, v in sorted(res6["files"].items()) if k.startswith("rerun_seq_")]
    check("켬: --sequential --does 3,11 → 칸 하나에 DOE 3 만(11 없음)·종료 1",
          len(seq6) == 1 and T.script_does(seq6[0]) == [3] and res6["code"] == 1, f"{[T.script_does(s) for s in seq6]}")
    res7 = rerun(kcr, tmp5, does="11", first=6001)
    check("켬: --does 11 만 → sbatch 없음·'재실행 대상 DOE가 없습니다'·종료 1",
          not res7["order"] and "재실행 대상 DOE가 없습니다" in res7["out"] and res7["code"] == 1,
          f"{res7['order']} {res7['code']} {res7['out'][-300:]}")

    for label, table, sched in (("표 없음", False, T.UNSET), ("일정 끔", True, {"enabled": False})):
        tmp8, rc8 = T.prepared(f"c1_a55_out_{'nt' if not table else 'off'}", table=table, schedule=sched)
        T.run_submit(kcr, rc8)
        stale_script(tmp8, 0)
        res8 = rerun(kcr, tmp8, does="0,2")
        check(f"{label}: --does 0,2 → sbatch 2 만(옛 run_doe_000.sh 안 냄)·⚠️·종료 1",
              [T.doe_of(s) for s in res8["order"]] == [2] and res8["code"] == 1
              and "⚠️  --does 의 DOE [0] 는 이 캠페인(DOE 1~10) 밖" in res8["out"], f"{res8['order']} {res8['out'][-300:]}")
        res9 = rerun(kcr, tmp8, sequential=True, nodes=2, does="0,4", first=7001)
        seq9 = [T.script_does(v) for k, v in sorted(res9["files"].items()) if k.startswith("rerun_seq_")]
        check(f"{label}: --sequential --does 0,4 → 칸 하나에 DOE 4 만('--doe 0' = 모든 DOE 칸 없음)·종료 1",
              seq9 == [[4]] and res9["code"] == 1, f"{seq9} {res9['code']}")


TESTS = {"A55": test_a55}


def main():
    with contextlib.redirect_stdout(io.StringIO()):
        kcr = T.EPT.load_kcr()
    picked = [a for a in sys.argv[1:] if a in TESTS] or list(TESTS)
    for name in picked:
        TESTS[name](kcr)
    print()
    if FAILS:
        print("FAIL %d:" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
