# 12-23 미룬 일 묶음 T1(KooChainRun — A232·A260·A262·A259·A273~A277)을 가짜 Slurm·apptainer·KMM 으로 실제 명령줄까지 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_deferred_20261223/t1/tmp venv312/bin/python tests/test_deferred_20261223_kcr.py [A232 …]
      (인자를 주면 그 항목만. 실제 sbatch·srun·mpirun·LS-DYNA 는 부르지 않는다 — PATH 앞에 둔 가짜 실행 파일이 받은 인자·스크립트를
       적는다. pkill·fusermount 도 가짜, SLURM_JOB_ID 는 지우고 시작한다 — 헤드에서 러너 정리 길은 돌지 않는다)
      D23_ROOT=<다른 나무> : 그 나무의 KooChainRun·Runner 로 돈다(고치기 전 나무에서 FAIL 이 나는지 보는 용도)
      KCR_BIN=<컴파일본> : 시험할 나무의 KooChainRun 대신 그 실행 파일을 부른다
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
  [A262] drop_weight_impact run.sh 와 배치 사전 생성(batch_koomeshmodifier)이 KMM 출력의 [표식](새 키 줄을 읽었다는 줄)을 보지 않아 옛
         KMM 이면 새 키를 무시한 덱으로 LS-DYNA 에 갔다 → 누적 러너와 같은 판정(_unread_table_keys). 판정: 표식을 찍지 않는 가짜 옛
         KMM 으로 run.sh 를 돌리면 솔버를 부르지 않고 FAIL·종료 1(고치기 전 나무는 솔버가 불린다), 표식이 있으면 예전처럼 돈다, KMM
         종료 코드는 tee 뒤에도 잡힌다. 배치 submit 은 표식이 로그에 보인 뒤에만 sbatch(늦게 찍혀도), 끝까지 없으면 sbatch 0 번·옛
         .done 지움·🔴 종료 1. 진짜 KMM — 소스는 두 길 모두 지나가고, 옛 판 SIF(D23_OLD_SIF, v143)는 두 길 모두 막힌다. 새 키가 없으면
         run.sh·배치 submit 의 sbatch 인자·스크립트·화면이 고치기 전과 같다
  [A259] 누적 submit(DOE 잡·--sequential·rerun --sequential)의 잡 머리가 --nodes=1 고정이라 environment.nodes_per_job 2 이상의 러너
         다중 노드 갈래(srun·hostfile·shm_btl)가 노드 하나 안에서만 돌았다 → 같은 키(+ mpi_enabled)로 노드를 받는다. 판정: 가짜 sbatch 가
         받은 스크립트의 머리, 그 스크립트를 Slurm 이 줄 환경(SLURM_JOB_NUM_NODES·SLURM_NTASKS — 머리에서 읽음)으로 bash 로 끝까지 돌려
         가짜 srun·mpirun 이 받은 인자·호스트 파일·실행 폴더(공유 Output, 거기서 덱과 include 가 보인다), KMM·DTI·deep 후처리가 스텝마다 한
         번이고 srun·mpirun 을 거치지 않는다, 노드 하나인 옛 스크립트의 rerun 은 예전처럼 로컬 폴더, 키 없음·1 은 submit·잡 실행 모두 고치기
         전과 같다
  [A277] kill_dyna.sh 가 노드 목록을 쉼표로 먼저 잘라 'node[001,003]' 을 'node[001'·'003]' 으로 봤다(라이선스 회수·프로세스 정리에서 빠짐),
         scontrol 이 없으면 압축 표기를 그대로 노드 이름으로 썼다(도는 잡의 홀드를 회수 대상으로 볼 수 있다), 'None assigned' 의 assigned 를
         노드로 셌다. 판정: 가짜 squeue·sacct·lstc_qrun·ssh 로 --dry-run 과 실제 갈래(가짜 lstc_qkill·ssh)가 고른 대상
  [A275] 배치 submit 을 다시 하면 앞 실행의 pregenerated/Run_N/.done 을 보고 새 덱이 나오기 전에(옛 덱으로) 냈다. 판정: 늦게 쓰는 가짜 KMM 으로
         다시 submit 할 때 sbatch 마다 그때 덱이 새것인가
  [A274] 배치 KMM 이 덱을 다 만들지 못해 DOE 잡을 덜 냈는데 submit 종료 0 → 누적 submit 의 다른 길처럼 하나라도 못 내면 🔴 종료 1
  [A282] 배치 KMM 이 덱(.done)을 다 만든 뒤 요소 소실(종료 코드 3) 등 0 이 아닌 코드로 끝나도 submit 은 잡을 모두 내고 종료 0 이었다 → 낸 잡은 그대로
         두고 🔴(로그·stop 안내)·종료 1. 판정: 가짜 KMM 과, *PART 없는 요소가 든 덱을 읽는 진짜 KMM
  [A283] rerun --exclude-nodes auto 가 다중 노드 잡의 'node[001,003]' 을 노드 이름 하나로 두어 --sequential 이 빈 노드를 셀 때 빠지지 않았고, 손으로 준
         'node[001,003]' 은 쉼표로 잘려 --exclude 가 깨졌다. 판정: 가짜 sacct·sinfo·scontrol 로 낸 잡 수와 --exclude 글
  [A273] submit --mode large-scale 이 --partition·--memory 도 받고 쓰지 않았다 → 준 값이 environment 를 이긴다(단계 배열·못 낸 단계의 rerun·
         종합 리포트 잡 아님)
  [A276] large-scale + scratch_run + nodes_per_job 2 이상 — scratch 는 첫 노드의 로컬 폴더라 다른 노드 랭크가 덱을 못 본다 → 누적과 같이
         WARNING 뒤 scratch 를 끈다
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
KCR_BIN = os.environ.get("KCR_BIN")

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
    if os.environ.get("D23_DECK"):   # 이 sbatch 때 배치 덱(D23_DECK 의 {{}} 자리에 DOE 번호)의 글
        import re
        deck = os.environ["D23_DECK"].replace("{{}}", str(int(re.search(r"run_doe_(\d+)\.sh", args[-1]).group(1))))
        with open(os.path.join(log, "deck_at_sbatch.txt"), "a") as f:
            f.write((open(deck).read().split()[-1] if os.path.exists(deck) else "없음") + "\n")
    if os.environ.get("D23_KMM_MARKS"):   # 이 sbatch 가 가짜 KMM 이 표식을 찍은 뒤인가
        with open(os.path.join(log, "sbatch_after_marks.txt"), "a") as f:
            f.write(str(os.path.exists(os.path.join(log, "marks_printed"))) + "\n")
    if str(n) in os.environ.get("D23_SBATCH_FAIL", "").split(","):
        sys.exit("sbatch: error: 가짜 실패")
    jid = int(os.environ.get("D23_FIRST_JOB", "1001")) + n - 1
    print(jid if "--parsable" in args else f"Submitted batch job {{jid}}")
elif name == "sinfo" and "%l" in args:
    print(os.environ.get("D23_PART_MAX", "7-00:00:00"))
elif name == "sinfo" and "idle,mix" in args and os.environ.get("D23_CLUSTER"):
    print(json.loads(os.environ["D23_CLUSTER"]).get("idle", ""))
elif name == "sacct" and "--format=JobID,State" in args:
    ids = args[args.index("-j") + 1].split(",")
    print("".join(f"{{j}}|{{s}}\n" for j, s in json.loads(os.environ.get("D23_SACCT", "{{}}")).items() if j.split("_")[0] in ids), end="")
elif name in ("squeue", "sacct", "lstc_qrun") and os.environ.get("D23_CLUSTER"):   # kill_dyna.sh 가 묻는 것 — A277
    c = json.loads(os.environ["D23_CLUSTER"])
    if name == "lstc_qrun":
        print("Using user specified server 0@10.0.0.7\n" + "\n".join(c["holds"]))
    elif name == "sacct":
        print("\n".join(c["sacct"]))
    elif "--format=%N" in args:
        print(c["squeue"].get(args[args.index("-j") + 1], ""))
    elif "%i|%T|%S|%N" in args:
        print("\n".join(c["running"]))
elif name == "scontrol" and os.environ.get("D23_CLUSTER"):   # 진짜처럼 — 압축 표기 전체만 읽는다(잘린 조각은 오류). absent 면 없는 명령처럼
    known = json.loads(os.environ["D23_CLUSTER"])["hostlists"]
    if os.environ.get("D23_SCONTROL") == "absent" or args[-1] not in known:
        sys.exit(f"scontrol: error: Invalid hostlist: {{args[-1]}}")
    print("\n".join(known[args[-1]]))
elif name == "scontrol" and args[:2] == ["show", "hostnames"]:
    print("\n".join(os.environ.get("D23_HOSTS", "node001,node002").split(",")))
elif name in ("srun", "mpirun", "apptainer", "ls-dyna") and os.environ.get("D23_SOLVE"):   # 가짜 해석·가짜 deep_report
    deck = next((a[2:] for a in args if a.startswith("i=")), None)
    if deck:   # 이 폴더(cwd)에서 덱과 그 상대 경로 include 가 보이나 · 호스트 파일 · dynain 을 남긴다
        hf = args[args.index("-hostfile") + 1] if "-hostfile" in args else None
        with open(os.path.join(log, "solve.jsonl"), "a") as f:
            f.write(json.dumps({{"by": name, "cwd": os.getcwd(), "deck": os.path.exists(deck), "include": os.path.exists("sub/part.k"),
                                "hosts": open(hf).read().split() if hf else None}}) + "\n")
        open("dynain", "w").write("*KEYWORD\n*END\n")
    elif "-o" in args:
        out = args[args.index("-o") + 1]
        os.makedirs(out, exist_ok=True)
        for x in ("result.json", "analysis_result.json"):
            open(os.path.join(out, x), "w").write('{{"ok": true}}')
'''
FAKE = SESSION / "fake_bin"
FAKE.mkdir()
for _n in ("sbatch", "sinfo", "scontrol", "sacct", "squeue", "scancel", "pkill", "fusermount", "findmnt", "apptainer", "ls-dyna", "srun",
           "mpirun", "ssh", "sshpass", "lstc_qrun", "lstc_qkill"):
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


def kcr_cmd(tree):
    """그 나무의 KooChainRun 을 부르는 앞부분 — 시험할 나무이고 KCR_BIN 이 있으면 그 실행 파일(컴파일본)."""
    return [KCR_BIN] if KCR_BIN and Path(tree) == CODE else [PY, Path(tree) / "KooChainRun"]


def kcr(tree, args, cwd, log, **environ):
    return run([*kcr_cmd(tree), *args], cwd, log, **environ)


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
        text = make(tree, d)
        if KCR_BIN and tree == CODE:   # 컴파일본은 스크립트에 제 실행 파일 경로를 적는다
            text = text.replace(str(Path(KCR_BIN).resolve().parent / "KooChainRun"), "<TREE>/KooChainRun")
        got.append(text.replace(str(d), "<D>").replace(str(tree), "<TREE>"))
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
# 가짜 KMM — <옵션 파일> 의 RunDirectoryMode 폴더에 Run_1/Output/DropWeightImpactTestSet.k 를(DROP_ATTITUDE 면 Runid 마다 Run_N/DropSet.k·
# .done 을) 쓰고, D23_KMM_MARKS(쉼표) 의 [표식]을 찍는다. D23_KMM_LATE(초)면 .done 을 다 만들고 그만큼 뒤에 찍는다
import os, re, sys, time
cfg = open(sys.argv[1], encoding="utf-8").read()
out = re.search(r"\*RunDirectoryMode,True,([^,\s]+)", cfg).group(1)
late = float(os.environ.get("D23_KMM_LATE") or 0)
if "DROP_ATTITUDE" in cfg and os.environ.get("D23_KMM_SLOW"):   # 덱을 쓰기까지 걸리는 시간
    time.sleep(float(os.environ["D23_KMM_SLOW"]))


def marks():
    for m in [x for x in os.environ.get("D23_KMM_MARKS", "").split(",") if x]:
        print(f"  [{{m}}] 읽었다", flush=True)
    open(os.path.join(os.environ["D23_LOG"], "marks_printed"), "w").close()


print("KMM 시작", sys.argv[1], flush=True)
if not late:
    marks()
if "DROP_ATTITUDE" in cfg and not os.environ.get("D23_KMM_RC"):
    for r in re.search(r"^Runid,(.*)$", cfg, re.M).group(1).split(",")[:int(os.environ.get("D23_KMM_N", "99"))]:   # D23_KMM_N 개만 만든다
        os.makedirs(os.path.join(out, "Run_" + r, "Output"), exist_ok=True)
        open(os.path.join(out, "Run_" + r, "DropSet.k"), "w").write("*KEYWORD\\n*END\\n" + os.environ.get("D23_KMM_TAG", ""))
        open(os.path.join(out, "Run_" + r, ".done"), "w").write("done")
    if late:
        time.sleep(late)
        marks()
    sys.exit(int(os.environ.get("D23_KMM_N_RC", "0")))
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


# ══ [A262] KMM 표식 — drop_weight_impact run.sh · 배치 사전 생성 ═══════════════════════════════════════════════
IMP_NEW = {"rigid_body": True, "elform": 13, "d3plot_dt": 5e-05}
SIM_NEW = {"keep_deck_database": True, "keep_deck_endtime": True}
DWI_MARKS = ["KeepDeckDatabase", "KeepDeckEndTime", "ImpactorRigidBody", "ImpactorElform", "D3plotDt"]
OLD_SIF = os.environ.get("D23_OLD_SIF", "/opt/apptainers/SmartTwinPreprocessor_backup_20261215_205146.sif")   # v143(12-15 에 물러난 판)


def batch_campaign(tag, sim=None, kmm=None):
    """DROP 1 스텝 · DOE 3 · batch_koomeshmodifier 캠페인 → (폴더, runner_config 경로)."""
    def edit(rc):
        rc["scenario"]["batch_koomeshmodifier"] = True
        rc["simulation_params"].update(sim or {})
    return drop_campaign(new_dir(tag), angles=3, env={"koomeshmodifier_path": str(kmm or KMM)}, rc_edit=edit)


def batch_submit(tree, d, rcp, **environ):
    log = new_dir("log")
    return kcr(tree, ["submit", rcp], d, log, **environ), log


def test_a262():
    print("[A262] drop_weight_impact run.sh · 배치 사전 생성 — KMM 이 새 키 줄을 읽었다는 [표식]을 본다")
    d = new_dir("a262_old")
    p, sh = dwi_prepare(CODE, d, {"sif_path": "/opt/x/LS.sif"}, IMP_NEW, SIM_NEW)
    q, log, st = dwi_run(sh)
    check("(1) DWI 새 키 다섯 + 표식 없는 옛 KMM(종료 0) → 솔버를 부르지 않는다 · status.txt FAIL (KMM version skew: 다섯) · 종료 1 · ❌",
          q.returncode == 1 and not calls(log, "apptainer") and st == "FAIL (KMM version skew: " + " ".join(DWI_MARKS) + ")"
          and "❌ [KMM version skew]" in q.stdout and "v143 이하" in q.stdout, f"rc={q.returncode} {calls(log)} {st} {q.stdout[-700:]}")
    q, log, st = dwi_run(sh, task=2, D23_KMM_MARKS=",".join(DWI_MARKS))
    check("(2) 표식 다섯이 다 있으면 예전처럼 솔버까지(PASS) · KMM 출력은 화면과 results/…/kmm.log 둘 다",
          q.returncode == 0 and len(calls(log, "apptainer")) == 1 and st == "PASS" and "[D3plotDt] 읽었다" in q.stdout
          and "[D3plotDt] 읽었다" in (sh.parent / "results/dwi_0002/kmm.log").read_text(encoding="utf-8")
          if (sh.parent / "results/dwi_0002/kmm.log").exists() else False, f"rc={q.returncode} {st} {q.stdout[-500:]}")
    q, log, st = dwi_run(sh, D23_KMM_MARKS="KeepDeckDatabase,KeepDeckEndTime,D3plotDt")
    check("  일부만 읽었으면 빠진 것만 짚고 막는다", q.returncode == 1 and not calls(log, "apptainer")
          and st == "FAIL (KMM version skew: ImpactorRigidBody ImpactorElform)", f"{q.returncode} {st}")
    q, log, st = dwi_run(sh, D23_KMM_MARKS=",".join(DWI_MARKS), D23_KMM_RC=3)
    check("  KMM 이 종료 3 이면 tee 뒤에도 FAIL (KooMeshModifier)·종료 1", q.returncode == 1 and st == "FAIL (KooMeshModifier)"
          and not calls(log, "apptainer"), f"{q.returncode} {st}")

    def make(tree, dd):
        q, sh2 = dwi_prepare(tree, dd, {"sif_path": "/opt/x/LS.sif"}, {"rigid_body": False}, {"keep_deck_database": False})
        r, lg, s2 = dwi_run(sh2)
        return q.stdout + r.stdout + json.dumps(calls(lg)) + str(s2) + "".join(
            f"{x}\n{x.read_text(encoding='utf-8')}" for x in sorted(dd.rglob("*")) if x.is_file())
    same_as_base("DWI 새 키 없음(false) — prepare·run.sh 실행의 화면·부른 명령·파일 모두", make)

    # 배치 사전 생성 — submit 을 끝까지(가짜 KMM·가짜 sbatch)
    d, rcp = batch_campaign("a262_b_old", SIM_NEW)
    p, log = batch_submit(CODE, d, rcp)
    left = sorted(x.parent.name for x in (d / "output/pregenerated").glob("Run_*/.done"))
    check("(3) 배치 새 키 둘 + 표식 없는 옛 KMM → sbatch 0 번 · 🔴 [KMM version skew](두 키) · 종료 1 · 옛 .done 을 남기지 않는다",
          p.returncode == 1 and not calls(log, "sbatch") and "🔴 [KMM version skew]" in p.stdout
          and "KeepDeckDatabase, KeepDeckEndTime" in p.stdout and not left, f"rc={p.returncode} {len(calls(log, 'sbatch'))} {left} {p.stdout[-900:]}")
    p, log = batch_submit(CODE, d, rcp, D23_KMM_MARKS="KeepDeckDatabase,KeepDeckEndTime")
    check("  KMM 을 바꿔 다시 submit → 셋 다 낸다 · 종료 0", p.returncode == 0 and len(calls(log, "sbatch")) == 3, f"{p.returncode} {p.stdout[-600:]}")
    d, rcp = batch_campaign("a262_b_late", SIM_NEW)
    p, log = batch_submit(CODE, d, rcp, D23_KMM_MARKS="KeepDeckDatabase,KeepDeckEndTime", D23_KMM_LATE=5)
    f = log / "sbatch_after_marks.txt"
    after = f.read_text().split() if f.exists() else []
    check("(4) .done 이 표식보다 먼저 보여도(5 초) 표식이 로그에 보인 뒤에만 낸다 — sbatch 셋 모두 표식 뒤",
          p.returncode == 0 and after == ["True"] * 3, f"{p.returncode} {after} {p.stdout[-500:]}")
    d, rcp = batch_campaign("a262_b_rc", SIM_NEW)
    p, log = batch_submit(CODE, d, rcp, D23_KMM_RC=1)
    check("  표식 전에 KMM 이 종료 1 로 멈추면(옛 KMM 의 UNKNOWN_KEY) sbatch 0 번 · 🔴 KooMeshModifier 실패 · 종료 1",
          p.returncode == 1 and not calls(log, "sbatch") and "🔴 KooMeshModifier 실패 (exit code: 1)" in p.stdout, f"{p.returncode} {p.stdout[-500:]}")

    def make_b(tree, dd):
        d0, rcp0 = src
        shutil.copytree(d0, dd, dirs_exist_ok=True)
        rc = dd / "runner_config.json"
        rc.write_text(rc.read_text(encoding="utf-8").replace(str(d0), str(dd)), encoding="utf-8")
        q, lg = batch_submit(tree, dd, rc)
        files = [x for x in sorted(dd.rglob("*")) if x.is_file()]
        return re.sub(r"PID: \d+", "PID", q.stdout) + str(q.returncode) + "\n".join(
            json.dumps(c) for c in calls(lg)) + "\n".join(sent(lg)) + "".join(f"{x}\n{x.read_text(encoding='utf-8')}" for x in files)
    src = batch_campaign("a262_b_none")
    same_as_base("배치 새 키 없음 — submit 의 화면·종료 코드·부른 명령·스크립트·파일 모두", make_b)
    real_kmm()


def real_kmm():
    """진짜 KMM — 시험 나무의 소스와 옛 판 SIF(v143)로 두 길을."""
    sys.path.insert(0, str(ROOT / "tests"))
    import test_pre_deferred_e1 as E1   # 판 덱(plate)·출력 카드(DROP_DECK)·감싸개
    kmms = [("소스", E1.KMM_SRC, True)]
    if os.path.isfile(OLD_SIF) and os.access(E1.APPTAINER, os.X_OK):
        kmms.append(("옛 v143", E1.wrapper("d23old", f'exec {E1.APPTAINER} exec --no-home -B /data "{OLD_SIF}" {E1.OLD_KMM} "$@"'), False))
    else:
        print(f"  (옛 판 SIF 가 없어 건너뛴다: {OLD_SIF})")
    global MODEL
    keep = MODEL
    for name, kmm, new in kmms:
        MODEL = E1.plate()
        d = new_dir("a262_real")
        p, sh = dwi_prepare(CODE, d, {"sif_path": "/opt/x/LS.sif", "koomeshmodifier_path": kmm},
                            dict(IMP_NEW, density=7.85e-09, youngs_modulus=2e5, poisson_ratio=0.3), {"keep_deck_database": True})
        q, log, st = dwi_run(sh)
        want = (0, 1, "PASS") if new else (1, 0, "FAIL (KMM version skew: KeepDeckDatabase ImpactorRigidBody ImpactorElform D3plotDt)")
        check(f"(5) 진짜 KMM({name}) — DWI run.sh {'는 솔버까지' if new else '가 솔버 전에 막는다'}",
              (q.returncode, len(calls(log, "apptainer")), st) == want, f"{q.returncode} {st} {q.stdout[-900:]}")
        MODEL = E1.DROP_DECK
        d, rcp = batch_campaign("a262_real_b", {"keep_deck_database": True}, kmm)
        p, log = batch_submit(CODE, d, rcp)
        n = len(calls(log, "sbatch"))
        lg = d / "output/slurm_scripts/batch_koomeshmodifier.log"
        check(f"  진짜 KMM({name}) — 배치 submit {'은 셋 다 낸다' if new else '은 한 건도 내지 않는다(종료 1)'}",
              (p.returncode, n) == ((0, 3) if new else (1, 0)) and (new or "🔴 [KMM version skew]" in p.stdout),
              f"{p.returncode} {n} {p.stdout[-700:]} {lg.read_text(errors='replace')[-600:] if lg.exists() else ''}")
    MODEL = keep


# ══ [A259] 누적 submit — nodes_per_job ═════════════════════════════════════════════════════════════
CUM_KMM = SESSION / "CumKMM"
CUM_KMM.write_text(f"""#!{PY}
# 가짜 KMM(누적 러너) — 단계 설정이면 Run_<n>/DropSet.k(상대 경로 *INCLUDE 하나)·DynamicRelaxation/dynaintoinitial.txt, DTI 면 Output/DropSet_dti.k
import json, os, re, sys
cfg = open(sys.argv[1], encoding="utf-8").read()
dti = os.path.basename(sys.argv[1]) == "dynaintoinitial.txt"
with open(os.path.join(os.environ["D23_LOG"], "calls.jsonl"), "a") as f:
    f.write(json.dumps(["KMM", "DTI" if dti else "DROP"]) + chr(10))
if dti:
    open(os.path.join("Output", "DropSet_dti.k"), "w").write("*KEYWORD\\n*END\\n")
    sys.exit(0)
n = 1 + len([x for x in os.listdir(".") if x.startswith("Run_")])
os.makedirs(f"Run_{{n}}/DynamicRelaxation")
os.makedirs(f"Run_{{n}}/sub")
open(f"Run_{{n}}/sub/part.k", "w").write("*KEYWORD\\n*END\\n")
open(f"Run_{{n}}/DropSet.k", "w").write("*KEYWORD\\n*INCLUDE\\nsub/part.k\\n*END\\n")
open(f"Run_{{n}}/DynamicRelaxation/dynaintoinitial.txt", "w").write("DTI\\n")
print(f"{{n}} is generated as run_id")
""", encoding="utf-8")
os.chmod(CUM_KMM, 0o755)
MULTI = {"nodes_per_job": 2, "mpi_enabled": True, "mpi_launcher": "srun"}


def cum_campaign(tag, env=None, steps=2, tree=None, angles=2):
    """DROP × steps 누적 캠페인 — 가짜 KMM·LS-DYNA SIF·inline deep 후처리 → (폴더, runner_config)."""
    d = new_dir(tag) / "camp"   # 제 부모 폴더 — submit 의 KC-03 점검이 옆 폴더 캠페인 수를 화면에 적는다
    d.mkdir()
    kcr_sh = d / "kcr.sh"
    kcr_sh.write_text(f'#!/bin/bash\nexec {" ".join(map(str, kcr_cmd(tree or CODE)))} "$@"\n')
    os.chmod(kcr_sh, 0o755)
    (d / "post.sif").write_text("x")

    def edit(rc):
        rc["postprocess"] = {"enabled": True, "auto_deep": True, "sif_path": str(d / "post.sif")}
    return drop_campaign(d, steps=steps, angles=angles, rc_edit=edit, env={
        "koomeshmodifier_path": str(CUM_KMM), "lsdyna_path": "ls-dyna", "lsdyna_apptainer_sif": "/opt/x/LS.sif", "job_stagger_seconds": 0,
        "squashfuse_cleanup": "job", "koochainrun_path": str(kcr_sh), "apptainer_tmpdir": str(d / "node_local"), **(env or {})})


def submit(tree, d, rcp, *extra, **environ):
    log = new_dir("log")
    return kcr(tree, ["submit", rcp, *extra], d, log, **environ), log


def does(log):
    """가짜 sbatch 가 받은 DOE·칸 잡 스크립트만 — 끝에 따로 내는 구면 후처리 잡(노드 1·태스크 1)은 뺀다."""
    return [s for s in sent(log) if "KCR_JOB_SCRIPT" in s]


def head(script):
    """잡 머리의 노드·태스크 값."""
    x = directives(script)
    return tuple(x.get(k) for k in ("nodes", "ntasks", "ntasks-per-node", "cpus-per-task"))


def job(script, d, **environ):
    """잡 스크립트를 배정된 첫 노드에서처럼 bash 로 — Slurm 이 머리에서 정할 값만 준다(SLURM_JOB_ID 는 두지 않는다) → (프로세스, 기록 폴더)."""
    log, x = new_dir("log"), directives(script)
    f = log / "job.sh"
    f.write_text(re.sub(r"(?m)^( *)sleep .*$", r"\1:", script), encoding="utf-8")
    n = int(x["nodes"])
    p = run(["bash", f], d, log, D23_SOLVE=1, SLURM_JOB_NUM_NODES=n, SLURM_NTASKS=x["ntasks"], D23_HOSTS=",".join(f"node{i + 1:03d}" for i in range(n)),
            SLURM_JOB_NODELIST="node[001-%03d]" % n if n > 1 else "node001", **environ)
    return p, log


def solves(log):
    p = Path(log, "solve.jsonl")
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def runs(d):
    return {k: v["status"] for k, v in json.loads((d / "output/simulation_index.json").read_text())["scenarios"][0]["runs"].items()}


def test_a259():
    print("[A259] 누적 submit — nodes_per_job 2 이상(+ mpi_enabled)이면 DOE 잡이 노드를 그만큼 받는다")
    lic = {"LSTC_LICENSE_SERVER": "10.0.0.7"}
    d, rcp = cum_campaign("a259_srun", {**MULTI, "shm_btl": True, "lsdyna_apptainer_env": lic})
    p, log = submit(CODE, d, rcp)
    s = does(log)
    check("(1) nodes_per_job 2·ncpu 4 → 가짜 sbatch 가 받은 두 DOE 스크립트 머리 --nodes=2·--ntasks=8·--ntasks-per-node=4·--cpus-per-task=1",
          p.returncode == 0 and [head(x) for x in s] == [("2", "8", "4", "1")] * 2, f"rc={p.returncode} {[head(x) for x in s]} {p.stdout[-500:]}")
    q, log = job(s[0], d)
    got, sv = calls(log), solves(log)
    want = ["srun", "--mpi=pmi2", "apptainer", "exec", "--bind", "/data:/data", "--env", "LSTC_LICENSE_SERVER=10.0.0.7",
            "--env", "OMPI_MCA_btl=self,vader,tcp", "/opt/x/LS.sif", "ls-dyna", "i=DropSet.k"]
    check("(2) 그 스크립트를 끝까지 돌리면 스텝마다 srun --mpi=pmi2 apptainer exec … --env OMPI_MCA_btl=self,vader,tcp … ls-dyna(두 번) · 종료 0",
          q.returncode == 0 and [c[:len(want)] for c in got if c[0] == "srun"] == [want] * 2, f"rc={q.returncode} {got} {q.stdout[-900:]}")
    check("  실행 폴더는 두 노드가 함께 보는 Run_N/Output(노드 로컬 apptainer_tmpdir 아래가 아니다) · 거기서 덱과 상대 경로 include 가 보인다",
          [x["cwd"] for x in sv] == [str(d / f"output/Run_{i}/Output") for i in (1, 2)] and all(x["deck"] and x["include"] for x in sv), sv)
    check("  KMM 두 번·DTI 한 번·deep_report 두 번 — 첫 노드에서 스텝마다 한 번씩, srun 은 LS-DYNA 만", [c[1] for c in got if c[0] == "KMM"]
          == ["DROP", "DTI", "DROP"] and sum(c[0] == "apptainer" and str(d / "post.sif") in c and "-o" in c for c in got) == 2
          and not any(c[0] == "srun" and "ls-dyna" not in c for c in got), got)
    kept = [sorted(x.name for x in (d / f"output/Run_{i}/Output").iterdir()) for i in (1, 2)]
    check("  산출이 Output 에 남고(stage-out·지우기 없음) 두 스텝 completed", all("dynain" in k and "DropSet.k" in k for k in kept)
          and list(runs(d).values()) == ["completed"] * 2, f"{kept} {runs(d)}")

    d, rcp = cum_campaign("a259_mpirun", {**MULTI, "mpi_launcher": "mpirun"}, steps=1)
    p, log = submit(CODE, d, rcp, "--ncpu-per-job", "6")
    s = does(log)
    q, log = job(s[0], d)
    got, sv = calls(log, "mpirun"), solves(log)
    out = d / "output/Run_1/Output"
    check("(3) mpirun 길 + --ncpu-per-job 6 → 머리 2·12·6, mpirun -np 12 -hostfile <Output>/slurm_hostfile(node001·node002) apptainer exec …",
          head(s[0]) == ("2", "12", "6", "1") and len(got) == 1 and got[0][:7] == ["mpirun", "-np", "12", "-hostfile", str(out / "slurm_hostfile"),
          "apptainer", "exec"] and sv[0]["hosts"] == ["node001", "node002"] and sv[0]["cwd"] == str(out) and q.returncode == 0,
          f"{head(s[0])} {got} {sv} {q.stdout[-600:]}")

    d, rcp = cum_campaign("a259_seq", MULTI, steps=1, angles=5)
    p, log = submit(CODE, d, rcp, "--sequential", "--nodes", "2")
    s = does(log)
    check("(4) --sequential --nodes 2 → 칸 둘, 칸마다 노드 2(머리 2·8·4) · 화면에 2 칸 × 노드 2 = 4", [head(x) for x in s] == [("2", "8", "4", "1")] * 2
          and "2 칸 × 노드 2 = 4 nodes" in p.stdout, f"{[head(x) for x in s]} {p.stdout[-600:]}")
    q, log = job(s[1], d)
    check("  칸 스크립트(DOE 2·4)를 돌리면 srun 두 번 · 공유 Output 둘 · 종료 0", q.returncode == 0 and len(calls(log, "srun")) == 2
          and len({x["cwd"] for x in solves(log)}) == 2 and all("/Output" in x["cwd"] for x in solves(log)), f"{calls(log)} {q.stdout[-500:]}")
    log = new_dir("log")
    q = kcr(CODE, ["rerun", d, "--force", "--sequential", "--nodes", "2"], d, log, D23_FIRST_JOB=2001)
    check("  rerun --sequential 이 다시 낸 칸도 머리 2·8·4", q.returncode == 0 and does(log) and {head(x) for x in does(log)} == {("2", "8", "4", "1")},
          f"{q.returncode} {[head(x) for x in does(log)]} {q.stdout[-700:]}")

    d, rcp = cum_campaign("a259_nompi", {"nodes_per_job": 2}, steps=1)
    p, log = submit(CODE, d, rcp)
    check("(5) mpi_enabled 없이 nodes_per_job 2 → ⚠️ 한 줄 뒤 노드 1(러너는 한 프로세스라 둘째 노드가 논다)", p.returncode == 0
          and [head(x) for x in does(log)] == [("1", "4", None, "1")] * 2 and "⚠️ environment.nodes_per_job 2" in p.stdout, p.stdout[-700:])
    d, rcp = cum_campaign("a259_str", {**MULTI, "nodes_per_job": "2"}, steps=1)
    p, log = submit(CODE, d, rcp)
    check("  정수가 아닌 값(\"2\") → ❌ · sbatch 0 번 · 종료 1", p.returncode == 1 and not does(log) and "❌ environment.nodes_per_job" in p.stdout,
          f"{p.returncode} {p.stdout[-400:]}")
    d, rcp = cum_campaign("a259_scr", {**MULTI, "scratch_run": {"enabled": True, "scratch_base": "/scratch"}}, steps=1)
    p, log = submit(CODE, d, rcp)
    check("  scratch_run 과 함께면(scratch 는 첫 노드에만 있다) WARNING 뒤 scratch 를 끈다", "nodes_per_job 2 이상 + scratch_run" in p.stdout
          and [head(x) for x in does(log)] == [("2", "8", "4", "1")] * 2 and not any("SCRATCH_DIR" in x for x in does(log)), p.stdout[-600:])

    def rid(t):
        return re.sub(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(,\d+)?", "<T>", t)

    def whole(env, *extra):
        """submit → 잡 실행 → rerun --sequential 까지의 화면·부른 명령·스크립트·실행 폴더."""
        def make(tree, dd):
            d0, rcp0 = cum_campaign("a259_cmp", env, tree=tree)
            q, lg = submit(tree, d0, rcp0, *extra)
            r, lg1 = job(sent(lg)[0], d0)
            lg2 = new_dir("log")
            u = kcr(tree, ["rerun", d0, "--force", "--sequential", "--nodes", "1"], d0, lg2, D23_FIRST_JOB=2001)
            t = "\n".join([q.stdout, *sent(lg), json.dumps(calls(lg)), json.dumps(calls(lg1)), json.dumps(solves(lg1)), str(r.returncode),
                           str(runs(d0)), *re.sub(r"rerun_seq_\d+", "rerun_seq_N", "\n".join(sent(lg2) + [json.dumps(calls(lg2)), u.stdout])).splitlines()])
            assert len(solves(lg1)) >= 2, r.stdout[-800:]
            for x in (lg, lg1, lg2):
                t = t.replace(str(x), "<LOG>")
            return re.sub(r"PID: \d+|apptainer_job_\d+", "<P>", rid(t)).replace(str(d0), "<D>")
        return make
    same_as_base("노드 키 없음 — submit 스크립트·화면, 잡 안에서 부른 명령·실행 폴더, rerun --sequential", whole({}))
    same_as_base("nodes_per_job 1 + mpi_enabled — 같다", whole({"nodes_per_job": 1, "mpi_enabled": True}))
    same_as_base("--sequential --nodes 2, 노드 키 없음 — 같다", whole({}, "--sequential", "--nodes", "2"))
    # nodes_per_job 을 나중에 더해도 옛(노드 1) 스크립트의 rerun 은 예전 그대로 로컬 폴더에서
    if (BASE / "KooChainRun").exists():
        seen = []
        for tree in (CODE, BASE):
            d, rcp = cum_campaign("a259_old", MULTI, steps=1, tree=tree)
            _p, log = submit(BASE, d, rcp)
            q, log = job(does(log)[0], d)
            seen.append((q.returncode, [c for c in calls(log) if c[0] == "srun"], [re.sub(r"apptainer_job_\d+", "J", x["cwd"]).replace(str(d), "<D>")
                                                                                  for x in solves(log)]))
        check("(6) 고치기 전 submit 이 만든 노드 1 스크립트를 돌리면(rerun) 예전처럼 노드 로컬 폴더 · 같은 srun 줄", seen[0] == seen[1]
              and seen[0][2] == ["<D>/node_local/J/Run_1"], seen)


# ══ [A277] kill_dyna.sh 의 노드 목록 ══════════════════════════════════════════════════════════════
def kill_dyna(d, *args, **environ):
    """그 캠페인 폴더의 kill_dyna.sh 를 bash 로(가짜 squeue·sacct·lstc·ssh·scontrol) → (프로세스, 회수 대상, 정리 노드, 기록 폴더)."""
    log = new_dir("log")
    p = run(["bash", d / "kill_dyna.sh", *args], d, log, USER="tester", **environ)
    got = [ln.strip()[len("[dry-run] "):] for ln in p.stdout.splitlines() if ln.strip().startswith("[dry-run] ")]
    return p, sorted(x.split(" — ")[0] for x in got if "@" in x), sorted(x.split(" ")[0] for x in got if "프로세스 정리" in x), log


def test_a277():
    print("[A277] kill_dyna.sh — 대괄호 안 쉼표가 든 노드 목록")
    d, rcp = drop_campaign(new_dir("a277"), angles=4)
    (d / "jobs.json").write_text(json.dumps({"jobs": {str(i + 1): {"job_id": str(1001 + i)} for i in range(4)}}))
    hold = lambda pid, host, hh="09:00": f"tester {pid}@{host} MPPDYNA 16 Wed Dec 23 {hh}"  # noqa: E731
    cluster = {"squeue": {"1001": "node[001,003]", "1002": ""},
               "sacct": ["node[001-003,007]", "a[1-2],b3", "None assigned", "r[1-2]n[09-10]", "solo"],
               # 남의 캠페인(내 계정) 잡 2001 이 other[011,013] 과 node[005,007] 에서 돈다 — 거기 홀드는 건드리지 않는다
               "running": ["2001|RUNNING|2026-12-23T08:00:00|other[011,013]", "2002|RUNNING|2026-12-23T08:00:00|node[005,007]"],
               "holds": [hold(11, "node001"), hold(13, "node003"), hold(17, "node007"), hold(21, "a2"), hold(23, "b3"), hold(29, "r2n10"),
                         hold(31, "other013"), "someone 99@node001 MPPDYNA 16 Wed Dec 23 09:00"],
               "hostlists": {"node[001,003]": ["node001", "node003"], "node[001-003,007]": ["node001", "node002", "node003", "node007"],
                             "a[1-2],b3": ["a1", "a2", "b3"], "r[1-2]n[09-10]": ["r1n09", "r1n10", "r2n09", "r2n10"], "solo": ["solo"],
                             "other[011,013]": ["other011", "other013"], "node[005,007]": ["node005", "node007"]}}
    nodes = ["a1", "a2", "b3", "node001", "node002", "node003", "node007", "r1n09", "r1n10", "r2n09", "r2n10", "solo"]
    zombies = ["11@node001", "13@node003", "21@a2", "23@b3", "29@r2n10"]
    for label, sc in (("scontrol 있음", ""), ("scontrol 없음", "absent")):
        p, lic, proc, log = kill_dyna(d, "--dry-run", D23_CLUSTER=json.dumps(cluster), D23_SCONTROL=sc)
        check(f"({label}) node[001,003]·node[001-003,007]·a[1-2],b3·r[1-2]n[09-10] → 프로세스 정리 노드 {len(nodes)} 대(None assigned 는 빼고)",
              proc == nodes and f"사용한 노드: {len(nodes)}개" in p.stdout, f"{proc} {p.stdout[:500]}")
        check(f"  라이선스 회수도 같은 노드로 — 다섯 · 도는 잡(other[011,013]·node[005,007])의 노드 홀드는 회수하지 않는다", lic == zombies,
              f"{lic} {p.stdout[:900]}")
        check("  --dry-run 은 lstc_qkill·pkill 을 부르지 않는다", not calls(log, "lstc_qkill") and not calls(log, "pkill")
              and not any("pkill" in " ".join(c) for c in calls(log, "ssh")), calls(log)[-5:])
    p, _l, _p, log = kill_dyna(d, D23_CLUSTER=json.dumps(cluster))
    ssh = sorted(re.search(r"@(\S+)", " ".join(c)).group(1) for c in calls(log, "ssh") if "pkill" in c[-1])
    check("실제 갈래(가짜 lstc_qkill·ssh) — 회수 다섯과 노드 정리 열두 대가 위와 같다 · 종료 0", p.returncode == 0 and ssh == nodes
          and sorted(c[1] for c in calls(log, "lstc_qkill")) == zombies, f"rc={p.returncode} {ssh} {calls(log, 'lstc_qkill')} {p.stdout[-500:]}")
    one = dict(cluster, squeue={"1001": "node001"}, sacct=["node001", "node002", "None assigned"], running=[], holds=[hold(11, "node001")])
    p, lic, proc, log = kill_dyna(d, "--dry-run", D23_CLUSTER=json.dumps(one))
    check("단일 노드 잡만이면 예전과 같은 대상(None assigned 의 assigned 는 노드가 아니다)", (lic, proc) == (["11@node001"], ["node001", "node002"]),
          f"{lic} {proc}")


# ══ [A275]·[A274] 배치 사전 생성 — 옛 .done · 끝 코드 ═════════════════════════════════════════════════════════
def test_a275():
    print("[A275] 배치 submit 을 다시 할 때 앞 실행의 .done 으로 옛 덱을 내지 않는다")
    d, rcp = batch_campaign("a275")
    deck = {"D23_DECK": str(d / "output/pregenerated/Run_{}/DropSet.k")}
    p, log = batch_submit(CODE, d, rcp, D23_KMM_TAG=" 첫덱", **deck)
    first = (log / "deck_at_sbatch.txt").read_text().split()
    p2, log2 = batch_submit(CODE, d, rcp, D23_KMM_TAG=" 새덱", D23_KMM_SLOW=5, **deck)
    at = (log2 / "deck_at_sbatch.txt").read_text().split()
    check("(1) KMM 이 덱을 5 초 뒤에 쓰는 둘째 submit — sbatch 셋 모두 그때 덱이 새것(옛 .done 이 아니라 이번 것을 본다)",
          p.returncode == p2.returncode == 0 and first == ["첫덱"] * 3 and at == ["새덱"] * 3, f"{first} {at} {p2.stdout[-500:]}")
    p3, log3 = batch_submit(CODE, d, rcp, D23_KMM_RC=1, **deck)
    left = sorted(x.name for x in (d / "output/pregenerated").glob("Run_*/DropSet.k"))
    check("(2) 셋째 submit 의 KMM 이 덱을 쓰기 전에 죽으면 옛 덱으로 한 건도 내지 않는다 · 옛 덱 파일은 지우지 않는다",
          not calls(log3, "sbatch") and len(left) == 3, f"{len(calls(log3, 'sbatch'))} {left} {p3.stdout[-400:]}")


def test_a274():
    print("[A274] 배치 KMM 이 덱을 다 만들지 못하면 submit 종료 1")
    d, rcp = batch_campaign("a274_0")
    p, log = batch_submit(CODE, d, rcp, D23_KMM_RC=1)
    check("(1) KMM 종료 1 · 덱 0 → sbatch 0 번 · 🔴 · 종료 1", p.returncode == 1 and not calls(log, "sbatch") and "🔴" in p.stdout
          and "3개 가운데 3개" in p.stdout, f"rc={p.returncode} {p.stdout[-900:]}")
    d, rcp = batch_campaign("a274_2")
    p, log = batch_submit(CODE, d, rcp, D23_KMM_N=2, D23_KMM_N_RC=1)
    jobs = json.loads((d / "jobs.json").read_text())["jobs"]
    check("(2) 셋 가운데 둘만 만들고 KMM 종료 1 → 둘은 내고(jobs.json 에도) 🔴 · 종료 1(누적 submit 의 일부 실패와 같다)",
          p.returncode == 1 and len(calls(log, "sbatch")) == 2 and sorted(jobs) == ["1", "2"] and "3개 가운데 1개" in p.stdout,
          f"rc={p.returncode} {sorted(jobs)} {p.stdout[-900:]}")
    check("  덱이 없는 DOE 3 을 짚고, 잡이 KMM 을 직접 돌리는 rerun --sequential 을 권한다", "덱이 없는 DOE [3]" in p.stdout
          and "--sequential" in p.stdout.split("🔴")[-1], p.stdout[-600:])
    log2 = new_dir("log")
    q = kcr(CODE, ["rerun", d, "--force", "--sequential", "--nodes", "1"], d, log2, D23_FIRST_JOB=2001)
    s = sent(log2)
    check("  그 rerun 은 DOE 3 을 --skip-koomeshmodifier 없이 낸다", q.returncode == 0 and len(s) == 1 and "--doe 3\n" in s[0]
          and "--skip-koomeshmodifier" not in s[0], f"{q.returncode} {len(s)} {q.stdout[-600:]}")
    d, rcp = batch_campaign("a274_sb")
    p, log = batch_submit(CODE, d, rcp, D23_SBATCH_FAIL="2")
    check("(3) 덱은 다 있는데 sbatch 하나가 실패해도 🔴 · 종료 1", p.returncode == 1 and len(calls(log, "sbatch")) == 3
          and "3개 가운데 1개" in p.stdout, f"rc={p.returncode} {p.stdout[-700:]}")
    d, rcp = batch_campaign("a274_ok")
    p, log = batch_submit(CODE, d, rcp)
    check("(4) 모두 내면 예전처럼 종료 0 · 🔴 없음", p.returncode == 0 and len(calls(log, "sbatch")) == 3 and "🔴" not in p.stdout, p.stdout[-400:])


def test_a282():
    print("[A282] 배치 KMM 이 덱을 다 만든 뒤 0 이 아닌 코드로 끝나면 submit 종료 1")
    d, rcp = batch_campaign("a282")
    p, log = batch_submit(CODE, d, rcp, D23_KMM_N_RC=3)
    last = p.stdout.split("🔴")[-1]
    check("(1) 덱 셋 · KMM 종료 3 → 셋 다 냈다는 것·종료 코드·stop 을 짚는 🔴 뒤 종료 1", p.returncode == 1 and len(calls(log, "sbatch")) == 3
          and "종료 코드 3" in last and "KooChainRun stop" in last and "덱이 없는 DOE" not in p.stdout, f"rc={p.returncode} {p.stdout[-900:]}")
    global MODEL
    sys.path.insert(0, str(ROOT / "tests"))
    import test_pre_deferred_e1 as E1
    keep, lines = MODEL, E1.DROP_DECK.splitlines()
    i = next(k for k, x in enumerate(lines) if x.startswith("*ELEMENT_SOLID")) + 1
    while lines[i].startswith("$"):
        i += 1
    MODEL = "\n".join(lines[:i] + [f"{9001:8d}{99:8d}" + lines[i][16:]] + lines[i:]) + "\n"   # PID 99 를 정의한 *PART 가 없는 요소
    try:
        d, rcp = batch_campaign("a282_real", kmm=E1.KMM_SRC)
        p, log = batch_submit(CODE, d, rcp)
    finally:
        MODEL = keep
    lg = (d / "output/slurm_scripts/batch_koomeshmodifier.log").read_text(errors="replace")
    check("(2) 진짜 KMM — *PART 없는 요소가 든 덱이면 로그에 요소 소실, submit 은 🔴 · 종료 1", p.returncode == 1 and "요소 소실" in lg
          and "종료 코드 3" in p.stdout.split("🔴")[-1], f"rc={p.returncode} {p.stdout[-700:]} {lg[-500:]}")


def test_a283():
    print("[A283] rerun --exclude-nodes — 압축 표기 노드 목록")
    d, rcp = drop_campaign(new_dir("a283"), angles=4)
    submit(CODE, d, rcp)
    names = [f"node{i:03d}" for i in (1, 2, 3, 4)]
    cluster = {"idle": "node[001-004]", "sacct": ["node[001,003]", "None assigned"],
               "hostlists": {"node[001-004]": names, "node[001,003]": names[::2], "node002,node[003-004]": names[1:]}}
    env = {"D23_SACCT": json.dumps({str(1001 + i): "FAILED" for i in range(4)}), "D23_FIRST_JOB": 2001}

    def rerun(nodes, c=cluster, *extra, **more):
        log = new_dir("log")
        q = kcr(CODE, ["rerun", d, "--force", "--exclude-nodes", nodes, *extra], d, log, D23_CLUSTER=json.dumps(c), **env, **more)
        s = sent(log)
        return q, s, sorted({x.split("=", 1)[1] for t in s for x in t.splitlines() if x.startswith("#SBATCH --exclude=")}), log
    q, s, ex, _ = rerun("auto", cluster, "--sequential")
    check("(1) auto — 실패한 두 노드 잡 node[001,003] → 빈 네 노드에서 둘을 빼 칸 2 개 · --exclude=node001,node003",
          q.returncode == 0 and len(s) == 2 and ex == ["node001,node003"], f"{q.returncode} {len(s)} {ex} {q.stdout[-600:]}")
    q, s, ex, _ = rerun("node002,node[003-004]", cluster, "--sequential")
    check("(2) 손으로 준 node002,node[003-004] → 칸 1 개 · 세 노드", len(s) == 1 and ex == ["node002,node003,node004"], f"{len(s)} {ex} {q.stdout[-600:]}")
    q, s, ex, log = rerun("node002, node004", cluster, "--sequential")
    check("(3) 대괄호 없는 목록은 예전 그대로(scontrol 은 빈 노드를 펼 때만)", len(s) == 2 and ex == ["node002,node004"]
          and [c[-1] for c in calls(log, "scontrol")] == ["node[001-004]"], f"{len(s)} {ex} {calls(log, 'scontrol')}")
    q, s, ex, log = rerun("node[001,003]", cluster, D23_SCONTROL="absent")
    got = [c[c.index("--exclude") + 1] for c in calls(log, "sbatch") if "--exclude" in c]
    check("(4) scontrol 이 없으면 준 글 그대로 --exclude 에(sbatch 는 압축 표기를 읽는다)", len(got) == 4 and set(got) == {"node[001,003]"}, f"{got} {q.stdout[-500:]}")


# ══ [A273]·[A276] large-scale — --partition·--memory · scratch_run + 다중 노드 ═══════════════════════════════════
def test_a273():
    print("[A273] submit --mode large-scale --partition·--memory → 단계 배열의 #SBATCH")
    pm = lambda log: [(directives(s).get("partition"), directives(s).get("mem")) for s in sent(log)]  # noqa: E731
    envv = {"partition": "normal", "memory": "64G"}
    d, rcp = drop_campaign(new_dir("a273"), steps=2, env=envv)
    p, log = ls_submit(CODE, d, rcp, "--partition", "long", "--memory", "8G")
    check("(1) --partition long --memory 8G → 두 단계 배열의 --partition=long·--mem=8G(environment 를 이긴다) · 화면에도",
          p.returncode == 0 and pm(log) == [("long", "8G")] * 2 and "long" in p.stdout and "8G" in p.stdout, f"{p.returncode} {pm(log)}")
    d, rcp = drop_campaign(new_dir("a273_one"), steps=2, env=envv)
    p, log = ls_submit(CODE, d, rcp, "--partition", "long", "--time-limit", "10:00:00")
    asked = [c[c.index("-p") + 1] for c in calls(log, "sinfo") if "%l" in c and "-p" in c]
    check("(2) 하나만 주면 다른 것은 environment 그대로 · 시간 제한의 파티션 최대도 준 파티션으로 묻는다",
          pm(log) == [("long", "64G")] * 2 and set(asked) <= {"long"}, f"{pm(log)} {asked}")
    d, rcp = drop_campaign(new_dir("a273_rr"), steps=2, env=envv)
    p, log = ls_submit(CODE, d, rcp, "--partition", "long", "--memory", "8G", D23_SBATCH_FAIL="2")
    for t in range(2):
        s = d / "data" / "D23" / f"runid_{t:05d}" / "Step001"
        s.mkdir(parents=True, exist_ok=True)
        (s / ".lock").write_text('{"exit_code": 0}\n')
    log2 = new_dir("log")
    q = kcr(CODE, ["rerun", d, "--force"], d, log2, D23_FIRST_JOB=2001, D23_SACCT=json.dumps({f"1001_{t}": "COMPLETED" for t in range(2)}))
    check("(3) Step 2 sbatch 실패 → rerun 이 만든 Step 2 배열도 long·8G", p.returncode == 1 and q.returncode == 0 and pm(log2) == [("long", "8G")],
          f"{p.returncode} {q.returncode} {pm(log2)} {q.stdout[-700:]}")
    d0, rcp0 = drop_campaign(new_dir("a273_none"), steps=2, env=envv)

    def make(tree, dd):
        shutil.copytree(d0, dd, dirs_exist_ok=True)
        rc = dd / "runner_config.json"
        rc.write_text(rc.read_text(encoding="utf-8").replace(str(d0), str(dd)), encoding="utf-8")
        q, lg = ls_submit(tree, dd, rc, D23_SBATCH_FAIL="2")   # 못 낸 단계 기록(jobs.json unsubmitted)까지 견준다
        files = sorted(x for x in dd.rglob("*") if x.is_file())
        t = "\n".join([q.stdout, json.dumps(calls(lg)), *sent(lg), *(f"{x}\n{x.read_text(encoding='utf-8')}" for x in files)])
        return re.sub(r'"config_sha256": "\w+"', "<SHA>", t)   # 경로가 든 파일의 해시
    same_as_base("둘 다 없음 — sbatch 인자·스크립트·화면·jobs.json(unsubmitted 까지) 모두", make)


def test_a276():
    print("[A276] large-scale + scratch_run + nodes_per_job 2 이상 → scratch 를 끈다")
    scr = {"scratch_run": {"enabled": True, "scratch_base": "/scratch"}}
    d, rcp = drop_campaign(new_dir("a276"), steps=2, env={**scr, "nodes_per_job": 2})
    p, log = ls_submit(CODE, d, rcp)
    check("(1) WARNING 한 번 · 두 단계 배열 --nodes=2 · 스크립트에 scratch 가 없다(공유 단계 폴더에서 돈다)", p.returncode == 0
          and p.stdout.count("nodes_per_job 2 이상 + scratch_run") == 1 and "Scratch Run: 활성" not in p.stdout
          and [directives(s).get("nodes") for s in sent(log)] == ["2", "2"] and not any("SCRATCH_DIR" in s or "/scratch" in s for s in sent(log)),
          f"{p.returncode} {[('SCRATCH_DIR' in s) for s in sent(log)]} {p.stdout[-700:]}")
    d2, rcp2 = drop_campaign(new_dir("a276_plain"), steps=2, env={"nodes_per_job": 2})
    _p, log2 = ls_submit(CODE, d2, rcp2)
    check("  그 스크립트는 scratch_run 을 주지 않은 것과 같다", [s.replace(str(d), "<D>") for s in sent(log)] == [s.replace(str(d2), "<D>") for s in sent(log2)])

    for label, env in (("노드 1 + scratch_run", scr), ("노드 2, scratch 없음", {"nodes_per_job": 2})):
        def make(tree, dd, env=env):
            d0, rc = drop_campaign(dd / "c", steps=2, env=env)
            q, lg = ls_submit(tree, d0, rc)
            return "\n".join([q.stdout, json.dumps(calls(lg)), *sent(lg)])
        same_as_base(f"{label} — 화면·스크립트 그대로", make)


TESTS = {"A232": test_a232, "A260": test_a260, "A262": test_a262, "A259": test_a259, "A277": test_a277, "A275": test_a275, "A274": test_a274, "A282": test_a282, "A283": test_a283,
         "A273": test_a273, "A276": test_a276}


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
