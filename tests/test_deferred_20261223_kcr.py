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
for _n in ("sbatch", "sinfo", "scontrol", "sacct", "squeue", "scancel", "pkill", "fusermount", "findmnt"):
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


TESTS = {"A232": test_a232}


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
