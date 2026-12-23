# 설계 연구 PK-RL2(dynaforge_kcr — deck_variants → KCR prepare·submit → 기다림 → KPI → 원장)를 실제 deck_variants 와 가짜 Slurm 으로 판정하는 배선 시험
"""
실행: TMPDIR=/data/koopark/Test_design_study_20261220/tmp venv312/bin/python tests/test_design_study_pkrl2.py [SPEC LOOP …]
      (인자를 주면 그 항목만. TMPDIR 이 /tmp 아래면 멈춘다 — 연구 폴더는 계산·로그인 노드가 보는 NFS 꼴로 시험한다)

  배선만 본 시험이다 — 실제 sbatch·LS-DYNA 는 부르지 않는다.
  - deck_variants 는 호스트 KooRemapper(a1da83c5, KR_BIN 으로 바꿀 수 있다)를 DynaForge 예제 덱(400 KB — 기저 rib_t + 셸 두께 can_t)으로 실제로 부른다.
  - KCR prepare·submit 은 소스 KooChainRun 으로 실제로 돈다.
  - Slurm 은 PATH 앞의 가짜다(sbatch·sacct·squeue·sinfo·scontrol). pkill·fusermount·findmnt·scancel·ssh 도 가짜로 두고 불리면 기록한다.
    러너 정리(pkill squashfuse)는 잡 스크립트 안에만 있고, 가짜 sbatch 는 스크립트를 돌리지 않는다.
  - 가짜 잡은 sbatch 가 떼어 낸 프로세스다. 지연 뒤 후보 덱에서 셸 두께(SECID 4 T1)와 기저 절점(2243 y)을 읽어 닫힌 식 KPI 를 쓴다
    (simulation_index·Output/d3hsp·Output/report/report.brief.json). 그래서 KPI 가 후보 값과 맞으면 덱이 값을 실어 날랐다는 뜻이다.

  [SPEC]   만들 때 검사 — 상대 경로·cad_op·다른 owner·기저 없는 morph_basis·postprocess 없는 틀·deep 을 따로 내는 틀·모르는 칸·KPI 이름·받지 않는 mode 는
           bad_spec, 설정이 모자란 kmm_recipe_kcr(PK-RL4 — tests/test_design_study_pkrl4.py)도 bad_spec
  [ITER]   study run --iterations N 이 딱 N 개만 평가하고 멈춘다(A266)
  [LOOP]   lhs(none)·bo 한 바퀴 — 후보 3(묶음 2)·DOE 2. KPI = 후보 값의 닫힌 식(런 사이 극값 — DOE 2 쪽)·제약 판정,
           sbatch 수 = 후보 × DOE, core_h = sacct CPUTimeRAW, 평가마다 런 둘·phase harvested, deck_variants 부르기 = 묶음 수
  [FAIL]   deck_variants 거절(기저 valid 밖)·런 실패(Error termination)는 failed·why 로 남고 연구는 예산까지 잇는다. 사전 검사 거절은
           run 이 deck_build 로 멈추고 원장에 아무것도 쓰지 않는다(CLI 오류 한 줄·끝 코드 1). sbatch 가 잡을 하나도 못 내면
           submit_failed 로 멈추고, 고친 뒤 다시 띄우면 멈췄던 후보부터 잇는다
  [RESUME] 잡을 기다리는 study run 을 SIGKILL 로 끊는다 → status 에 inflight·다음 명령 run → 다시 띄우면 (캠페인, DOE) 마다 sbatch 한 번,
           원장 id 가 겹치지 않고, 끊지 않은 연구와 후보 차례가 같다
  [FP]     원장 평가마다 값 지문 = 후보 id, 덱 파일 = <일괄 열쇠>/<지문>.k, sha256 = 파일 = DynaForge 보고, repro 칸(기준 덱·바이너리·KCR 캠페인·잡)
  [SIZE]   §11 — run 한 줄 ≤ 300자, status summary ≤ 1,500자(압축 — 들여쓰기 2 글자 수도 잰다), result 20줄 + next_cursor·total,
           덱 바이트를 싣지 않는다
  [SIF]    kooremapper 칸을 비우고 호스트에 바이너리가 없으면 시나리오 틀의 전처리 SIF 로 감싸 부른다 — 가짜 apptainer 로 한 바퀴(덱·KPI·
           바이너리 sha256 이 바로 부른 것과 같다), 호스트에 있으면 그대로, SIF 도 없으면 까닭. PRE_SIF(기본 /opt/apptainers/…)가 있으면 실물로도
  [SAFE]   가짜 pkill·fusermount·findmnt·scancel·ssh 가 불리지 않았고 SLURM_JOB_ID 가 없다
"""
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PY = sys.executable
KCR = str(ROOT / "KooChainRun")
KR_BIN = os.environ.get("KR_BIN", "/home/koopark/claude/KooRemapper/build/linux/bin/KooRemapper")
EXAMPLE = "/home/koopark/claude/KooRemapper/examples/deck_variants"
FAILS = []
NUMBERS = {}
ENV = {}            # 준비한 자리(가짜 bin·덱·틀)

os.environ.pop("SLURM_JOB_ID", None)          # 러너 정리(pkill squashfuse)는 잡 밖이면 돌지 않는다 — 헤드에서 시험해도 안전하게


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_dir(prefix):
    return os.path.realpath(tempfile.mkdtemp(prefix=prefix))


def SC():
    from Runner import StudyCli
    return StudyCli


def LG():
    from Runner import StudyLedger
    return StudyLedger


def eval_lines(d):
    p = os.path.join(d, "evaluations.jsonl")
    if not os.path.exists(p):
        return []
    return [json.loads(x) for x in open(p, encoding="utf-8").read().splitlines() if x.strip() and '"kind":"eval"' in x]


def sha_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


# ── 가짜 Slurm ──────────────────────────────────────────────────────────────
FAKE_SBATCH = r'''#!{py}
# 가짜 sbatch — 잡 스크립트에서 "KooChainRun run <runner_config> --doe N" 을 읽어 가짜 잡을 떼어 돌리고 잡 번호를 준다(스크립트는 돌리지 않는다)
import fcntl, json, os, re, subprocess, sys
B = os.path.dirname(os.path.abspath(__file__))
script = sys.argv[-1]
if os.environ.get("FAKE_SBATCH_FAIL"):
    print("sbatch: error: 가짜 실패(FAKE_SBATCH_FAIL)", file=sys.stderr)
    sys.exit(1)
with open(os.path.join(B, "sbatch.calls"), "a") as f:
    f.write(script + "\n")
with open(os.path.join(B, ".counter.lock"), "w") as lk:
    fcntl.flock(lk, fcntl.LOCK_EX)
    cp = os.path.join(B, "counter")
    n = int(open(cp).read()) + 1 if os.path.exists(cp) else 7001
    open(cp, "w").write(str(n))
jid = str(n)
text = open(script, encoding="utf-8").read()
m = re.search(r" run (\S+runner_config\.json) --doe (\d+)", text)
os.makedirs(os.path.join(B, "jobs"), exist_ok=True)
json.dump({{"script": script, "config": m.group(1) if m else None, "doe": int(m.group(2)) if m else None}},
          open(os.path.join(B, "jobs", jid + ".json"), "w"))
if m:
    subprocess.Popen([sys.executable, os.path.join(B, "fake_job.py"), jid], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
else:
    open(os.path.join(B, "jobs", jid + ".done"), "w").write("COMPLETED")
print("Submitted batch job " + jid)
'''

FAKE_JOB = r'''#!{py}
# 가짜 잡 — 지연 뒤 후보 덱의 셸 두께(SECID 4 T1)·기저 절점(2243 y)으로 닫힌 식 KPI 를 쓰고 simulation_index·d3hsp·report.brief.json 을 남긴다
import fcntl, json, os, sys, tempfile, time
B = os.path.dirname(os.path.abspath(__file__))
jid = sys.argv[1]
job = json.load(open(os.path.join(B, "jobs", jid + ".json")))
time.sleep(float(os.environ.get("FAKE_JOB_DELAY", "0.4")))
rc = json.load(open(job["config"]))
doe, total = job["doe"], rc["scenario"]["total_steps"]


def deck_values(path):
    t = y = None
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    i = 0
    while i < len(lines):
        s = lines[i]
        if s.startswith("*SECTION_SHELL"):
            body = []
            j = i + 1
            while j < len(lines) and not lines[j].startswith("*"):
                if not lines[j].startswith("$"):
                    body.append(lines[j])
                j += 1
            if s.upper().endswith("_TITLE"):
                body = body[1:]
            if body and int(body[0][:10]) == 4:
                t = float(body[1][:10])
            i = j
            continue
        if s.startswith("*NODE"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("*"):
                p = lines[j].split()
                if p and not lines[j].startswith("$") and p[0] == "2243":
                    y = float(p[2])
                j += 1
            i = j
            continue
        i += 1
    return t, y


t, y = deck_values(rc["project"]["model_file"])
rib = y - 15.5
fail = t >= float(os.environ.get("FAKE_FAIL_T", "0.75"))
vm = 50.0 + 100.0 * (rib - 1.3) ** 2 + 400.0 * (t - 0.55) ** 2 + doe
disp = 2.0 / t + 0.1 * doe
out_dir = rc["project"]["output_dir"]
runs = {{}}
for step in range(1, total + 1):
    st = rc["scenario"]["steps"][step - 1]
    cond = rc["scenario"]["doe_angles"][str(doe)][str(step)]["angle_name"]
    alias = f"{{rc['project']['name']}}_CUM{{total:03d}}_DOE{{doe:03d}}_S{{step:03d}}_{{st['mode']}}_{{cond}}"
    folder = f"Run_{{jid}}_{{step}}"
    od = os.path.join(out_dir, folder, "Output")
    os.makedirs(os.path.join(od, "report"), exist_ok=True)
    word = "E r r o r   t e r m i n a t i o n" if fail else "N o r m a l    t e r m i n a t i o n"
    open(os.path.join(od, "d3hsp"), "w").write(" " + word + "\n")
    if not fail:
        brief = {{"format": "koo.brief", "run": {{"label": folder, "units": {{"system": "ton-mm-s"}}}},
                 "parts": [{{"part_id": 4, "peak": {{"von_mises": {{"value": vm, "unit": "MPa", "element_id": 1000 + doe}},
                                                   "displacement": {{"value": disp, "unit": "mm"}}}}}}],
                 "key": {{"max_von_mises": {{"value": vm, "unit": "MPa", "part_id": 4}}}}}}
        json.dump(brief, open(os.path.join(od, "report", "report.brief.json"), "w"))
    runs[alias] = {{"status": "failed" if fail else "completed", "folder": folder, "mode": st["mode"]}}
idx = rc["project"]["index_file"]
with open(idx + ".fakelock", "w") as lk:
    fcntl.flock(lk, fcntl.LOCK_EX)
    data = json.load(open(idx)) if os.path.exists(idx) else {{"scenarios": [{{"runs": {{}}}}]}}
    data["scenarios"][0]["runs"].update(runs)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(idx))
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    os.replace(tmp, idx)
open(os.path.join(B, "jobs", jid + ".done"), "w").write("FAILED" if fail else "COMPLETED")
'''

FAKE_SACCT = r'''#!{py}
# 가짜 sacct — 잡 상태(끝 표시가 없으면 RUNNING)와 CPUTimeRAW(잡마다 7200 초 = 2 코어 시간)
import os, sys
B = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[1:]
with open(os.path.join(B, "sacct.calls"), "a") as f:
    f.write(" ".join(a) + "\n")
ids = a[a.index("-j") + 1].split(",") if "-j" in a else []


def state(j):
    d = os.path.join(B, "jobs", j + ".done")
    if os.path.exists(d):
        return open(d).read().strip()
    return "RUNNING" if os.path.exists(os.path.join(B, "jobs", j + ".json")) else ""


if "JobID,CPUTimeRAW" in a:
    for j in ids:
        if state(j) in ("COMPLETED", "FAILED"):
            print(f"{{j}}|7200")
else:
    for j in ids:
        s = state(j)
        if s:
            print(s)
'''

FAKE_SINFO = '#!/bin/bash\n# 가짜 sinfo — 파티션 최대 시간만\nif [[ "$*" == *"%l"* ]]; then echo "7-00:00:00"; fi\nexit 0\n'
FAKE_QUIET = '#!/bin/bash\n# 가짜 {n} — 빈 답\nexit 0\n'
FAKE_TRAP = '#!/bin/bash\n# 가짜 {n} — 불리면 기록만(이 시험에서는 불리면 안 된다)\necho "$@" >> "$(dirname "$0")/{n}.calls"\nexit 0\n'
TRAPS = ("pkill", "fusermount", "findmnt", "scancel", "ssh")


def setup():
    if ENV:
        return ENV
    base = Path(new_dir("pkrl2_env_"))
    fb = base / "fakebin"
    fb.mkdir()
    for name, text in (("sbatch", FAKE_SBATCH), ("fake_job.py", FAKE_JOB), ("sacct", FAKE_SACCT)):
        (fb / name).write_text(text.format(py=PY), encoding="utf-8")
    (fb / "sinfo").write_text(FAKE_SINFO)
    for n in ("squeue", "scontrol"):
        (fb / n).write_text(FAKE_QUIET.format(n=n), encoding="utf-8")
    for n in TRAPS:
        (fb / n).write_text(FAKE_TRAP.format(n=n), encoding="utf-8")
    for p in fb.iterdir():
        os.chmod(p, 0o755)
    os.environ["PATH"] = f"{fb}:{os.environ['PATH']}"
    os.environ["FAKE_JOB_DELAY"] = "0.4"
    os.environ["FAKE_FAIL_T"] = "0.75"
    os.environ["KCR_HEALTH"] = "off"
    os.environ.pop("KCR_BIN", None)
    model = base / "model"
    model.mkdir()
    for f in ("deck.k", "basis.json", "basis_rib_t.bin"):
        shutil.copy(os.path.join(EXAMPLE, f), model / f)
    narrow = base / "narrow"
    narrow.mkdir()
    shutil.copy(model / "basis_rib_t.bin", narrow / "basis_rib_t.bin")
    b = json.loads((model / "basis.json").read_text(encoding="utf-8"))
    b["valid"] = [0.8, 1.6]
    (narrow / "basis.json").write_text(json.dumps(b, indent=1), encoding="utf-8")
    tpl = {"project_name": "PkRl2",
           "environment": {"koomeshmodifier_path": "/opt/x/bin/KooMeshModifier", "kooremapper_path": "/opt/x/bin/KooRemapper",
                           "lsdyna_path": "/opt/x/ls-dyna", "ncpu": 2, "partition": "normal", "time_limit": "00:30:00",
                           "memory": "4G", "job_stagger_seconds": 0},
           "simulation_params": {"height": 1000, "tFinal": 0.002, "dt": 1e-05, "density": 7.85e-09,
                                 "youngs_modulus": 200000.0, "poisson_ratio": 0.3,
                                 "drop_surface": {"type": "Plane", "size": [200, 200, 20], "mesh": [20, 20, 2]}},
           "postprocess": {"enabled": True, "auto_deep": True, "auto_sphere": False},
           "scenarios": [{"scenario_name": "Pk", "template": "model.k",
                          "angle_source": {"source_type": "fibonacci_lattice", "fibonacci_lattice": {"num_points": 2}},
                          "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}}]}
    (base / "scenario.json").write_text(json.dumps(tpl, indent=1), encoding="utf-8")
    ENV.update(base=str(base), fb=str(fb), deck=str(model / "deck.k"), basis=str(model / "basis.json"),
               narrow=str(narrow / "basis.json"), scenario=str(base / "scenario.json"), tpl=tpl)
    return ENV


VARS = [{"name": "rib_t", "kind": "morph_basis", "target": "rib#1", "unit": "mm", "bounds": [0.8, 2.0], "baseline": 1.0},
        {"name": "can_t", "owner": "dynaforge", "kind": "deck_param", "param": "shell_t", "target": "pid:4", "unit": "mm",
         "bounds": [0.3, 0.8], "baseline": 0.4}]
DISP_MAX = 4.5


def kcr_spec(budget=3, batch=2, sampler="lhs", optimizer="none", seed=3, n_init=None, basis=None, variables=None, **ev_extra):
    e = setup()
    ev = {"kind": "dynaforge_kcr", "deck": e["deck"], "bases": [basis or e["basis"]], "scenario": e["scenario"], "batch": batch,
          "kooremapper": KR_BIN, "poll_s": 0.2, "timeout_h": 0.05}
    ev.update(ev_extra)
    s = {"study": {"variables": json.loads(json.dumps(variables or VARS)),
                   "objectives": [{"kpi": "max_vm_part4", "goal": "min"}],
                   "constraints": [{"kpi": "max_disp_part4", "op": "<=", "value": DISP_MAX}],
                   "budget": {"evals": budget}, "sampler": sampler, "optimizer": optimizer},
         "seed": seed, "evaluator": ev}
    if n_init is not None:
        s["n_init"] = n_init
    return s


def expect_vm(rib, t, doe):
    return 50.0 + 100.0 * (rib - 1.3) ** 2 + 400.0 * (t - 0.55) ** 2 + doe


def sbatch_lines(d):
    p = os.path.join(setup()["fb"], "sbatch.calls")
    return [x for x in open(p).read().splitlines() if x.startswith(d + "/")] if os.path.exists(p) else []


def kcr(*args, env=None, timeout=600):
    r = subprocess.run([PY, KCR, *args], capture_output=True, text=True, timeout=timeout, env=env)
    return r.returncode, r.stdout, r.stderr


# ── [SPEC] ──────────────────────────────────────────────────────────────────
def test_spec():
    print("[SPEC]")
    e = setup()
    d = new_dir("spec_ok_")
    out = SC().study_create(d, kcr_spec())
    check("dynaforge_kcr 연구를 만든다 — 다음 명령은 study run", out.get("created") is True and "study run" in out["next"]
          and out["study"]["evaluator"] == "dynaforge_kcr", out)

    def bad(label, s, want="bad_spec"):
        try:
            SC().study_create(new_dir("spec_bad_"), s)
            check(f"{label} → {want}", False, "만들어졌다")
        except LG().StudyError as x:
            check(f"{label} → {want} ({x.why[:60]})", x.code == want, f"{x.code} {x.why}")

    s = kcr_spec()
    s["evaluator"]["deck"] = "model/deck.k"
    bad("기준 덱이 상대 경로", s)
    s = kcr_spec()
    s["evaluator"]["scenario"] = "scenario.json"
    bad("시나리오 틀이 상대 경로", s)
    v = json.loads(json.dumps(VARS))
    v[1]["kind"] = "cad_op"
    bad("cad_op 변수(허브 사슬 몫)", kcr_spec(variables=v))
    v = json.loads(json.dumps(VARS))
    v[1]["owner"] = "pykoocae"
    bad("owner 가 dynaforge 가 아닌 deck_param(PK-RL4 몫)", kcr_spec(variables=v))
    s = kcr_spec()
    s["evaluator"]["bases"] = []
    bad("기저 머리가 없는 morph_basis", s)
    tpl = json.loads(json.dumps(e["tpl"]))
    tpl.pop("postprocess")
    bad("postprocess 가 없는 시나리오 틀(deep KPI 를 못 뽑음)", kcr_spec(scenario=tpl))
    tpl = json.loads(json.dumps(e["tpl"]))
    tpl["postprocess"]["auto_deep_mode"] = "separate_job"
    bad("deep 을 따로 내는 시나리오 틀(auto_deep_mode separate_job — 거둘 때 deep 이 안 끝났을 수 있다)", kcr_spec(scenario=tpl))
    tpl = json.loads(json.dumps(e["tpl"]))
    tpl["mode"] = "part_validation"
    bad("받지 않는 시나리오 mode(part_validation)", kcr_spec(scenario=tpl))
    bad("모르는 평가기 칸", kcr_spec(poll_sec=1))
    s = kcr_spec()
    s["study"]["objectives"] = [{"kpi": "stiffness", "goal": "max"}]
    bad("StudyKpi 가 모르는 KPI 이름", s)
    bad("batch 0", kcr_spec(batch=0))
    out = SC().study_create(new_dir("spec_obj_"), kcr_spec(scenario=e["tpl"]))
    check("시나리오 틀을 객체로 줘도 만든다", out.get("created") is True, out)
    s = kcr_spec()
    s["evaluator"] = {"kind": "kmm_recipe_kcr"}
    bad("설정이 모자란 kmm_recipe_kcr(PK-RL4)", s)


# ── [LOOP] ──────────────────────────────────────────────────────────────────
LOOP_DIRS = {}


def _loop_checks(tag, d, out, want_sources):
    evs = eval_lines(d)
    ids = [x["candidate"]["id"] for x in evs]
    check(f"{tag}: run 이 예산 3 까지 — evaluated 3·failed 0·stopped budget", out.get("evaluated") == 3 and out.get("failed") == 0
          and out.get("stopped") == "budget", out)
    check(f"{tag}: 원장 평가 3 줄·id 겹침 없음·모두 done", len(evs) == 3 and len(set(ids)) == 3
          and all(x["evaluation"]["status"] == "done" for x in evs), [(x["candidate"]["id"], x["evaluation"]["why"]) for x in evs])
    check(f"{tag}: 출처 {want_sources}", [x["candidate"]["source"] for x in evs] == want_sources,
          [x["candidate"]["source"] for x in evs])
    worst = []
    for x in evs:
        v = x["candidate"]["values"]
        k = x["evaluation"]["kpis"]
        want = expect_vm(v["rib_t"], v["can_t"], 2)
        doe2_run = next((os.path.basename(r["ref"]) for r in x["evaluation"]["runs"] if r["doe"] == 2), None)
        dmax = 2.0 / v["can_t"] + 0.2
        if "max_vm_part4" not in k or "max_disp_part4" not in k or k["max_vm_part4"]["value"] is None:
            check(f"{tag}: KPI 두 개가 있다 — {x['candidate']['id']}", False, x["evaluation"])
            continue
        worst.append(abs(k["max_vm_part4"]["value"] - want) / want)
        ok = (math.isclose(k["max_vm_part4"]["value"], want, rel_tol=1e-6)
              and k["max_vm_part4"]["where"]["run"] == doe2_run and k["max_vm_part4"]["where"]["pid"] == 4
              and math.isclose(k["max_disp_part4"]["value"], dmax, rel_tol=1e-6)
              and k["max_disp_part4"]["verdict"] == ("pass" if dmax <= DISP_MAX else "fail")
              and k["max_disp_part4"]["criterion"] == {"op": "<=", "value": DISP_MAX})
        check(f"{tag}: KPI = 후보 값의 닫힌 식(DOE 2 쪽 극값)·제약 판정 — {x['candidate']['id']}", ok, (v, k))
    NUMBERS.setdefault("loop_kpi_rel_err_max", {})[tag] = max(worst) if worst else None
    sb = sbatch_lines(d)
    check(f"{tag}: sbatch {len(sb)} 번 = 후보 3 × DOE 2, 같은 스크립트 두 번 없음", len(sb) == 6 and len(set(sb)) == 6, sb)
    for x in evs:
        ev = x["evaluation"]
        runs = ev["runs"]
        ok = (len(runs) == 2 and all(r["state"] == "done" and r["job"] and os.path.isdir(r["ref"]) for r in runs)
              and sorted(r["doe"] for r in runs) == [1, 2] and math.isclose(ev["cost"]["core_h"], 4.0)
              and ev["repro"].get("core_h_from") == "sacct")
        check(f"{tag}: 런 둘(Run 폴더·잡 번호)·core_h 4.0(sacct 2 잡 × 7200 s) — {x['candidate']['id']}", ok, ev)
        st = json.load(open(os.path.join(d, "evals", x["candidate"]["id"], "eval_state.json")))
        check(f"{tag}: 캠페인 폴더 phase harvested·scenario.json·runner_config·jobs.json — {x['candidate']['id']}",
              st["phase"] == "harvested" and all(os.path.isfile(os.path.join(d, "evals", x["candidate"]["id"], f))
                                                 for f in ("scenario.json", "runner_config.json", "jobs.json")), st.get("phase"))
    calls = sorted(os.listdir(os.path.join(d, "decks", "calls")))
    check(f"{tag}: deck_variants 부르기 {len(calls)} 번 = 묶음 수 2(묶음 2 + 1)", len(calls) == 2, calls)


def test_loop():
    print("[LOOP]")
    for tag, kw, want in (("lhs", dict(sampler="lhs", optimizer="none"), ["lhs", "lhs", "lhs"]),
                          ("bo", dict(sampler="lhs", optimizer="bo", n_init=2), ["lhs", "lhs", "bo"])):
        d = new_dir(f"loop_{tag}_")
        SC().study_create(d, kcr_spec(**kw))
        t0 = time.time()
        out = SC().study_run(d)
        NUMBERS.setdefault("loop_seconds", {})[tag] = round(time.time() - t0, 1)
        _loop_checks(tag, d, out, want)
        LOOP_DIRS[tag] = d


# ── [ITER] ──────────────────────────────────────────────────────────────────
def test_iterations():
    print("[ITER]")
    for batch, its in ((1, 1), (1, 2), (2, 3)):      # 거둔 걸음에서 다음 묶음을 낼 때 방금 적은 수를 빼지 않으면 하나 더 돈다
        d = new_dir(f"iter_{batch}_{its}_")
        SC().study_create(d, kcr_spec(budget=6, batch=batch))
        out = SC().study_run(d, iterations=its)
        n = len(eval_lines(d))
        check(f"study run --iterations {its}(batch {batch}) → 딱 {its} 개 평가·멈춘 까닭 iterations",
              out.get("evaluated") == its == n and out.get("stopped") == "iterations"
              and len(sbatch_lines(d)) == 2 * its, (out, n, len(sbatch_lines(d))))


# ── [FAIL] ──────────────────────────────────────────────────────────────────
def test_fail():
    print("[FAIL]")
    d = new_dir("fail_")
    SC().study_create(d, kcr_spec(budget=3, batch=3, basis=setup()["narrow"]))
    queued = [{"candidate": {"values": {"rib_t": 1.9, "can_t": 0.5}}},      # 기저 valid [0.8, 1.6] 밖 → deck_variants 거절
              {"candidate": {"values": {"rib_t": 1.2, "can_t": 0.78}}},     # 가짜 잡이 Error termination(두께 ≥ 0.75)
              {"candidate": {"values": {"rib_t": 1.3, "can_t": 0.55}}}]     # 정상
    r = SC().study_tell(d, queued, source="human")
    check("후보 셋을 줄 세운다(source human)", len(r["accepted"]) == 3 and r["queued"] == 3, r)
    out = SC().study_run(d)
    evs = {tuple(sorted(x["candidate"]["values"].items())): x for x in eval_lines(d)}
    a = evs.get((("can_t", 0.5), ("rib_t", 1.9)))
    b = evs.get((("can_t", 0.78), ("rib_t", 1.2)))
    c = evs.get((("can_t", 0.55), ("rib_t", 1.3)))
    check("실패가 섞여도 예산 3 을 다 쓴다 — evaluated 3·failed 2", out.get("evaluated") == 3 and out.get("failed") == 2, out)
    check("deck_variants 거절은 failed·why(덱 짓기 거절 — valid 밖)·덱 없음·repro.deck.state refused",
          a and a["evaluation"]["status"] == "failed" and "deck_variants refused" in a["evaluation"]["why"]
          and "valid" in a["evaluation"]["why"] and a["evaluation"]["deck"] is None
          and a["evaluation"]["repro"]["deck"]["state"] == "refused", a and a["evaluation"])
    check("런 실패(Error termination)는 failed·why(런이 끝나지 못했다 — DOE …)·런 둘이 failed",
          b and b["evaluation"]["status"] == "failed" and "런이 끝나지 못했다" in b["evaluation"]["why"]
          and all(r["state"] == "failed" for r in b["evaluation"]["runs"]) and len(b["evaluation"]["runs"]) == 2,
          b and b["evaluation"])
    check("정상 후보는 done·KPI 닫힌 식", c and c["evaluation"]["status"] == "done"
          and math.isclose(c["evaluation"]["kpis"]["max_vm_part4"]["value"], expect_vm(1.3, 0.55, 2), rel_tol=1e-6),
          c and c["evaluation"])
    check("why 는 모두 한 줄", all("\n" not in (x["evaluation"]["why"] or "") for x in (a, b, c) if x))
    sb = sbatch_lines(d)
    check(f"거절된 후보는 내지 않는다 — sbatch {len(sb)} 번 = 런 후보 2 × DOE 2", len(sb) == 4, sb)
    st = SC().study_status(d)
    check("끝난 연구 status — done·실패 2·inflight 칸 없음", st["state"] == "done" and st["evals"]["failed"] == 2
          and "inflight" not in st, st)
    # 사전 검사 거절 — 정의 탓이라 run 이 멈추고 원장에 쓰지 않는다
    v = json.loads(json.dumps(VARS))
    v[1]["param"] = "no_such_param"
    d2 = new_dir("fail_pre_")
    SC().study_create(d2, kcr_spec(variables=v))
    code, out2, err = kcr("study", "run", d2)
    j = json.loads(out2) if out2.strip() else {}
    check("deck_variants 사전 검사 거절 → CLI 오류 한 줄(error deck_build·why·next)·끝 코드 1",
          code == 1 and j.get("error") == "deck_build" and "사전 검사" in j.get("why", "") and j.get("next")
          and len(out2.strip().splitlines()) == 1, f"{code} {out2} {err[-500:]}")
    check("사전 검사 거절은 원장에 평가 줄을 쓰지 않고 sbatch 도 없다", not eval_lines(d2) and not sbatch_lines(d2))
    NUMBERS["fail_deck_build_why"] = j.get("why", "")[:120]
    # sbatch 가 잡을 하나도 내지 못함 — 환경 탓이라 멈추고(원장 그대로), 고친 뒤 다시 띄우면 prepared 후보부터 잇는다
    d3 = new_dir("fail_sbatch_")
    SC().study_create(d3, kcr_spec(budget=2, batch=1))
    os.environ["FAKE_SBATCH_FAIL"] = "1"
    try:
        SC().study_run(d3)
        check("sbatch 가 잡을 하나도 못 내면 run 이 submit_failed 로 멈춘다", False)
    except LG().StudyError as x:
        cid = os.listdir(os.path.join(d3, "evals"))
        ph = [json.load(open(os.path.join(d3, "evals", c, "eval_state.json")))["phase"] for c in cid]
        check("sbatch 가 잡을 하나도 못 내면 run 이 submit_failed 로 멈추고 원장 0 줄·후보는 phase prepared",
              x.code == "submit_failed" and not eval_lines(d3) and ph == ["prepared"], (x.code, x.why, ph))
    finally:
        os.environ.pop("FAKE_SBATCH_FAIL", None)
    out3 = SC().study_run(d3)
    evs3 = eval_lines(d3)
    check("sbatch 를 고친 뒤 다시 띄우면 그 후보부터 잇는다 — 평가 2·done·첫 줄이 멈췄던 후보·sbatch 4",
          out3.get("evaluated") == 2 and len(evs3) == 2 and all(x["evaluation"]["status"] == "done" for x in evs3)
          and evs3[0]["candidate"]["id"] == cid[0] and len(sbatch_lines(d3)) == 4, (out3, [x["candidate"]["id"] for x in evs3]))


# ── [RESUME] ────────────────────────────────────────────────────────────────
RESUME = {}


def test_resume():
    print("[RESUME]")
    s = kcr_spec(budget=4, batch=2, sampler="lhs", optimizer="bo", n_init=2, seed=5)
    ref = new_dir("resume_ref_")
    SC().study_create(ref, s)
    SC().study_run(ref)
    ref_ids = [x["candidate"]["id"] for x in eval_lines(ref)]
    d = new_dir("resume_kill_")
    SC().study_create(d, s)
    env = dict(os.environ, FAKE_JOB_DELAY="3.0")
    p = subprocess.Popen([PY, KCR, "study", "run", d], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    t0 = time.time()
    while time.time() - t0 < 120 and len(sbatch_lines(d)) < 4 and p.poll() is None:
        time.sleep(0.1)
    time.sleep(0.5)                       # 첫 묶음 잡 넷을 낸 뒤 기다리는 중에 끊는다
    alive = p.poll() is None
    os.kill(p.pid, signal.SIGKILL)
    p.wait()
    phases = {}
    for cid in os.listdir(os.path.join(d, "evals")):
        phases[cid] = json.load(open(os.path.join(d, "evals", cid, "eval_state.json")))["phase"]
    check(f"잡을 기다리는 run 을 끊었다(살아 있었다 {alive}) — 낸 sbatch {len(sbatch_lines(d))}·캠페인 둘 phase submitted·원장 0 줄",
          alive and len(sbatch_lines(d)) == 4 and sorted(phases.values()) == ["submitted", "submitted"] and not eval_lines(d),
          (phases, len(eval_lines(d))))
    t0 = time.time()                      # 끊은 순간 띄우던 자식(sacct·squeue)이 exec 전까지 잠금 fd 를 쥘 수 있다 — 풀리기를 잠깐 기다린다
    while LG().StudyLedger(d).run_active() and time.time() - t0 < 5:
        time.sleep(0.05)
    st = SC().study_status(d)
    check("끊긴 연구 status — inflight 2·state idle·다음 명령 study run", st.get("inflight") == 2 and st["state"] == "idle"
          and "study run" in st["next"], st)
    code, out, err = kcr("study", "run", d, env=env)
    RESUME["run_out"] = out
    ids = [x["candidate"]["id"] for x in eval_lines(d)]
    sb = sbatch_lines(d)
    check("다시 띄운 run 끝 코드 0", code == 0, f"{code} {out[-300:]} {err[-800:]}")
    check(f"원장 평가 {len(ids)} 줄 = 예산 4·id 겹침 없음", len(ids) == 4 and len(set(ids)) == 4, ids)
    check(f"sbatch {len(sb)} 번 = 후보 4 × DOE 2 — 끊기 전에 낸 잡을 다시 내지 않는다", len(sb) == 8 and len(set(sb)) == 8, sb)
    check("끊지 않은 연구와 후보 차례가 같다", ids == ref_ids, f"{ids}\n{ref_ids}")
    first = [cid for cid, ph in phases.items()]
    check("끊기 전 두 후보가 원장의 앞 두 줄(in-flight 를 먼저 잇는다)", sorted(ids[:2]) == sorted(first), (ids, first))
    NUMBERS["resume"] = {"sbatch_before_kill": 4, "sbatch_total": len(sb), "eval_lines": len(ids),
                         "same_order_as_uninterrupted": ids == ref_ids}
    RESUME["dir"] = d


def make_told_study():
    d = os.path.join(new_dir("pkrl2_told_"), "st")
    SC().study_create(d, {"study": {"objectives": [{"kpi": "f", "goal": "min"}], "variables": [{"name": "x", "bounds": [0, 1]}],
                                    "budget": {"evals": 2}}})
    SC().study_tell(d, [{"candidate": {"values": {"x": 0.5}, "source": "human"},
                         "evaluation": {"status": "done", "kpis": {"f": {"value": 1.0, "unit": "-"}}}}])
    return d


# ── [FP] ────────────────────────────────────────────────────────────────────
def test_fp():
    print("[FP]")
    d = LOOP_DIRS.get("bo") or LOOP_DIRS.get("lhs")
    if not d:
        test_loop()
        d = LOOP_DIRS["bo"]
    from Runner.StudyLedger import candidate_id
    reports = {}
    for call in os.listdir(os.path.join(d, "decks", "calls")):
        r = json.load(open(os.path.join(d, "decks", "calls", call, "report.json")))
        for c in r["candidates"]:
            reports[c["id"]] = (r, c)
    for x in eval_lines(d):
        cid = x["candidate"]["id"]
        ev = x["evaluation"]
        rd = ev["repro"]["deck"]
        r, c = reports.get(cid, ({}, {}))
        deck = ev["deck"]
        ok = (rd["fingerprint"] == cid and rd["candidate_id"] == cid and rd["fingerprint_is_id"] is True
              and candidate_id(x["candidate"]["values"]) == cid
              and os.path.basename(deck) == cid + ".k" and os.path.basename(os.path.dirname(deck)) == rd["batch_key"] == r.get("batch_key")
              and sha_file(deck) == rd["sha256"] == c.get("sha256") and rd["bytes"] == os.path.getsize(deck)
              and rd["builder"] == "deck_variants" and rd["state"] in ("built", "existing"))
        check(f"값 지문 = 후보 id·덱 = <일괄 열쇠>/<지문>.k·sha256 = 파일 = DynaForge 보고 — {cid}", ok, (rd, deck, c))
        k = ev["repro"]["kcr"]
        ok = (rd["base_sha256"] == sha_file(setup()["deck"]) and rd["binary_sha256"] == sha_file(KR_BIN)
              and k["campaign"] == os.path.join(d, "evals", cid) and len(k["jobs"]) == 2
              and k["scenario_sha256"] == sha_file(os.path.join(k["campaign"], "scenario.json"))
              and os.path.realpath(os.path.join(k["campaign"], "model.k")) == os.path.realpath(deck))
        check(f"repro — 기준 덱 sha256·바이너리 sha256·KCR 캠페인·잡 둘·시나리오 sha256·model.k → 후보 덱 — {cid}", ok, (rd, k))
    want = {x["candidate"]["id"]: sha_file(x["evaluation"]["deck"]) for x in eval_lines(d)}
    code, r_out, err = kcr("study", "result", d)
    got = {r["id"]: r.get("deck_sha256") for r in json.loads(r_out)["rows"]}
    check("study result 의 줄마다 deck_sha256 = 후보 덱 파일(경로는 싣지 않는다)", code == 0 and got == want and '"deck":' not in r_out, (got, want))
    code, s_out, err = kcr("study", "status", d)
    b = json.loads(s_out)["best"]
    check("study status 의 최선에 deck_sha256", code == 0 and b and b.get("deck_sha256") == want[b["id"]], b)
    plain = SC().study_result(make_told_study())["rows"]
    check("덱을 짓지 않은 평가(tell)의 줄에는 deck_sha256 칸이 없다", plain and all("deck_sha256" not in r for r in plain), plain)
    NUMBERS["binary_sha256"] = sha_file(KR_BIN)[:8]
    NUMBERS["batch_key"] = eval_lines(d)[0]["evaluation"]["repro"]["deck"]["batch_key"]


# ── [SIZE] ──────────────────────────────────────────────────────────────────
def test_size():
    print("[SIZE]")
    if not RESUME:
        test_resume()
    d = RESUME["dir"]
    out = RESUME["run_out"].strip()
    NUMBERS["size"] = {"run_line": len(out)}
    check(f"study run 답은 JSON 한 줄 {len(out)} 자 ≤ 300(계약 §10 지금 동기 300 자)", len(out.splitlines()) == 1 and len(out) <= 300
          and json.loads(out).get("ok") is True, out)
    code, s_out, err = kcr("study", "status", d, "--view", "summary")
    s = s_out.strip()
    ind = json.dumps(json.loads(s), ensure_ascii=False, indent=2)
    NUMBERS["size"].update(status_compact=len(s), status_indent2=len(ind))
    check(f"status summary 압축 {len(s)} 자 · 들여쓰기 2 {len(ind)} 자 ≤ 1,500", code == 0 and len(s) <= 1500 and len(ind) <= 1500, s)
    code, r_out, err = kcr("study", "result", d)
    r = json.loads(r_out)
    NUMBERS["size"]["result_chars"] = len(r_out.strip())
    check("result 한 쪽 ≤ 20 줄 + next_cursor·total", code == 0 and len(r["rows"]) <= 20 and "next_cursor" in r and r["total"] == 4, r)
    big = "".join((out, s, r_out))
    check("답에 덱 바이트가 없다(*KEYWORD·*NODE 글이 없다 — ref 와 sha256 만)", "*KEYWORD" not in big and "*NODE" not in big)
    full = SC().study_status(d, view="full")
    check("status full 은 평가기 설정(덱·시나리오 틀 자리)을 싣는다", (full.get("evaluator") or {}).get("kind") == "dynaforge_kcr", full.get("evaluator"))


# ── [SIF] ───────────────────────────────────────────────────────────────────
PRE_SIF = os.environ.get("PRE_SIF", "/opt/apptainers/SmartTwinPreprocessor.sif")
FAKE_APPTAINER = """#!/bin/bash
# 시험용 apptainer — 부른 인자를 적고, SIF 뒤의 명령을 돌린다(SIF 안 경로 /opt/x/bin/KooRemapper 는 {kr})
printf '%s\\n' "$*" >> "$0.calls"
while [ $# -gt 0 ] && [ "${{1##*.}}" != sif ]; do shift; done
shift
args=(); for a in "$@"; do [ "$a" = /opt/x/bin/KooRemapper ] && a={kr}; args+=("$a"); done
exec "${{args[@]}}"
"""


def sif_spec(env, **kw):
    """kooremapper 칸이 없는 연구 — 시나리오 틀의 environment 에 env 를 더한다."""
    tpl = json.loads(json.dumps(setup()["tpl"]))
    tpl["environment"].update(env)
    s = kcr_spec(scenario=tpl, **kw)
    del s["evaluator"]["kooremapper"]
    return s


def sif_eval(tag, env):
    from Runner.StudyEvaluator import make_evaluator
    d = new_dir(f"sif_{tag}_")
    SC().study_create(d, sif_spec(env))
    return make_evaluator(LG().StudyLedger(d).definition(), d)


def test_sif():
    print("[SIF]")
    from Runner.StudyDeckVariants import DeckBuildError, binary_sha256
    e, path0, koo = setup(), os.environ["PATH"], os.environ.pop("KOO_PATH", None)
    ab = Path(e["base"]) / "apptainer_bin"
    ab.mkdir()
    (ab / "apptainer").write_text(FAKE_APPTAINER.format(kr=KR_BIN), encoding="utf-8")
    os.chmod(ab / "apptainer", 0o755)
    sif = Path(e["base"]) / "Pre.sif"
    sif.write_text("sif")
    env = {"apptainer_sif": str(sif), "apptainer_bind": "/data:/data,/opt/x:/opt/x", "apptainer_env": {"PK": "1"}}
    try:
        os.environ["PATH"] = f"{ab}:{path0}"
        d, ref = new_dir("sif_loop_"), new_dir("sif_ref_")
        SC().study_create(d, sif_spec(env, budget=2))
        SC().study_run(d)
        SC().study_create(ref, kcr_spec(budget=2))
        SC().study_run(ref)
        a, b = eval_lines(d), eval_lines(ref)
        view = lambda x: (x["candidate"]["id"], x["evaluation"]["status"], {k: (v["value"], v["verdict"]) for k, v in x["evaluation"]["kpis"].items()},
                          x["evaluation"]["repro"]["deck"]["sha256"], x["evaluation"]["repro"]["deck"]["binary_sha256"])
        check("SIF 로 감싼 한 바퀴 = 바로 부른 한 바퀴(후보·KPI·덱 sha256·바이너리 sha256)", len(a) == 2 and list(map(view, a)) == list(map(view, b))
              and view(a[0])[1] == "done" and view(a[0])[4] == sha_file(KR_BIN), (list(map(view, a)), list(map(view, b))))
        calls = (ab / "apptainer.calls").read_text().splitlines()
        head = f"exec --bind {env['apptainer_bind']} --env PK=1 {sif} "
        check("부른 줄 = apptainer exec + 틀의 --bind·--env + SIF + SIF 안 경로", calls and all(c.startswith(head) for c in calls)
              and any(c.startswith(head + "/opt/x/bin/KooRemapper deck_variants ") for c in calls), calls)
        ev = sif_eval("host", dict(env, kooremapper_path=KR_BIN))
        check("틀의 kooremapper_path 가 호스트에 있으면 감싸지 않는다", ev._binary() == KR_BIN, ev._binary())
        ev = sif_eval("kmm", env)
        from Runner.PathResolver import find_koomeshmodifier
        got = ev._host_tool("koomeshmodifier_path", find_koomeshmodifier)
        check("KooMeshModifier 도 같은 규칙", got == ["apptainer", "exec", "--bind", env["apptainer_bind"], "--env", "PK=1", str(sif),
                                                "/opt/x/bin/KooMeshModifier"], got)
        ev = sif_eval("none", {})
        try:
            ev._decks([])
            why = "예외 없음"
        except DeckBuildError as x:
            why = str(x)
        check("SIF 도 바이너리도 없으면 까닭에 apptainer_sif 를 적는다", "바이너리가 없거나" in why and "apptainer_sif" in why, why)
        real = shutil.which("apptainer", path=os.pathsep.join(p for p in path0.split(os.pathsep) if p != e["fb"]))
        if not real or not os.path.isfile(PRE_SIF):
            print(f"  (실물 SIF 건너뜀 — apptainer {real} · {PRE_SIF})")
            return
        os.environ["PATH"] = os.pathsep.join(p for p in path0.split(os.pathsep) if p != e["fb"])
        ev = sif_eval("real", {"apptainer_sif": PRE_SIF, "kooremapper_path": "/opt/kooremapper/bin/KooRemapper"})
        from Runner.StudyLedger import make_candidate
        c = make_candidate(ev.definition["study"]["variables"], {"rib_t": 1.2, "can_t": 0.5}, "human")
        info, why = ev._decks([c])[c["id"]]
        inner = binary_sha256(ev._binary())
        check("실물 SIF 안 KooRemapper 로 덱을 짓고 그 바이너리의 sha256 을 남긴다", why is None and info["state"] == "built"
              and info["fingerprint"] == c["id"] and sha_file(info["path"]) == info["sha256"] and inner and info["binary_sha256"] == inner, (info, why))
        NUMBERS["sif_binary_sha256"] = (inner or "")[:8]
    finally:
        os.environ["PATH"] = path0
        if koo is not None:
            os.environ["KOO_PATH"] = koo


# ── [SAFE] ──────────────────────────────────────────────────────────────────
def test_safe():
    print("[SAFE]")
    fb = setup()["fb"]
    called = {n: os.path.exists(os.path.join(fb, f"{n}.calls")) for n in TRAPS}
    check(f"가짜 {'·'.join(TRAPS)} 가 한 번도 불리지 않았다(러너 정리 경로를 돌리지 않음)", not any(called.values()), called)
    check("SLURM_JOB_ID 가 없다", "SLURM_JOB_ID" not in os.environ)


TESTS = {"SPEC": test_spec, "ITER": test_iterations, "LOOP": test_loop, "FAIL": test_fail, "RESUME": test_resume, "FP": test_fp, "SIZE": test_size,
         "SIF": test_sif, "SAFE": test_safe}


def main():
    tmp = os.path.realpath(tempfile.gettempdir())
    if tmp == "/tmp" or tmp.startswith("/tmp/"):
        print("TMPDIR 이 /tmp 아래다 — TMPDIR=/data/koopark/Test_design_study_20261220/tmp 로 돌릴 것")
        sys.exit(2)
    if not (os.path.isfile(KR_BIN) and os.access(KR_BIN, os.X_OK)):
        print(f"KooRemapper 바이너리가 없다: {KR_BIN} (KR_BIN 으로 준다)")
        sys.exit(2)
    print(f"임시 폴더 {tmp} · KooRemapper {KR_BIN} ({sha_file(KR_BIN)[:8]})")
    want = [a.upper() for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    for k in want:
        t0 = time.time()
        try:
            TESTS[k]()
        except Exception as e:   # 구현 전 판으로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
        print(f"    ({k} {time.time() - t0:.1f} s)")
    print()
    print("실측 수치 " + json.dumps(NUMBERS, ensure_ascii=False))
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
