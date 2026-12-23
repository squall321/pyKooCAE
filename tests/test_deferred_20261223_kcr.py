# 12-23 미룬 일 묶음 T1(KooChainRun — A232·A260·A262·A259)을 가짜 Slurm·apptainer·KMM 으로 실제 명령줄까지 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_deferred_20261223/t1/tmp venv312/bin/python tests/test_deferred_20261223_kcr.py [A232 …]
      (인자를 주면 그 항목만. 실제 sbatch·srun·mpirun·LS-DYNA 는 부르지 않는다 — PATH 앞에 둔 가짜 실행 파일이 받은 인자·스크립트를
       적는다. pkill·fusermount 도 가짜, SLURM_JOB_ID 는 지우고 시작한다 — 헤드에서 러너 정리 길은 돌지 않는다)
      D23_ROOT=<다른 나무> : 그 나무의 KooChainRun·Runner 로 돈다(고치기 전 나무에서 FAIL 이 나는지 보는 용도)
      D23_BASE=<고치기 전 나무> : 키를 주지 않은 산출의 바이트를 견줄 나무(기본 /data/koopark/Test_deferred_20261223/t1/base =
      ba27f3fe). 없으면 그 견줌만 건너뛴다

  [A232] submit --mode large-scale 이 --time-limit 을 받고도 쓰지 않았다(배열 --time 은 늘 environment.timeout) → 준 값이 단계 배열의
         #SBATCH --time 으로 들어간다. 판정: 가짜 sbatch 가 받은 스크립트의 --time, 종료 시간 표 배율·파티션 최대, 못 낸 단계를 rerun 이
         같은 값으로 내는지, 주지 않으면 sbatch 인자·스크립트·화면이 고치기 전과 같다
  [A260] drop_weight_impact run.sh 의 LS-DYNA 줄이 'apptainer exec <sif> <solver_command>' 라 environment.lsdyna_apptainer_env(라이선스
         env)·shm_btl·lsdyna_apptainer_bind 가 걸리지 않았다 → 누적 러너와 같은 도우미(ApptainerWrapper.exec_options)로 넣는다. 판정:
         prepare 가 만든 run.sh 를 bash 로 돌려 가짜 apptainer 가 받은 인자(누적 러너가 부른 --bind·--env 와 같다, 빈칸·$·따옴표가 든
         값도 그대로), 사용자 OMPI_MCA_btl 이 이긴다, sif_path 가 없으면 ⚠️, 진짜 LS-DYNA SIF 가 있으면 컨테이너 안 OMPI_MCA_btl 값
         (LS-DYNA 는 돌리지 않는다 — printenv), 키가 없으면 prepare 가 쓴 파일·화면이 고치기 전과 같다. 누적 러너의 실행 줄은 도우미를
         떼어낸 뒤에도 그대로(고치기 전 나무와 견줌)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = Path(os.environ.get("D23_ROOT") or ROOT).resolve()   # 시험할 나무 (기본 = 이 파일이 든 나무)
BASE = Path(os.environ.get("D23_BASE") or "/data/koopark/Test_deferred_20261223/t1/base")
PY = str(ROOT / "venv312" / "bin" / "python")

os.environ.pop("SLURM_JOB_ID", None)
if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_deferred_20261223/t1/tmp")
    sys.exit(2)
SESSION = Path(os.path.realpath(tempfile.mkdtemp(prefix="d23_")))
FAILS = []


def check(name, cond, detail=""):
    print("  %-110s %s" % (name[:110], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1500]))


def new_dir(tag):
    return Path(tempfile.mkdtemp(prefix=f"{tag}_", dir=SESSION))


# ── 가짜 실행 파일 — 이름과 받은 인자를 한 줄(JSON)로 $D23_LOG/calls.jsonl 에 적는다 ─────────────────────────────
FAKE_EXE = r'''#!{py}
import json, os, shutil, sys
name, args, log = os.path.basename(sys.argv[0]), sys.argv[1:], os.environ["D23_LOG"]
with open(os.path.join(log, "calls.jsonl"), "a") as f:
    f.write(json.dumps([name] + args, ensure_ascii=False) + "\n")
if name == "sbatch":
    n = len([x for x in os.listdir(log) if x.startswith("sbatch_")]) + 1
    shutil.copy2(args[-1], os.path.join(log, f"sbatch_{{n:03d}}.sh"))
    if str(n) in os.environ.get("D23_SBATCH_FAIL", "").split(","):
        sys.exit("sbatch: error: 가짜 실패")
    jid = int(os.environ.get("D23_FIRST_JOB", "1001")) + n - 1
    print(jid if "--parsable" in args else f"Submitted batch job {{jid}}")
elif name == "sinfo" and "%l" in args:
    print(os.environ.get("D23_PART_MAX", "7-00:00:00"))
elif name == "sacct" and "--format=JobID,State" in args:
    ids = args[args.index("-j") + 1].split(",")
    print("".join(f"{{j}}|{{s}}\n" for j, s in json.loads(os.environ.get("D23_SACCT", "{{}}")).items() if j.split("_")[0] in ids), end="")
elif name == "scontrol" and args[:2] == ["show", "hostnames"]:
    print("\n".join(os.environ.get("D23_HOSTS", "node001,node002").split(",")))
'''
FAKE = SESSION / "fake_bin"
FAKE.mkdir()
for _n in ("sbatch", "sinfo", "scontrol", "sacct", "squeue", "scancel", "pkill", "fusermount", "findmnt", "apptainer", "ls-dyna", "srun",
           "mpirun"):
    (FAKE / _n).write_text(FAKE_EXE.format(py=PY), encoding="utf-8")
    os.chmod(FAKE / _n, 0o755)


def run(cmd, cwd, log, timeout=600, **environ):
    """가짜 실행 파일을 PATH 앞에 두고 cmd → CompletedProcess(출력·오류 합침)."""
    env = dict(os.environ, PATH=f"{FAKE}:{os.environ['PATH']}", D23_LOG=str(log), PYTHONDONTWRITEBYTECODE="1", KCR_HEALTH="off",
               **{k: str(v) for k, v in environ.items()})
    env.pop("SLURM_JOB_ID", None)
    env = {k: v for k, v in env.items() if v != "<지움>"}
    return subprocess.run([str(c) for c in cmd], cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          encoding="utf-8", errors="replace", env=env, timeout=timeout)


def calls(log, name=None):
    p = Path(log, "calls.jsonl")
    out = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []
    return [c for c in out if name is None or c[0] == name]


def sent(log):
    """가짜 sbatch 가 받은 스크립트 글 — 낸 차례대로."""
    return [p.read_text(encoding="utf-8") for p in sorted(Path(log).glob("sbatch_*.sh"))]


def directives(script):
    """#SBATCH 줄 → {키: 값}."""
    return dict(re.findall(r"^#SBATCH --([a-z-]+)=(\S+)", script, re.M))


def kcr(tree, args, cwd, log, **environ):
    return run([PY, Path(tree) / "KooChainRun", *args], cwd, log, **environ)


NODE = lambda nid, x, y, z: f"{nid:>8}{x:>16.6f}{y:>16.6f}{z:>16.6f}\n"  # noqa: E731
MODEL = ("*KEYWORD\n*NODE\n" + "".join(NODE(i + 1, *xyz) for i, xyz in enumerate(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]))
    + "*PART\nbox\n" + f"{1:>10}{1:>10}{1:>10}\n" + "*SECTION_SOLID\n" + f"{1:>10}{1:>10}\n"
    + "*MAT_ELASTIC\n" + f"{1:>10}{'7.85E-09':>10}{'210000.0':>10}{'0.3':>10}\n"
    + "*ELEMENT_SOLID\n" + "".join(f"{v:>8}" for v in (1, 1, 1, 2, 3, 4, 5, 6, 7, 8)) + "\n*END\n")
DROP_SIM = {"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 7.85e-09, "youngs_modulus": 210000.0, "poisson_ratio": 0.3,
            "drop_surface": {"type": "Plane", "size": [60, 60, 5], "mesh": [6, 6, 1]}}


def drop_campaign(d, steps=1, angles=2, env=None, rc_edit=None):
    """DROP × steps · 각도 angles(DOE 수) 시나리오를 KooChainRun prepare(시험 나무)로 → (폴더, runner_config 경로)."""
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    (d / "model.k").write_text(MODEL)
    user = {"project_name": "D23", "base_dir": str(d), "simulation_params": dict(DROP_SIM),
            "environment": {"koomeshmodifier_path": "/opt/x/bin/KooMeshModifier", "lsdyna_path": "/opt/x/ls-dyna", "ncpu": 4,
                            "apptainer_tmpdir": str(d / "apptmp"), **(env or {})},
            "scenarios": [{"scenario_name": "SA", "template": "model.k",
                           "angle_source": {"source_type": "explicit", "explicit": {"angles": [
                               {"name": f"A{i}", "roll": 5 * i, "pitch": 10, "yaw": 0} for i in range(angles)]}},
                           "cumulative": {"num_steps": steps, "mode_sequence": ["DROP"] * steps}}]}
    (d / "scenario.json").write_text(json.dumps(user, ensure_ascii=False, indent=1), encoding="utf-8")
    p = kcr(CODE, ["prepare", "scenario.json"], d, new_dir("log"))
    rcp = d / "runner_config.json"
    if not rcp.exists():
        raise RuntimeError(f"prepare 실패 rc {p.returncode}\n{p.stdout[-1500:]}")
    if rc_edit:
        rc = json.loads(rcp.read_text(encoding="utf-8"))
        rc_edit(rc)
        rcp.write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    return d, rcp


def same_as_base(label, make):
    """make(나무, 폴더) → 글. 시험 나무와 고치기 전 나무의 글이 같은가(폴더 이름·나무 경로는 자리표). 고치기 전 나무가 없으면 건너뛴다."""
    if not (BASE / "KooChainRun").exists():
        print(f"  (고치기 전 나무 {BASE} 가 없어 건너뛴다: {label})")
        return
    got = []
    for tree in (CODE, BASE):
        d = new_dir("cmp")
        got.append(make(tree, d).replace(str(d), "<D>").replace(str(tree), "<TREE>"))
    a, b = (re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?", "<T>", g) for g in got)
    diff = [x for x in zip(a.splitlines(), b.splitlines()) if x[0] != x[1]][:6]
    check(f"[바이트] {label}", a == b and len(a) > 200, f"길이 {len(a)}·{len(b)} {diff}")


# ══ [A232] large-scale --time-limit ═════════════════════════════════════════════════════════════
def ls_submit(tree, d, rcp, *extra, **environ):
    """submit --mode large-scale(노드 2 × 노드당 3) → (끝난 프로세스, 가짜 기록 폴더)."""
    log = new_dir("log")
    return kcr(tree, ["submit", rcp, "--mode", "large-scale", "--nodes", "2", "--jobs-per-node", "3", "--data-root", d / "data",
                      *extra], d, log, **environ), log


def times(log):
    return [directives(s).get("time") for s in sent(log)]


def test_a232():
    print("[A232] submit --mode large-scale --time-limit T → 단계 배열의 #SBATCH --time=T")
    d, rcp = drop_campaign(new_dir("a232"), steps=2, env={"timeout": 5400})
    p, log = ls_submit(CODE, d, rcp, "--time-limit", "10:00:00")
    check("(1) --time-limit 10:00:00 → 가짜 sbatch 가 받은 두 단계 스크립트의 --time 이 10:00:00 (environment.timeout 5400 초를 이긴다)",
          p.returncode == 0 and times(log) == ["10:00:00"] * 2, f"rc={p.returncode} {times(log)} {p.stdout[-600:]}")
    check("  화면에도 그 값 한 줄", "Time limit:     10:00:00" in p.stdout, p.stdout[:700])
    d0, rcp0 = drop_campaign(new_dir("a232_none"), steps=2, env={"timeout": 5400, "time_limit": "33:00:00"})
    p, log = ls_submit(CODE, d0, rcp0)
    check("(2) 주지 않으면 environment.timeout(5400 초 = 01:30:00) 그대로 — environment.time_limit 은 읽지 않는다",
          p.returncode == 0 and times(log) == ["01:30:00"] * 2 and "Time limit" not in p.stdout, f"{times(log)}")

    def make(tree, dd):
        shutil.copytree(d0, dd, dirs_exist_ok=True, ignore=shutil.ignore_patterns("data", "*.sh", "jobs.json*"))
        rc = dd / "runner_config.json"
        rc.write_text(rc.read_text(encoding="utf-8").replace(str(d0), str(dd)), encoding="utf-8")
        q, lg = ls_submit(tree, dd, rc)
        files = sorted(x for x in dd.rglob("*") if x.is_file() and x.name != "calls.jsonl")
        return "\n".join([q.stdout, json.dumps(calls(lg)), *sent(lg), *(f"{x}\n{x.read_text(encoding='utf-8')}" for x in files)])
    same_as_base("--time-limit 없음 — sbatch 인자·스크립트·화면·쓴 파일 모두", make)

    # 종료 시간 표 — 누적 submit 처럼 배율을 곱하고 파티션 최대에서 자른다
    def table(rc):
        rc["scenario"]["doe_endtim"] = {"1": {"1": 0.002}, "2": {"1": 0.0005}}   # tFinal 0.001 → 배율 2
    d2, rcp2 = drop_campaign(new_dir("a232_tab"), rc_edit=table)
    p, log = ls_submit(CODE, d2, rcp2, "--time-limit", "1-02:00:00")
    check("(3) 종료 시간 표 배율 2 → 1-02:00:00 × 2 = 52 시간(누적 submit 과 같은 뜻)", times(log) == ["52:00:00"],
          f"{times(log)} {p.stdout[-600:]}")
    shutil.rmtree(d2 / "data")
    p, log = ls_submit(CODE, d2, rcp2, "--time-limit", "1-02:00:00", D23_PART_MAX="1-12:00:00")
    check("  파티션 최대 1-12:00:00(36 시간)이면 거기서 자르고 🔴 한 줄", times(log) == ["36:00:00"] and "🔴" in p.stdout,
          f"{times(log)} {p.stdout[-600:]}")

    # 못 낸 단계를 rerun 이 낼 때도 같은 값
    d3, rcp3 = drop_campaign(new_dir("a232_rr"), steps=2, env={"timeout": 5400})
    p, log = ls_submit(CODE, d3, rcp3, "--time-limit", "09:00:00", D23_SBATCH_FAIL="2")
    for t in range(2):
        s = d3 / "data" / "D23" / f"runid_{t:05d}" / "Step001"
        s.mkdir(parents=True, exist_ok=True)
        (s / ".lock").write_text('{"exit_code": 0}\n')
    log2 = new_dir("log")
    q = kcr(CODE, ["rerun", d3, "--force"], d3, log2, D23_FIRST_JOB=2001,
            D23_SACCT=json.dumps({f"1001_{t}": "COMPLETED" for t in range(2)}))
    check("(4) Step 2 sbatch 실패 → 뒤 rerun 이 만든 Step 2 배열도 --time=09:00:00",
          p.returncode == 1 and q.returncode == 0 and times(log2) == ["09:00:00"], f"{p.returncode} {q.returncode} {times(log2)} {q.stdout[-900:]}")


# ══ drop_weight_impact — prepare 가 만든 run.sh 를 bash 로 ══════════════════════════════════════════════════════
FAKE_KMM = r'''#!{py}
# 가짜 KMM — <옵션 파일> 의 RunDirectoryMode 폴더에 Run_1/Output/DropWeightImpactTestSet.k 를 쓰고, D23_KMM_MARKS(쉼표) 의 [표식]을 찍는다
import os, re, sys
cfg = open(sys.argv[1], encoding="utf-8").read()
out = re.search(r"\*RunDirectoryMode,True,(\S+)", cfg).group(1)
print("KMM 시작", sys.argv[1], flush=True)
for m in [x for x in os.environ.get("D23_KMM_MARKS", "").split(",") if x]:
    print(f"  [{{m}}] 읽었다")
if os.environ.get("D23_KMM_RC"):
    print("요소 소실 (종료 코드 3)", file=sys.stderr)
    sys.exit(int(os.environ["D23_KMM_RC"]))
os.makedirs(os.path.join(out, "Run_1", "Output"), exist_ok=True)
open(os.path.join(out, "Run_1", "Output", "DropWeightImpactTestSet.k"), "w").write("*KEYWORD\n*END\n")
print("KMM 끝")
'''
KMM = SESSION / "KooMeshModifier"
KMM.write_text(FAKE_KMM.format(py=PY), encoding="utf-8")
os.chmod(KMM, 0o755)
# 90-environment.sh 가 OMPI_MCA_btl=tcp,self 를 박은 LS-DYNA SIF(배포판) — 읽기·printenv 만. /data/apptainers 의 2025-12-30 판에는 그 줄이 없다
LS_SIF = os.environ.get("D23_LS_SIF", "/home/koopark/serviceApptainers/LSDynaBasic_aocc420_ompi4.0.5_mpp_d.sif")


def dwi_prepare(tree, d, env=None, imp=None, sim=None):
    """drop_weight_impact 시나리오(충격 위치 둘)를 prepare 로 → (끝난 프로세스, run.sh 경로)."""
    d = Path(d)
    (d / "model.k").write_text(MODEL)
    user = {"project_name": "D23Dwi", "mode": "drop_weight_impact", "model_file": "model.k", "output_dir": "dwi_output",
            "simulation_params": {"tFinal": 0.0001, "dt": 1e-05, "impactor": {"type": "Sphere", "radius": 2.0, "height": 100, **(imp or {})},
                                  "locations": {"mode": "list", "points": [[0.2, 0.3], [0.7, 0.6]]}, **(sim or {})},
            "environment": {"koomeshmodifier_path": str(KMM), "ncpu": 4, "memory": "2G", **(env or {})}}
    (d / "scenario.json").write_text(json.dumps(user, indent=1, ensure_ascii=False), encoding="utf-8")
    return kcr(tree, ["prepare", "scenario.json"], d, new_dir("log")), d / "dwi_output" / "run.sh"


def dwi_run(run_sh, task=1, **environ):
    """배열 작업 하나를 bash 로(실제 Slurm 없이) → (끝난 프로세스, 가짜 기록 폴더, status.txt 글)."""
    log = new_dir("log")
    p = run(["bash", run_sh], run_sh.parent, log, SLURM_ARRAY_TASK_ID=task, SLURM_ARRAY_JOB_ID=1001, **environ)
    st = run_sh.parent / "results" / f"dwi_{task:04d}" / "status.txt"
    return p, log, st.read_text(encoding="utf-8").strip() if st.exists() else None


def runner_calls(tree, env):
    """그 나무의 누적 러너 LSDynaSolverRunner 로 가짜 apptainer·srun·mpirun 한 번 → 부른 명령 목록(별도 프로세스)."""
    d, log = new_dir("rn"), new_dir("log")
    (d / "deck.k").write_text("*KEYWORD\n*END\n")
    e = {"lsdyna_path": "ls-dyna", "ncpu": 4, "squashfuse_cleanup": "job", "apptainer_tmpdir": "/data/koopark/Test_deferred_20261223/t1/tmp/a",
         **env}
    code = (f"import sys, json\nsys.path.insert(0, {str(tree)!r})\nfrom Runner.CumulativeScenarioRunner import LSDynaSolverRunner\n"
            f"LSDynaSolverRunner({{'environment': json.loads({json.dumps(e)!r})}}).run('deck.k', {str(d)!r}, timeout=60)\n")
    p = run([PY, "-c", code], d, log, SLURM_JOB_NODELIST="node[001-002]")
    got = [[a.replace(str(d), "<D>") for a in c] for c in calls(log)]
    return got or [["<없음>", p.stdout[-400:]]]


def test_a260():
    print("[A260] drop_weight_impact run.sh — LS-DYNA apptainer exec 에 --bind·--env(누적 러너와 같은 도우미)")
    keys = {"lsdyna_apptainer_bind": "/data:/data,/opt/lic:/opt/lic", "shm_btl": True,
            "lsdyna_apptainer_env": {"LSTC_LICENSE_SERVER": "10.0.0.7", "LSTC_NOTE": "a b$HOME'c"}}
    d = new_dir("a260")
    p, sh = dwi_prepare(CODE, d, {"sif_path": "/opt/x/LS.sif", "solver_command": "ls-dyna", **keys})
    q, log, st = dwi_run(sh)
    got = calls(log, "apptainer")
    want = ["apptainer", "exec", "--bind", "/data:/data,/opt/lic:/opt/lic", "--env", "LSTC_LICENSE_SERVER=10.0.0.7",
            "--env", "LSTC_NOTE=a b$HOME'c", "--env", "OMPI_MCA_btl=self,vader", "/opt/x/LS.sif", "ls-dyna",
            "i=DropWeightImpactTestSet.k", "ncpu=4", "memory=2G"]
    check("(1) run.sh 를 bash 로 → 가짜 apptainer 가 받은 인자에 --bind·--env 라이선스·--env OMPI_MCA_btl=self,vader(값 글자 그대로)·PASS",
          p.returncode == 0 and got == [want] and st == "PASS", f"{got} {st} {p.stdout[-300:]} {q.stdout[-500:]}")
    rn = [c for c in runner_calls(CODE, {"lsdyna_apptainer_sif": "/opt/x/LS.sif", **keys}) if c[0] == "apptainer"]
    opts = rn[0][:rn[0].index("/opt/x/LS.sif")] if rn and "/opt/x/LS.sif" in rn[0] else []
    if "--pwd" in opts:
        del opts[opts.index("--pwd"):opts.index("--pwd") + 2]   # run.sh 는 cd 뒤에 부른다
    check("  누적 러너(단일 노드)가 같은 키로 부른 apptainer 의 --bind·--env 와 같다", opts == want[:want.index("/opt/x/LS.sif")], opts)

    d = new_dir("a260_user")
    p, sh = dwi_prepare(CODE, d, {"sif_path": "/opt/x/LS.sif", "shm_btl": True, "lsdyna_apptainer_env": {"OMPI_MCA_btl": "self,tcp"}})
    q, log, st = dwi_run(sh)
    got = calls(log, "apptainer")
    check("(2) lsdyna_apptainer_env 의 OMPI_MCA_btl 이 shm_btl 을 이긴다(한 번만) · bind 키가 없으면 --bind 를 넣지 않는다",
          len(got) == 1 and got[0][:5] == ["apptainer", "exec", "--env", "OMPI_MCA_btl=self,tcp", "/opt/x/LS.sif"]
          and "이 이긴다" in p.stdout, f"{got} {p.stdout[-400:]}")
    d = new_dir("a260_nosif")
    p, sh = dwi_prepare(CODE, d, {"shm_btl": True, "lsdyna_apptainer_env": {"LSTC_LICENSE_SERVER": "10.0.0.7"}})
    q, log, st = dwi_run(sh)
    check("(3) sif_path 가 없으면 걸 곳이 없다 — prepare 가 ⚠️ 한 줄, 솔버는 예전처럼 바로",
          p.returncode == 0 and "⚠️" in p.stdout and "sif_path" in p.stdout and not calls(log, "apptainer")
          and [c[:2] for c in calls(log, "ls-dyna")] == [["ls-dyna", "i=DropWeightImpactTestSet.k"]], f"{p.stdout[-500:]} {calls(log)}")
    d = new_dir("a260_bad")
    p, sh = dwi_prepare(CODE, d, {"sif_path": "/opt/x/LS.sif", "shm_btl": "yes"})
    q, log, st = dwi_run(sh)
    check("(4) shm_btl 값이 true/false 가 아니면 ⚠️ 뒤 끔", "shm_btl" in p.stdout and "⚠️" in p.stdout
          and calls(log, "apptainer")[0][:3] == ["apptainer", "exec", "/opt/x/LS.sif"], f"{p.stdout[-400:]} {calls(log, 'apptainer')}")

    # 진짜 SIF — 90-environment.sh 가 박은 값을 --env 가 이기는지(LS-DYNA 는 돌리지 않는다)
    real = shutil.which("apptainer", path=os.environ["PATH"])
    if real and os.path.isfile(LS_SIF):
        vals = {}
        for tag, extra in (("off", {}), ("on", {"shm_btl": True})):
            d = new_dir(f"a260_real_{tag}")
            p, sh = dwi_prepare(CODE, d, {"sif_path": LS_SIF, "solver_command": "printenv OMPI_MCA_btl", **extra})
            text = sh.read_text(encoding="utf-8").replace("\napptainer exec ", f"\n{real} exec ")
            sh.write_text(text, encoding="utf-8")
            q, log, st = dwi_run(sh)
            vals[tag] = next((ln for ln in q.stdout.splitlines() if ln.startswith(("tcp", "self"))), q.stdout[-300:])
        check("(5) 진짜 LS-DYNA SIF 안 OMPI_MCA_btl — 키 없음 tcp,self(이미지가 박은 값) · shm_btl self,vader",
              vals == {"off": "tcp,self", "on": "self,vader"}, vals)
    else:
        print(f"  (진짜 LS-DYNA SIF·apptainer 가 없어 (5) 를 건너뛴다: {LS_SIF})")

    # 키 없음 — prepare 가 쓴 파일·화면 바이트 그대로(sif_path 있음·없음, 다른 모드 키 lsdyna_apptainer_sif 가 있어도)
    for label, env in (("sif_path 있음", {"sif_path": "/opt/x/LS.sif", "solver_command": "ls-dyna -x"}), ("sif_path 없음", {}),
                       ("shm_btl false·빈 lsdyna_apptainer_env", {"sif_path": "/opt/x/LS.sif", "shm_btl": False, "lsdyna_apptainer_env": {}})):
        def make(tree, dd, env=env):
            q, _sh = dwi_prepare(tree, dd, env)
            return q.stdout + "".join(f"{x}\n{x.read_text(encoding='utf-8')}" for x in sorted(dd.rglob("*")) if x.is_file())
        same_as_base(f"drop_weight_impact prepare — {label}: 화면·run.sh·configs·runner_config", make)
    if (BASE / "Runner").exists():
        grid = [dict(m, **s, **x) for m in ({}, {"mpi_enabled": True}, {"nodes_per_job": 2, "mpi_enabled": True, "mpi_launcher": "srun"},
                                             {"nodes_per_job": 2, "mpi_enabled": True})
                for s in ({}, {"lsdyna_apptainer_sif": "/opt/x/LS.sif"})
                for x in ({}, {"shm_btl": True}, dict(keys), {"lsdyna_apptainer_bind": "", "lsdyna_apptainer_env": {"A": 1}})]
        a, b = [[runner_calls(t, g) for g in grid] for t in (CODE, BASE)]
        check(f"[바이트] 누적 러너의 LS-DYNA 실행 줄 {len(grid)} 꼴(노드·실행기·SIF·키) — 고치기 전 나무와 같다",
              a == b and sum(any(c[0] == "apptainer" or "apptainer" in c for c in x) for x in a) >= 8,
              [(g, x, y) for g, x, y in zip(grid, a, b) if x != y][:2])


TESTS = {"A232": test_a232, "A260": test_a260}


def main():
    want = [a for a in sys.argv[1:] if not a.startswith("-")] or list(TESTS)
    for k in want:
        TESTS[k]()
    print(f"\n시험 나무 {CODE}\nFAILS: {len(FAILS)}")
    for f in FAILS:
        print("  -", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
