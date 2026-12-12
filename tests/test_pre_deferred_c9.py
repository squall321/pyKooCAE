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
  [A199·A204] (리뷰 r02·r06) large-scale submit·rerun 이 배열을 낸 뒤(조절 기다림 밖) Ctrl-C 를 받으면 traceback 으로 죽어 jobs.json 에 그
         배열이 없었다(stop·rerun 이 못 찾고, rerun 은 다음 차례가 다시 r001 이라 스크립트를 덮고 같은 단계를 또 냈다). 누적 rerun
         (JobManager.resubmit_does·--sequential)도 끝에 한 번 써 같았다 → Ctrl-C 를 sbatch 실패처럼(그 단계·DOE·칸부터 내지 않고 ⏹ 한 줄 —
         sbatch 가 도는 중이었으면 squeue 로 확인) 받아 낸 것을 jobs.json 에 적고 🔴 종료 1, large-scale submit 은 첫 시나리오면 unsubmitted
         (A177)를 남기고 sbatch 마다 jobs.json 을 고쳐 쓴다(.bak 은 처음 한 번 — submit 전 것). 판정: 단계 폴더 만드는 중·sbatch 도는 중
         (가로채기)·실제 하위 프로세스 SIGINT, 그 뒤 rerun 이 잇는다·겹쳐 내지 않는다·r001 을 덮지 않는다, 누적 rerun·--sequential
  [A205] (리뷰 r10·r11 a) large-scale 판정 켜는 조건이 문서(도움말 health_json '모두 선택'·LargeScaleStep 머리말 '빈 {} 도 on'·매뉴얼
         4-3 '또는 KCR_HEALTH=on')와 달랐다 — Designer 가 scenario.json "health": {} 를 버려 finish-step 이 없었고, KCR_HEALTH=on 만으로는
         _finish_step_command 가 줄을 넣지 않아 invalid 런이 .lock 을 받았다 → 빈 {} 도 runner_config 에, submit 셸 KCR_HEALTH=on 이면
         블록이 없어도 finish-step. health 없음·false·KCR_HEALTH 가 on 이 아닌 캠페인은 runner_config·배열 스크립트 바이트 그대로
  [A206] (리뷰 r09) KMM 리더가 *INCLUDE 읽기 OSError 를 '(<e.strerror>)' 로 맺어 '[Errno' 가 없으면 A115 분류기(kmm_deterministic_failure)가
         결정적 실패로 보아 NFS 순간 오류(EIO·ESTALE)도 재시도하지 않았다 → 분류기가 표식 줄 근처의 '(<strerror>)' 꼴(errno 표의 모든 글)도
         OS 오류로 본다(KMM 은 손대지 않음 — 배포된 KMM 판도 그대로 맞는다). 판정: 첫 실행만 EIO 를 내는 실제 KMM 감싸개로 누적 러너
         run_all 이 재시도해 completed, 분류기 단위(EIO·ESTALE·EACCES·[Errno] → 재시도, OS 글 없는 표식 → 결정적 그대로)
  [A198] (리뷰 r01) scratch_run 단계 마무리(finish-step)가 deep_report.sh RUN_DIR·provenance·health run_dir 에 scratch 경로를 남겨, 결과
         복사·scratch 정리 뒤 postprocess --deep 이 없는 자리를 돌아 종료 1 이었다 → 배열 스크립트가 --final-dir "$ORIG_STEP_DIR" 를
         넘기고 finish-step 이 판정·deep 은 scratch 에서 돈 뒤 기록(deep_report.sh RUN_DIR·provenance·health·extraction 의 run_dir 과 그
         아래 경로)을 NFS 단계 폴더로 적는다. 판정: 실제 배열 작업(가짜 apptainer deep)·세 기록에 scratch 글 없음·postprocess --deep 이
         NFS 단계 폴더를 돌아 종료 0, scratch 아닌 캠페인은 그대로
  [A200] (리뷰 r04) harvest --from-scenario(RiskHarvester.parts_from_scenario)가 sampling.method 를 보지 않고 parts·cases 를 모두 읽어,
         쓰지 않는 쪽 목록이 남은 시나리오에서 prepare 가 옮기지 않는 파트도 기준으로 삼았다(explicit: prepare [2]·harvest [9, 2]) →
         prepare(PartMoveDOE.parse_part_doe)와 같은 규칙(explicit 은 cases, lhs·grid·기본 lhs 는 parts, 그 밖 method 는 같은 ValueError)
  [A207] (리뷰 r11 b) health 에 .report_root 보기의 Run_*(Output → 단계 폴더 링크)를 주면 _is_ls_step_dir 가 이름만 봐 A188 덱(provenance
         덱·없으면 Run_1/DropSet.k)을 쓰지 않았다(목표 시각 d3hsp·단위 모름) → 링크를 풀어 그 단계 폴더의 덱. 단계 폴더를 바로 주면 예전
         그대로, 누적 Run_*(Output 진짜 폴더)도 그대로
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


# ── [A205] large-scale 판정 켜는 조건 = 문서 — "health": {} 도 블록, KCR_HEALTH=on 이면 블록이 없어도 ─────────────────────────
def drop_user(tmp, project, **extra):
    """보드·칩 모델 · 각도 하나 · DROP 1 (리뷰 r10 의 꼴) + extra 최상위 키."""
    return {"project_name": project, "base_dir": tmp, "simulation_params": dict(t1.DROP_SIM), **extra,
            "scenarios": [angle_scenario("H", 15, 10)]}


def test_a205():
    print("[A205] large-scale 건강 판정 켜는 조건 — scenario.json \"health\": {} (모두 선택)도 블록, submit 셸의 KCR_HEALTH=on 이면 블록이 없어도")
    T = kcr_tools()
    # (1) 리뷰 r10 — Designer 가 빈 {} 를 버려 runner_config 에 health 키가 없었고 배열 스크립트에 finish-step 이 없었다
    rows = {}
    for label, extra in (("{}", {"health": {}}), ("{binout: true}", {"health": {"binout": True}}), ("없음", {}),
                         ("false", {"health": False})):
        tmp = new_tmp("c9_a205_")
        user = drop_user(tmp, "C9H", **extra)
        user["environment_extra"] = {"koochainrun_path": T["real"]}
        tmp, rcp, rc = t1.kcr_campaign("c9_a205", user)
        data = new_tmp("c9_a205_data_")
        out, code = ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
        rows[label] = ("health" in rc, rc.get("health"), "finish-step" in read(c7.ls_scripts(tmp)[0]), code)
    check("(1) scenario.json \"health\": {} → runner_config health {} · 배열 스크립트 finish-step(기본값만 적은 블록 {binout: true} 와 같다)",
          rows["{}"][:3] == (True, {}, True) and rows["{binout: true}"][::2] == (True, True), str(rows))
    check("  (1) health 없음·false 는 예전 그대로 — runner_config 키 없음 · finish-step 없음", rows["없음"][::2] == (False, False)
          and rows["false"][::2] == (False, False), str(rows))

    # (2) 리뷰 r11 (a) — KCR_HEALTH=on 을 내보낸 셸에서 submit(sbatch 는 환경을 넘긴다): health·postprocess 블록이 없어도 finish-step 을 넣고
    #     invalid 런은 실패(.lock 없음). 예전엔 finish-step 줄이 없어 판정 없이 .lock·종료 0
    saved = os.environ.get("KCR_HEALTH")
    os.environ["KCR_HEALTH"] = "on"
    try:
        tmp, rcp, proj, data, out, code = health_campaign("a205_on", T["real"])
    finally:
        if saved is None:
            os.environ.pop("KCR_HEALTH", None)
        else:
            os.environ["KCR_HEALTH"] = saved
    sh = c7.ls_scripts(tmp)[0]
    r = run_task(sh, 0, extra_env={"KCR_HEALTH": "on"})
    step = c7.step_dir(proj, 1, 0)
    check("(2) submit 셸 KCR_HEALTH=on · 블록 없음 → 배열 스크립트 finish-step · 같은 invalid 런 배열 종료 1 · .lock 없음 · health invalid",
          "finish-step" in read(sh) and r.returncode == 1 and not (step / ".lock").exists()
          and json.loads(read(step / "health.json") or "{}").get("verdict") == "invalid", f"rc {r.returncode} {r.stdout[-500:]}")
    # (3) KCR_HEALTH 가 on 이 아니면(없음·off·record) 블록 없는 캠페인 배열 스크립트는 예전 바이트 그대로
    if os.environ.get("C9_ROOT"):
        return
    tmp, rcp, rc = c7.chain_campaign("c9a205plain", 2)
    data = new_tmp("c9_a205_plain_data_")
    for v in (None, "off", "record", "On"):
        env = {} if v is None else {"KCR_HEALTH": v}
        for s in (1, 2):
            a = script_of(BASE, rcp, data, s, env)
            b = script_of(CODE, rcp, data, s, env)
            if v == "On":
                rem, add = changed_lines(a, b)
                check(f"(3) KCR_HEALTH=On(대소문자 무시) Step {s} — 고치기 전 나무에 finish-step 단계 마무리 블록만 더했다",
                      not rem and add and "finish-step" in b and "finish-step" not in a, f"빠짐 {rem[:4]} 들어옴 {add[:4]}")
            else:
                check(f"(3) KCR_HEALTH={v} Step {s} · 블록 없음 → 배열 스크립트 = 고치기 전 나무 바이트 그대로", a == b and a.startswith("#!"),
                      str(changed_lines(a, b))[:400])


# ── [A198] scratch_run 단계 마무리 — 기록(deep_report.sh·provenance·health·extraction)의 자리는 NFS 단계 폴더 ─────────────────────────
FAKE_APPTAINER = r'''#!/bin/bash
# 가짜 apptainer — 부른 인자를 적는다. 'python3 -m koo_deep_report <RUN_DIR> -o <REPORT>' 면 RUN_DIR 에 d3hsp 가 있을 때만 리포트 JSON 둘을 쓰고
# 0, 없으면 '결과 없음' 1(실제 도구가 산출물 없는 폴더에서 실패하는 것 흉내). 그 밖(python3 -c 확인 등)은 0
echo "$*" >> "%s/apptainer_calls.txt"
args=("$@")
for ((i=0; i<${#args[@]}; i++)); do
  if [ "${args[$i]}" = "koo_deep_report" ]; then
    RUN="${args[$((i+1))]}"
    for ((j=i; j<${#args[@]}; j++)); do [ "${args[$j]}" = "-o" ] && OUT="${args[$((j+1))]}"; done
    if [ ! -f "$RUN/d3hsp" ]; then echo "koo_deep_report(가짜): 결과 없음 $RUN" >&2; exit 1; fi
    mkdir -p "$OUT"; echo '{"ok": 1}' > "$OUT/result.json"; echo '{"ok": 1}' > "$OUT/analysis_result.json"
    exit 0
  fi
done
exit 0
'''


def fake_apptainer():
    d = Path(new_tmp("c9_app_"))
    (d / "apptainer").write_text(FAKE_APPTAINER % d)
    os.chmod(d / "apptainer", 0o755)
    (d / "post.sif").write_text("fake sif\n")
    return d


def strings_in(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings_in(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings_in(v)


def deep_campaign(tag, scratch_base=None):
    """각도 하나 · DROP 1 + postprocess(auto_deep inline·d3plot 지우기 관문)·health(기록만) [+ scratch_run] → submit --mode large-scale
    → (폴더, runner_config, 프로젝트 폴더, 데이터 루트, 가짜 apptainer 폴더)."""
    app = fake_apptainer()
    env = {"koochainrun_path": kcr_tools()["real"]}
    if scratch_base:
        env["scratch_run"] = {"enabled": True, "scratch_base": scratch_base, "cleanup_on_success": True}
    tmp, rcp, rc = c7.chain_campaign(f"c9{tag}", 1, env=env)
    rc = json.loads(Path(rcp).read_text(encoding="utf-8"))
    rc["postprocess"] = {"enabled": True, "auto_deep": True, "auto_sphere": False, "sif_path": str(app / "post.sif"),
                         "delete_d3plot_after_deep": True}
    rc["health"] = {"binout": False, "enforce": False}
    Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    data, proj, out, code = c7.ls_submit(tmp, rcp)
    return tmp, rcp, proj, data, app


def records(step):
    """단계 폴더의 기록 JSON 셋(provenance·health·extraction) → {이름: dict 또는 None}."""
    return {n: (json.loads(read(Path(step, n))) if Path(step, n).is_file() else None)
            for n in ("provenance.json", "health.json", "extraction.json")}


def test_a198():
    import re
    print("[A198] scratch_run 단계 마무리(finish-step) — deep_report.sh RUN_DIR·provenance·health·extraction 의 run_dir 를 NFS 단계 폴더로")
    sb = new_tmp("c9_a198_scratch_")
    tmp, rcp, proj, data, app = deep_campaign("a198", scratch_base=sb)
    sh = c7.ls_scripts(tmp)[0]
    r = run_task(sh, 0, extra_env={"KCR_HEALTH": "record"}, path_front=str(app))
    step = c7.step_dir(proj, 1, 0)
    m = re.search(r'^RUN_DIR="([^"]*)"', read(step / "deep_report.sh"), re.M)
    run_dir = m.group(1) if m else None
    calls = read(app / "apptainer_calls.txt").splitlines()
    first_deep = next((ln.split("koo_deep_report", 1)[1].split()[0] for ln in calls if "koo_deep_report" in ln and "--help" not in ln), None)
    check("(1) 리뷰 r01 — 배열 작업 종료 0 · NFS 단계 폴더 deep_report.sh 의 RUN_DIR = NFS 단계 폴더(예전 scratch — 정리 뒤 없는 자리) · "
          "단계 안 deep 은 scratch 에서 돌았다(로컬 산출물 그대로 읽기)",
          r.returncode == 0 and run_dir == str(step) and bool(first_deep) and first_deep.startswith(sb.rstrip("/")),
          f"rc {r.returncode} RUN_DIR={run_dir} 단계 deep 대상={first_deep} {r.stdout[-500:]}")
    rec = records(step)
    bad = {n: [s for s in strings_in(d) if s.startswith(sb.rstrip("/"))] for n, d in rec.items() if d}
    check("(2) provenance.json·health.json·extraction.json(d3plot 관문) run_dir = NFS 단계 폴더 · 세 기록 어디에도 scratch 경로가 없다"
          "(health 리포트 칸·provenance postprocess 로그 자리 포함)",
          all(rec[n] and rec[n].get("run_dir") == str(step) for n in rec) and not any(bad.values()),
          f"run_dir={ {n: (d or {}).get('run_dir') for n, d in rec.items()} } scratch 글={bad}")
    # (3) 나중에 postprocess --deep(.report_root 보기의 Run_*/deep_report.sh 링크) — NFS 단계 폴더를 돌고 성공(예전 종료 1)
    (app / "apptainer_calls.txt").unlink(missing_ok=True)
    code, out = _kcr_cli(["postprocess", rcp, "--deep"], tmp, str(app))
    targets = sorted({ln.split("koo_deep_report", 1)[1].split()[0] for ln in read(app / "apptainer_calls.txt").splitlines()
                      if "koo_deep_report" in ln and "--help" not in ln})
    check("(3) postprocess --deep → 종료 0 · koo_deep_report 대상 = NFS 단계 폴더(예전 지워진 scratch 를 돌아 종료 1)",
          code == 0 and targets == [str(step)], f"code {code} 대상 {targets} {out[-400:]}")

    # (4) scratch 가 아닌 캠페인 — finish-step 줄에 --final-dir 없음, 기록은 예전처럼 그 단계 폴더
    tmp, rcp, proj, data, app = deep_campaign("a198_nfs")
    sh = c7.ls_scripts(tmp)[0]
    r = run_task(sh, 0, extra_env={"KCR_HEALTH": "record"}, path_front=str(app))
    step = c7.step_dir(proj, 1, 0)
    rec = records(step)
    check("(4) scratch 아닌 캠페인 → finish-step 줄에 --final-dir 없음 · 종료 0 · 기록 run_dir = 단계 폴더(예전 그대로)",
          "--final-dir" not in read(sh) and r.returncode == 0 and all(rec[n] and rec[n].get("run_dir") == str(step) for n in rec),
          f"rc {r.returncode} { {n: (d or {}).get('run_dir') for n, d in rec.items()} }")
    # (5) 배열 스크립트 바이트 — scratch + 단계 마무리: finish-step 줄은 고치기 전 나무 줄 끝에 --final-dir "$ORIG_STEP_DIR" 만 더했다
    #     (나머지 바뀐 줄은 A202 EXIT trap·Lock 블록, A203 끝 코드 갈래 안뿐)
    if os.environ.get("C9_ROOT"):
        return
    tmp, rcp, proj, data, app = deep_campaign("a198_bytes", scratch_base=new_tmp("c9_a198b_scratch_"))
    a, b = script_pair(rcp, data, 1)
    fa = [ln for ln in a.splitlines() if 'finish-step "$STEP_DIR"' in ln]
    fb = [ln for ln in b.splitlines() if 'finish-step "$STEP_DIR"' in ln]
    rem, add = changed_lines(a, b)
    spans = [("cleanup() {", "trap cleanup EXIT"), ("# EXIT trap", "cleanup() {"), ("FINISH_RC=$?", "EXIT_CODE=0"),
             ("EXIT_CODE=0", None)]
    rest_rem = [x for x in rem if x[1] not in fa]
    rest_add = [x for x in add if x[1] not in fb]
    check("(5) scratch + 단계 마무리 배열 스크립트 — finish-step 줄 = 고치기 전 줄 + ' --final-dir \"$ORIG_STEP_DIR\"' · 그 밖 바뀐 줄은 "
          "A202·A203 구간 안뿐",
          len(fa) == len(fb) == 1 and fb[0] == fa[0] + ' --final-dir "$ORIG_STEP_DIR"' and within(rest_rem, a, spans)
          and within(rest_add, b, spans), f"{fa} → {fb} · 그 밖 빠짐 {rest_rem[:4]} 들어옴 {rest_add[:4]}")


def _kcr_cli(args, cwd, path_front=None, extra_env=None, timeout=600):
    """시험 나무 KooChainRun 을 실제 명령으로(가짜 Slurm·pkill PATH 앞 + path_front) → (종료 코드, 출력)."""
    import subprocess
    b = c7.fake_bin()
    path = f"{b['safe']}:{os.environ['PATH']}" if not path_front else f"{path_front}:{b['safe']}:{os.environ['PATH']}"
    env = dict(os.environ, PATH=path, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg")
    env.pop("SLURM_JOB_ID", None)
    env.update(extra_env or {})
    r = subprocess.run([PY, str(CODE / "KooChainRun")] + list(args), cwd=str(cwd), capture_output=True, text=True, env=env,
                       timeout=timeout, encoding="utf-8", errors="replace", input="")
    return r.returncode, r.stdout + r.stderr


# ── [A200] harvest --from-scenario — sampling.method 로 parts·cases 가운데 prepare 가 쓰는 쪽만 ─────────────────────────
def test_a200():
    print("[A200] harvest --from-scenario 가 prepare 와 같은 규칙으로 — sampling.method explicit 이면 cases, 아니면(lhs·grid, 기본 lhs) parts")
    tmp = new_tmp("c9_a200_")
    Path(tmp, "model.k").write_text(t1.model_stack())
    # (1)(2) 리뷰 r04 — 쓰지 않는 쪽 목록이 남아 있으면 둘이 다른 파트를 봤다(explicit: prepare [2]·harvest [9, 2])
    pd1 = {"sampling": {"method": "explicit"}, "cases": [{"name": "C", "moves": [{"pid": 2, "dx": 1.0}]}],
           "parts": [{"pid": 9, "dx": [-1, 1]}]}
    scen, user = c7.scenario_with(tmp, pd1, "s1.json")
    h1, e1 = c7.harvest_pids(scen)
    p1 = c7.designer_pids(tmp, user)
    check("(1) method explicit + 남은 parts(PID 9) → harvest 기준 PID = prepare 이동 PID [2] (예전 harvest [9, 2])",
          h1 == p1 == ["2"], f"prepare {p1} · harvest {h1} {e1}")
    Path(tmp, "moves.json").write_text(json.dumps({"sampling": {"method": "lhs", "num_samples": 2}, "parts": [{"pid": 2, "dx": [-1, 1]}],
                                                   "cases": [{"name": "old", "moves": [{"pid": 1, "dx": 1.0}]}]}), encoding="utf-8")
    scen, user = c7.scenario_with(tmp, {"file": "moves.json"}, "s2.json")
    h2, e2 = c7.harvest_pids(scen)
    p2 = c7.designer_pids(tmp, user)
    check("(2) part_doe.file 안 method lhs + 남은 cases(PID 1) → harvest = prepare [2] (예전 harvest [2, 1])", h2 == p2 == ["2"],
          f"prepare {p2} · harvest {h2} {e2}")
    pd3 = {"sampling": {"method": "GRID", "nx": 2}, "parts": [{"pid": 3, "dx": [-1, 1]}], "cases": [{"name": "x", "moves": [{"pid": 4}]}]}
    scen, user = c7.scenario_with(tmp, pd3, "s3.json")
    h3, e3 = c7.harvest_pids(scen)
    p3 = c7.designer_pids(tmp, user)
    check("(3) method GRID(대소문자 무시) + 남은 cases(PID 4) → harvest = prepare [3]", h3 == p3 == ["3"], f"prepare {p3} · harvest {h3} {e3}")
    pd4 = {"cases": [{"name": "c", "moves": [{"pid": 5, "dx": 1.0}]}]}     # method 없음 = lhs — prepare 는 'parts 가 비어 있다'
    scen, user = c7.scenario_with(tmp, pd4, "s4.json")
    h4, e4 = c7.harvest_pids(scen)
    perr, _out = t1.designer_error(tmp, user)
    check("(4) method 없음(lhs) + cases 만 → prepare 가 멈추고(parts 가 비었다) harvest 도 '파트를 찾지 못했습니다'(method 규칙을 짚는다) "
          "— 예전 harvest 는 cases 의 PID 5 를 기준으로 했다",
          h4 is None and "파트를 찾지 못했습니다" in e4 and "explicit" in e4 and perr is not None and "parts" in str(perr),
          f"harvest {h4} {e4} · prepare {perr!r}")
    pd5 = {"sampling": {"method": "sobol"}, "parts": [{"pid": 6, "dx": [-1, 1]}]}
    scen, user = c7.scenario_with(tmp, pd5, "s5.json")
    h5, e5 = c7.harvest_pids(scen)
    perr5, _out = t1.designer_error(tmp, user)
    check("(5) 모르는 method(sobol) → harvest 도 prepare 와 같은 ValueError('지원하지 않는 part_doe.sampling.method')",
          h5 is None and "지원하지 않는 part_doe.sampling.method" in e5 and "지원하지 않는 part_doe.sampling.method" in str(perr5),
          f"harvest {h5} {e5} · prepare {perr5!r}")
    # (6) KooChainRun harvest --from-scenario 명령 — explicit + 남은 parts 로 수확하면 'PID 2' 만, 모르는 method 는 🔴 한 줄·종료 1
    camp = c7.sphere_dir(tmp)
    scen, _ = c7.scenario_with(tmp, pd1, "s6.json")
    code, out = t1.cli(["harvest", str(camp), "--from-scenario", str(scen)], cwd=tmp)
    check("(6) harvest --from-scenario(explicit + 남은 parts) → 종료 0 · 'PID 2' 파트 기준(9 없음)",
          code == 0 and "part_doe → PID 2\n" in out, f"code={code} {out[-400:]}")
    scen, _ = c7.scenario_with(tmp, pd5, "s7.json")
    code, out = t1.cli(["harvest", str(camp), "--from-scenario", str(scen)], cwd=tmp)
    reds = red_lines(out)
    check("  (6) 모르는 method → 🔴 한 줄(지원하지 않는 method·종료 코드 1) · 종료 1 · traceback 없음",
          code == 1 and len(reds) == 1 and "sobol" in reds[0] and "Traceback" not in out, f"code={code} {out[-400:]}")


# ── [A207] .report_root 보기의 Run_* 를 health 에 줘도 단계 폴더와 같은 덱(A188) ─────────────────────────
def test_a207():
    import shutil
    print("[A207] health <.report_root 보기의 Run_*> 도 단계 폴더와 같은 덱(A188 — provenance 덱, 없으면 Run_1/DropSet.k)")
    import test_pre_deferred_c8 as c8   # 실제 정상 런으로 만든 large-scale 단계 폴더(ls_step)·health 부르기
    kcr = c5.load_kcr()
    root = Path(new_tmp("c9_a207_"))
    proj = root / "data" / "LsC9"
    s_ok = c8.ls_step(proj, 0)
    (root / "output").mkdir()
    rcp = root / "runner_config.json"
    rcp.write_text(json.dumps({"project": {"name": "LsC9", "output_dir": str(root / "output"),
                                           "model_file": str(c8.REAL_RUN / "DropSet.k")},
                               "environment": {"ncpu": 1}, "health": {"binout": False}}, indent=1), encoding="utf-8")
    jobs = {"mode": "large-scale", "project_dir": str(proj), "jobs": {}}
    (root / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    from Runner.LargeScaleJobs import build_report_view
    view = Path(build_report_view(jobs, rcp, json.loads(rcp.read_text(encoding="utf-8")))) / "Run_runid_00000_Step001"
    c8.health_call(kcr, s_ok)
    h_step = c8.hjson(s_ok)
    o_v, c_v = c8.health_call(kcr, view)
    h_view = c8.hjson(view)
    key = ("target_end_time_source", "units", "target_end_time")
    check("(1) 리뷰 r11 (b) — health <보기 Run_*> 의 목표 시각 출처·단위·목표 시각 = health <단계 폴더>(덱 ENDTIM·mm-t-s) · '생성 덱 없음' 없음 "
          "(예전 보기는 d3hsp·단위 모름)",
          h_step.get("target_end_time_source") == "덱 ENDTIM" and all(h_view.get(k) == h_step.get(k) for k in key)
          and "생성 덱 없음" not in (h_view.get("missing") or []),
          f"단계 { {k: h_step.get(k) for k in key} } · 보기 { {k: h_view.get(k) for k in key} } {h_view.get('missing')}")
    check("  (1) health.json 자리는 예전처럼 준 폴더(보기 Run_* — 누적 Run_* 와 같은 꼴) · 끝 코드 0", (view / "health.json").is_file() and c_v == 0,
          f"code {c_v} {o_v[-300:]}")
    # (2) 단계 폴더를 가리키는 링크(이름이 runid/Step 꼴이 아님)도 풀어 같은 덱
    link = root / "my_link"
    os.symlink(s_ok, link)
    c8.health_call(kcr, link)
    h_link = c8.hjson(link)
    check("(2) 단계 폴더 링크(이름 my_link) → 같은 덱(덱 ENDTIM)", h_link.get("target_end_time_source") == "덱 ENDTIM",
          f"{h_link.get('target_end_time_source')} {h_link.get('missing')}")
    # (3) provenance.json 의 덱이 있으면 그것이 먼저(A188) — 보기 Run_* 도
    alt = root / "alt_deck.k"
    shutil.copy(c8.REAL_RUN / "DropSet.k", alt)
    text = alt.read_text(encoding="utf-8", errors="replace")
    import re
    m = re.search(r"^\*CONTROL_TERMINATION\s*\n(?:\$.*\n)*(.{10})", text, re.M)
    if m:
        alt.write_text(text[:m.start(1)] + f"{0.123:10.4f}" + text[m.end(1):], encoding="utf-8")
    (s_ok / "provenance.json").write_text(json.dumps({"deck": {"path": str(alt)}}), encoding="utf-8")
    c8.health_call(kcr, view)
    h_view2 = c8.hjson(view)
    check("(3) 단계 폴더 provenance.json 덱(ENDTIM 0.123)이 있으면 보기 Run_* 도 그 덱(A188 차례)",
          bool(m) and h_view2.get("target_end_time") == 0.123, f"ENDTIM 줄 찾음 {bool(m)} · 목표 {h_view2.get('target_end_time')}")
    # (4) 대조 — 누적 Run_*(Output 이 진짜 폴더)는 예전 그대로(덱 = 런 폴더 DropSet.k)
    cum = root / "output" / "Run_cum"
    (cum / "Output").mkdir(parents=True)
    for n in ("d3hsp", "glstat", "mes0000"):
        shutil.copy(c8.REAL_RUN / "Output" / n, cum / "Output" / n)
    shutil.copy(c8.REAL_RUN / "DropSet.k", cum / "DropSet.k")
    c8.health_call(kcr, cum)
    h_cum = c8.hjson(cum)
    check("(4) 대조 — 누적 Run_*(Output 진짜 폴더) → 런 폴더 DropSet.k 덱(덱 ENDTIM, 예전 그대로)",
          h_cum.get("target_end_time_source") == "덱 ENDTIM", f"{h_cum.get('target_end_time_source')} {h_cum.get('missing')}")


# ── [A206] KMM 인클루드 읽기 OS 오류(strerror 꼴)도 A115 분류기가 순간 오류로 — 재시도 ─────────────────────────
EIO_LAUNCHER = r'''#!{py}
# 시험 나무 KMM 소스를 부르되 첫 실행에서만 리더(ReadKeywordsfromFile)가 sub/parts.k 를 여는 순간 OSError(EIO) — NFS 순간 오류 흉내(리뷰 r09)
import builtins, errno, os, runpy, sys
GEN, MARK, CALLS = {gen!r}, {mark!r}, {calls!r}
_real_open = builtins.open
def _open(file, *a, **k):
    f = file if isinstance(file, str) else None
    if f and f.endswith(os.sep + "sub" + os.sep + "parts.k") and not os.path.exists(MARK):
        if sys._getframe(1).f_code.co_name == "ReadKeywordsfromFile":
            _real_open(MARK, "w").close()
            raise OSError(errno.EIO, os.strerror(errno.EIO), f)
    return _real_open(file, *a, **k)
builtins.open = _open
with _real_open(CALLS, "a") as fh:
    fh.write(" ".join(sys.argv[1:]) + "\n")
sys.path.insert(0, GEN)
sys.argv = [os.path.join(GEN, "KooMeshModifier.py")] + sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def test_a206():
    print("[A206] KMM 인클루드 읽기 순간 OS 오류 — KMM 이 '[Errno N]' 없이 '(<strerror>)' 로 맺어도 러너(A115 분류기)가 재시도한다")
    t1.runner_env()
    tools = Path(new_tmp("c9_a206_tools_"))
    mark, calls = tools / "eio_once.mark", tools / "kmm_calls.txt"
    kmm = tools / "kmm_eio.py"
    kmm.write_text(EIO_LAUNCHER.format(py=PY, gen=str(CODE / "occProject" / "Generators"), mark=str(mark), calls=str(calls)))
    os.chmod(kmm, 0o755)
    tmp = new_tmp("c9_a206_")
    user = t1.therm_user(tmp, ["C"], seq=("DROP",), angles=1)
    user["simulation_params"].update(dict(t1.DROP_SIM))
    user["environment_extra"] = {"koomeshmodifier_path": str(kmm)}
    tmp, rcp, rc = t1.kcr_campaign("c9_a206", user)
    head, rest = t1.model_stack().split("*NODE", 1)          # 본 파일(노드·요소) + 하위 폴더 인클루드 sub/parts.k(*PART·*SECTION·*MAT)
    Path(tmp, "sub").mkdir(exist_ok=True)
    Path(tmp, "sub", "parts.k").write_text("*KEYWORD\n" + head.replace("*KEYWORD\n", "") + "*END\n")
    Path(tmp, "model.k").write_text("*KEYWORD\n*INCLUDE\nsub/parts.k\n*NODE" + rest)
    R = t1.new_runner(rcp)
    with t1.captured() as cap:
        ok = R.run_all()
    rec = next(iter(t1.runs_of(rc).values()), {})
    n = len(read(calls).splitlines())
    check("(1) 리뷰 r09 — 인클루드 읽기 EIO 한 번 → 러너가 재시도해 completed(KMM 2 번) · '결정적' 로그 없음 — 예전 KMM 1 번·failed",
          ok is True and n == 2 and rec.get("status") == "completed" and "결정적" not in cap.text(),
          f"run_all={ok} · KMM {n} 번 · status {rec.get('status')} · error {str(rec.get('error'))[:200]}")

    from Runner.CumulativeScenarioRunner import kmm_deterministic_failure as kdf
    p = f"{tmp}/sub/parts.k"
    kmm_tail = f"🔴 *INCLUDE 파일을 읽을 수 없다: {p} (Input/output error) — 권한·경로를 확인할 것 (종료 코드 1)\n"
    rows = {"strerror EIO": kdf(1, kmm_tail),
            "strerror ESTALE": kdf(1, kmm_tail.replace("Input/output error", os.strerror(116))),
            "strerror EACCES": kdf(1, kmm_tail.replace("Input/output error", "Permission denied")),
            "[Errno 5]": kdf(1, kmm_tail.replace("(Input/output error)", "([Errno 5] Input/output error)"))}
    check("(2) 분류기 — KMM 인클루드 OS 오류 꼴 '(<strerror>)'(EIO·ESTALE·EACCES)도 '[Errno' 꼴처럼 재시도 대상(None)",
          all(v is None for v in rows.values()), str(rows))
    det = {"파트 없음": kdf(1, "🔴 *PART 2 가 없다 — 덱을 확인할 것 (종료 코드 1)\n"),
           "괄호 글": kdf(1, "🔴 Height 값이 틀렸다(숫자 아님) (종료 코드 1)\n"),
           "요소 소실": kdf(3, "🔴 요소 12 개를 잃었다 (종료 코드 3)\n"),
           "strerror 없는 인클루드": kdf(1, f"🔴 *INCLUDE 파일을 읽을 수 없다: {p} (알 수 없는 까닭) — 권한·경로를 확인할 것 (종료 코드 1)\n")}
    check("  (2) 대조 — OS 오류 글이 없는 KMM 표식(입력 오류·괄호 안 한국어 글·요소 소실)은 예전처럼 결정적(재시도 없음)",
          all(v for v in det.values()), str(det))


# ── [A199·A204] submit·rerun 이 배열·잡을 낸 뒤(조절 기다림 밖) Ctrl-C — 낸 것은 jobs.json 에 ─────────────────────────
class Interrupting:
    """가짜 Slurm 감싸개 — at 번째 sbatch 에서 KeyboardInterrupt(sbatch 가 도는 중 Ctrl-C). sbatch 마다 그 순간 jobs.json 글을 적어 둔다."""

    def __init__(self, fake, at=None, jobs_path=None):
        self.fake, self.at, self.n, self.jobs_path, self.seen = fake, at, 0, jobs_path, []

    def __call__(self, cmd, *a, **k):
        if os.path.basename(str(cmd[0])) == "sbatch":
            self.n += 1
            if self.jobs_path:
                self.seen.append(read(self.jobs_path))
            if self.n == self.at:
                raise KeyboardInterrupt
        return self.fake(cmd, *a, **k)


def kcall_ki(fn, args, rec):
    """c5.kcall 과 같되 KeyboardInterrupt 가 명령 밖으로 나오면(고치기 전 판) 시험이 죽지 않게 판정용 글로."""
    try:
        return c5.kcall(fn, args, rec)
    except KeyboardInterrupt:
        return "<KeyboardInterrupt 가 명령 밖으로 나왔다>", "KeyboardInterrupt"


def arrays_of(tmp):
    return [(a["step"], a["job_id"], a.get("tasks"), a.get("dependency"), a.get("rerun_round")) for a in c7.jobs_json(tmp).get("arrays", [])]


def slurm_dir(tag, sleep_at=None, fail_at=None, base=5000):
    """PATH 앞에 둘 가짜 Slurm — sbatch(번호 base + 차례, sleep_at 차례는 30 초 잔다 — 도는 중에 Ctrl-C, fail_at 차례는 rc 1)·sinfo·
    squeue·sacct(빈 출력)·scontrol·scancel·pkill(기록만)."""
    d = Path(new_tmp(f"c9_{tag}_slurm_"))
    (d / "sbatch").write_text(f'''#!/bin/bash
echo "$*" >> "{d}/sbatch.log"
n=$(wc -l < "{d}/sbatch.log")
if [ "$n" = "{sleep_at}" ]; then sleep 30; fi
if [ "$n" = "{fail_at}" ]; then echo "sbatch: error: 가짜 실패" >&2; exit 1; fi
jid=$(({base} + n))
case " $* " in *" --parsable "*) echo "$jid";; *) echo "Submitted batch job $jid";; esac
''')
    (d / "sinfo").write_text('#!/bin/bash\necho "7-00:00:00"\n')
    for n in ("squeue", "sacct", "scontrol", "scancel", "pkill"):
        (d / n).write_text(f'#!/bin/bash\necho "$*" >> "{d}/{n}.log"\nexit 0\n')
    for p in d.iterdir():
        os.chmod(p, 0o755)
    return d


def kcr_interrupt(args, cwd, slurm, when):
    """시험 나무 KooChainRun 을 하위 프로세스로(가짜 Slurm PATH 앞) — when(slurm 폴더) 이 참이 되면 그 프로세스에만 SIGINT →
    (종료 코드, 화면, SIGINT 보냈나)."""
    import signal
    import subprocess
    import time
    env = dict(os.environ, PATH=f"{slurm}:{c7.fake_bin()['safe']}:{os.environ['PATH']}", PYTHONDONTWRITEBYTECODE="1")
    env.pop("SLURM_JOB_ID", None)
    log = Path(cwd, f"kcr_{args[0]}_{time.time_ns()}.out")
    sent = False
    with open(log, "w") as f:
        p = subprocess.Popen([PY, str(CODE / "KooChainRun")] + args, cwd=str(cwd), stdout=f, stderr=subprocess.STDOUT, env=env)
        t0 = time.time()
        while p.poll() is None and time.time() - t0 < 300:
            if not sent and when(Path(slurm)):
                p.send_signal(signal.SIGINT)
                sent = True
            time.sleep(0.02)
        if p.poll() is None:
            p.kill()
        rc = p.wait()
    return rc, read(log), sent


def n_lines(p):
    return len(read(p).splitlines())


def test_a199():
    import Runner.LargeScaleDOEManager as LSM
    print("[A199·A204] large-scale submit·rerun·누적 rerun 이 배열·잡을 낸 뒤(조절 기다림 밖) Ctrl-C — 낸 것은 jobs.json 에 남고 🔴 종료 1")
    kcr = c5.load_kcr()
    LS = c7.LS3_ID
    # (1) submit — Step 1 배열을 낸 뒤 Step 2 runid 단계 폴더를 만드는 중 Ctrl-C(리뷰 r02 의 자리). 예전: traceback·종료 -2·jobs.json 없음
    tmp, rcp, data = c7.ls3_campaign("c9_a199_dirs")
    orig = LSM.LargeScaleDOEManager._create_step_dirs

    def boom(self, scenario, step_num):
        if step_num == 2:
            raise KeyboardInterrupt
        return orig(self, scenario, step_num)
    LSM.LargeScaleDOEManager._create_step_dirs = boom
    try:
        rec = c5.Rec(C1.FakeSlurmLS(1001))
        out, code = kcall_ki(kcr.cmd_submit, c5.submit_args(rcp, mode="large-scale", nodes=2, jobs_per_node=3, data_root=data), rec)
    finally:
        LSM.LargeScaleDOEManager._create_step_dirs = orig
    j = c7.jobs_json(tmp)
    un = j.get("unsubmitted") or {}
    reds = red_lines(out)
    check("(1) Step 2 runid 폴더를 만드는 중 Ctrl-C → 종료 1 · ⏹ 줄 · 🔴 한 줄(Ctrl-C·rerun 이 Step 2~3 을 낸다) · sbatch 1 번",
          code == 1 and "⏹" in out and len(reds) == 1 and "Ctrl-C" in reds[0] and "Step 2~3" in reds[0] and "rerun" in reds[0]
          and len(rec.sbatches()) == 1, f"code={code} reds={reds} sbatch={len(rec.sbatches())} {out[-500:]}")
    check("  (1) jobs.json — 낸 Step 1 배열(1001) · unsubmitted{from_step 2 · steps_total 3}(A177 — 앞 단계가 끝나면 rerun 이 낸다)",
          [a[:2] for a in arrays_of(tmp)] == [(1, "1001")] and (un.get("from_step"), un.get("steps_total"), un.get("scenario_id"))
          == (2, 3, LS), f"{arrays_of(tmp)} {un}")
    for t in range(6):
        C1.lock(data, t, 1)
    rec = c5.Rec(C1.FakeSlurmLS(2001, {f"1001_{t}": "COMPLETED" for t in range(6)}))
    out2, code2 = c7.ls3_rerun(tmp, rec)
    check("  (1) Step 1 이 끝난 뒤 rerun → Step 2(의존 없음)·Step 3(afterok) 을 낸다 · 종료 0",
          code2 == 0 and [os.path.basename(c[-1]) for c in rec.sbatches()] == [f"rerun_r001_slurm_{LS}_S002_Array.sh",
                                                                           f"rerun_r001_slurm_{LS}_S003_Array.sh"],
          f"code={code2} {[c[-1] for c in rec.sbatches()]} {out2[-400:]}")

    # (2) submit — Step 2 sbatch 가 도는 중 Ctrl-C · sbatch 마다 jobs.json 을 고쳐 쓴다 · 있던 jobs.json(다른 캠페인)은 처음 한 번만 .bak
    tmp, rcp, data = c7.ls3_campaign("c9_a199_inflight")
    Path(tmp, "jobs.json").write_text('{"jobs": {"1": {"job_id": "777"}}}\n', encoding="utf-8")
    ki = Interrupting(C1.FakeSlurmLS(1001), at=2, jobs_path=Path(tmp, "jobs.json"))
    rec = c5.Rec(ki)
    out, code = kcall_ki(kcr.cmd_submit, c5.submit_args(rcp, mode="large-scale", nodes=2, jobs_per_node=3, data_root=data), rec)
    j = c7.jobs_json(tmp)
    seen2 = json.loads(ki.seen[1]) if len(ki.seen) > 1 and ki.seen[1].strip().startswith("{") else {}
    check("(2) Step 2 sbatch 가 도는 중 Ctrl-C → 종료 1 · ⏹ 줄에 'squeue 로 확인'(그 배열이 기록 없이 났을 수 있다) · jobs.json Step 1 배열 · "
          "unsubmitted from_step 2",
          code == 1 and "squeue" in out and [a[:2] for a in arrays_of(tmp)] == [(1, "1001")]
          and (j.get("unsubmitted") or {}).get("from_step") == 2, f"code={code} {arrays_of(tmp)} {out[-500:]}")
    check("  (2) Step 2 sbatch 를 부르는 순간 jobs.json 에 이미 Step 1 배열(1001)이 있다(sbatch 마다 고쳐 쓴다 — Ctrl-C 밖 끊김에도 남는다) · "
          "jobs.json.bak = submit 전에 있던 jobs.json",
          seen2.get("mode") == "large-scale" and [a.get("job_id") for a in seen2.get("arrays", [])] == ["1001"]
          and read(Path(tmp, "jobs.json.bak")) == '{"jobs": {"1": {"job_id": "777"}}}\n',
          f"그 순간 jobs.json {str(seen2)[:300]} · .bak {read(Path(tmp, 'jobs.json.bak'))[:200]!r}")

    # (3) 대조 — 끊김 없는 submit 은 jobs.json·화면이 예전과 같다(C5 large_scale_submit GOLDEN) · 마지막 jobs.json 에 unsubmitted 없음
    tmp, rcp, data = c7.ls3_campaign("c9_a199_ok")
    rec = c5.Rec(C1.FakeSlurmLS(1001))
    out, code = c7.ls3_submit(rcp, data, rec)
    j = c7.jobs_json(tmp)
    check("(3) 대조 — 끊김 없는 submit → 종료 0 · 배열 셋 · unsubmitted 없음 · ⏹ 없음", code == 0 and len(arrays_of(tmp)) == 3
          and "unsubmitted" not in j and "⏹" not in out, f"code={code} {arrays_of(tmp)} {out[-300:]}")

    # (4) 리뷰 r02 — 실제 KooChainRun 하위 프로세스에 SIGINT(Step 2 sbatch 가 도는 중)
    tmp, rcp, data = c7.ls3_campaign("c9_a199_sig")
    sl = slurm_dir("a199sig", sleep_at=2)
    rc4, out4, sent = kcr_interrupt(["submit", rcp, "--mode", "large-scale", "--nodes", "2", "--jobs-per-node", "3", "--data-root", data],
                                    tmp, sl, lambda d: n_lines(d / "sbatch.log") >= 2)
    j = c7.jobs_json(tmp)
    check("(4) 리뷰 r02 — 실제 SIGINT(Step 2 sbatch 가 도는 중) → 종료 1(예전 -2·traceback) · jobs.json Step 1 배열(5001) · unsubmitted "
          "from_step 2 · traceback 없음",
          sent and rc4 == 1 and [a[:2] for a in arrays_of(tmp)] == [(1, "5001")] and (j.get("unsubmitted") or {}).get("from_step") == 2
          and "Traceback" not in out4, f"rc {rc4} sent {sent} {arrays_of(tmp)} {out4[-600:]}")

    # (5) 리뷰 r06 — rerun 이 처음 submit 에서 못 낸 Step 2 를 낸 뒤 Step 3 을 만드는 중 Ctrl-C. 예전: jobs.json 에 그 배열 없음 →
    #     다시 rerun 이 같은 r001 이름으로 스크립트를 덮고 Step 2 를 또 냈다
    tmp, rcp, data = c7.ls3_campaign("c9_a204")
    c7.ls3_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001), fail={2}))
    for t in range(6):
        C1.lock(data, t, 1)
    real_prep = kcr._ls_prepare_unsubmitted

    def boom3(jobs, unsub, step, cache):
        if step == 3:
            raise KeyboardInterrupt
        return real_prep(jobs, unsub, step, cache)
    kcr._ls_prepare_unsubmitted = boom3
    try:
        rec = c5.Rec(C1.FakeSlurmLS(2001, {f"1001_{t}": "COMPLETED" for t in range(6)}))
        out5, code5 = kcall_ki(kcr.cmd_rerun, c5.rerun_args(tmp, nodes=None), rec)
    finally:
        kcr._ls_prepare_unsubmitted = real_prep
    reds = red_lines(out5)
    r001 = Path(tmp, f"rerun_r001_slurm_{LS}_S002_Array.sh")
    r001_text = read(r001)
    check("(5) 리뷰 r06 — rerun 이 Step 2(2001)를 낸 뒤 Step 3 을 만드는 중 Ctrl-C → 종료 1 · ⏹ 줄 · 🔴 한 줄(단계 3 부터) · jobs.json arrays 에 "
          "Step 2 rerun(2001·rerun_round 1)",
          code5 == 1 and "⏹" in out5 and len(reds) == 1 and "단계 3" in reds[0] and (2, "2001", "0-5", None, 1) in arrays_of(tmp),
          f"code={code5} {arrays_of(tmp)} {reds} {out5[-500:]}")
    rec = c5.Rec(C1.FakeSlurmLS(3001, {**{f"1001_{t}": "COMPLETED" for t in range(6)}, **{f"2001_{t}": "PENDING" for t in range(6)}}))
    out6, code6 = c7.ls3_rerun(tmp, rec)
    check("  (5) 그 뒤 rerun(2001 이 아직 대기) → 대상 없음 · sbatch 없음 — 예전엔 기록 없는 2001 과 같은 Step 2 를 또 냈다",
          code6 == 0 and not rec.sbatches() and "재실행 대상 DOE가 없습니다" in out6, f"code={code6} {rec.sbatches()} {out6[-300:]}")
    for t in range(6):
        C1.lock(data, t, 2)
    rec = c5.Rec(C1.FakeSlurmLS(4001, {**{f"1001_{t}": "COMPLETED" for t in range(6)}, **{f"2001_{t}": "COMPLETED" for t in range(6)}}))
    out7, code7 = c7.ls3_rerun(tmp, rec)
    check("  (5) Step 2 가 끝난 뒤 rerun → Step 3 만 rerun_r002 이름으로 낸다 · rerun_r001 Step 2 스크립트는 그대로(덮지 않음) · 종료 0",
          code7 == 0 and [os.path.basename(c[-1]) for c in rec.sbatches()] == [f"rerun_r002_slurm_{LS}_S003_Array.sh"]
          and read(r001) == r001_text and r001_text, f"code={code7} {[c[-1] for c in rec.sbatches()]} {out7[-400:]}")

    # (6) rerun — Step 3 sbatch 가 도는 중 Ctrl-C(하위 프로세스 SIGINT)
    tmp, rcp, data = c7.ls3_campaign("c9_a204_sig")
    c7.ls3_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001), fail={2}))
    for t in range(6):
        C1.lock(data, t, 1)
    sl = slurm_dir("a204sig", sleep_at=2, base=7000)
    rc8, out8, sent = kcr_interrupt(["rerun", tmp, "--force"], tmp, sl, lambda d: n_lines(d / "sbatch.log") >= 2)
    check("(6) rerun 하위 프로세스 SIGINT(Step 3 sbatch 가 도는 중) → 종료 1 · jobs.json Step 2 rerun(7001) · traceback 없음",
          sent and rc8 == 1 and (2, "7001") in [a[:2] for a in arrays_of(tmp)] and "Traceback" not in out8,
          f"rc {rc8} sent {sent} {arrays_of(tmp)} {out8[-500:]}")

    # (7) 누적 rerun(JobManager.resubmit_does) — 셋째 DOE sbatch 가 도는 중 Ctrl-C → 낸 DOE 1·2 만 resubmitted 로 적고 🔴 종료 1
    ctmp, crc = c5.cum_campaign("c9_a204_cum")
    c5.kcall(kcr.cmd_submit, c5.submit_args(crc), c5.Rec(c5.sched().FakeSlurm(1001)))
    rec = c5.Rec(Interrupting(c5.sched().FakeSlurm(2001), at=3))
    out9, code9 = kcall_ki(kcr.cmd_rerun, c5.rerun_args(ctmp), rec)
    jj = c7.jobs_json(ctmp).get("jobs") or {}
    res = sorted((k for k, v in jj.items() if v.get("status") == "resubmitted"), key=int)
    check("(7) 누적 rerun 셋째 DOE sbatch 중 Ctrl-C → 종료 1 · ⏹ 줄 · jobs.json DOE 1·2 만 resubmitted(나머지 예전 기록) · 🔴 재제출 실패",
          code9 == 1 and "⏹" in out9 and res == ["1", "2"] and len(jj) == 10 and any("재제출 실패" in r for r in red_lines(out9)),
          f"code={code9} resubmitted={res} n={len(jj)} {out9[-500:]}")
    # (8) 누적 rerun --sequential — 둘째 칸 sbatch 중 Ctrl-C → 칸 0 의 DOE 만 resubmitted · 🔴 종료 1
    ctmp, crc = c5.cum_campaign("c9_a204_seq")
    c5.kcall(kcr.cmd_submit, c5.submit_args(crc), c5.Rec(c5.sched().FakeSlurm(1001)))
    rec = c5.Rec(Interrupting(c5.sched().FakeSlurm(2001), at=2))
    out10, code10 = kcall_ki(kcr.cmd_rerun, c5.rerun_args(ctmp, sequential=True, nodes=3), rec)
    jj = c7.jobs_json(ctmp).get("jobs") or {}
    res = sorted((k for k, v in jj.items() if v.get("status") == "resubmitted"), key=int)
    check("(8) 누적 rerun --sequential 둘째 칸 sbatch 중 Ctrl-C → 종료 1 · ⏹ 줄 · 칸 0 DOE(1·4·7·10)만 resubmitted · 🔴",
          code10 == 1 and "⏹" in out10 and res == ["1", "4", "7", "10"] and red_lines(out10), f"code={code10} {res} {out10[-500:]}")


TESTS = {"A197": test_a197, "A202": test_a202, "A203": test_a203, "A199": test_a199, "A205": test_a205, "A206": test_a206,
         "A198": test_a198, "A200": test_a200, "A207": test_a207}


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
