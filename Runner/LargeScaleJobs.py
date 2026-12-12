# large-scale(배열 %N) 캠페인을 jobs.json·rerun·stop 에 잇는 도우미 — 배열 번호 묶음·DOE 상태(.lock + sacct)·다시 낼 배열 스크립트 (A45)·종합 리포트 보기 (A88)
"""
KooChainRun submit --mode large-scale(LargeScaleDOEManager)은 단계마다 배열 작업 하나(--array=<처음>-<끝>%N, 다음 단계는 앞
단계 배열에 afterok)를 내고, 런은 <data_root>/<project_name>/runid_<배열 번호 5자리>/Step<단계 3자리>/ 에서 돈다. 단계가
끝나면 그 폴더에 .lock 을 쓴다. 이 모듈은 그 캠페인을 jobs.json(mode large-scale)에 적고, 그 기록과 .lock 으로 DOE 상태를
매기고, 끝나지 않은 DOE 를 다시 낼 배열 스크립트를 만든다. 배열 번호(task) = Designer 의 doe_index(0 부터), DOE 번호 = task + 1
(누적 모드·doe_angles 와 같은 1 부터).

jobs.json (large-scale) — 누적 모드 jobs.json 에는 "mode" 가 없다:
  {"project_name", "config_path", "submitted_at", "mode": "large-scale", "doe_count", "steps_total", "project_dir",
   "concurrent_limit",
   "arrays": [{"scenario_id", "step", "job_id", "job_name", "tasks": "0-5", "limit", "script_path", "dependency",
               "submitted_at"[, "rerun": true, "rerun_round": n][, "cancelled": true]}],
   "jobs": {"<DOE>": {"job_id": <마지막 단계 작업 '배열_번호'>, "job_name", "status", "submitted_at", "script_path", "task",
                      "runid", "step_job_ids": {"<단계>": "배열_번호"}[, "prev_job_id", "rerun"]}}}
"""
import glob
import json
import os
import re
import subprocess
from datetime import datetime
from typing import Dict, List, Optional

MODE = "large-scale"
# 상태 분류 — JobManager.get_doe_status 의 갈래(running·killed·failed·not_started)에 맞춘다
RUNNING_STATES = {"RUNNING", "PENDING", "REQUEUED", "CONFIGURING", "COMPLETING", "SUSPENDED"}
KILLED_STATES = {"CANCELLED", "TIMEOUT", "NODE_FAIL", "OUT_OF_MEMORY", "PREEMPTED", "DEADLINE", "BOOT_FAIL"}


def compress_tasks(tasks) -> str:
    """[0, 1, 2, 5, 7, 8] → '0-2,5,7-8' (Slurm --array 꼴)."""
    xs = sorted(set(int(t) for t in tasks))
    out, i = [], 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
            j += 1
        out.append(str(xs[i]) if i == j else f"{xs[i]}-{xs[j]}")
        i = j + 1
    return ",".join(out)


def expand_tasks(spec) -> List[int]:
    """'0-2,5' · '[0-2,5%6]' · '0-9:2' → 배열 번호 목록(뒤 %N 과 대괄호는 뺀다). 읽지 못하는 조각은 건너뛴다."""
    s = str(spec or "").strip().strip("[]").split("%")[0]
    out = []
    for part in s.split(","):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?(?::(\d+))?", part.strip())
        if m:
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            out.extend(range(a, b + 1, max(1, int(m.group(3) or 1))))
    return out


def load_jobs(test_dir) -> Optional[dict]:
    """test_dir/jobs.json 이 large-scale 캠페인 기록이면 그 내용, 아니면(없음·누적 모드·읽지 못함) None."""
    try:
        with open(os.path.join(str(test_dir), "jobs.json"), encoding="utf-8") as f:
            jobs = json.load(f)
    except (OSError, ValueError):
        return None
    return jobs if isinstance(jobs, dict) and jobs.get("mode") == MODE else None


def build_jobs(manager, config_path, submitted_at: Optional[str] = None) -> dict:
    """run() 을 마친 LargeScaleDOEManager(submitted_arrays) → jobs.json 내용. DOE 기록은 첫 시나리오만 — 시나리오가 여럿이면
    runid 폴더(배열 번호)를 같이 써 DOE 마다 기록이 뜻이 없다(submit 이 시나리오 둘 이상을 막는다 — A197). 배열 기록은 모두 남긴다."""
    now = submitted_at or datetime.now().isoformat()
    scen = (manager.scenarios or [{}])[0]
    steps = scen.get("steps", []) or []
    tasks = sorted(set(int(s["doe_index"]) for s in steps if s.get("doe_index") is not None))
    arrays = [dict(a) for a in getattr(manager, "submitted_arrays", [])]
    by_step = {}
    for a in arrays:
        if a.get("scenario_id") == scen.get("scenario_id"):
            by_step.setdefault(int(a["step"]), a)
    last = by_step[max(by_step)] if by_step else None
    jobs = {}
    for t in tasks:
        sj = {str(s): f"{by_step[s]['job_id']}_{t}" for s in sorted(by_step) if t in expand_tasks(by_step[s]["tasks"])}
        jobs[str(t + 1)] = {"job_id": f"{last['job_id']}_{t}" if last else None,
                            "job_name": last["job_name"] if last else None,
                            "status": "submitted" if sj else "not_submitted", "submitted_at": now,
                            "script_path": last["script_path"] if last else None,
                            "task": t, "runid": f"runid_{t:05d}", "step_job_ids": sj}
    return {"project_name": manager.project_name, "config_path": str(config_path), "submitted_at": now, "mode": MODE,
            "doe_count": len(tasks), "steps_total": (len(steps) // len(tasks)) if tasks else 0,
            "project_dir": manager.project_dir, "concurrent_limit": manager.total_concurrent_jobs,
            "arrays": arrays, "jobs": jobs}


def array_states(job_ids) -> Dict[str, str]:
    """배열 작업들의 작업마다 상태 {'배열_번호': State} — sacct 한 번(-X, JobID·State). 아직 갈라지지 않은 대기 묶음
    '123_[4-6%2]' 은 '123_4'… 로 푼다. sacct 가 없거나 실패하면 JobManager 처럼 squeue(도는·기다리는 작업만)로 보고, 둘 다
    안 되면 {} (상태 모름)."""
    ids = [str(j) for j in job_ids if j]
    if not ids:
        return {}
    text = None
    for cmd in (["sacct", "-j", ",".join(ids), "-X", "--format=JobID,State", "--noheader", "--parsable2"],
                ["squeue", "-j", ",".join(ids), "-h", "-o", "%i|%T"]):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0:
            text = r.stdout
            break
    if text is None:
        return {}
    out = {}
    for line in text.splitlines():
        jid, _, state = line.strip().partition("|")
        m = re.fullmatch(r"(\d+)_(\d+|\[[^\]]*\])", jid.strip())
        if not m:
            continue
        state = (state.split() or ["UNKNOWN"])[0]       # 'CANCELLED by 1000' → CANCELLED
        for t in ([int(m.group(2))] if m.group(2).isdigit() else expand_tasks(m.group(2))):
            out[f"{m.group(1)}_{t}"] = state
    return out


def latest_task_jobs(jobs) -> Dict[tuple, str]:
    """(단계, 배열 번호) → 마지막으로 낸 배열 작업 '배열_번호' (jobs.json arrays 차례 — 뒤에 다시 낸 것이 이긴다)."""
    out = {}
    for a in jobs.get("arrays", []) or []:
        if a.get("job_id"):
            for t in expand_tasks(a.get("tasks")):
                out[(int(a["step"]), t)] = f"{a['job_id']}_{t}"
    return out


def doe_status(jobs, states) -> Dict[int, dict]:
    """jobs.json(large-scale) + 작업 상태 → {DOE: {status, slurm_state, steps_completed, steps_total, job_id}} — JobManager.
    get_doe_status 와 같은 꼴. 끝난 단계 = Step001 부터 이어진 .lock 수. 다 끝났으면 completed, 아니면 끝나지 않은 첫 단계의
    (마지막으로 낸) 배열 작업 상태로 running(RUNNING·PENDING 등)·killed(CANCELLED·TIMEOUT 등)·failed(FAILED, 또는 COMPLETED
    인데 .lock 없음)·not_started(작업 없음·상태 모름). job_id 는 그 작업(다 끝났으면 마지막 단계 작업)."""
    total = int(jobs.get("steps_total") or 0)
    pdir = jobs.get("project_dir") or ""
    latest = latest_task_jobs(jobs)
    out = {}
    for key, info in sorted((jobs.get("jobs") or {}).items(), key=lambda kv: int(kv[0])):
        t = int(info.get("task", int(key) - 1))
        done = 0
        while done < total and os.path.isfile(os.path.join(pdir, f"runid_{t:05d}", f"Step{done + 1:03d}", ".lock")):
            done += 1
        jid = latest.get((min(done + 1, total), t))
        state = states.get(jid, "UNKNOWN") if jid else "UNKNOWN"
        if done >= total:
            status = "completed"
        elif state in RUNNING_STATES:
            status = "running"
        elif state in KILLED_STATES:
            status = "killed"
        elif state in ("FAILED", "COMPLETED"):
            status = "failed"
        else:
            status = "not_started"
        out[int(key)] = {"status": status, "slurm_state": state, "steps_completed": done, "steps_total": total,
                         "job_id": jid}
    return out


def blocked_does(status_map) -> List[int]:
    """앞 단계에 실패·중단 DOE 가 있는데 그보다 뒤 단계에서 대기(PENDING)인 DOE — 배열 afterok 는 앞 단계 배열이 모두 성공해야
    풀려, 이들은 영영 돌지 않을 수 있다."""
    bad = [i["steps_completed"] + 1 for i in status_map.values() if i["status"] in ("failed", "killed")]
    if not bad:
        return []
    return sorted(d for d, i in status_map.items()
                  if i["status"] == "running" and i["slurm_state"] == "PENDING" and i["steps_completed"] + 1 > min(bad))


def rerun_plan(jobs, status_map, target_does) -> Dict[int, List[int]]:
    """다시 낼 단계마다 배열 번호 {단계: [배열 번호]}. DOE 는 끝나지 않은 첫 단계부터 마지막 단계까지 다시 돈다 — 다 끝난 DOE
    를 --does 로 주면 1 단계부터."""
    total = int(jobs.get("steps_total") or 0)
    plan = {}
    for d in target_does:
        info = status_map.get(d) or {}
        t = int(((jobs.get("jobs") or {}).get(str(d)) or {}).get("task", d - 1))
        done = int(info.get("steps_completed", 0))
        for s in range(1 if done >= total else done + 1, total + 1):
            plan.setdefault(s, []).append(t)
    return {s: sorted(set(v)) for s, v in sorted(plan.items())}


def original_scripts(jobs) -> Dict[int, str]:
    """단계 → 처음 낸(다시 내지 않은) 배열 스크립트 경로."""
    out = {}
    for a in jobs.get("arrays", []) or []:
        if not a.get("rerun") and a.get("script_path"):
            out.setdefault(int(a["step"]), a)
    return {s: a["script_path"] for s, a in out.items()}


def next_round(jobs) -> int:
    return 1 + max([int(a.get("rerun_round", 0)) for a in jobs.get("arrays", []) or []] or [0])


def rerun_script(orig_text: str, tasks, limit, dependency: Optional[str]) -> str:
    """원래 단계 배열 스크립트 글 → 다시 낼 글. '#SBATCH --array=' 줄을 '<목록>%N' 으로, '#SBATCH --dependency=' 줄은
    dependency 가 있으면 'afterok:<그것>' 으로 바꾸고 없으면 뺀다(원래 줄이 없으면 배열 줄 바로 뒤에 넣는다). 나머지는 그대로다."""
    arr = f"#SBATCH --array={compress_tasks(tasks)}" + (f"%{limit}" if limit else "") + "\n"
    dep = f"#SBATCH --dependency=afterok:{dependency}\n" if dependency else None
    out, has_arr, has_dep = [], False, False
    for ln in orig_text.splitlines(True):
        if ln.startswith("#SBATCH --array="):
            out.append(arr)
            has_arr = True
        elif ln.startswith("#SBATCH --dependency="):
            has_dep = True
            if dep:
                out.append(dep)
        else:
            out.append(ln)
    if not has_arr:
        raise ValueError("배열 스크립트에 '#SBATCH --array=' 줄이 없다")
    if dep and not has_dep:
        out.insert(next(i for i, ln in enumerate(out) if ln.startswith("#SBATCH --array=")) + 1, dep)
    return "".join(out)


def apply_rerun(jobs, plan, new_ids: Dict[int, str], now: str) -> None:
    """다시 낸 단계(new_ids {단계: 배열 작업})를 jobs.json DOE 기록에 옮긴다 — 단계별 작업 번호, 마지막 단계까지 냈으면 job_id
    (예전 것은 prev_job_id), status resubmitted."""
    total = int(jobs.get("steps_total") or 0)
    task_doe = {int(v.get("task", int(k) - 1)): k for k, v in (jobs.get("jobs") or {}).items()}
    touched = {}
    for s, jid in new_ids.items():
        for t in plan.get(s, []):
            k = task_doe.get(t)
            if k is not None:
                jobs["jobs"][k].setdefault("step_job_ids", {})[str(s)] = f"{jid}_{t}"
                touched.setdefault(k, set()).add(s)
    for k, steps in touched.items():
        e = jobs["jobs"][k]
        if total in steps:
            e["prev_job_id"] = e.get("job_id")
            e["job_id"] = e["step_job_ids"][str(total)]
        e.update(status="resubmitted", submitted_at=now, rerun=True)


# ── 종합 리포트 자리(A88) ────────────────────────────────────────────────────────────
REPORT_VIEW = ".report_root"


def report_view_output(jobs) -> Optional[str]:
    """large-scale 캠페인의 종합 리포트·postprocess 가 볼 output 폴더 — <project_dir>/.report_root/output (없으면 None)."""
    pdir = (jobs or {}).get("project_dir")
    return os.path.join(pdir, REPORT_VIEW, "output") if pdir else None


def _symlink(target: str, link: str) -> None:
    if os.path.islink(link):
        if os.readlink(link) == target:
            return
        os.unlink(link)
    elif os.path.exists(link):
        return                      # 사람이 둔 진짜 파일·폴더는 건드리지 않는다
    os.symlink(target, link)


def _model_parts(runner_config) -> Dict[str, str]:
    """모델 덱의 *PART 제목 {pid: 제목} — 리포트의 파트 이름(DropSet.json model.parts). 덱을 못 읽으면 {}."""
    model = ((runner_config or {}).get("project") or {}).get("model_file")
    if not model or not os.path.isfile(model):
        return {}
    try:
        from Runner.DeckScan import scan_deck
        return {pid: (p.get("title") or "") for pid, p in scan_deck(model)["parts"].items()}
    except Exception:  # noqa: BLE001 — 이름은 보조 정보다(없으면 도구가 Part_<id>)
        return {}


def build_report_view(jobs, config_path, runner_config) -> Optional[str]:
    """large-scale 결과(<project_dir>/runid_XXXXX/StepYYY/ — 산출물이 단계 폴더에 바로 있다)를 누적 꼴로 보는 폴더를 만든다 → 그
    output 경로. 종합 리포트(sphere_report.sh·koo_sphere_report --test-dir)와 postprocess 는 <test_dir>/output/Run_*/Output 꼴을 읽는다.
      .report_root/runner_config.json            → 캠페인 runner_config(DOE 각도·이름) 링크
      .report_root/output/Run_runid_XXXXX_StepYYY/Output       → 그 단계 폴더 링크(LS-DYNA 산출물·deep report/)
                                                /DropSet.json  → 단계 metadata.json 의 각도(orientation_euler_deg)·모델 파트 이름
                                                /deep_report.sh → 단계 마무리(finish-step)가 쓴 것이 있으면 링크
      .report_root/output/sphere_report.sh       → postprocess 블록이 있을 때(그 output 을 본다)
    단계 폴더는 건드리지 않는다(링크·작은 json 만). 다시 부르면 맞춰 고치고, 단계 폴더가 없어진 이름은 보기에서 뺀다."""
    out = report_view_output(jobs)
    pdir = (jobs or {}).get("project_dir")
    if not out or not os.path.isdir(pdir):
        return None
    root = os.path.dirname(out)
    os.makedirs(out, exist_ok=True)
    _symlink(os.path.abspath(str(config_path)), os.path.join(root, "runner_config.json"))
    parts = _model_parts(runner_config)
    keep = set()
    for step_dir in sorted(glob.glob(os.path.join(pdir, "runid_*", "Step*"))):
        if not os.path.isdir(step_dir):
            continue
        name = f"Run_{os.path.basename(os.path.dirname(step_dir))}_{os.path.basename(step_dir)}"
        keep.add(name)
        vd = os.path.join(out, name)
        os.makedirs(vd, exist_ok=True)
        _symlink(step_dir, os.path.join(vd, "Output"))
        if os.path.isfile(os.path.join(step_dir, "deep_report.sh")):
            _symlink(os.path.join(step_dir, "deep_report.sh"), os.path.join(vd, "deep_report.sh"))
        try:
            with open(os.path.join(step_dir, "metadata.json"), encoding="utf-8") as f:
                ang = (json.load(f) or {}).get("angle") or {}
        except (OSError, ValueError):
            ang = {}
        ds = {"initial_conditions": {"orientation_euler_deg": {k: float(ang.get(k) or 0.0) for k in ("roll", "pitch", "yaw")}},
              "model": {"parts": parts}, "source": "large-scale 단계 metadata.json — KooChainRun 종합 리포트 보기(A88)"}
        p = os.path.join(vd, "DropSet.json")
        text = json.dumps(ds, ensure_ascii=False, indent=1)
        try:
            with open(p, encoding="utf-8") as f:
                same = f.read() == text
        except OSError:
            same = False
        if not same and not os.path.islink(p):
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
    for n in os.listdir(out):           # 단계 폴더가 없어진 보기 이름 — 이 함수가 만든 것(링크·DropSet.json)만 지운다
        vd = os.path.join(out, n)
        if n.startswith("Run_") and n not in keep and os.path.isdir(vd) and not os.path.islink(vd):
            for m in ("Output", "deep_report.sh", "DropSet.json"):
                q = os.path.join(vd, m)
                if os.path.islink(q) or (m == "DropSet.json" and os.path.isfile(q)):
                    os.unlink(q)
            try:
                os.rmdir(vd)
            except OSError:
                pass                    # 사람이 둔 파일이 남아 있으면 둔다
    pp = (runner_config or {}).get("postprocess")
    if pp:
        from Runner.PostprocessShellGenerator import build_sphere_report_sh
        sh = os.path.join(out, "sphere_report.sh")
        with open(sh, "w", encoding="utf-8") as f:
            f.write(build_sphere_report_sh(out, sif_path=pp.get("sif_path"), options=pp))
        os.chmod(sh, 0o755)
    return out
