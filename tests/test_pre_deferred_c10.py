# 전처리 미룬 일 묶음 C10(문서 정리가 찾은 KooChainRun 결함 — 코어 과할당·진동 섞인 시퀀스·remesh_tetra·도움말·시험)을 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c10 venv312/bin/python tests/test_pre_deferred_c10.py [A218 …]
      (인자를 주면 그 항목만. 실제 sbatch·scancel·scontrol·squeue·LS-DYNA 는 부르지 않는다 — Slurm 명령은 subprocess 가로채기,
      LS-DYNA·mpirun 은 받은 인자만 적는 가짜, 러너 정리 경로(pkill)는 가짜만 PATH 앞에 두고 SLURM_JOB_ID 없이 돈다)
      C10_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 나무
      /data/koopark/Test_pre_deferred_20261128/c10_base 에서 FAIL 이 나는지 보는 용도). 가짜 Slurm·가로채기는
      tests/test_pre_deferred_c5.py, 러너·Designer 도우미는 tests/test_pre_deferred_t1.py 것을 같은 나무로.
      --print-golden : GOLDEN 값을 뽑는다(고치기 전 나무 C10_ROOT=…/c10_base 에서만 뜻이 있다)

  [A218] 러너의 LS-DYNA ncpu 기본은 32 인데 submit 의 #SBATCH --ntasks 는 --ncpu-per-job > environment.ncpu > 16 이고
         --ncpu-per-job 은 러너로 가지 않았다 — environment.ncpu 가 없으면 16 코어 잡이 LS-DYNA 를 32 로, --ncpu-per-job 8 이면
         environment.ncpu 로 돌았다(과할당) → 정본은 submit 이 정한 잡 코어 수(= --ntasks). KooChainRun 잡 스크립트(KCR_JOB_SCRIPT 를
         내보낸다) 안의 러너는 Slurm 이 주는 SLURM_NTASKS 를 LS-DYNA ncpu=·-np 로 쓴다. 판정: 러너 단위(잡 안·밖, 다른 잡 스크립트,
         값이 같으면 environment.ncpu 그대로, 못 읽는 값), submit·--sequential·rerun --sequential 잡 스크립트의 --ntasks 를 Slurm 처럼
         SLURM_NTASKS 로 준 러너의 실제 실행 인자(ncpu=·-np)가 같다, 잡 스크립트 바이트(GOLDEN — environment.ncpu 가 있는 캠페인·
         --ncpu-per-job 캠페인·없는 캠페인 모두 고치기 전과 같다)
"""
import contextlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("C10_ROOT"):
    os.environ["C5_ROOT"] = os.environ["C10_ROOT"]   # C5 도우미(가짜 Slurm·가로채기)·T1 도우미(러너·Designer)도 같은 나무로
else:
    os.environ.pop("C5_ROOT", None)
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_c5 as c5   # noqa: E402 — TMPDIR 검사·SLURM_JOB_ID 빼기·시험할 나무(CODE)·Runner 묶기

t1 = c5.t1
CODE = c5.CODE
PY = c5.PY
FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 고치기 전 나무(c10_base = 9c7f1e05)에서 --print-golden 으로 뽑은 sha256
    # A218 — 누적 submit·--sequential 잡 스크립트(output/slurm_scripts/*.sh, 임시 폴더·KooChainRun 경로는 자리표)
    "a218_noncpu_submit": "81cf0c54f11a89dcea1233a13b6b746f48f6b7384057dde7fa9bcb808933523d",
    "a218_noncpu_sequential": "7591ef35385c1ea38fd34b3882739c71d20fe3f882bcde34e8023e2cfb675f81",
    "a218_ncpu32_flag8_submit": "4ae7ebe23a5e7d57a7050558a66ab550014f98721d2f427185d39bfe5af00ccf",
    "a218_ncpu32_flag8_sequential": "f82c7ddde9db0684eeb8b5102cbf1fbea5c84cea7c3aa54248df50686fbdc7ea",
    "a218_ncpu12_submit": "25b3d7def67605b9b906d75999eb6df748435748f2d643f48231723a7766e402",
    "a218_ncpu12_sequential": "35fb35c4768d25ad4553aad880c15e2b6a5589bcdd42858576aa533c294e7352",
}


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


def golden(key, text, label):
    h = t1.sha(text)
    if PRINT_GOLDEN:
        print(f'    "{key}": "{h}",')
        return
    check(f"[GOLDEN] {label}", GOLDEN.get(key) == h, f"{key}: {h} != {GOLDEN.get(key)}")


# ── [A218] 잡 코어 수 — sbatch --ntasks 와 러너의 LS-DYNA ncpu ─────────────────────────────────
FAKE_SOLVER = r'''#!{py}
# 가짜 LS-DYNA·mpirun — 받은 인자를 한 줄(JSON)로 적고 끝난다
import json, sys
with open({log!r}, "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
'''


@contextlib.contextmanager
def job_env(**kv):
    """잡 환경 흉내 — SLURM_NTASKS·KCR_JOB_SCRIPT 를 주어진 값만 잠깐 둔다. SLURM_JOB_ID 는 두지 않는다(러너 정리 길은 돌지 않는다)."""
    keys = ("SLURM_NTASKS", "KCR_JOB_SCRIPT")
    old = {k: os.environ.pop(k, None) for k in keys}
    os.environ.update({k: str(v) for k, v in kv.items() if v is not None})
    try:
        yield
    finally:
        for k, v in old.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def dyna_run(env, mpi=False, **job):
    """러너 LSDynaSolverRunner(시험 나무)로 가짜 LS-DYNA 를 한 번 → (실행 인자, 러너 로그 글, 성공). mpi 면 mpirun(같은 가짜)."""
    from Runner.CumulativeScenarioRunner import LSDynaSolverRunner
    d = Path(new_tmp("c10_dyna_"))
    log = d / "argv.jsonl"
    fake = d / "fake.py"
    fake.write_text(FAKE_SOLVER.format(py=PY, log=str(log)))
    os.chmod(fake, 0o755)
    e = dict(env, lsdyna_path=str(fake), squashfuse_cleanup="job")   # job — 잡 밖이면 exec 뒤 기다리지 않는다(실행 줄은 같다)
    for k in ("lsdyna_apptainer_sif", "apptainer_sif"):
        e.pop(k, None)
    if mpi:
        e.update(mpi_enabled=True, mpi_path=str(fake))
    Path(d, "deck.k").write_text("*KEYWORD\n*END\n")
    with job_env(**job), t1.captured() as cap:
        ok = LSDynaSolverRunner({"environment": e}).run(str(d / "deck.k"), str(d), timeout=60)
    lines = log.read_text().splitlines() if log.exists() else []
    return (json.loads(lines[0]) if lines else []), cap.text(), ok


def used_ncpu(argv):
    """가짜가 받은 인자에서 LS-DYNA 코어 수 — mpirun '-np N' 또는 LS-DYNA 'ncpu=N'."""
    if "-np" in argv:
        return argv[argv.index("-np") + 1]
    return next((a[5:] for a in argv if a.startswith("ncpu=")), None)


def ntasks_of(script_text):
    m = re.search(r"^#SBATCH --ntasks=(\S+)$", script_text, re.M)
    return m.group(1) if m else None


def job_scripts(tmp, pattern):
    return sorted(Path(tmp, "output", "slurm_scripts").glob(pattern))


def scripts_digest(tmp, kcr_path):
    files = [(str(p), p.read_text(encoding="utf-8")) for p in job_scripts(tmp, "*.sh")]
    return c5.digest(files, [(kcr_path, "<KCR>"), (tmp, "<TMP>")])


def test_a218():
    print("[A218] 잡 코어 수 — 러너의 LS-DYNA ncpu 를 sbatch --ntasks(submit 의 --ncpu-per-job > environment.ncpu > 16)와 같게")
    t1.runner_env()   # 가짜 pkill·fusermount·findmnt 를 PATH 앞에(러너 정리 길은 SLURM_JOB_ID 가 없어 돌지 않지만 혹시라도)
    # (1) 러너 단위 — KooChainRun 잡 스크립트 안(KCR_JOB_SCRIPT)이면 Slurm 이 준 SLURM_NTASKS
    js = "/data/x/output/slurm_scripts/run_doe_001.sh"
    for label, env, job, want, note in (
            ("environment.ncpu 없음 · 잡 --ntasks 16", {}, {"SLURM_NTASKS": 16, "KCR_JOB_SCRIPT": js}, "16", True),
            ("environment.ncpu 32 · submit --ncpu-per-job 8 → --ntasks 8", {"ncpu": 32}, {"SLURM_NTASKS": 8, "KCR_JOB_SCRIPT": js},
             "8", True),
            ("environment.ncpu 12 · --ntasks 12(같음)", {"ncpu": 12}, {"SLURM_NTASKS": 12, "KCR_JOB_SCRIPT": js}, "12", False)):
        argv, log, ok = dyna_run(env, **job)
        check(f"(1) {label} → LS-DYNA ncpu={want}" + (" · 러너 로그에 까닭 한 줄(SLURM_NTASKS)" if note else " · 까닭 줄 없음"),
              ok and used_ncpu(argv) == want and (("SLURM_NTASKS" in log) == note), f"argv={argv} log={log[-300:]}")
    argv, log, ok = dyna_run({"ncpu": 32}, mpi=True, SLURM_NTASKS=8, KCR_JOB_SCRIPT=js)
    check("  (1) MPI(mpi_enabled, 한 노드) environment.ncpu 32 · --ntasks 8 → mpirun -np 8", ok and used_ncpu(argv) == "8",
          f"argv={argv}")
    # 대조 — 예전 그대로: 잡 밖(헤드·로컬)·KooChainRun 잡 스크립트가 아닌 Slurm 잡·못 읽는 SLURM_NTASKS
    for label, env, job, want in (
            ("잡 밖(SLURM_NTASKS 없음) · environment.ncpu 없음", {}, {"KCR_JOB_SCRIPT": js}, "32"),
            ("다른 잡 스크립트(KCR_JOB_SCRIPT 없음) · SLURM_NTASKS 4", {}, {"SLURM_NTASKS": 4}, "32"),
            ("다른 잡 스크립트 · environment.ncpu 6 · SLURM_NTASKS 1", {"ncpu": 6}, {"SLURM_NTASKS": 1}, "6"),
            ("잡 밖 · environment.ncpu 6", {"ncpu": 6}, {}, "6"),
            ("SLURM_NTASKS 'abc'(못 읽음) · environment.ncpu 없음", {}, {"SLURM_NTASKS": "abc", "KCR_JOB_SCRIPT": js}, "32")):
        argv, log, ok = dyna_run(env, **job)
        check(f"  (1) 대조 {label} → 예전 그대로 ncpu={want} · 까닭 줄 없음", ok and used_ncpu(argv) == want and "SLURM_NTASKS" not in log,
              f"argv={argv} log={log[-300:]}")

    # (2) submit 이 만든 잡 스크립트의 --ntasks 를 Slurm 처럼 SLURM_NTASKS 로 준 러너 — 실제 LS-DYNA 실행 인자가 같다
    kcr = c5.load_kcr()
    kcr_path = str(Path(kcr.__file__).resolve())
    cases = (("noncpu", None, {}, "16"), ("ncpu32_flag8", {"ncpu": 32}, {"ncpu_per_job": 8}, "8"),
             ("ncpu12", {"ncpu": 12}, {}, "12"))
    for tag, env, kw, want in cases:
        tmp, rcp = c5.cum_campaign(f"c10_a218_{tag}", env)
        renv = json.loads(Path(rcp).read_text(encoding="utf-8"))["environment"]
        out, code = c5.kcall(kcr.cmd_submit, c5.submit_args(rcp, **kw), c5.Rec(c5.sched().FakeSlurm(1001)))
        scripts = job_scripts(tmp, "run_doe_*.sh")
        nts = {ntasks_of(p.read_text(encoding="utf-8")) for p in scripts}
        txt = scripts[0].read_text(encoding="utf-8") if scripts else ""
        check(f"(2) {tag} submit → 종료 0 · DOE 잡 스크립트 10 · #SBATCH --ntasks={want} · KCR_JOB_SCRIPT 를 내보낸다",
              code in (0, None) and len(scripts) == 10 and nts == {want} and f'export KCR_JOB_SCRIPT="{scripts[0]}"' in txt,
              f"code={code} n={len(scripts)} ntasks={nts} {out[-300:]}")
        golden(f"a218_{tag}_submit", scripts_digest(tmp, kcr_path), f"{tag} submit 잡 스크립트 바이트(고치기 전과 같다)")
        for mpi in (False, True):
            argv, _log, ok = dyna_run(renv, mpi=mpi, SLURM_NTASKS=ntasks_of(txt), KCR_JOB_SCRIPT=str(scripts[0]) if scripts else "")
            check(f"  (2) {tag} 그 잡 안 러너 {'mpirun -np' if mpi else 'LS-DYNA ncpu='} {want} = --ntasks — 예전 "
                  f"{renv.get('ncpu', 32)}", ok and used_ncpu(argv) == want, f"argv={argv}")
        # --sequential(노드 3) — 칸 스크립트도 같다
        tmp2, rcp2 = c5.cum_campaign(f"c10_a218_{tag}_seq", env)
        c5.kcall(kcr.cmd_submit, c5.submit_args(rcp2, sequential=True, nodes=3, **kw), c5.Rec(c5.sched().FakeSlurm(1001)))
        seq = job_scripts(tmp2, "run_seq_*.sh")
        stxt = seq[0].read_text(encoding="utf-8") if seq else ""
        argv, _log, ok = dyna_run(renv, SLURM_NTASKS=ntasks_of(stxt), KCR_JOB_SCRIPT=str(seq[0]) if seq else "")
        check(f"  (2) {tag} --sequential 칸 스크립트 3 · --ntasks={want} · 그 잡 안 러너 ncpu={want}",
              len(seq) == 3 and {ntasks_of(p.read_text(encoding='utf-8')) for p in seq} == {want} and used_ncpu(argv) == want,
              f"n={len(seq)} argv={argv}")
        golden(f"a218_{tag}_sequential", scripts_digest(tmp2, kcr_path), f"{tag} --sequential 칸 스크립트 바이트(고치기 전과 같다)")
    # rerun --sequential — 다시 만든 칸 스크립트(--ntasks = environment.ncpu > 16)
    tmp3, rcp3 = c5.cum_campaign("c10_a218_rerun_seq", None)
    c5.kcall(kcr.cmd_submit, c5.submit_args(rcp3), c5.Rec(c5.sched().FakeSlurm(1001)))
    out3, code3 = c5.kcall(kcr.cmd_rerun, c5.rerun_args(tmp3, sequential=True, nodes=3), c5.Rec(c5.sched().FakeSlurm(2001)))
    rs = job_scripts(tmp3, "rerun_seq_*.sh")
    rtxt = rs[0].read_text(encoding="utf-8") if rs else ""
    renv3 = json.loads(Path(rcp3).read_text(encoding="utf-8"))["environment"]
    argv, _log, ok = dyna_run(renv3, SLURM_NTASKS=ntasks_of(rtxt), KCR_JOB_SCRIPT=str(rs[0]) if rs else "")
    check("(3) environment.ncpu 없음 rerun --sequential → 칸 스크립트 · --ntasks=16 · KCR_JOB_SCRIPT · 그 잡 안 러너 ncpu=16 — 예전 32",
          rs and ntasks_of(rtxt) == "16" and "export KCR_JOB_SCRIPT=" in rtxt and used_ncpu(argv) == "16",
          f"code={code3} n={len(rs)} argv={argv} {out3[-300:]}")


TESTS = {"A218": test_a218}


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
    real = {n: c5.n_calls(safe / f"{n}.calls") for n in ("pkill", "fusermount", "findmnt")}
    check(f"가짜 pkill·fusermount·findmnt 는 한 번도 불리지 않았다(러너 정리 길 없음): {real}", not any(real.values()), str(real))
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
