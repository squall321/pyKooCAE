# 전처리 미룬 일 묶음 C4(KooChainRun 남은 것 — lock·include 이월·DeckScan·캠페인 훑기·large-scale·시험 환경)를 가짜 실행 파일로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c4.py [A95 …]
      (인자를 주면 그 항목만. 실제 sbatch·scontrol·LS-DYNA 는 부르지 않는다 — pkill·fusermount·findmnt 는 기록만 하는 가짜를
       PATH 앞에 둔다. SLURM_JOB_ID 는 지우고 시작한다)

  [A95] 잡 스크립트 첫머리의 `find <output_dir> -name "*.lock" -mmin +10 -delete` — flock 은 mtime 을 바꾸지 않아 캠페인이 10 분을
        넘으면 잡이 뜰 때마다 simulation_index.json.lock 을 지웠다(쥐고 있어도). 지운 뒤 여는 쪽은 새 inode 에 잠금을 걸어 상호배제가
        깨진다(러너 a878852 의 「lock 파일을 지우지 말 것」과 어긋남). 잡 스크립트 넷(submit·scratch·sequential·rerun --sequential)에
        lock 을 지우는 줄이 없고, 쥔 lock(20 분 묵음)이 그대로 남아 새로 여는 쪽이 배타 잠금을 얻지 못한다. 줄을 지운 것 말고는
        바꾸기 전 코드와 바이트 같다(test_kcr_doe_schedule [0]·test_pre_deferred_c2 [A48]·test_vibration_regression [R9] 의 GOLDEN 은
        그 줄을 norm 이 빼고 다시 뽑았다)
"""
import contextlib
import fcntl
import io
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

FAILS = []
SKIPS = []

# ── 안전 장치 — 헤드 노드에서 러너 정리(pkill -u 사용자 squashfuse)가 돌면 다른 세션의 컨테이너가 죽는다(11-17 사고) ──
os.environ.pop("SLURM_JOB_ID", None)
os.environ.pop("SLURM_RESTART_COUNT", None)
if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp")
    sys.exit(2)
WORK = Path(tempfile.mkdtemp(prefix="c4_"))
SAFE_BIN = WORK / "safe_bin"
SAFE_BIN.mkdir()
for _n in ("pkill", "fusermount", "findmnt"):
    (SAFE_BIN / _n).write_text(f'#!/bin/bash\necho "$@" >> "{SAFE_BIN}/{_n}.calls"\nexit 0\n')
    os.chmod(SAFE_BIN / _n, 0o755)
os.environ["PATH"] = f"{SAFE_BIN}:{os.environ['PATH']}"
os.environ["APPTAINERENV_PREPEND_PATH"] = str(SAFE_BIN)
os.environ["KCR_HEALTH"] = "off"
logging.basicConfig(level=logging.INFO, handlers=[logging.NullHandler()])


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:700]))


def n_lines(p):
    return len(Path(p).read_text().splitlines()) if Path(p).exists() else 0


def load_kcr():
    import test_kcr_endtime_presim as EPT
    with contextlib.redirect_stdout(io.StringIO()):
        return EPT.load_kcr()


def sched_mod():
    import test_kcr_doe_schedule as T
    return T


def prepared_env(tag, **env):
    """v134 시험의 10 DOE 캠페인(표 없음) + environment 덮어쓰기 → (폴더, runner_config 경로)."""
    T = sched_mod()
    tmp, rcp = T.prepared(f"c4_{tag}", table=False)
    rc = json.loads(Path(rcp).read_text(encoding="utf-8"))
    rc["environment"].update(env)
    Path(rcp).write_text(json.dumps(rc, indent=1), encoding="utf-8")
    return tmp, rcp


# ── [A95] 잡 스크립트가 쥔 lock 을 지우지 않는다 ─────────────────────────────────────
LOCK_DELETE = re.compile(r"\.lock\b.*(-delete\b|\brm\b)|\brm\b.*\.lock\b")


def job_scripts(kcr):
    """잡 스크립트 넷 {경로: (output_dir, {이름: 글})} — submit·scratch submit·--sequential·rerun --sequential."""
    T = sched_mod()
    out = {}
    tmp, rcp = prepared_env("a95_sub")
    out["submit"] = (tmp, rcp, T.run_submit(kcr, rcp))
    tmp, rcp = prepared_env("a95_scr", scratch_run={"enabled": True, "scratch_base": "/scratch"})
    out["scratch"] = (tmp, rcp, T.run_submit(kcr, rcp))
    tmp, rcp = prepared_env("a95_seq")
    out["sequential"] = (tmp, rcp, T.run_submit(kcr, rcp, sequential=True, nodes=3))
    tmp, rcp = prepared_env("a95_rr")
    T.run_submit(kcr, rcp)
    out["rerun_sequential"] = (tmp, rcp, T.run_rerun(kcr, tmp, sequential=True, nodes=3))
    res = {}
    for k, (tmp, rcp, r) in out.items():
        od = json.loads(Path(rcp).read_text(encoding="utf-8"))["project"]["output_dir"]
        res[k] = (od, {n: v for n, v in r["files"].items() if n.endswith(".sh")})
    return res


def held_lock_kept(lines, out_dir):
    """out_dir/simulation_index.json.lock 을 20 분 묵혀 쥔 채 lines(잡 스크립트의 lock 지우는 줄)를 돌린 뒤 — 파일이 같은 inode 로
    남고, 러너와 같은 열기(_open_lock)로 새로 연 쪽이 배타 잠금을 얻지 못하면 True(상호배제 그대로)."""
    from Runner.CumulativeScenarioRunner import _open_lock
    lock = Path(out_dir) / "simulation_index.json.lock"
    fd = _open_lock(str(lock))
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        old = time.time() - 20 * 60
        os.utime(lock, (old, old))
        ino = os.stat(lock).st_ino
        for ln in lines:
            subprocess.run(["bash", "-c", ln], capture_output=True, timeout=120,
                           env={"PATH": f"{SAFE_BIN}:/usr/bin:/bin", "HOME": str(WORK)})
        same = lock.exists() and os.stat(lock).st_ino == ino
        fd2 = _open_lock(str(lock))
        try:
            fcntl.flock(fd2, fcntl.LOCK_EX | fcntl.LOCK_NB)
            second = True
        except BlockingIOError:
            second = False
        finally:
            os.close(fd2)
        return same and not second
    finally:
        os.close(fd)


def test_a95():
    print("[A95] 잡 스크립트 첫머리 stale lock find — 쥔 simulation_index.json.lock 을 지우지 않는다")
    kcr = load_kcr()
    for path, (out_dir, sh) in job_scripts(kcr).items():
        dels = [ln.strip() for v in sh.values() for ln in v.splitlines() if LOCK_DELETE.search(ln)]
        check(f"{path}: 잡 스크립트 {len(sh)}개에 lock 을 지우는 줄이 없다", sh and not dels, dels[:2])
        check(f"{path}: 20 분 묵은 쥔 index lock — 잡 스크립트 첫머리 뒤에도 같은 inode, 새로 여는 쪽은 배타 잠금 못 얻음",
              held_lock_kept(dels, out_dir), dels[:1])
        bad = [n for n, v in sh.items() if subprocess.run(["bash", "-n"], input=v, capture_output=True, text=True).returncode]
        check(f"{path}: bash -n 통과", not bad, bad)


TESTS = {"A95": test_a95}


def main():
    picked = [a for a in sys.argv[1:] if a in TESTS] or list(TESTS)
    for name in picked:
        try:
            TESTS[name]()
        except Exception as e:   # 고치기 전 코드로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{name} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
    pk = SAFE_BIN / "pkill.calls"
    check("가짜 pkill 은 한 번도 불리지 않았다(진짜 pkill 도 없다)", n_lines(pk) == 0, f"{n_lines(pk)}")
    print()
    for s in SKIPS:
        print("  건너뜀: " + s)
    if FAILS:
        print("FAIL %d:" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK" + (f" (건너뜀 {len(SKIPS)})" if SKIPS else ""))


if __name__ == "__main__":
    main()
