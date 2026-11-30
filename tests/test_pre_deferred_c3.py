# 전처리 미룬 일 묶음 C3(KooChainRun 판정·후처리 배선 — A84·A81·A80·A46·A47·A54·A58·A59)을 가짜 Slurm·가짜 솔버로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c3.py [A84 …]
      (인자를 주면 그 항목만. 실제 sbatch·squeue·scontrol·LS-DYNA 는 부르지 않는다 — subprocess.run·os.system 을 가로챈다)

  [A84] 조회 명령(diagnose·status)이 simulation_index.json 을 다시 쓰지 않는다 (smarttwinmcp 요청 11-30)
      scratch_run 캠페인(simulation_index_doe_*.json 이 있음)에서 diagnose → JobManager.get_doe_status → _load_simulation_index 가
      DOE 별 index 를 병합해 메인 simulation_index.json 을 원자적으로 덮어썼다(없으면 새로 만들었다). → 조회 길은 병합을 메모리로만.
      메인 index 의 바이트·mtime 이 그대로이고 없던 파일도 생기지 않는다. 진단 내용은 병합본으로(DOE 별 index 의 실패가 보인다).
      status(KC-06 CampaignStatus)는 이미 읽기만 했다 — 지키는 판정. rerun(--dry-run 포함)은 예전처럼 병합본을 메인 index 에 쓴다
"""
import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import test_kcr_doe_schedule as T  # noqa: E402  (prepare·가짜 KMM·KCR 불러오기 도우미 — v134 시험)

EPT = T.EPT
FAILS = []


def check(name, cond, detail=""):
    print("  %-70s %s" % (name[:70], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


class FakeSlurm:
    """subprocess.run 가로채기 — sacct(State 하나 질의)는 states 의 그 작업 상태를, sinfo·squeue·scontrol 은 빈 답을 준다.
    sbatch 는 적기만 하고 번호를 준다. 다른 명령은 시험을 멈춘다."""

    def __init__(self, states=None, first=9001):
        self.states, self.calls, self.sbatch, self.next = dict(states or {}), [], [], first

    def __call__(self, cmd, *a, **k):
        self.calls.append(list(cmd))
        cp = lambda out, rc=0: subprocess.CompletedProcess(cmd, rc, stdout=out, stderr="")  # noqa: E731
        if cmd[0] == "sbatch":
            self.sbatch.append(list(cmd[1:]))
            self.next += 1
            return cp(f"Submitted batch job {self.next - 1}\n")
        if cmd[0] == "sacct":
            ids = cmd[cmd.index("-j") + 1].split(",") if "-j" in cmd else []
            if "--format=State" in cmd and ids:
                return cp(self.states[ids[0]] + "\n" if ids[0] in self.states else "")
            return cp("")
        if cmd[0] in ("sinfo", "squeue", "scontrol"):
            return cp("")
        raise RuntimeError(f"예상 밖 명령 {cmd}")


def run_cmd(fn, args, fake, answers=None):
    """fn(args) 를 가짜 Slurm 으로 → (화면 출력, 종료 코드). os.system(status 의 squeue -u) 도 막는다."""
    import builtins
    real, real_sys, real_input, buf, code = subprocess.run, os.system, builtins.input, io.StringIO(), 0
    subprocess.run = fake
    os.system = lambda c: fake.calls.append(["os.system", c]) or 0
    if answers is not None:
        builtins.input = lambda prompt="": answers.pop(0) if answers else "n"
    try:
        with contextlib.redirect_stdout(buf):
            fn(args)
    except SystemExit as e:
        code = e.code
    except Exception as e:   # 죽으면 판정이 FAIL 로 남게(바꾸기 전 코드로 돌릴 때)
        code = f"예외 {type(e).__name__}: {e}"
    finally:
        subprocess.run, os.system, builtins.input = real, real_sys, real_input
    return buf.getvalue(), code


def snap(p):
    """파일 → (바이트, mtime_ns) — 없으면 None."""
    return (Path(p).read_bytes(), os.stat(p).st_mtime_ns) if os.path.exists(p) else None


# ── [A84] 조회 명령은 simulation_index.json 을 쓰지 않는다 ─────────────────
def scratch_campaign(tag, main_index=True):
    """육면 6 자세 × 2 스텝(EPT.scen_faces2) — scratch_run 이 남기는 DOE 별 index 둘(DOE 1 두 단계 끝, DOE 2 단계 1 실패)과
    jobs.json(DOE 1·2 잡). main_index 면 옛 메인 index(런 없음)를 둔다. → (테스트 폴더, runner_config, 메인 index 경로)."""
    from Runner.JobManager import JobManager
    tmp = os.path.realpath(EPT.new_tmp(f"c3_a84_{tag}_"))
    EPT.designer_prepare(tmp, EPT.scen_faces2(tmp))
    rc_path = os.path.join(tmp, "runner_config.json")
    rc = json.load(open(rc_path, encoding="utf-8"))
    out, idx = rc["project"]["output_dir"], rc["project"]["index_file"]
    os.makedirs(out, exist_ok=True)
    alias = lambda d, s: JobManager.__new__(JobManager)._generate_alias(rc, d, s)  # noqa: E731
    r1 = {alias(1, 1): {"status": "completed", "folder": "Run_d1s1"}, alias(1, 2): {"status": "completed", "folder": "Run_d1s2"}}
    r2 = {alias(2, 1): {"status": "failed", "folder": "Run_d2s1", "error": "가짜 실패"}}
    Path(out, "Run_d1s1", "Output").mkdir(parents=True)
    Path(out, "Run_d1s1", "Output", "dynain").write_text("*KEYWORD\n*END\n", encoding="utf-8")   # 중간 단계 끝 = dynain 있음
    for n, runs in ((1, r1), (2, r2)):
        Path(out, f"simulation_index_doe_{n:03d}.json").write_text(
            json.dumps({"project": "EtpReg", "scenarios": [{"runs": runs}]}, indent=2, ensure_ascii=False), encoding="utf-8")
    if main_index:
        Path(idx).write_text(json.dumps({"project": "EtpReg", "scenarios": [{"runs": {}}], "note": "옛 메인 index"},
                                        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        old = time.time() - 3600
        os.utime(idx, (old, old))   # 한 시간 전 — 다시 쓰면 mtime 이 바뀐다
    Path(tmp, "jobs.json").write_text(json.dumps({"jobs": {"1": {"job_id": "501", "status": "submitted"},
                                                           "2": {"job_id": "502", "status": "submitted"}}}, indent=2),
                                      encoding="utf-8")
    return tmp, rc_path, idx


def test_a84(kcr):
    print("[A84] diagnose·status 는 simulation_index.json 을 다시 쓰지 않는다 — 병합은 메모리로만")
    fake_states = {"501": "COMPLETED", "502": "FAILED"}
    tmp, rc_path, idx = scratch_campaign("diag")
    before = snap(idx)
    out, code = run_cmd(kcr.cmd_diagnose, argparse.Namespace(test_dir=tmp), FakeSlurm(fake_states))
    check("diagnose(scratch DOE 별 index 둘) — 메인 simulation_index.json 바이트·mtime 그대로",
          before is not None and snap(idx) == before, f"{code} {out[-300:]}")
    groups = {m.group(1): [int(x) for x in m.group(2).split(",") if x.strip()]
              for m in re.finditer(r"\[([^\]]+)\] \d+개\n\s+DOE: \[([0-9, ]*)\]", out)}
    check("diagnose — 진단은 병합본으로: [기타 실패] DOE 2(DOE 별 index 의 실패) · [실행 안 됨] 3~6 · DOE 1(끝)은 없음",
          code == 0 and "총 실패/미완료 DOE: 5개" in out and groups == {"기타 실패": [2], "실행 안 됨": [3, 4, 5, 6]},
          f"{groups} {out[-600:]}")
    left = [p.name for p in Path(idx).parent.glob("*.tmp")]
    check("diagnose — 임시 파일(.tmp)도 남기지 않는다", not left, str(left))

    tmp_n, rc_n, idx_n = scratch_campaign("nomain", main_index=False)
    out_n, code_n = run_cmd(kcr.cmd_diagnose, argparse.Namespace(test_dir=tmp_n), FakeSlurm(fake_states))
    check("diagnose — 메인 index 가 없으면 새로 만들지 않는다(예전엔 병합본으로 만들었다)",
          code_n == 0 and not os.path.exists(idx_n), f"{code_n} {os.path.exists(idx_n)} {out_n[-300:]}")

    b2 = snap(idx)
    out_s, code_s = run_cmd(kcr.cmd_status, argparse.Namespace(config=rc_path, watch=False, csv=None),
                            FakeSlurm(fake_states))
    check("status <config>(KC-06 표) — 메인 index 바이트·mtime 그대로(이미 읽기만 — 지키는 판정)",
          code_s == 0 and snap(idx) == b2 and "DOE 6 × 단계 2" in out_s, f"{code_s} {out_s[-400:]}")
    out_c, code_c = run_cmd(kcr.cmd_status, argparse.Namespace(config=rc_path, watch=False, csv=""),
                            FakeSlurm(fake_states))
    check("status --csv — 표 파일만 쓰고 메인 index 는 그대로",
          code_c == 0 and snap(idx) == b2 and os.path.exists(os.path.join(os.path.dirname(idx), "doe_status.csv")),
          f"{code_c} {out_c[-300:]}")

    out_r, code_r = run_cmd(kcr.cmd_rerun, argparse.Namespace(test_dir=tmp, dry_run=True, force=True, does=None,
                                                              exclude_nodes=None, sequential=False, nodes=None,
                                                              cleanup_stale=False), FakeSlurm(fake_states))
    merged = json.loads(Path(idx).read_text(encoding="utf-8")) if os.path.exists(idx) else {}
    runs = ((merged.get("scenarios") or [{}])[0].get("runs") or {})
    check("rerun --dry-run — 예전처럼 병합본(DOE 1·2 런 셋)을 메인 index 에 쓴다(run·rerun 은 그대로)",
          code_r == 0 and snap(idx) != b2 and len(runs) == 3 and "note" not in merged, f"{code_r} {sorted(runs)}")


TESTS = {"A84": test_a84}


def main():
    with contextlib.redirect_stdout(io.StringIO()):
        kcr = EPT.load_kcr()
    picked = [a for a in sys.argv[1:] if a in TESTS] or list(TESTS)
    for name in picked:
        TESTS[name](kcr)
    print()
    if FAILS:
        print("FAIL %d:" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
