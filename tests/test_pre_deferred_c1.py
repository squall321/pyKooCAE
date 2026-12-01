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
  [A56] REMAP(KooRemapper 변환)만 있는 시나리오 (메모리 project_remap_runner_only 17줄)
      angle_source 가 없으면 DOE 하나(각도 0/0/0, 이름 REMAP)·안내 한 줄. 예전엔 DROP 프로세서의 angle_source 기본값(cuboid
      26 방향)으로 같은 변환을 하는 DOE 가 26 개 생겼다. angle_source 를 준 REMAP 만 시나리오·DROP 이 섞인 시나리오의
      runner_config 는 바꾸기 전 코드와 바이트 동일(GOLDEN — 721fc9a 에서 --print-golden 으로 뽑았다), DOE 가 둘 이상이면
      ⚠️ 한 줄. `KooChainRun prepare` 명령으로도 DOE 하나
  [A45] large-scale(배열 %N)을 jobs.json·rerun·stop·harvest 에 잇기 (docs/doe_schedule_v134_20261108/PLAN.md 10·28)
      ① submit --mode large-scale 이 jobs.json(mode large-scale — 단계 배열 작업·DOE 마다 배열 작업 번호)을 쓴다. 배열 스크립트
         slurm_*.sh 는 바꾸기 전 코드와 바이트 동일(GOLDEN). 예전엔 jobs.json 이 없어 stop·rerun 이 아무것도 못 했다
      ② rerun — 단계마다 runid_XXXXX/StepYYY/.lock 과 배열 작업 상태(sacct 한 번, 대기 묶음 '123_[4-5%6]' 풀기)로 DOE 상태를
         정하고, 끝나지 않은 DOE 를 끝나지 않은 첫 단계부터 단계마다 배열(--array=<목록>%N, 다음 단계는 afterok)로 다시 낸다.
         --dry-run·--does(끝난 DOE 는 1 단계부터·캠페인 밖은 A55 처럼)·--sequential 무시 알림·앞 단계 실패 알림
      ③ stop — 배열 작업을 통째로 scancel
      ④ harvest — runid_XXXXX/StepYYY 아래 result.json 을 런 하나씩(이름 runid_XXXXX_StepYYY)으로, 각도는 DOE(= 배열 번호 + 1)의
         doe_angles. 테스트 폴더의 jobs.json 이 large-scale 이면 project_dir 을 훑는다. Run_ 폴더(누적) 수확은 그대로
  [A44] collect — 사양 근거: Examples/fullangle_drop_cluster_e2e/README.md·scripts/regen_sphere_report.sh 가 「analysis_results/
      는 KooChainRun collect 가 만드는 심볼릭 링크 모음」이라 적었는데 collect 는 'not yet implemented' 였다. 누적 캠페인은
      sphere_report.sh 와 같은 규칙(Run_*/Output 의 mes0000*·d3hsp*·*.log 에 정상 종료 문구 + report/ 에 result.json 또는
      analysis_result.json)으로 <테스트 폴더>/analysis_results/<Run> → Run_*/Output/report 링크를 만든다(output_dir 을 주면
      거기). 다시 하면 링크만 새로 — 사람이 둔 파일은 지우지 않는다. 모을 것이 없으면 종료 1. large-scale 은 결과 자리만 알린다
"""
import argparse
import contextlib
import copy
import hashlib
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
# 바꾸기 전 코드(721fc9a)로 뽑은 runner_config sha256(임시 폴더 → <TMP>) — 바뀌지 않아야 하는 경우들
GOLDEN = {
    "drop_remap": "ea6536ba0df0263e56688a2d506aa80d0b7f166152f153636c2a60bba4d320b6",
    "remap_explicit3": "7fd0cc827684310dbd7e53d6616a6081e528bb58fdbcad52d524885b329e32d9",
    "remap_faces": "d96e7a2b4bb984d0ed2f42365b15491ec72f9ef2d9f6341433959ee781086307",
    # large-scale 배열 스크립트 slurm_*.sh (임시 폴더 → <TMP>, 데이터 루트 → <DATA>) — C7 A159 에서 바뀜(예전 be755443…): KMM 을 옵션
    # 파일 이름으로 부르기·2 단계 DTI 를 앞 단계 Run_1 의 KMM DTI 설정으로·덱 자리 Run_1/DropSet.k 줄만
    "a45_scripts": "5a2a4075eb7c9008ccd4dfd3aa294f6b17d1c01d5ce7f972a9bf565f290079a3",
}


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


# ── [A56] REMAP 만 있는 시나리오 ────────────────────────────────
def remap_user(tmp, seq, **extra):
    """REMAP 시나리오 — REMAP 스텝마다 step_params(op matdb). extra 는 시나리오 키(angle_source 등)."""
    return {"project_name": "RemapOnly", "base_dir": tmp,
            "environment": {"koomeshmodifier_path": "/opt/x/bin/KooMeshModifier",
                            "kooremapper_path": "/opt/x/bin/KooRemapper", "lsdyna_path": "/opt/x/ls-dyna"},
            "simulation_params": {"height": 1000, "tFinal": 0.004},
            "scenarios": [{"scenario_name": "Remap", "template": "model.k",
                           "cumulative": {"num_steps": len(seq), "mode_sequence": seq,
                                          "step_params": {str(i + 1): {"op": "matdb", "config": {"materials": []}}
                                                          for i, m in enumerate(seq) if m == "REMAP"}},
                           **copy.deepcopy(extra)}]}


def designer(tag, seq, **extra):
    """Designer(prepare 의 앞부분) → (임시 폴더, runner_config, 화면 출력, runner_config sha256 — 임시 폴더는 <TMP>)."""
    tmp = os.path.realpath(T.EPT.new_tmp(f"c1_a56_{tag}_"))
    rc, out = T.EPT.designer_prepare(tmp, remap_user(tmp, seq, **extra))
    text = Path(tmp, "runner_config.json").read_text(encoding="utf-8")
    return tmp, rc, out, hashlib.sha256(text.replace(tmp, "<TMP>").encode("utf-8")).hexdigest()


EXPLICIT3 = {"source_type": "explicit", "explicit": {"angles": [
    {"name": "A", "roll": 0, "pitch": 0}, {"name": "B", "roll": 90, "pitch": 0}, {"name": "C", "roll": 0, "pitch": 90}]}}
FACES = {"source_type": "cuboid_geometry",
         "cuboid_geometry": {"include_faces": True, "include_edges": False, "include_corners": False}}
# 바뀌지 않아야 하는 경우 → (모드 순서, 시나리오 키, DOE 수, REMAP ⚠️ 줄이 나오는가)
A56_SAME = {"drop_remap": (["DROP", "REMAP"], {}, 26, False),
            "remap_explicit3": (["REMAP"], {"angle_source": EXPLICIT3}, 3, True),
            "remap_faces": (["REMAP", "REMAP"], {"angle_source": FACES}, 6, True)}


def test_a56(kcr):
    print("[A56] REMAP 만 있는 시나리오 — angle_source 가 없으면 DOE 하나(각도 0/0/0)")
    for tag, seq in (("one", ["REMAP"]), ("two", ["REMAP", "REMAP"])):
        tmp, rc, out, _ = designer(tag, seq)
        sc = rc["scenario"]
        want = {str(s): {"angle_name": "REMAP", "roll": 0.0, "pitch": 0.0, "yaw": 0.0} for s in range(1, len(seq) + 1)}
        check(f"{seq}: doe_count 1 · doe_angles = 이름 REMAP 각도 0/0/0 · 스텝 condition REMAP · step_params 그대로",
              sc["doe_count"] == 1 and sc["doe_angles"] == {"1": want}
              and [(s["mode"], s["condition"]) for s in sc["steps"]] == [("REMAP", "REMAP")] * len(seq)
              and all(s["params"] == {"op": "matdb", "config": {"materials": []}} for s in sc["steps"]),
              json.dumps(sc, ensure_ascii=False)[:400])
        check(f"{seq}: 안내 한 줄 '[REMAP] … DOE 하나' · ⚠️ 없음", out.count("[REMAP]") == 1 and "DOE 하나" in out
              and "⚠️" not in out, out[-300:])
        ls_steps = rc["scenarios"][0]["steps"]
        check(f"{seq}: scenarios(대규모 모드용) 스텝 {len(seq)}개 — doe_index 0 · 각도 REMAP 0/0/0",
              len(ls_steps) == len(seq) and all(s["doe_index"] == 0 and s["angle"] == {"name": "REMAP", "roll": 0.0,
                                                "pitch": 0.0, "yaw": 0.0} for s in ls_steps), str(ls_steps)[:300])
    for name, (seq, extra, n, warn) in A56_SAME.items():
        tmp, rc, out, dg = designer(name, seq, **extra)
        check(f"{name}: runner_config sha256 == 바꾸기 전 · DOE {n}", GOLDEN.get(name) == dg
              and rc["scenario"]["doe_count"] == n, f"{dg} != {GOLDEN.get(name)} · {rc['scenario']['doe_count']}")
        line = f"⚠️  [REMAP] REMAP 만 있는 시나리오인데 DOE 가 {n} 개다"
        check(f"{name}: REMAP ⚠️ 줄 {'있음' if warn else '없음'}", (line in out) == warn and ("[REMAP]" in out) == warn,
              out[-300:])
    tmp = os.path.realpath(T.EPT.new_tmp("c1_a56_cli_"))
    code, out = T.EPT.cli_prepare(tmp, remap_user(tmp, ["REMAP"]))
    rc = json.load(open(os.path.join(tmp, "runner_config.json"), encoding="utf-8")) if code == 0 else {}
    check("KooChainRun prepare(REMAP 만) — 종료 0 · doe_count 1 · 안내 줄",
          code == 0 and rc["scenario"]["doe_count"] == 1 and "[REMAP]" in out, out[-400:])


# ── [A45] large-scale 배열 ─────────────────────────────────────
class FakeSlurmLS:
    """large-scale 용 가짜 Slurm — sbatch(--parsable 이면 번호만)·sinfo %l(7-00:00:00)·sacct(JobID,State 묶음 질의는
    states 의 'JOB_TASK' 또는 'JOB_[범위%N]' 줄을, State 하나 질의는 그 작업 상태를)·scancel(기록, rc 0). 다른 명령은 멈춘다."""

    def __init__(self, first=1001, states=None, sacct_fail=False, squeue_rows=None):
        self.next, self.states = first, dict(states or {})
        self.sbatch, self.scancel = [], []
        self.sacct_fail, self.squeue_rows = sacct_fail, list(squeue_rows or [])

    def __call__(self, cmd, *a, **k):
        cp = lambda out, rc=0: subprocess.CompletedProcess(cmd, rc, stdout=out, stderr="")  # noqa: E731
        if cmd[0] == "sbatch":
            self.sbatch.append(list(cmd[1:]))
            jid, self.next = str(self.next), self.next + 1
            return cp(f"{jid}\n" if "--parsable" in cmd else f"Submitted batch job {jid}\n")
        if cmd[0] == "sinfo":
            return cp("7-00:00:00\n" if "%l" in cmd else "")
        if cmd[0] == "sacct" and self.sacct_fail:
            return cp("", 1)
        if cmd[0] == "squeue" and "%i|%T" in cmd:
            return cp("".join(r + "\n" for r in self.squeue_rows))
        if cmd[0] == "sacct":
            ids = cmd[cmd.index("-j") + 1].split(",")
            fmt = next((x for x in cmd if x.startswith("--format=")), "")
            if fmt == "--format=JobID,State":
                rows = [f"{j}|{s}" for j, s in self.states.items() if j.split("_")[0] in ids]
                return cp("".join(r + "\n" for r in rows))
            if fmt == "--format=State":
                return cp(self.states[ids[0]] + "\n" if ids[0] in self.states else "")
            return cp("")
        if cmd[0] == "scancel":
            self.scancel.append(list(cmd[1:]))
            return cp("")
        if cmd[0] in ("squeue", "scontrol"):
            return cp("")
        raise RuntimeError(f"예상 밖 명령 {cmd}")


def ls_call(fn, args, fake, answers=None):
    import builtins
    real, real_input, buf, code = subprocess.run, builtins.input, io.StringIO(), 0
    subprocess.run = fake
    if answers is not None:
        builtins.input = lambda prompt="": answers.pop(0) if answers else "n"
    try:
        with contextlib.redirect_stdout(buf):
            fn(args)
    except SystemExit as e:
        code = e.code
    except Exception as e:   # 죽으면 판정이 FAIL 로 남게(바꾸기 전 코드로 돌릴 때)
        code = f"예외 {type(e).__name__}: {e}"
    finally:
        subprocess.run, builtins.input = real, real_input
    return buf.getvalue(), code


def ls_campaign(tag):
    """육면 6 자세 × 2 스텝(EPT.scen_faces2) — prepare 뒤 large-scale 로 낸다(노드 2 × 노드당 3 → %6). 결과(runid) 폴더는
    테스트 폴더 밖 다른 임시 폴더. → (테스트 폴더, runner_config, 데이터 루트, 화면 출력, 종료 코드, 가짜 Slurm)."""
    tmp = os.path.realpath(T.EPT.new_tmp(f"c1_a45_{tag}_"))
    data = os.path.realpath(T.EPT.new_tmp(f"c1_a45_{tag}_data_"))
    T.EPT.designer_prepare(tmp, T.EPT.scen_faces2(tmp))
    rc = os.path.join(tmp, "runner_config.json")
    args = argparse.Namespace(config=rc, mode="large-scale", nodes=2, jobs_per_node=3, ncpu_per_job=None, partition=None,
                              memory=None, time_limit=None, data_root=data, sequential=False, pilot=None,
                              ignore_budget=False)
    fake = FakeSlurmLS(1001)
    with contextlib.redirect_stdout(io.StringIO()):
        kcr = T.EPT.load_kcr()
    out, code = ls_call(kcr.cmd_submit, args, fake)
    return tmp, rc, data, out, code, fake, kcr


def ls_scripts_digest(tmp, data):
    """slurm_*.sh 글(임시 폴더 → <TMP>, 데이터 루트 → <DATA>) → sha256."""
    h = hashlib.sha256()
    for p in sorted(Path(tmp).glob("slurm_*.sh")):
        t = p.read_text(encoding="utf-8").replace(data, "<DATA>").replace(tmp, "<TMP>")
        h.update(p.name.encode("utf-8") + b"\0" + t.encode("utf-8") + b"\0")
    return h.hexdigest()


def jobs_of(tmp):
    p = os.path.join(tmp, "jobs.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def lock(data, t, step):
    p = Path(data, "EtpReg", f"runid_{t:05d}", f"Step{step:03d}")
    p.mkdir(parents=True, exist_ok=True)
    Path(p, ".lock").write_text('{"exit_code": 0}\n', encoding="utf-8")


def ls_rerun(kcr, tmp, fake, does=None, dry_run=False, sequential=False):
    args = argparse.Namespace(test_dir=tmp, dry_run=dry_run, force=True, does=does, exclude_nodes=None,
                              sequential=sequential, nodes=None, cleanup_stale=False)
    return ls_call(kcr.cmd_rerun, args, fake)


def strip_ad(text):
    """배열·의존 줄을 뺀 글 — 다시 내는 스크립트가 원본과 나머지가 같은지 본다."""
    return "".join(ln for ln in text.splitlines(True)
                   if not ln.startswith(("#SBATCH --array=", "#SBATCH --dependency=")))


def test_a45(kcr_unused):
    print("[A45] ① submit --mode large-scale 이 jobs.json 을 쓴다 — 배열 스크립트는 그대로")
    tmp, rc, data, out, code, fake, kcr = ls_campaign("submit")
    j = jobs_of(tmp)
    sh1, sh2 = (os.path.join(tmp, f"slurm_Faces2_S002_S00{s}_Array.sh") for s in (1, 2))
    check("submit 종료 0 · sbatch 2번(단계 배열 둘, --parsable)",
          code == 0 and [c[-1] for c in fake.sbatch] == [sh1, sh2] and all("--parsable" in c for c in fake.sbatch),
          f"{code} {fake.sbatch} {out[-300:]}")
    check("jobs.json — mode large-scale · doe_count 6 · steps_total 2 · project_dir · concurrent_limit 6",
          j is not None and j.get("mode") == "large-scale" and j.get("doe_count") == 6 and j.get("steps_total") == 2
          and j.get("project_dir") == os.path.join(data, "EtpReg") and j.get("concurrent_limit") == 6
          and j.get("config_path") == rc, json.dumps(j, ensure_ascii=False)[:400] if j else "없음")
    arr = (j or {}).get("arrays") or []
    check("jobs.json arrays — 단계 1(1001, 0-5, 의존 없음)·단계 2(1002, 0-5, afterok 1001)·스크립트 경로",
          [(a.get("step"), a.get("job_id"), a.get("tasks"), a.get("dependency"), a.get("script_path")) for a in arr]
          == [(1, "1001", "0-5", None, sh1), (2, "1002", "0-5", "1001", sh2)], str(arr)[:400])
    jj = (j or {}).get("jobs") or {}
    check("jobs.json jobs — DOE 1~6 = 배열 번호 0~5 · runid · 단계별 작업 번호 · job_id 는 마지막 단계 작업",
          sorted(jj, key=int) == [str(d) for d in range(1, 7)]
          and all(jj[str(d)].get("task") == d - 1 and jj[str(d)].get("runid") == f"runid_{d - 1:05d}"
                  and jj[str(d)].get("step_job_ids") == {"1": f"1001_{d - 1}", "2": f"1002_{d - 1}"}
                  and jj[str(d)].get("job_id") == f"1002_{d - 1}" and jj[str(d)].get("status") == "submitted"
                  for d in range(1, 7)), str(jj)[:400])
    check("배열 스크립트 slurm_*.sh — 바꾸기 전 코드와 바이트 동일(GOLDEN)",
          ls_scripts_digest(tmp, data) == GOLDEN.get("a45_scripts"), ls_scripts_digest(tmp, data))
    check("화면 — jobs.json 경로·rerun/stop 안내", os.path.join(tmp, "jobs.json") in out and "KooChainRun rerun" in out
          and "KooChainRun stop" in out, out[-500:])

    print("[A45] ② rerun --dry-run — .lock·배열 작업 상태로 DOE 상태 (단계 1 에 실패가 있어 단계 2 배열이 기다리는 중)")
    for t in (0, 1, 3, 4):
        lock(data, t, 1)
    st_blocked = {"1001_0": "COMPLETED", "1001_1": "COMPLETED", "1001_2": "FAILED", "1001_3": "COMPLETED",
                  "1001_4": "COMPLETED", "1001_5": "TIMEOUT", "1002_[0-5%6]": "PENDING"}
    fake2 = FakeSlurmLS(2001, st_blocked)
    before = Path(tmp, "jobs.json").read_text(encoding="utf-8") if Path(tmp, "jobs.json").exists() else None
    out_d, code_d = ls_rerun(kcr, tmp, fake2, dry_run=True)
    rows = {int(m.group(1)): (m.group(2), m.group(3), m.group(4)) for m in
            re.finditer(r"^\s+(\d+)\s+(\S+)\s+(\S+)\s+(\d+/\d+)\s*$", out_d, re.M)}
    check("상태 표 — 1·2·4·5 running PENDING 1/2 · 3 failed FAILED 0/2 · 6 killed TIMEOUT 0/2 (대기 묶음 1002_[0-5%6] 풀기)",
          rows == {1: ("running", "PENDING", "1/2"), 2: ("running", "PENDING", "1/2"), 3: ("failed", "FAILED", "0/2"),
                   4: ("running", "PENDING", "1/2"), 5: ("running", "PENDING", "1/2"),
                   6: ("killed", "TIMEOUT", "0/2")}, f"{rows} {out_d[-600:]}")
    check("--dry-run — 대상 DOE [3, 6]·sbatch 없음·jobs.json 그대로·다시 내는 스크립트 없음",
          "재실행 대상: 2개 - DOE [3, 6]" in out_d and not fake2.sbatch and code_d == 0 and before is not None
          and Path(tmp, "jobs.json").read_text(encoding="utf-8") == before
          and not list(Path(tmp).glob("rerun_*")), f"{fake2.sbatch} {out_d[-400:]}")
    check("앞 단계 실패 알림 — 단계 2 에서 기다리는 DOE [1, 2, 4, 5] 는 afterok 로 영영 안 돌 수 있다 → stop 뒤 rerun",
          "afterok" in out_d and "[1, 2, 4, 5]" in out_d and "KooChainRun stop" in out_d, out_d[-600:])
    out_q, code_q = ls_rerun(kcr, tmp, FakeSlurmLS(2001, sacct_fail=True, squeue_rows=["1002_[0-5%6]|PENDING"]),
                             dry_run=True)
    rows_q = {int(m.group(1)): m.group(2) for m in re.finditer(r"^\s+(\d+)\s+(\S+)\s+\S+\s+\d+/\d+\s*$", out_q, re.M)}
    check("sacct 가 안 되면 squeue 로 — 단계 2 대기 DOE 1·2·4·5 는 running(다시 내지 않음), 끝난 작업은 모름 → 3·6 not_started",
          rows_q == {1: "running", 2: "running", 3: "not_started", 4: "running", 5: "running", 6: "not_started"}
          and "재실행 대상: 2개 - DOE [3, 6]" in out_q, f"{rows_q} {out_q[-400:]}")

    print("[A45] ③ stop — 배열 작업을 통째로 scancel")
    fake4 = FakeSlurmLS(4001)
    out_s, code_s = ls_call(kcr.cmd_stop, argparse.Namespace(test_dir=tmp), fake4)
    arr4 = (jobs_of(tmp) or {}).get("arrays") or []
    ids = [a["job_id"] for a in arr4]
    check("stop — scancel 1001·1002 (작업 하나씩이 아니라 배열째)·종료 0",
          code_s == 0 and ids == ["1001", "1002"] and fake4.scancel == [["1001"], ["1002"]],
          f"{code_s} {fake4.scancel} {out_s[-400:]}")
    check("stop — jobs.json arrays 에 cancelled 표시", arr4 and all(a.get("cancelled") for a in arr4), str(arr4)[:300])

    print("[A45] ② rerun — stop 뒤: 끝나지 않은 첫 단계부터 단계마다 배열(%N, 다음 단계는 afterok)로")
    st_after = dict(st_blocked)
    st_after.pop("1002_[0-5%6]")
    st_after.update({f"1002_{t}": "CANCELLED by 1000" for t in range(6)})
    fake5 = FakeSlurmLS(2001, st_after)
    out_r, code_r = ls_rerun(kcr, tmp, fake5)
    rs = sorted(Path(tmp).glob("rerun_*_slurm_Faces2_S002_S00*_Array.sh"))
    check("rerun — 대상 6 개 · sbatch 2번: 단계 1 배열(DOE 3·6) 다음 단계 2 배열(DOE 1~6) · --parsable · 종료 0 · 알림 없음",
          code_r == 0 and "재실행 대상: 6개" in out_r and len(fake5.sbatch) == 2 and len(rs) == 2
          and [os.path.basename(c[-1]) for c in fake5.sbatch] == [p.name for p in rs]
          and all("--parsable" in c for c in fake5.sbatch) and "afterok 로" not in out_r,
          f"{code_r} {fake5.sbatch} {out_r[-500:]}")
    if len(rs) == 2:
        t1, t2 = (p.read_text(encoding="utf-8") for p in rs)
        o1, o2 = (Path(p).read_text(encoding="utf-8") for p in (sh1, sh2))
        check("단계 1 스크립트 — '#SBATCH --array=2,5%6'·의존 줄 없음·나머지는 원본 그대로",
              "#SBATCH --array=2,5%6\n" in t1 and "--dependency" not in t1 and strip_ad(t1) == strip_ad(o1), t1[:400])
        check("단계 2 스크립트 — '#SBATCH --array=0-5%6'·'afterok:2001'(새 단계 1 배열)·나머지는 원본 그대로",
              "#SBATCH --array=0-5%6\n" in t2 and "#SBATCH --dependency=afterok:2001\n" in t2
              and strip_ad(t2) == strip_ad(o2), t2[:500])
    j2 = jobs_of(tmp)
    a2 = (j2 or {}).get("arrays") or []
    check("jobs.json arrays — 원래 둘 + 다시 낸 둘(rerun, 2001 단계 1 '2,5' · 2002 단계 2 '0-5' afterok 2001)",
          len(a2) == 4 and [(a.get("step"), a.get("job_id"), a.get("tasks"), a.get("dependency"), a.get("rerun"))
                            for a in a2[2:]] == [(1, "2001", "2,5", None, True), (2, "2002", "0-5", "2001", True)],
          str(a2)[:500])
    jj2 = (j2 or {}).get("jobs") or {}
    check("jobs.json jobs — DOE 3·6 단계 1·2 새 작업, 나머지는 단계 2 만 · 모두 resubmitted · job_id 2002_t · prev_job_id",
          jj2.get("3", {}).get("step_job_ids") == {"1": "2001_2", "2": "2002_2"}
          and jj2.get("6", {}).get("step_job_ids") == {"1": "2001_5", "2": "2002_5"}
          and all(jj2.get(k, {}).get("step_job_ids") == {"1": f"1001_{int(k) - 1}", "2": f"2002_{int(k) - 1}"}
                  for k in ("1", "2", "4", "5"))
          and all(jj2[k]["status"] == "resubmitted" and jj2[k]["job_id"] == f"2002_{int(k) - 1}"
                  and jj2[k]["prev_job_id"] == f"1002_{int(k) - 1}" for k in jj2), str(jj2)[:600])

    lock(data, 0, 2)   # DOE 1 은 끝났다
    fake3 = FakeSlurmLS(3001, {"2002_0": "COMPLETED"})
    out_3, code_3 = ls_rerun(kcr, tmp, fake3, does="1,7", sequential=True)
    rs3 = [c[-1] for c in fake3.sbatch]
    check("--does 1,7 --sequential — 7 은 캠페인 밖(⚠️·종료 1), 끝난 DOE 1 은 단계 1 부터: 배열 '0%6' 둘(afterok 3001)",
          code_3 == 1 and "⚠️  --does 의 DOE [7] 는 이 캠페인(DOE 1~6) 밖" in out_3 and len(rs3) == 2
          and "#SBATCH --array=0%6\n" in Path(rs3[0]).read_text(encoding="utf-8")
          and "#SBATCH --dependency=afterok:3001\n" in Path(rs3[1]).read_text(encoding="utf-8")
          and "--sequential 은 쓰지 않고" in out_3 and not list(Path(tmp, "output", "slurm_scripts").glob("rerun_seq_*")),
          f"{code_3} {rs3} {out_3[-500:]}")

    print("[A45] ④ harvest — runid_XXXXX/StepYYY 결과, 각도는 DOE(배열 번호 + 1)의 doe_angles")
    angles = json.load(open(rc, encoding="utf-8"))["scenario"]["doe_angles"]
    for t in range(6):
        p = Path(data, "EtpReg", f"runid_{t:05d}", "Step002", "report")
        p.mkdir(parents=True, exist_ok=True)
        Path(p, "result.json").write_text(json.dumps({"parts": {"1": {"name": "Body", "peak_stress": 100.0 + 50 * t},
                                                                "2": {"name": "Glass", "peak_stress": 80.0 - 5 * t}}}),
                                          encoding="utf-8")
    hargs = argparse.Namespace(test_dir=tmp, out=None, top=None, hot_only=False, z_thr=1.5, yield_factor=1.0, parts=None,
                               from_scenario=None, yield_uniform=None, yield_by_part=None, impact_map=False)
    out_h, code_h = ls_call(kcr.cmd_harvest, hargs, FakeSlurmLS())
    doc = json.load(open(os.path.join(tmp, "risk_angles.json"), encoding="utf-8")) if code_h == 0 else {}
    got = {a["name"]: (a["roll"], a["pitch"], a["yaw"]) for a in doc.get("angles", [])}
    want = {f"runid_{t:05d}_Step002": (angles[str(t + 1)]["1"]["roll"], angles[str(t + 1)]["1"]["pitch"],
                                       angles[str(t + 1)]["1"]["yaw"]) for t in range(6)}
    check("harvest(테스트 폴더) — project_dir 의 result.json 6 개 · 이름 runid_XXXXX_Step002 · 각도 = doe_angles[배열 번호+1]",
          code_h == 0 and got == want, f"{code_h} {got} {out_h[-400:]}")
    from Runner.AdaptiveOrientation import _run_id_from_path
    check("_run_id_from_path — Run_ 폴더(누적)는 그대로, runid/Step 은 runid_XXXXX_StepYYY, 그 밖은 위 폴더",
          _run_id_from_path("/o/Run_20260101_ab/report/result.json") == "Run_20260101_ab"
          and _run_id_from_path("/d/P/runid_00003/Step002/report/result.json") == "runid_00003_Step002"
          and _run_id_from_path("/d/P/runid_00003/result.json") == "runid_00003"
          and _run_id_from_path("/x/foo/result.json") == "foo", "")


# ── [A44] collect ───────────────────────────────────────────────
NORMAL = " N o r m a l    t e r m i n a t i o n \n"


def fake_run(out_dir, name, normal_in=None, report=()):
    """Run 폴더 하나 — normal_in(파일 이름)에 정상 종료 문구, report 에 든 파일 이름으로 Output/report/ 를 만든다."""
    o = Path(out_dir, name, "Output")
    o.mkdir(parents=True, exist_ok=True)
    Path(o, "d3plot").write_text("x", encoding="utf-8")
    if normal_in:
        Path(o, normal_in).write_text("...\n" + NORMAL, encoding="utf-8")
    for f in report:
        Path(o, "report").mkdir(exist_ok=True)
        Path(o, "report", f).write_text("{}", encoding="utf-8")


def links(d):
    return {p.name: os.readlink(p) for p in Path(d).iterdir() if p.is_symlink()} if Path(d).is_dir() else {}


def test_a44(kcr):
    print("[A44] collect — 정상 종료 + deep 리포트가 있는 Run 의 report/ 를 analysis_results/ 에 링크(sphere 입력)")
    tmp = os.path.realpath(T.EPT.new_tmp("c1_a44_"))
    user = T.EPT.scen_faces2(tmp)
    user["project_name"] = proj = f"C1Collect{os.getpid()}"   # 옛 갈래가 /data/<이름> 을 만들면 알아보고 지운다
    T.EPT.designer_prepare(tmp, user)
    rc = os.path.join(tmp, "runner_config.json")
    out = json.load(open(rc, encoding="utf-8"))["project"]["output_dir"]
    fake_run(out, "Run_A", "d3hsp", ("result.json", "analysis_result.json"))
    fake_run(out, "Run_B", "mes0000", ("analysis_result.json",))
    fake_run(out, "Run_C", "d3hsp")                                   # 정상 종료, deep 리포트 없음
    fake_run(out, "Run_D", None, ("result.json",))                    # 정상 종료 문구 없음
    fake_run(out, "Run_E", "run.log", ("result.json",))
    ar = os.path.join(tmp, "analysis_results")
    o1, c1 = ls_call(kcr.cmd_collect, argparse.Namespace(config=rc, output_dir=None), FakeSlurmLS())
    want = {n: os.path.join(out, n, "Output", "report") for n in ("Run_A", "Run_B", "Run_E")}
    check("기본 — <테스트 폴더>/analysis_results 에 Run_A·B·E 링크(→ Run_*/Output/report) · 종료 0",
          c1 == 0 and links(ar) == want, f"{c1} {links(ar)} {o1[-500:]}")
    check("화면 — 정상 종료 + deep 리포트 3 / Run 5 · deep 리포트 없음 1(Run_C) · 정상 종료 아님 1(Run_D)",
          "3 / 5" in o1 and "deep 리포트 없음 1" in o1 and "정상 종료 아님 1" in o1 and "not yet implemented" not in o1,
          o1[-500:])
    for f in ("result.json", "analysis_result.json"):
        os.remove(os.path.join(out, "Run_A", "Output", "report", f))
    Path(ar).mkdir(exist_ok=True)
    Path(ar, "keep.txt").write_text("사람이 둔 파일\n", encoding="utf-8")
    o2, c2 = ls_call(kcr.cmd_collect, argparse.Namespace(config=rc, output_dir=None), FakeSlurmLS())
    check("다시 collect — 리포트가 사라진 Run_A 링크는 지우고(링크만), 사람이 둔 파일은 그대로",
          c2 == 0 and set(links(ar)) == {"Run_B", "Run_E"} and Path(ar, "keep.txt").exists(), f"{links(ar)} {o2[-300:]}")
    custom = os.path.join(tmp, "results_x")
    o3, c3 = ls_call(kcr.cmd_collect, argparse.Namespace(config=rc, output_dir=custom), FakeSlurmLS())
    check("output_dir 을 주면 거기에 같은 링크", c3 == 0 and set(links(custom)) == {"Run_B", "Run_E"}, f"{links(custom)}")
    made = os.path.isdir(f"/data/{proj}")
    if made and not os.listdir(f"/data/{proj}"):
        os.rmdir(f"/data/{proj}")   # 시험이 남긴 빈 폴더는 치운다
    check("/data/<project_name> 를 만들지 않는다(예전 갈래는 LargeScaleDOEManager 생성자가 만들었다)", not made, "")

    junk_before = os.path.exists("/data/EtpReg")   # 옛 갈래는 아래 두 캠페인(EtpReg)에서도 /data/EtpReg 를 만든다
    tmp0 = os.path.realpath(T.EPT.new_tmp("c1_a44_none_"))
    T.EPT.designer_prepare(tmp0, T.EPT.scen_faces2(tmp0))
    rc0 = os.path.join(tmp0, "runner_config.json")
    fake_run(json.load(open(rc0, encoding="utf-8"))["project"]["output_dir"], "Run_X", "d3hsp")
    o4, c4 = ls_call(kcr.cmd_collect, argparse.Namespace(config=rc0, output_dir=None), FakeSlurmLS())
    check("모을 것이 없으면(정상 종료 Run 에 deep 리포트 없음) 종료 1 · postprocess --deep 안내",
          c4 == 1 and "postprocess" in o4 and links(os.path.join(tmp0, "analysis_results")) == {}, f"{c4} {o4[-300:]}")

    tmp_l, rc_l, data_l, *_ = ls_campaign("collect")
    lock(data_l, 0, 1)
    lock(data_l, 0, 2)
    lock(data_l, 1, 1)
    o5, c5 = ls_call(kcr.cmd_collect, argparse.Namespace(config=rc_l, output_dir=None), FakeSlurmLS())
    check("large-scale(jobs.json) — 링크·복사 없이 결과 자리(project_dir)와 끝난 DOE 1/6 · 끝난 단계 폴더 3 을 알린다 · 종료 0",
          c5 == 0 and os.path.join(data_l, "EtpReg") in o5 and "1/6" in o5 and "3" in o5
          and not os.path.exists(os.path.join(tmp_l, "analysis_results")), f"{c5} {o5[-400:]}")
    if not junk_before and os.path.isdir("/data/EtpReg") and not os.listdir("/data/EtpReg"):
        os.rmdir("/data/EtpReg")   # 옛 갈래(바꾸기 전 코드로 돌릴 때)가 남긴 빈 폴더


def print_golden():
    """바꾸기 전 코드에서만 뜻이 있다 — GOLDEN 값을 뽑는다."""
    out = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for name, (seq, extra, n, warn) in A56_SAME.items():
            out[name] = designer(name, seq, **extra)[3]
        tmp, rc, data, *_ = ls_campaign("golden")
        out["a45_scripts"] = ls_scripts_digest(tmp, data)
    print(json.dumps(out, indent=1))


TESTS = {"A55": test_a55, "A56": test_a56, "A45": test_a45, "A44": test_a44}


def main():
    if "--print-golden" in sys.argv:
        print_golden()
        return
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
