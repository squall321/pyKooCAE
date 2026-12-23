# 설계 연구 KCR 반쪽 — 후보 덱마다 KCR 캠페인 폴더를 짓고 prepare·submit·기다림·거두기·KPI 모음으로 계약 §7 평가를 만든다 (PK-RL2)
"""덱을 짓는 쪽(StudyDeckVariants — PK-RL4 에서는 KMM 레시피)과 나눠, 덱 경로를 받은 뒤의 일만 한다.

캠페인 폴더 <연구>/evals/<후보 id>/
  eval_state.json   {"candidate": §7, "phase", "started_at", "started_ns", "at", "wave", "deck": {덱 짓기 결과}, "kcr": {campaign, scenario_sha256,
                    runner_config_sha256, jobs}, "submitted_ns", "noresult_ns", "why", "evaluation"} — 임시 파일로 바꿔 쓴다
  scenario.json     KCR 시나리오 틀 사본 — scenarios[].template = model.k, base_dir = 이 폴더, project_name = <틀 이름>_<후보 id>
  model.k           후보 덱으로 가는 심볼릭 링크(scratch_run 의 cp <모델 폴더>/*.k 가 다른 후보 덱을 끌고 가지 않게 폴더를 나눈다)
  runner_config.json · jobs.json · output/   KooChainRun prepare·submit 이 쓴다 · eval.log 에 두 명령의 출력
phase — deck → prepared → submitted → harvested | failed. 다시 띄우면 이 차례로 잇는다: jobs.json 에 잡 번호가 있으면 낸 것으로 보고 다시 내지 않는다,
harvested·failed 는 적어 둔 평가를 그대로 돌려준다. 시작했지만 원장에 없는 캠페인(in-flight)은 inflight() 가 시작 차례로 돌려준다.
wave 는 함께 낸 묶음 표시다 — 묶음은 모두 끝나야 함께 원장에 든다(StudyEvaluator.advance).
보기(look) — 한 번만 본다(기다리지 않는다 — tick·run 걸음). JobManager.get_doe_status(sacct·squeue + simulation_index). DOE 가 끝났는데(slurm 끝
상태) 런 기록이 없으면 처음 본 때(noresult_ns)부터 2 × poll_s 동안은 기다리고(NFS 늦음) 그래도 없으면 끝난 것으로 본다. 낸 때(submitted_ns)부터
timeout 이 지나면 시간 초과다. 끝 — completed 만 성공이고 failed·killed·license_error·기록 없음은 그 후보 실패다.
KPI — DOE 마다 마지막 단계 Run_*/Output(StudyKpi.PostOutput) → 런 사이 극값(min_sf·min_p3 은 가장 작은 값, 나머지는 가장 큰 값, where {pid, run}).
비용 — sacct 로 잰 값이 먼저고, 답이 없는 잡은 배정 코어 × 런 시각(provenance.json) → 앞 평가의 중앙값 차례로 어림한다(core_cost, PK-RL6).
후보 실패(prepare 실패·submit 일부만·DOE 실패·시간 초과·목적 KPI 모두 없음)는 그 후보의 why 로 돌려준다. 환경 탓 — KooChainRun 을 실행할 수
없음(kcr_unavailable)·submit 이 잡을 하나도 못 냄(submit_failed) — 은 StudyError 로 run 을 멈춘다(예산을 태우지 않게, 다시 띄우면 잇는다).
"""
import contextlib
import io
import json
import os
import re
import shlex
import statistics
import subprocess
import tempfile
import time
from datetime import datetime, timedelta

from Runner.StudyLedger import StudyError, core_h_full, one_line, utc_now

EVALS = "evals"
STATE_FILE = "eval_state.json"
FINAL = ("completed", "failed", "killed", "license_error")
SLURM_WAIT = ("PENDING", "RUNNING", "REQUEUED", "REQUEUE_HOLD", "REQUEUE_FED", "CONFIGURING", "COMPLETING", "SUSPENDED",
              "RESIZING", "SIGNALING", "STAGE_OUT", "UNKNOWN", "")
MIN_AXES = ("min_sf", "min_p3")
REJECT_MODES = ("part_validation", "drop_weight_impact")


def _sha(path):
    from Runner.StudyDeckVariants import file_sha256
    return file_sha256(path) if path and os.path.isfile(path) else None


def _atomic_json(path, obj):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp.", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


# ── 시나리오 틀 ─────────────────────────────────────────────────────────────
def load_template(scenario):
    """시나리오 틀 — 파일 경로(절대)나 객체 → dict 사본."""
    if isinstance(scenario, dict):
        return json.loads(json.dumps(scenario))
    with open(scenario, encoding="utf-8") as f:
        return json.load(f)


def template_problems(tpl, kpi_axes):
    """시나리오 틀의 문제 목록(빈 목록이면 쓸 수 있다). kpi_axes = 뽑을 KPI 의 축 낱말."""
    if not isinstance(tpl, dict):
        return ["시나리오 틀은 JSON 객체여야 한다"]
    out = []
    if tpl.get("mode") in REJECT_MODES:
        out.append(f"시나리오 mode {tpl['mode']} 는 받지 않는다 — 누적 캠페인(DROP·IMPACT·THERM …)만")
    sc = tpl.get("scenarios")
    if not isinstance(sc, list) or not sc or not all(isinstance(s, dict) for s in sc):
        out.append("시나리오 틀에 scenarios 목록이 없다")
    pp = tpl.get("postprocess") or {}
    if any(a != "mass_g" for a in kpi_axes) and not (isinstance(pp, dict) and pp.get("enabled") and pp.get("auto_deep", True)):
        out.append("시나리오 틀에 postprocess.enabled true(auto_deep)가 없다 — 런마다 deep 산출이 없으면 KPI 를 못 뽑는다")
    elif isinstance(pp, dict) and str(pp.get("auto_deep_mode", "inline")).lower() == "separate_job":
        out.append("시나리오 틀의 postprocess.auto_deep_mode separate_job 은 받지 않는다 — deep 잡이 끝나기 전에 거두면 KPI 가 비어 실패가 된다(inline 으로)")
    return out


def kcr_cmd(tpl):
    """KooChainRun 명령(목록) — KCR 이 저를 부르는 규칙(D3plotGate.kcr_command) 그대로. 모르면 None."""
    from Runner.D3plotGate import kcr_command
    c = kcr_command(tpl)
    return shlex.split(c) if c else None


# ── 캠페인 폴더 ─────────────────────────────────────────────────────────────
class Campaign:
    def __init__(self, study_dir, cand):
        self.cid = cand["id"]
        self.dir = os.path.join(os.path.abspath(study_dir), EVALS, self.cid)
        self.path = os.path.join(self.dir, STATE_FILE)
        self.state = None
        if os.path.isfile(self.path):
            try:
                with open(self.path, encoding="utf-8") as f:
                    self.state = json.load(f)
            except (OSError, ValueError):
                self.state = None
        if not isinstance(self.state, dict) or (self.state.get("candidate") or {}).get("id") != self.cid:
            self.state = {"candidate": {"id": cand["id"], "values": cand["values"], "source": cand["source"]}, "phase": "new"}

    @property
    def phase(self):
        return self.state.get("phase", "new")

    def save(self, **kw):
        os.makedirs(self.dir, exist_ok=True)
        if "started_at" not in self.state:     # 시작 차례 — 묶음 안 후보 차례를 다시 띄워도 그대로 잇게(초 단위 글은 같을 수 있다)
            self.state.update(started_at=utc_now(), started_ns=time.time_ns())
        self.state.update(kw, at=utc_now())
        _atomic_json(self.path, self.state)

    def log(self, text):
        os.makedirs(self.dir, exist_ok=True)
        with open(os.path.join(self.dir, "eval.log"), "a", encoding="utf-8") as f:
            f.write(text if text.endswith("\n") else text + "\n")

    def job_rows(self):
        """jobs.json 의 {DOE: 기록} — 잡 번호가 있는 DOE 만. 없거나 깨졌으면 {}."""
        try:
            with open(os.path.join(self.dir, "jobs.json"), encoding="utf-8") as f:
                j = json.load(f)
            return {int(k): v for k, v in (j.get("jobs") or {}).items() if (v or {}).get("job_id")}
        except (OSError, ValueError, TypeError, AttributeError):
            return {}

    def jobs(self):
        """{DOE: 잡 번호}."""
        return {k: str(v["job_id"]) for k, v in self.job_rows().items()}


def inflight(study_dir, known_ids):
    """시작했지만 원장에 평가가 없는 캠페인(Campaign) — 시작 차례. 원장에 있는 id 의 폴더는 읽지 않는다."""
    root = os.path.join(os.path.abspath(study_dir), EVALS)
    if not os.path.isdir(root):
        return []
    rows = []
    for name in os.listdir(root):
        if name in known_ids:
            continue
        p = os.path.join(root, name, STATE_FILE)
        try:
            with open(p, encoding="utf-8") as f:
                s = json.load(f)
        except (OSError, ValueError):
            continue
        c = s.get("candidate") or {}
        if c.get("id") == name and isinstance(c.get("values"), dict) and s.get("phase") not in (None, "new"):
            rows.append((s.get("started_ns") or 0, name, {"id": c["id"], "values": c["values"], "source": c.get("source")}))
    return [Campaign(study_dir, r[2]) for r in sorted(rows)]


# ── KCR 부르기 ──────────────────────────────────────────────────────────────
def _last_line(text):
    keep = [x.strip() for x in text.splitlines() if x.strip() and not set(x.strip()) <= set("=-")]
    bad = [x for x in keep if x.startswith(("❌", "🔴", "Error", "ERROR")) or "Error:" in x]
    return one_line((bad or keep or ["(출력 없음)"])[-1], 160)


def run_kcr(camp, cmd, args, timeout):
    """KooChainRun <args> 를 캠페인 폴더에서 — (끝 코드, 마지막 뜻있는 줄). 출력은 eval.log 에.
    명령을 실행할 수 없으면(OSError) 후보 탓이 아니라 StudyError(kcr_unavailable) — run 을 멈춘다."""
    try:
        p = subprocess.run(cmd + args, cwd=camp.dir, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired as e:
        camp.log(f"$ KooChainRun {' '.join(args)}\n# {type(e).__name__}: {e}")
        return 1, f"{type(e).__name__}: {e}"
    except OSError as e:
        camp.log(f"$ KooChainRun {' '.join(args)}\n# {type(e).__name__}: {e}")
        raise StudyError("kcr_unavailable", one_line(f"KooChainRun 을 부르지 못했다({' '.join(cmd)}): {type(e).__name__}: {e}"),
                         "KooChainRun study status {dir}")
    camp.log(f"$ KooChainRun {' '.join(args)}\n# rc {p.returncode}\n{p.stdout}{p.stderr}")
    return p.returncode, _last_line(p.stdout + "\n" + p.stderr)


def write_scenario(camp, tpl, deck_path):
    """후보 덱으로 시나리오 사본을 쓴다 → scenario.json sha256."""
    os.makedirs(camp.dir, exist_ok=True)
    link = os.path.join(camp.dir, "model.k")
    if os.path.lexists(link):
        os.unlink(link)
    os.symlink(os.path.abspath(deck_path), link)
    sc = json.loads(json.dumps(tpl))
    sc["project_name"] = f"{tpl.get('project_name') or 'Study'}_{camp.cid}"
    sc["base_dir"] = camp.dir
    for s in sc["scenarios"]:
        s["template"] = "model.k"
    path = os.path.join(camp.dir, "scenario.json")
    _atomic_json(path, sc)
    return _sha(path)


def prepare_submit(camp, tpl, cmd, submit_args, timeout=1800):
    """phase deck|prepared → submitted. 후보 실패면 (False, 까닭). jobs.json 에 잡 번호가 이미 있으면 내지 않고 받아들인다.
    submit 이 잡을 하나도 내지 못하면(sbatch·파티션·조절·예산 — 덱을 읽지 않는 단계) StudyError(submit_failed) — run 을 멈추고,
    다시 띄우면 이 후보(phase prepared)부터 잇는다. 일부만 냈으면 그 후보 실패다(낸 잡은 stop 으로)."""
    if not camp.jobs():
        scen_sha = write_scenario(camp, tpl, camp.state["deck"]["path"])
        rc, last = run_kcr(camp, cmd, ["prepare", "scenario.json"], timeout)
        rc_path = os.path.join(camp.dir, "runner_config.json")
        if rc != 0 or not os.path.isfile(rc_path):
            return False, f"KooChainRun prepare 실패(rc {rc}): {last}"
        camp.save(phase="prepared", kcr={"campaign": camp.dir, "scenario_sha256": scen_sha,
                                         "runner_config_sha256": _sha(rc_path)})
        if not camp.jobs():
            rc, last = run_kcr(camp, cmd, ["submit", "runner_config.json", "--mode", "cumulative", *submit_args], timeout)
            n = len(camp.jobs())
            if n == 0:
                raise StudyError("submit_failed", one_line(f"KooChainRun submit 이 잡을 하나도 내지 못했다(rc {rc}): {last} — "
                                                           f"{camp.dir}/eval.log"), "KooChainRun study run {dir}")
            if rc != 0:
                return False, f"KooChainRun submit 이 일부만 냈다(rc {rc}, 낸 잡 {n}): {last} — 낸 잡은 KooChainRun stop {camp.dir}"
    jobs = camp.jobs()
    kcr = dict(camp.state.get("kcr") or {"campaign": camp.dir})
    kcr["jobs"] = sorted(set(jobs.values()), key=lambda x: (len(x), x))
    camp.save(phase="submitted", kcr=kcr, submitted_ns=camp.state.get("submitted_ns") or time.time_ns())
    return True, None


# ── 기다림 ──────────────────────────────────────────────────────────────────
def doe_status(camp):
    """{DOE: {status, slurm_state, steps_completed, steps_total, job_id}} — 화면 글은 삼킨다(표준 출력은 JSON 한 줄)."""
    from Runner.JobManager import JobManager
    with contextlib.redirect_stdout(io.StringIO()):
        return JobManager(camp.dir).get_doe_status(persist_index=False)


def _doe_word(s):
    st = s.get("status")
    if st in FINAL:
        return "final"
    if st == "running":
        return "wait"
    if not s.get("job_id"):
        return "noresult"
    return "wait" if str(s.get("slurm_state") or "").upper() in SLURM_WAIT else "noresult"


def look(camp, poll_s, timeout_s, now_ns=None):
    """submitted 캠페인을 한 번 본다(기다리지 않는다) → (끝났나, 상태 표). 시간 초과면 (True, None).
    런 기록 없는 DOE 를 처음 본 때는 eval_state 의 noresult_ns 에 적는다 — tick 사이에도 2 × poll_s 를 잇는다."""
    now = now_ns or time.time_ns()
    settle = int(2.0 * poll_s * 1e9)
    st = doe_status(camp)
    seen = dict(camp.state.get("noresult_ns") or {})
    ok, new_seen = bool(st), False
    for doe, s in st.items():
        w = _doe_word(s)
        if w == "wait":
            ok = False
        elif w == "noresult":
            if str(doe) not in seen:
                seen[str(doe)], new_seen = now, True
            if now - seen[str(doe)] < settle:
                ok = False
    if new_seen:
        camp.save(noresult_ns=seen)
    if ok:
        return True, st
    t0 = camp.state.get("submitted_ns") or camp.state.get("started_ns") or now
    if now - t0 >= timeout_s * 1e9:
        return True, None
    return False, st


# ── 거두기 ──────────────────────────────────────────────────────────────────
def _sacct_seconds(ids):
    """{잡: 코어 · 초} — sacct CPUTimeRAW(할당 CPU × 걸린 시간). 답하지 않은 잡은 없다."""
    try:
        p = subprocess.run(["sacct", "-j", ",".join(ids), "-X", "-n", "-P", "-o", "JobID,CPUTimeRAW"], capture_output=True,
                           text=True, timeout=30, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return {}
    got = {}
    for line in p.stdout.splitlines() if p.returncode == 0 else ():
        parts = line.strip().split("|")
        if len(parts) >= 2 and parts[0].split(".")[0] in ids and parts[1].strip().isdigit():
            got[parts[0].split(".")[0]] = int(parts[1])
    return got


def _slurm_seconds(text):
    """Slurm 시간 글(분 · 분:초 · 시:분:초 · 일-시[:분[:초]]) → 초. 읽지 못하면(UNLIMITED 등) None."""
    m = re.fullmatch(r"(?:(\d+)-)?(\d+)(?::(\d+))?(?::(\d+))?", str(text).strip())
    if not m:
        return None
    d, a, b, c = m.group(1), *(int(x or 0) for x in m.groups()[1:])
    if d is not None:
        return int(d) * 86400 + a * 3600 + b * 60 + c
    return a * 3600 + b * 60 + c if m.group(4) else a * 60 + b


def _node_cpus():
    """{노드: CPU 수} — sinfo. 못 읽으면 {}."""
    try:
        p = subprocess.run(["sinfo", "-h", "-N", "-o", "%N %c"], capture_output=True, text=True, timeout=30,
                           encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return {}
    rows = [x.split() for x in p.stdout.splitlines()]
    return {r[0]: int(r[1]) for r in rows if len(r) == 2 and r[1].isdigit()}


def _script_cores(script, node, cpus):
    """(배정 코어, --time 초) — 잡 스크립트 #SBATCH 에서. 독점(--exclusive — KCR 기본) 잡은 노드 전체를 받으므로 그 노드의 CPU 수,
    모르면 --ntasks × --cpus-per-task(적게 어림). 스크립트를 못 읽으면 (None, None)."""
    try:
        with open(script, encoding="utf-8", errors="replace") as f:
            opt = dict(re.findall(r"^#SBATCH\s+--([a-z-]+)(?:=(\S+))?", f.read(), re.M))
        cores = int(opt["ntasks"]) * int(opt.get("cpus-per-task") or 1)
    except (OSError, TypeError, KeyError, ValueError):
        return None, None
    if "exclusive" in opt:
        cores = max(cores, cpus.get(node, 0))
    return cores, _slurm_seconds(opt.get("time", ""))


def _wall_seconds(script, run_dirs, cpus):
    """잡 하나의 배정 코어 × 런 시각(초) — 그 잡이 돈 런들의 provenance.json 에서 가장 이른 started_at ~ 가장 늦은 ended_at.
    끝 시각이 없는 런(끊김·도는 중)은 지금까지로 보되 --time 을 넘기지 않는다. 시각이나 코어를 모르면 None."""
    from Runner.RunProvenance import read_json
    recs = [p for p in (read_json(os.path.join(d, "provenance.json")) for d in run_dirs) if isinstance(p, dict)]
    cores, limit = _script_cores(script, next((p["node"] for p in recs if p.get("node")), None), cpus)
    starts, ends = [], []
    for p in recs:
        try:
            a = datetime.fromisoformat(p["started_at"])
            b = datetime.fromisoformat(p["ended_at"]) if p.get("ended_at") else datetime.now()
        except (KeyError, TypeError, ValueError):
            continue
        if not p.get("ended_at") and limit:
            b = min(b, a + timedelta(seconds=limit))
        starts.append(a)
        ends.append(b)
    sec = (max(ends) - min(starts)).total_seconds() if starts else 0
    return cores * sec if cores and sec > 0 else None


def _median_job_seconds(past):
    """앞 평가(성공)의 잡 하나 몫 코어 · 초의 중앙값 — 잡을 다 센 평가만, 중앙값으로 어림한 평가는 재료로 쓰지 않는다. 없으면 None."""
    out = []
    for e in past:
        r = e.get("repro") or {}
        n, src = len((r.get("kcr") or {}).get("jobs") or []), r.get("core_h_from")
        if e.get("status") == "done" and n and src and core_h_full(src) and "median" not in src:
            out.append(e["cost"]["core_h"] * 3600.0 / n)
    return statistics.median(out) if out else None


def core_cost(camp, folders, past):
    """낸 잡들의 (코어 시간, 그 가운데 어림 몫, 출처 낱말) — 잡마다 sacct(잰 값) → est:wall(배정 코어 × 런 시각) → est:median(앞 평가의
    중앙값). 한 가지로 다 세면 낱말만, 섞이면 "sacct(1/2 잡)+est:wall(1/2 잡)". 하나도 못 세면 (0.0, 0.0, "unknown").
    folders = {DOE: 런 폴더들}, past = 원장의 앞 평가들."""
    scripts, dirs = {}, {}
    for doe, rec in camp.job_rows().items():
        scripts[str(rec["job_id"])] = rec.get("script_path")
        dirs.setdefault(str(rec["job_id"]), []).extend(folders.get(doe) or [])      # --sequential 은 잡 하나가 DOE 여럿을 돈다
    if not scripts:
        return 0.0, 0.0, "unknown"
    sec = {"sacct": _sacct_seconds(sorted(scripts)), "est:wall": {}, "est:median": {}}
    rest = sorted(set(scripts) - set(sec["sacct"]))
    cpus = _node_cpus() if rest else {}
    for j in rest:
        s, word = _wall_seconds(scripts[j], dirs[j], cpus), "est:wall"
        if s is None:
            s, word = _median_job_seconds(past), "est:median"
        if s is not None:
            sec[word][j] = s
    words = [w if len(v) == len(scripts) else f"{w}({len(v)}/{len(scripts)} 잡)" for w, v in sec.items() if v]
    est = sum(sec["est:wall"].values()) + sum(sec["est:median"].values())
    return (sum(sec["sacct"].values()) + est) / 3600.0, est / 3600.0, "+".join(words) or "unknown"


def _kpis(runs, names, criteria):
    from Runner.StudyKpi import PostOutput, make_kpi, parse_kpi_name
    pos = [(r["ref"], os.path.basename(r["ref"]), PostOutput(os.path.join(r["ref"], "Output"))) for r in runs]
    out = {}
    for name in names:
        parsed = parse_kpi_name(name)
        crit = criteria.get(name)
        vals, reasons, unit = [], [], None
        for _ref, run_name, po in pos:
            try:
                v, u, why, where = po.metric(*parsed)
            except (OSError, ValueError, KeyError, TypeError) as e:
                v, u, why, where = None, None, f"산출을 읽지 못했다: {type(e).__name__}: {e}", None
            unit = unit or u
            if v is not None:
                vals.append((v, run_name, (where or {}).get("pid", parsed[1])))
            elif why:
                reasons.append(f"{run_name}: {why}")
        if vals:
            v, run_name, pid = (min if parsed[0] in MIN_AXES else max)(vals, key=lambda t: t[0])
            out[name] = make_kpi(v, unit, crit, where={"pid": pid, "run": run_name})
        else:
            out[name] = make_kpi(None, unit, crit, reason=one_line(reasons[0] if reasons else "런 산출이 없다"))
    return out


def _run_rows(camp, status):
    """상태 표 → (런 줄 [{ref, state, job, doe, provenance_sha256}], 끝내지 못한 DOE 글, {DOE: 단계마다의 런 폴더}).
    ref 는 마지막 단계의 런 폴더고 provenance_sha256 은 <ref>/provenance.json(런 출처 기록 — RunProvenance)의 지문이다. 기록이 없으면 null."""
    from Runner.JobManager import JobManager
    with open(os.path.join(camp.dir, "runner_config.json"), encoding="utf-8") as f:
        rc = json.load(f)
    out_dir = rc["project"]["output_dir"]
    total = rc["scenario"]["total_steps"]
    jm = JobManager(camp.dir)
    with contextlib.redirect_stdout(io.StringIO()):
        idx = jm._load_simulation_index(rc, persist=False)
    runs_idx = ((idx.get("scenarios") or [{}])[0]).get("runs") or {}
    runs, bad, folders = [], [], {}
    for doe in sorted(status):
        s = status[doe]
        names = [(runs_idx.get(jm._generate_alias(rc, doe, step)) or {}).get("folder") for step in range(1, total + 1)]
        folders[doe] = [os.path.join(out_dir, n) for n in names if n]
        ref = os.path.join(out_dir, names[-1]) if names[-1] else camp.dir
        ok = s.get("status") == "completed"
        runs.append({"ref": ref, "state": "done" if ok else s.get("status"), "job": s.get("job_id"), "doe": doe,
                     "provenance_sha256": _sha(os.path.join(ref, "provenance.json"))})
        if not ok:
            word = s.get("status")
            if word == "not_started":
                word = "끝났는데 런 기록 없음" if s.get("job_id") else "내지 않음"
            bad.append(f"DOE {doe} {word}({s.get('slurm_state')})")
    return runs, bad, folders


def spent(camp, past):
    """평가를 거두지 못한 캠페인(시간 초과·일부만 낸 제출·거두다 난 예외)이 지금까지 쓴 것 → {runs, cost, core_h_from, core_h_est}.
    런 기록을 못 읽어도 잡의 비용은 센다."""
    try:
        runs, _bad, folders = _run_rows(camp, doe_status(camp))
    except Exception:  # noqa: BLE001 — 거두기를 막은 그 깨진 기록일 수 있다. 까닭은 이미 why 에 있다
        runs, folders = [], {}
    return _cost_part(camp, runs, folders, past)


def _cost_part(camp, runs, folders, past):
    core_h, est, src = core_cost(camp, folders, past)
    return {"runs": runs, "cost": {"core_h": core_h}, "core_h_from": src, "core_h_est": est}


def harvest(camp, status, objectives, kpi_names, criteria, past=()):
    """끝난 캠페인 → 평가(§7) 몸통 {runs, kpis, status, why, cost} (+ 재현 칸은 부른 쪽이)."""
    runs, bad, folders = _run_rows(camp, status)
    base = _cost_part(camp, runs, folders, past)
    if bad:
        return dict(base, kpis={}, status="failed",
                    why=f"런이 끝나지 못했다 — {' · '.join(bad[:3])}" + (f" 외 {len(bad) - 3}" if len(bad) > 3 else ""))
    kpis = _kpis(runs, kpi_names, criteria)
    objs = [o["kpi"] for o in objectives]
    if objs and all(kpis[n]["value"] is None for n in objs):
        return dict(base, kpis=kpis, status="failed", why=f"목적 KPI 값이 없다 — {objs[0]}: {kpis[objs[0]].get('reason')}")
    return dict(base, kpis=kpis, status="done", why=None)


def count_inflight(study_dir, known_ids):
    return len(inflight(study_dir, known_ids))
