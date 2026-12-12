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
  [A202] (리뷰 r12) scratch_run 배열 작업의 EXIT trap 이 scratch → NFS 복사(rsync || cp || true)의 실패를 버리고 종료 0 이면 scratch 를
         지웠다 — NFS 엔 .lock 만(scratch 에 쓴 .lock 이 함께 복사) → 복사 성공을 보고 실패면 ❌ 한 줄·scratch 유지·종료 1, .lock 은 복사가
         된 뒤 trap 이 NFS 에(같은 글 꼴). 판정: 복사 실패·성공·cleanup_on_success false·앞에서 실패, 배열 스크립트 바이트(고치기 전 나무와
         — scratch 는 trap·Lock 블록 줄만, scratch 아닌 것은 같다)
  [A203] (리뷰 r07) health 판정이 적용인 캠페인에서 배열 작업이 finish-step 을 못 돌리면(노드 KCR 이 finish-step 을 모르는 옛 판 —
         argparse 2, koochainrun_path 가 틀림 — 127) ⚠️ 한 줄 뒤 판정 없이 .lock·종료 0 이었다 → 판정 적용(작업 KCR_HEALTH 가 앞서고, 없으면
         health 블록이 있고 enabled·enforce 가 false 아님 — finish-step health_mode 와 같은 차례)이면 ❌ 한 줄 뒤 그 끝 코드로 실패·.lock
         없음. 기록만·postprocess 만·KCR_HEALTH=record 면 예전 그대로. 배열 스크립트 바이트(고치기 전 나무와 — finish-step 끝 코드 갈래 줄만)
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


# ── 고치기 전 나무와 배열 스크립트 바이트 대조 ─────────────────────────
BASE = Path(os.environ.get("C9_BASE") or "/data/koopark/Test_pre_deferred_20261128/c9_base")


def script_of(tree, rcp, data, step=1, env=None):
    """tree 의 LargeScaleDOEManager 로 단계 step 배열 스크립트 글(write_only — sbatch·runid 폴더 없음, 노드 1 × 1·ncpu 1)."""
    import subprocess
    code = (f"import sys\nsys.path.insert(0, {str(tree)!r})\nfrom Runner.LargeScaleDOEManager import LargeScaleDOEManager\n"
            f"m = LargeScaleDOEManager({str(rcp)!r}, data_root={str(data)!r}, nodes=1, jobs_per_node=1, ncpu_per_job=1)\n"
            f"p = m.submit_step_array_job(m.scenarios[0], {step}, 0, 0, None, write_only=True)\n"
            f"print(open(p, encoding='utf-8').read(), end='')\n")
    e = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    e.pop("KCR_HEALTH", None)          # t1 이 시험 프로세스에 둔 off 는 넘기지 않는다 — env 로 준 값만
    e.update(env or {})
    r = subprocess.run([PY, "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, env=e)
    return r.stdout if r.returncode == 0 else f"<실패 rc {r.returncode}> {r.stderr[-400:]}"


def script_pair(rcp, data, step=1, env=None):
    """(고치기 전 나무 BASE 의 배열 스크립트 글, 시험 나무 CODE 의 글) — 같은 runner_config·데이터 루트."""
    return script_of(BASE, rcp, data, step, env), script_of(CODE, rcp, data, step, env)


def changed_lines(a, b):
    """두 글의 줄 차이 → (a 에서 빠진 [(줄 번호, 줄)], b 에 들어온 [(줄 번호, 줄)])."""
    import difflib
    al, bl = a.splitlines(), b.splitlines()
    rem, add = [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=al, b=bl, autojunk=False).get_opcodes():
        if tag != "equal":
            rem += [(i, al[i]) for i in range(i1, i2)]
            add += [(j, bl[j]) for j in range(j1, j2)]
    return rem, add


def within(lines, text, spans):
    """lines 의 줄 번호가 모두 text 의 (시작 표지, 끝 표지) 구간 하나 안에 드는가 — 끝 표지 None 은 글 끝."""
    tl = text.splitlines()

    def span(s, e):
        i = next((k for k, ln in enumerate(tl) if ln.startswith(s)), None)
        j = len(tl) - 1 if e is None else next((k for k, ln in enumerate(tl) if k >= (i or 0) and ln.startswith(e)), None)
        return (i, j) if i is not None and j is not None else None
    ranges = [r for r in (span(s, e) for s, e in spans) if r]
    return all(any(lo <= n <= hi for lo, hi in ranges) for n, _ in lines)


# ── [A202] scratch_run — 결과 복사가 실패하면 scratch 를 남기고 0 아닌 종료, .lock 은 복사가 된 뒤 NFS 에 ─────────────────────────
def files_under(d):
    return sorted(str(p.relative_to(d)) for p in Path(d).rglob("*") if p.is_file())


def scratch_campaign(tag, steps=1, cleanup=True, extra_env=None):
    """보드·칩 모델 · 각도 하나 · DROP × steps · scratch_run 켬 → submit --mode large-scale → (폴더, runner_config, scratch 뿌리,
    프로젝트 폴더, 데이터 루트, submit 종료 코드)."""
    sb = new_tmp(f"c9_{tag}_scratch_")
    env = {"scratch_run": {"enabled": True, "scratch_base": sb, "cleanup_on_success": cleanup}, **(extra_env or {})}
    tmp, rcp, rc = c7.chain_campaign(f"c9{tag}", steps, env=env)
    data, proj, out, code = c7.ls_submit(tmp, rcp)
    return tmp, rcp, sb, proj, data, code


def test_a202():
    print("[A202] scratch_run — scratch → NFS 결과 복사가 실패하면 scratch 를 남기고 0 아닌 종료, .lock 은 복사가 된 뒤 NFS 단계 폴더에")
    # (1) 리뷰 r12 — NFS 단계 폴더에 같은 이름의 비지 않은 dynain 폴더(rsync 'cannot delete non-empty directory'·cp 'cannot overwrite
    #     directory' — 실제로는 NFS 쿼터·ENOSPC·쓰기 오류에서 같은 길). 예전: 종료 0·scratch 지움·NFS 엔 .lock 만(dynain 없음)
    tmp, rcp, sb, proj, data, code = scratch_campaign("a202_fail")
    step = c7.step_dir(proj, 1, 0)
    (step / "dynain").mkdir()
    (step / "dynain" / "keep").write_text("x")
    r = c7.run_array_task(c7.ls_scripts(tmp)[0], 0)
    left = files_under(sb)
    check("(1) 결과 복사 실패 → 배열 작업 0 아닌 종료 · '❌ 결과 복사 실패' 줄 · 'Scratch 디렉토리 유지' 줄 — 예전엔 종료 0·'결과 복사 완료'",
          code == 0 and r.returncode != 0 and "❌ 결과 복사 실패" in r.stdout and "Scratch 디렉토리 유지" in r.stdout
          and "결과 복사 완료" not in r.stdout, f"submit {code} · rc {r.returncode} · 끝: {r.stdout[-700:]}")
    check("  (1) scratch 의 결과(LS-DYNA dynain·d3hsp — 유일한 사본)를 지우지 않는다 · NFS 단계 폴더에 .lock 없음(status·rerun 이 끝난 "
          "단계로 보지 않는다 — 다음 단계 afterok 도 풀리지 않는다)",
          any(x.endswith("/dynain") for x in left) and any(x.endswith("/d3hsp") for x in left) and not (step / ".lock").exists(),
          f"scratch {left[:8]} · NFS .lock {(step / '.lock').exists()}")

    # (2) 복사 성공 — 종료 0 · NFS .lock(예전과 같은 꼴) · NFS dynain 파일 · scratch 정리 · ✅ 완료 줄은 복사 뒤
    tmp, rcp, sb, proj, data, code = scratch_campaign("a202_ok")
    step = c7.step_dir(proj, 1, 0)
    r = c7.run_array_task(c7.ls_scripts(tmp)[0], 0)
    lock = read(step / ".lock")
    try:
        lk = json.loads(lock)
    except ValueError:
        lk = {}
    out = r.stdout
    check("(2) 복사 성공 → 종료 0 · NFS .lock {completed_at, exit_code 0} · NFS dynain 파일 · scratch 정리 · '✅ … 완료 (Lock: <NFS>/.lock)' "
          "줄은 '결과 복사 완료' 뒤",
          r.returncode == 0 and lk.get("exit_code") == 0 and bool(lk.get("completed_at")) and (step / "dynain").is_file()
          and not files_under(sb) and "결과 복사 완료" in out and f"완료 (Lock: {step}/.lock)" in out
          and out.index("결과 복사 완료") < out.index("완료 (Lock:"), f"rc {r.returncode} lock={lock!r} scratch={files_under(sb)[:4]} {out[-600:]}")
    check("  (2) .lock 글 꼴 — scratch 아닌 배열 작업(heredoc)과 같은 세 줄 JSON", lock.splitlines()[0] == "{" and lock.rstrip().endswith("}")
          and len(lock.splitlines()) == 4, repr(lock))

    # (3) cleanup_on_success false — 성공해도 scratch 유지, .lock 은 NFS
    tmp, rcp, sb, proj, data, code = scratch_campaign("a202_keep", cleanup=False)
    step = c7.step_dir(proj, 1, 0)
    r = c7.run_array_task(c7.ls_scripts(tmp)[0], 0)
    check("(3) cleanup_on_success false → 종료 0 · NFS .lock · scratch 유지(예전 그대로)",
          r.returncode == 0 and (step / ".lock").is_file() and files_under(sb) and "Scratch 디렉토리 유지" in r.stdout,
          f"rc {r.returncode} {r.stdout[-400:]}")

    # (4) 앞 단계에서 실패(step_config.txt 없음 → 종료 1) — 예전 그대로: 종료 1 · .lock 없음 · scratch 유지 · 결과는 NFS 로 복사
    tmp, rcp, sb, proj, data, code = scratch_campaign("a202_early")
    step = c7.step_dir(proj, 1, 0)
    (step / "step_config.txt").unlink()
    r = c7.run_array_task(c7.ls_scripts(tmp)[0], 0)
    check("(4) 작업 실패(step_config.txt 없음) → 종료 1(예전 코드 그대로) · .lock 없음 · scratch 유지 · '결과 복사 완료'",
          r.returncode == 1 and not (step / ".lock").exists() and files_under(sb) and "결과 복사 완료" in r.stdout
          and "Scratch 디렉토리 유지" in r.stdout, f"rc {r.returncode} {r.stdout[-400:]}")

    # (5) 배열 스크립트 바이트 — 고치기 전 나무와: scratch 스크립트는 EXIT trap(cleanup)·Lock 블록 줄만 바뀐다, scratch 아닌 것은 같다
    if os.environ.get("C9_ROOT"):
        return
    tmp, rcp, sb, proj, data, code = scratch_campaign("a202_bytes", steps=2)
    for s in (1, 2):
        a, b = script_pair(rcp, data, s)
        rem, add = changed_lines(a, b)
        spans = [("cleanup() {", "trap cleanup EXIT"), ("EXIT_CODE=0", None), ("# EXIT trap", "cleanup() {")]
        check(f"(5) scratch Step {s} 배열 스크립트 — 바뀐 줄은 EXIT trap(cleanup)·끝 Lock 블록 안뿐(빠짐 {len(rem)}·들어옴 {len(add)})",
              rem and add and within(rem, a, spans) and within(add, b, spans), f"빠짐 {rem[:6]} 들어옴 {add[:6]}")
    tmp, rcp, rc = c7.chain_campaign("c9a202plain", 2)
    data = new_tmp("c9_a202_plain_data_")
    for s in (1, 2):
        a, b = script_pair(rcp, data, s)
        check(f"  (5) scratch 아닌 Step {s} 배열 스크립트 = 고치기 전 나무 바이트 그대로", a == b and a.startswith("#!/bin/bash"),
              str(changed_lines(a, b))[:600])


# ── [A203] health 판정 적용 캠페인 — finish-step 을 못 돌리면(0·1·3 밖) 실패로 ─────────────────────────
def run_task(script, task=0, extra_env=None, path_front=None):
    """배열 작업 하나를 bash 로(배열 번호 task) — PATH 앞 = 가짜 Slurm·pkill(c7) (+ path_front), SLURM_JOB_ID 없음. KCR_HEALTH 는 이
    시험 프로세스 값(t1 이 off 로 둔다)을 넘기지 않는다 — extra_env 로 준 값만(없으면 runner_config 를 따른다)."""
    import subprocess
    b = c7.fake_bin()
    path = f"{b['safe']}:{os.environ['PATH']}" if not path_front else f"{path_front}:{b['safe']}:{os.environ['PATH']}"
    env = dict(os.environ, PATH=path, SLURM_ARRAY_TASK_ID=str(task), SLURM_ARRAY_JOB_ID="1001", PYTHONDONTWRITEBYTECODE="1",
               MPLBACKEND="Agg")
    for k in ("SLURM_JOB_ID", "KCR_HEALTH"):
        env.pop(k, None)
    env.update(extra_env or {})
    return subprocess.run(["bash", str(script)], cwd=str(Path(script).parent), capture_output=True, text=True, env=env, timeout=1800,
                          encoding="utf-8", errors="replace")


_TOOLS = {}


def kcr_tools():
    """environment.koochainrun_path 로 쓸 실행 파일(한 번) — 시험 나무 KooChainRun 감싸개, finish-step 을 모르는 옛 KCR 흉내(argparse
    'invalid choice' 와 같은 끝 코드 2), 없는 경로(셸 127)."""
    if not _TOOLS:
        d = Path(new_tmp("c9_kcr_tools_"))
        real = d / "kcr.sh"
        real.write_text(f'#!/bin/bash\nexec "{PY}" "{CODE / "KooChainRun"}" "$@"\n')
        old = d / "KooChainRun_old.sh"
        old.write_text('#!/bin/bash\n# finish-step 을 모르는 옛 KooChainRun 흉내\necho "usage: KooChainRun [-h] {prepare,submit,...} ..." >&2\n'
                       'echo "KooChainRun: error: argument command: invalid choice: \'$1\'" >&2\nexit 2\n')
        for p in (real, old):
            os.chmod(p, 0o755)
        _TOOLS.update(dir=d, real=str(real), old=str(old), missing=str(d / "no_such_KooChainRun"))
    return _TOOLS


def health_campaign(tag, kcr_path, health=None, postprocess=None, steps=1):
    """각도 하나 · DROP × steps 캠페인 + runner_config health·postprocess 블록(None 이면 키 없음) → submit --mode large-scale →
    (폴더, runner_config, 프로젝트 폴더, 데이터 루트, 화면, 종료 코드)."""
    tmp, rcp, rc = c7.chain_campaign(f"c9{tag}", steps, env={"koochainrun_path": kcr_path})
    rc = json.loads(Path(rcp).read_text(encoding="utf-8"))
    if health is not None:
        rc["health"] = health
    if postprocess is not None:
        rc["postprocess"] = postprocess
    Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    data, proj, out, code = c7.ls_submit(tmp, rcp)
    return tmp, rcp, proj, data, out, code


def finish_case(tag, kcr_path, health=None, postprocess=None, run_env=None):
    """캠페인 → 배열 작업 하나(가짜 LS-DYNA — d3hsp 에 Problem time 이 없어 health invalid 가 되는 런) → (종료 코드, NFS .lock 있음,
    health.json verdict, 화면)."""
    tmp, rcp, proj, data, out, code = health_campaign(tag, kcr_path, health, postprocess)
    r = run_task(c7.ls_scripts(tmp)[0], 0, extra_env=run_env)
    step = c7.step_dir(proj, 1, 0)
    hj = json.loads(read(step / "health.json") or "{}")
    return r.returncode, (step / ".lock").is_file(), hj.get("verdict"), r.stdout


def test_a203():
    print("[A203] health 판정 적용 캠페인 — 배열 작업이 finish-step 을 못 돌리면(끝 코드 0·1·3 밖 — 옛 KCR 2·경로 없음 127) 실패로(.lock 안 씀)")
    T = kcr_tools()
    on = {"binout": False}                       # enforce 기본(true) → 판정 적용
    rec_ = {"binout": False, "enforce": False}   # 기록만
    # (대조) 같은 invalid 런 — 시험 나무 KCR 은 finish-step 끝 코드 1 → 실패·.lock 없음(예전 그대로)
    rc0, lk0, v0, o0 = finish_case("a203_real", T["real"], health=on)
    check("(대조) 판정 적용 + 시험 나무 KCR → health invalid · 배열 종료 1 · .lock 없음(예전 그대로)", rc0 == 1 and not lk0 and v0 == "invalid",
          f"rc {rc0} lock {lk0} verdict {v0} {o0[-400:]}")
    # (1)(2) 리뷰 r07 — 예전엔 ⚠️ 한 줄 뒤 .lock·종료 0(판정 없이 다음 단계가 풀렸다)
    for i, (label, path, want_rc) in enumerate((("finish-step 을 모르는 KCR(끝 코드 2)", T["old"], 2),
                                                ("없는 koochainrun_path(셸 끝 코드 127)", T["missing"], 127)), 1):
        rc1, lk1, v1, o1 = finish_case(f"a203_{i}", path, health=on)
        lines = [ln for ln in o1.splitlines() if "finish-step" in ln]
        check(f"({i}) 판정 적용 + {label} → 배열 종료 {want_rc}(그 끝 코드) · .lock 없음 · ❌ 줄(판정 못 함·KooChainRun 경로·판 확인)",
              rc1 == want_rc and not lk1 and any(ln.startswith("❌") and f"rc {want_rc}" in ln and "koochainrun_path" in ln for ln in lines),
              f"rc {rc1} lock {lk1} {lines[-2:]} {o1[-300:]}")
    # (3) 판정이 적용되지 않는 캠페인은 예전 그대로 — ⚠️ 한 줄 뒤 .lock·종료 0
    rc3, lk3, v3, o3 = finish_case("a203_rec", T["old"], health=rec_)
    check("(3) health.enforce false(기록만) + 끝 코드 2 → ⚠️ 한 줄 · .lock · 종료 0(예전 그대로)",
          rc3 == 0 and lk3 and "⚠️  단계 마무리(finish-step) rc 2" in o3, f"rc {rc3} lock {lk3} {o3[-300:]}")
    sif = Path(T["dir"], "post.sif")
    sif.write_text("fake\n")
    rc4, lk4, v4, o4 = finish_case("a203_pp", T["missing"], postprocess={"enabled": True, "auto_deep": False, "auto_sphere": False,
                                                                         "sif_path": str(sif)})
    check("  (3) health 블록 없이 postprocess 만(기록만) + 끝 코드 127 → ⚠️ · .lock · 종료 0(예전 그대로)",
          rc4 == 0 and lk4 and "⚠️  단계 마무리(finish-step) rc 127" in o4, f"rc {rc4} lock {lk4} {o4[-300:]}")
    # (4) KCR_HEALTH 가 앞선다(finish-step health_mode 와 같은 차례) — 배열 작업의 환경 변수로
    rc5, lk5, v5, o5 = finish_case("a203_envrec", T["old"], health=on, run_env={"KCR_HEALTH": "record"})
    check("(4) 판정 적용 블록 + 작업 KCR_HEALTH=record + 끝 코드 2 → ⚠️ · .lock · 종료 0", rc5 == 0 and lk5, f"rc {rc5} lock {lk5} {o5[-300:]}")
    rc6, lk6, v6, o6 = finish_case("a203_envon", T["old"], health=rec_, run_env={"KCR_HEALTH": "On"})
    check("  (4) 기록만 블록 + 작업 KCR_HEALTH=On(대소문자 무시) + 끝 코드 2 → 종료 2 · .lock 없음", rc6 == 2 and not lk6,
          f"rc {rc6} lock {lk6} {o6[-300:]}")
    # (5) 배열 스크립트 바이트 — 고치기 전 나무와: health·postprocess 캠페인은 finish-step 끝 코드 갈래 줄만, 둘 다 없는 캠페인은 같다
    if os.environ.get("C9_ROOT"):
        return
    for label, h, pp in (("판정 적용", on, None), ("기록만", rec_, None), ("postprocess 만", None, {"enabled": True, "sif_path": str(sif)})):
        tmp, rcp, proj, data, out, code = health_campaign("a203_bytes", T["real"], h, pp, steps=2)
        for s in (1, 2):
            a, b = script_pair(rcp, data, s)
            rem, add = changed_lines(a, b)
            check(f"(5) {label} Step {s} 배열 스크립트 — 바뀐 줄은 finish-step 끝 코드 갈래(FINISH_RC … EXIT_CODE=0) 안뿐"
                  f"(빠짐 {len(rem)}·들어옴 {len(add)})", add and within(rem, a, [("FINISH_RC=$?", "EXIT_CODE=0")])
                  and within(add, b, [("FINISH_RC=$?", "EXIT_CODE=0")]), f"빠짐 {rem[:5]} 들어옴 {add[:8]}")


TESTS = {"A197": test_a197, "A202": test_a202, "A203": test_a203}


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
