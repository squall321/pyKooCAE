# 전처리 미룬 일 묶음 C6(KooChainRun — large-scale 제출 조용한 실패·part_doe 파일 키)을 가짜 Slurm 으로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c6.py [A143 …]
      (인자를 주면 그 항목만. 실제 sbatch·squeue·LS-DYNA 는 부르지 않는다 — Slurm 명령은 subprocess 가로채기, 러너 정리 경로는
      돌지 않는다(SLURM_JOB_ID 없음 — 가짜 pkill 이 불리지 않았는지 끝에 본다))
      C6_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도).
      가짜 Slurm·명령 가로채기·제출 경로 GOLDEN 은 tests/test_pre_deferred_c5.py 것을 같은 나무로 쓴다.

  [A143] submit --mode large-scale 에서 단계 배열 sbatch 가 실패하면(environment.submit_throttle 조절 중 Ctrl-C 포함) 다음 단계
         스크립트에 '--dependency=afterok:FAILED' 를 쓴 채 내려 했고, 끝에 '✅ 모든 Array Job 제출 완료'·'최종 Job ID: FAILED'
         뒤 종료 0 이었다 → 못 낸 단계부터 내지 않는다(그 뒤 단계 스크립트·runid 단계 폴더도 만들지 않는다), 낸 배열만 jobs.json
         (낸 것이 없으면 쓰지 않는다 — 있던 jobs.json 그대로), 🔴 한 줄(못 낸 단계·안 낸 단계·복구 길) 뒤 종료 1, 종합 리포트 잡은
         내지 않는다. LargeScaleDOEManager 를 홀로 돌릴 때도 종료 1. 성공하는 제출은 C5 의 15 경로 GOLDEN 그대로
  [A142] part_doe.file 안의 enabled·apply_step 이 쓰이지 않았다(get_apply_step 은 scenario.json 블록만 읽고, parse_part_doe 는
         파일을 합치기 전에 enabled 를 봤다) → 파일 값도 읽는다 — 차례는 scenario.json 블록 값 > 파일 값 > 기본값(enabled true·
         apply_step 1). 블록이 enabled false 면 파일을 읽지 않는다(없는 파일도 예전처럼 []). Designer(prepare·validate-scenario)는
         상대 경로 file 을 scenario.json 기준으로 풀어 두 값에 같이 쓴다 — 파일 apply_step 이 이동 표 스텝 키·A133 알림·러너 스텝
         설정까지, 파일 enabled false 면 이동 축이 없다. 파일에 두 키가 없으면 예전 그대로
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("C6_ROOT"):
    os.environ["C5_ROOT"] = os.environ["C6_ROOT"]   # C5 도우미(가짜 Slurm·가로채기·GOLDEN)도 같은 나무로
else:
    os.environ.pop("C5_ROOT", None)
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_c5 as c5   # noqa: E402 — TMPDIR 검사·SLURM_JOB_ID 빼기·시험할 나무(CODE)·Runner 묶기

CODE = c5.CODE
t1 = c5.t1
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


# ── [A143] large-scale submit — 단계 배열 sbatch 실패 ─────────────────────────────────
LS_ID = "Faces3_S003"   # 시나리오 이름 Faces3 · 스텝 3


def ls3_campaign(tag, env=None, postprocess=False):
    """육면 6 자세 × DROP 3 스텝(large-scale) → (폴더, runner_config 경로, 데이터 루트). env 는 environment 덮어쓰기."""
    T = c5.sched()
    tmp, data = new_tmp(f"c6_{tag}_"), new_tmp(f"c6_{tag}_data_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n", encoding="utf-8")
    user = T.EPT.scen_faces2(tmp)
    sc = user["scenarios"][0]
    sc["scenario_name"] = "Faces3"
    sc["cumulative"].update(num_steps=3, mode_sequence=["DROP", "DROP", "DROP"])
    T.EPT.designer_prepare(tmp, user)
    rcp = os.path.join(tmp, "runner_config.json")
    if env or postprocess:
        rc = json.loads(Path(rcp).read_text(encoding="utf-8"))
        rc["environment"].update(env or {})
        if postprocess:
            rc["postprocess"] = {"enabled": True, "sif_path": "/opt/x/SmartTwinPostprocessor.sif"}
        Path(rcp).write_text(json.dumps(rc, indent=1), encoding="utf-8")
    return tmp, rcp, data


def ls_submit(rcp, data, rec):
    """submit --mode large-scale(노드 2 × 노드당 3 → %6)을 가로챈 subprocess 로 → (화면, 종료 코드)."""
    kcr = c5.load_kcr()
    return c5.kcall(kcr.cmd_submit, c5.submit_args(rcp, mode="large-scale", nodes=2, jobs_per_node=3, data_root=data), rec)


def script(tmp, step):
    return os.path.join(tmp, f"slurm_{LS_ID}_S{step:03d}_Array.sh")


def sbatch_scripts(rec):
    return [os.path.basename(c[-1]) for c in rec.sbatches()]


def red_lines(out):
    return [ln for ln in out.splitlines() if ln.startswith("🔴")]


def jobs_of(tmp):
    p = Path(tmp, "jobs.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def step_dirs(data, step):
    return sorted(Path(data).glob(f"*/runid_*/Step{step:03d}"))


def failed_common(label, tmp, data, out, code, rec, k, sbatched=None):
    """Step k 를 못 냈을 때 공통 판정 — 종료 1·🔴 한 줄·✅/FAILED 의존 없음·뒤 단계 스크립트·폴더 없음·리포트 잡 없음.
    sbatched = sbatch 를 실제로 부른 단계(기본 1~k — 조절이 막은 단계는 sbatch 를 부르지 않는다)."""
    sbatched = list(range(1, k + 1)) if sbatched is None else sbatched
    reds = red_lines(out)
    check(f"{label} → 종료 1 · 🔴 한 줄(Step {k} 을 못 냈다·안 낸 단계) · '✅ 모든 Array Job 제출 완료'·'최종 Job ID: FAILED'·"
          "'Jobs submitted successfully' 없음",
          code == 1 and len(reds) == 1 and f"Step {k}" in reds[0] and "(종료 코드 1)" in reds[0]
          and "✅ 모든 Array Job 제출 완료" not in out and "최종 Job ID: FAILED" not in out
          and "Jobs submitted successfully" not in out, f"code={code} reds={reds} {out[-900:]}")
    files = c5.ls_files(tmp)
    check(f"  {label}: 어느 스크립트·jobs.json 에도 'afterok:FAILED' 가 없다 · 못 낸 단계 뒤 스크립트(slurm_*_S00{k + 1}~)·"
          "runid 단계 폴더가 없다",
          not any("afterok:FAILED" in t for _, t in files)
          and all(not os.path.exists(script(tmp, s)) and not step_dirs(data, s) for s in range(k + 1, 4)),
          f"{[n for n, t in files if 'afterok:FAILED' in t]} {[s for s in range(k + 1, 4) if os.path.exists(script(tmp, s))]}")
    check(f"  {label}: sbatch 는 Step {sbatched} 배열만(그 뒤 단계·종합 리포트 잡은 부르지 않는다)",
          sbatch_scripts(rec) == [os.path.basename(script(tmp, s)) for s in sbatched], str(sbatch_scripts(rec)))


def test_a143():
    print("[A143] large-scale submit — 단계 배열 sbatch 가 실패하면 그 단계부터 내지 않고, 낸 배열만 jobs.json, 🔴 종료 1")
    import test_pre_deferred_c1 as C1   # large-scale 가짜 Slurm(sbatch --parsable 이면 번호만)
    tmp, rcp, data = ls3_campaign("ok")
    rec = c5.Rec(C1.FakeSlurmLS(1001))
    out, code = ls_submit(rcp, data, rec)
    j = jobs_of(tmp) or {}
    check("(0) 대조 — 다 내면 종료 0 · Step 1~3 배열(1001·1002 afterok 1001·1003 afterok 1002) · '✅ 모든 Array Job 제출 완료'·"
          "jobs.json 배열 셋 · 🔴 없음",
          code == 0 and sbatch_scripts(rec) == [os.path.basename(script(tmp, s)) for s in (1, 2, 3)]
          and [(a["step"], a["job_id"], a["dependency"]) for a in j.get("arrays", [])]
          == [(1, "1001", None), (2, "1002", "1001"), (3, "1003", "1002")]
          and "✅ 모든 Array Job 제출 완료" in out and "최종 Job ID: 1003" in out and not red_lines(out),
          f"code={code} {sbatch_scripts(rec)} {j.get('arrays')} {out[-500:]}")

    # (1) Step 2 sbatch 실패 — Step 1 은 돈다. Step 3 은 내지 않는다(예전엔 afterok:FAILED 로 냈다)
    tmp, rcp, data = ls3_campaign("fail2")
    rec = c5.Rec(C1.FakeSlurmLS(1001), fail={2})
    out, code = ls_submit(rcp, data, rec)
    failed_common("(1) Step 2 실패", tmp, data, out, code, rec, 2)
    j = jobs_of(tmp) or {}
    jj = j.get("jobs") or {}
    check("  (1) jobs.json — 낸 Step 1 배열만(1001) · DOE 1~6 의 단계별 작업 번호는 Step 1 것만·job_id 1001_<번호>·submitted · "
          "steps_total 3",
          [(a["step"], a["job_id"]) for a in j.get("arrays", [])] == [(1, "1001")] and j.get("steps_total") == 3
          and sorted(jj, key=int) == [str(d) for d in range(1, 7)]
          and all(jj[str(d)].get("step_job_ids") == {"1": f"1001_{d - 1}"} and jj[str(d)].get("job_id") == f"1001_{d - 1}"
                  and jj[str(d)].get("status") == "submitted" for d in range(1, 7)),
          json.dumps(j, ensure_ascii=False)[:600])
    reds = red_lines(out)
    check("  (1) 🔴 줄 — 시나리오·Step 2~3 을 안 냈다·낸 배열은 돈다(jobs.json)·복구 길(배열이 끝난 뒤 rerun — C7 A177, 설정을 "
          "고치면 stop 뒤 submit 다시)", bool(reds) and LS_ID in reds[0] and "Step 2~3" in reds[0] and "jobs.json" in reds[0]
          and "KooChainRun stop" in reds[0] and "submit --mode large-scale" in reds[0] and "rerun" in reds[0], str(reds))
    check("  (1) 못 낸 단계 줄(❌ 제출 실패: …)이 🔴 줄 앞에 있다", "❌ 제출 실패: sbatch: error: 가짜 실패" in out
          and "🔴" in out and out.index("❌ 제출 실패") < out.index("🔴"), out[-700:])
    # 🔴 줄의 복구 길(배열이 끝난 뒤 rerun)이 맞는지 — Step 1 이 다 끝난 뒤 rerun 이 처음에 못 낸 Step 2·3 을 같은 설정으로 만들어
    # 낸다(C7 A177 — 예전엔 '처음 낸 배열 스크립트가 없다'·sbatch 없음·🔴 종료 1 이라 🔴 줄이 stop 뒤 submit 다시를 알렸다)
    for t in range(6):
        C1.lock(data, t, 1)
    rec2 = c5.Rec(C1.FakeSlurmLS(2001, {f"1001_{t}": "COMPLETED" for t in range(6)}))
    out2, code2 = c5.kcall(c5.load_kcr().cmd_rerun, c5.rerun_args(tmp, nodes=None), rec2)
    check("  (1) 그 뒤 rerun — DOE 6 개를 Step 2 부터 — 처음 submit 에서 못 낸 Step 2·3 을 같은 설정으로 만들어 sbatch 2번·종료 0 "
          "(C7 A177)", code2 == 0 and "재실행 대상: 6개" in out2 and "처음 submit 에서 못 낸 단계" in out2
          and [os.path.basename(c[-1]) for c in rec2.sbatches()] == [f"rerun_r001_slurm_{LS_ID}_S002_Array.sh",
                                                                    f"rerun_r001_slurm_{LS_ID}_S003_Array.sh"],
          f"code={code2} {out2[-500:]}")

    # (2) Step 1 sbatch 실패 — 낸 배열이 없다: jobs.json 을 쓰지 않는다(있던 것 그대로, .bak 없음)
    tmp, rcp, data = ls3_campaign("fail1")
    rec = c5.Rec(C1.FakeSlurmLS(1001), fail={1})
    out, code = ls_submit(rcp, data, rec)
    failed_common("(2) Step 1 실패", tmp, data, out, code, rec, 1)
    reds = red_lines(out)
    check("  (2) jobs.json 을 쓰지 않는다 · 🔴 줄 — 낸 배열이 없다·submit --mode large-scale 을 다시",
          not Path(tmp, "jobs.json").exists() and bool(reds) and "낸 배열이 없" in reds[0]
          and "submit --mode large-scale" in reds[0], f"{reds} {os.listdir(tmp)}")
    tmp, rcp, data = ls3_campaign("fail1_old")
    old = '{"jobs": {"1": {"job_id": "777"}}}\n'
    Path(tmp, "jobs.json").write_text(old, encoding="utf-8")
    rec = c5.Rec(C1.FakeSlurmLS(1001), fail={1})
    out, code = ls_submit(rcp, data, rec)
    check("  (2) 있던 jobs.json(다른 캠페인)은 바이트 그대로·jobs.json.bak 을 만들지 않는다·종료 1",
          code == 1 and Path(tmp, "jobs.json").read_text(encoding="utf-8") == old and not Path(tmp, "jobs.json.bak").exists(),
          f"code={code} {os.listdir(tmp)}")

    # (3) submit_throttle 조절 중 Ctrl-C — Step 2 앞에서 기다리다 멈춤(큐 상한 1 · Step 1 이 큐에 있다)
    import Runner.SlurmSubmit as SS
    tmp, rcp, data = ls3_campaign("ctrlc", env={"submit_throttle": {"max_queued": 1, "poll_seconds": 7}})
    q = c5.QueueModel(7, interrupt_at=1)
    real = (SS._sleep, SS._now)
    SS._sleep, SS._now = q.sleep, q.now
    try:
        rec = c5.Rec(q.wrap(C1.FakeSlurmLS(1001)))
        out, code = ls_submit(rcp, data, rec)
    finally:
        SS._sleep, SS._now = real
    failed_common("(3) 조절 중 Ctrl-C(Step 2 앞)", tmp, data, out, code, rec, 2, sbatched=[1])   # Step 2 는 조절이 막았다
    j = jobs_of(tmp) or {}
    check("  (3) ⏹ 한 줄 · Step 2 는 '❌ 제출 실패: submit_throttle: 기다리다 멈췄다' · jobs.json 은 Step 1 배열만 · 🔴 Step 2 · "
          "멈춘 뒤 squeue 없음",
          out.count("⏹ submit_throttle: 기다리다 멈췄다") == 1 and "❌ 제출 실패: submit_throttle: 기다리다 멈췄다" in out
          and [(a["step"], a["job_id"]) for a in j.get("arrays", [])] == [(1, "1001")]
          and any("Step 2" in ln for ln in red_lines(out)) and q.squeues == 2,
          f"{j.get('arrays')} squeues={q.squeues} {out[-700:]}")

    # (4) postprocess.enabled — 못 낸 단계가 있으면 종합 리포트 잡(sphere_report.sbatch)을 내지 않는다
    tmp, rcp, data = ls3_campaign("post", postprocess=True)
    rec = c5.Rec(C1.FakeSlurmLS(1001), fail={2})
    out, code = ls_submit(rcp, data, rec)
    failed_common("(4) postprocess + Step 2 실패", tmp, data, out, code, rec, 2)
    check("  (4) 종합 리포트 잡을 내지 않는다(sbatch 에 sphere_report.sbatch 없음·'[Sphere Postprocess]' 줄 없음)",
          not any("sphere_report.sbatch" in " ".join(c) for c in rec.sbatches()) and "[Sphere Postprocess]" not in out,
          out[-500:])

    # (5) LargeScaleDOEManager 를 홀로 돌릴 때(python -m Runner.LargeScaleDOEManager …) — 못 낸 단계가 있으면 종료 1
    from Runner import LargeScaleDOEManager as LSM
    tmp, rcp, data = ls3_campaign("main")
    rec = c5.Rec(C1.FakeSlurmLS(1001), fail={2})
    argv = sys.argv
    sys.argv = ["LargeScaleDOEManager.py", rcp, "--data-root", data, "--nodes", "2", "--jobs-per-node", "3"]
    try:
        out, code = c5.kcall(lambda _a: LSM.main(), None, rec)
    finally:
        sys.argv = argv
    check("(5) LargeScaleDOEManager 홀로 — Step 2 실패 → 종료 1 · 🔴 한 줄 · Step 3 안 냄 · '✅ 모든 Array Job 제출 완료' 없음",
          code == 1 and len(red_lines(out)) == 1 and sbatch_scripts(rec) == [os.path.basename(script(tmp, s)) for s in (1, 2)]
          and "✅ 모든 Array Job 제출 완료" not in out, f"code={code} {sbatch_scripts(rec)} {out[-500:]}")


# ── [A142] part_doe.file 안의 enabled·apply_step ─────────────────────────────────
def moves_file(tmp, name="moves.json", **extra):
    """part_doe.file 내용(이동 둘 — C5 A133 과 같은 케이스) + extra 키 → 파일 이름(상대)."""
    Path(tmp, name).write_text(json.dumps(dict(c5.CASES, **extra), ensure_ascii=False), encoding="utf-8")
    return name


def test_a142():
    print("[A142] part_doe.file 안의 enabled·apply_step 을 읽는다 — scenario.json 블록 값이 있으면 그쪽이 먼저")
    from Runner.PartMoveDOE import parse_part_doe, get_apply_step
    tmp = new_tmp("c6_a142_unit_")
    f_off, f_s2, f_plain = (str(Path(tmp, moves_file(tmp, n, **kw)))
                            for n, kw in (("off.json", {"enabled": False}), ("s2.json", {"apply_step": 2}), ("plain.json", {})))
    missing = str(Path(tmp, "nope.json"))

    def names(cs):
        return [c.name for c in cs]
    check("(1) 파일 enabled false · 블록에 enabled 없음 → 이동 없음 [] (예전엔 파일의 이동 둘을 썼다)",
          parse_part_doe({"file": f_off}) == [], names(parse_part_doe({"file": f_off})))
    check("  파일 apply_step 2 · 블록에 없음 → 2 (예전 1)", get_apply_step({"file": f_s2}) == 2, get_apply_step({"file": f_s2}))
    check("  블록 값이 먼저 — 블록 enabled true + 파일 false → 이동 둘 · 블록 apply_step 3 + 파일 2 → 3",
          names(parse_part_doe({"file": f_off, "enabled": True})) == ["MA", "MB"]
          and get_apply_step({"file": f_s2, "apply_step": 3}) == 3)
    check("  블록 enabled false 면 파일을 읽지 않는다 — 없는 파일이어도 [] · apply_step 1 (예전 그대로)",
          parse_part_doe({"file": missing, "enabled": False}) == [] and get_apply_step({"file": missing, "enabled": False}) == 1)
    try:
        parse_part_doe({"file": missing})
        err = None
    except FileNotFoundError as e:
        err = e
    check("  켜진 블록의 없는 파일은 예전처럼 FileNotFoundError", err is not None and "part_doe.file" in str(err), repr(err))
    check("  파일에 두 키가 없으면 예전 그대로 — 이동 둘 · apply_step 1 · file 없는 블록도 그대로(apply_step 2 → 2)",
          names(parse_part_doe({"file": f_plain})) == ["MA", "MB"] and get_apply_step({"file": f_plain}) == 1
          and get_apply_step(dict(c5.CASES, apply_step=2)) == 2 and get_apply_step(None) == 1)

    # (2) Designer — THERM → DROP + part_doe.file(상대 경로) 안의 apply_step 2 → 이동이 낙하 스텝에, A133 알림 없음
    tmp = new_tmp("c6_a142_therm_")
    user = t1.therm_user(tmp, ["HOT"], seq=("THERM", "DROP"))
    user["scenarios"][0]["part_doe"] = {"file": moves_file(tmp, apply_step=2)}
    rc, out, _t = t1.designer_prepare(tmp, user)
    moves = rc["scenario"].get("doe_part_moves", {})
    check("(2) THERM→DROP + part_doe.file 의 apply_step 2 → 이동 표가 스텝 2 키 · A133 ⚠️ 없음 · '이동 적용 스텝: 2'",
          bool(moves) and all(list(v) == ["2"] for v in moves.values()) and not c5.warn_lines(out)
          and "이동 적용 스텝: 2" in out, f"{str(moves)[:300]} {out[-600:]}")
    files = t1.runner_step_configs(rc, structural=False)
    got = sorted(n for n, t in files.items() if "PART_TRANSLATE" in t)
    check("  러너 스텝 설정 — 이동이 낙하 스텝(S002)에 들어간다(예전엔 THERM 스텝 키라 어디에도 없었다)",
          got == ["DOE001_S002", "DOE002_S002"], str(got))

    # (3) 같은 시나리오 — 블록 apply_step 1 이 파일 apply_step 2 보다 먼저: 예전처럼 스텝 1 키 + A133 ⚠️
    tmp = new_tmp("c6_a142_block_")
    user = t1.therm_user(tmp, ["HOT"], seq=("THERM", "DROP"))
    user["scenarios"][0]["part_doe"] = {"file": moves_file(tmp, apply_step=2), "apply_step": 1}
    rc, out, _t = t1.designer_prepare(tmp, user)
    moves = rc["scenario"].get("doe_part_moves", {})
    check("(3) 블록 apply_step 1 + 파일 apply_step 2 → 블록 값(스텝 1 키) · A133 ⚠️ 한 줄",
          bool(moves) and all(list(v) == ["1"] for v in moves.values()) and len(c5.warn_lines(out)) == 1,
          f"{str(moves)[:300]} {out[-600:]}")

    # (4) DROP 만 + part_doe.file 의 enabled false → 이동 축 없음 — part_doe 없는 같은 시나리오와 같은 runner_config
    tmp = new_tmp("c6_a142_off_")
    user = t1.therm_user(tmp, ["HOT"], seq=("DROP",), angles=2)
    _rc0, _o0, text0 = t1.designer_prepare(tmp, user)
    user["scenarios"][0]["part_doe"] = {"file": moves_file(tmp, enabled=False)}
    rc, out, text = t1.designer_prepare(tmp, user)
    check("(4) DROP 만 + part_doe.file 의 enabled false → 이동 축 없음(doe_part_moves 없음) · runner_config 가 part_doe 없는 것과 "
          "바이트 같다 (예전엔 DOE 가 이동 수만큼 늘었다)",
          "doe_part_moves" not in rc["scenario"] and text == text0, f"doe_count {rc['scenario'].get('doe_count')} "
          f"vs {_rc0['scenario'].get('doe_count')}")

    # (5) validate-scenario 명령 — 다른 작업 폴더에서 불러도 상대 경로 file 을 scenario.json 기준으로 풀어 apply_step 을 읽는다
    tmp = new_tmp("c6_a142_cli_")
    user = t1.therm_user(tmp, ["HOT"], seq=("THERM", "DROP"))
    user["scenarios"][0]["part_doe"] = {"file": moves_file(tmp, apply_step=2)}
    sc = Path(tmp, "scenario.json")
    sc.write_text(json.dumps(user, ensure_ascii=False, indent=1), encoding="utf-8")
    code, out = t1.cli(["validate-scenario", str(sc)], cwd=os.path.dirname(tmp))
    check("(5) validate-scenario(작업 폴더 = scenario.json 의 부모 밖) → 종료 0 · A133 ⚠️ 없음(파일 apply_step 2 = DROP) · ✅",
          code == 0 and not c5.warn_lines(out) and "✅" in out, f"code={code} {out[-600:]}")


TESTS = {"A143": test_a143, "A142": test_a142}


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
    check("가짜 pkill 은 한 번도 불리지 않았다(SLURM_JOB_ID 가 없어 러너 정리 경로가 돌지 않는다)", c5.n_calls(pk) == 0,
          f"{c5.n_calls(pk)}")
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
