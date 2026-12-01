# 전처리 미룬 일 묶음 C5(KooChainRun 남은 셋 — 결정적 실패 재시도·part_doe 열 스텝·제출 조절)를 가짜 실행 파일로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c5.py [A135 …]
      (인자를 주면 그 항목만. 실제 sbatch·squeue·scontrol·LS-DYNA 는 부르지 않는다 — LS-DYNA·KMM 은 가짜, 러너 정리 경로는 가짜
      pkill 만, Slurm 명령은 subprocess 가로채기)
      C5_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도).
      러너·Designer 도우미는 tests/test_pre_deferred_t1.py 것을 같은 나무로 쓴다.

  [A135] 러너의 KMM 판 어긋남 검사(_unread_table_keys — 스텝 설정에 EndTimeTable·RigidAngularVelocity 줄이 있는데 KMM 출력에 그
         [표식]이 없음 = 노드 KMM 이 v131 이하)는 같은 노드·같은 KMM 이면 다시 돌려도 같은데, 실패만 돌려줘 단계를 두 번 더 돌렸다
         → A115 의 KmmDeterministicError 길로 한 번만(실패 기록 error 에 까닭). 표식이 있는데 Run 폴더가 없는 것처럼 그 밖의 KMM
         뒤 실패는 예전처럼 재시도
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("C5_ROOT"):
    os.environ["T1_ROOT"] = os.environ["C5_ROOT"]   # T1 도우미(러너·Designer·KMM 감싸개)도 같은 나무로
else:
    os.environ.pop("T1_ROOT", None)
CODE = Path(os.environ.get("C5_ROOT") or ROOT).resolve()   # 시험할 나무 (기본 = 이 파일이 든 나무)
PY = str(ROOT / "venv312" / "bin" / "python")
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_t1 as t1   # noqa: E402 — TMPDIR 검사·SLURM_JOB_ID 빼기·러너 도우미

FAILS = []

# ── 안전 장치 — 헤드 노드에서 러너 정리(pkill -u 사용자 squashfuse)가 돌면 다른 세션의 컨테이너가 죽는다(11-17 사고) ──
os.environ.pop("SLURM_JOB_ID", None)
os.environ.pop("SLURM_RESTART_COUNT", None)
import tempfile  # noqa: E402
if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp")
    sys.exit(2)


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


# ── [A135] KMM 판 어긋남 → 재시도 없음 ─────────────────────────────────────
FAKE_KMM = r'''#!{py}
# 가짜 KMM — 부를 때마다 인자를 적고, 정한 출력·종료 코드로 끝난다(Run 폴더는 만들지 않는다)
import json, sys
spec = json.load(open({spec!r}))
with open(spec["calls"], "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\n")
sys.stdout.write(spec["stdout"])
sys.exit(spec["rc"])
'''


def fake_kmm(tag, stdout, rc=0):
    """가짜 KMM 경로와 부른 기록 파일."""
    d = Path(new_tmp(f"c5kmm_{tag}_"))
    calls = d / "calls.txt"
    (d / "spec.json").write_text(json.dumps({"calls": str(calls), "stdout": stdout, "rc": rc}, ensure_ascii=False))
    p = d / "kmm.py"
    p.write_text(FAKE_KMM.format(py=PY, spec=str(d / "spec.json")))
    os.chmod(p, 0o755)
    return str(p), calls


def n_calls(path):
    return len(Path(path).read_text().splitlines()) if Path(path).exists() else 0


def drop_campaign(tag, kmm, table=True):
    """DROP 1 스텝·각도 하나(DOE 하나) → prepare → runner_config 에 종료 시간 표(scenario.endtime_tables)를 넣는다(스텝 설정에
    EndTimeTable 줄이 들어간다) → (runner_config dict, 러너)."""
    t1.runner_env()
    tmp = new_tmp(f"{tag}_")
    user = t1.therm_user(tmp, ["C"], seq=("DROP",), angles=1)
    user["simulation_params"].update(dict(t1.DROP_SIM))
    user["environment_extra"] = {"koomeshmodifier_path": kmm}
    tmp, rcp, rc = t1.kcr_campaign(tag, user)
    if table:
        csv = Path(tmp, "endtime.csv")
        csv.write_text("name,roll,pitch,yaw,endtim\nA,0,0,0,0.001\n", encoding="utf-8")
        rc["scenario"]["endtime_tables"] = [{"template": rc["project"]["model_file"], "table": str(csv),
                                             "source": "table", "angles": 1}]
        Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    return rc, t1.new_runner(rcp)


def test_a135():
    print("[A135] KMM 판 어긋남(스텝 설정의 EndTimeTable 줄을 KMM 이 읽었다는 [표식]이 없음)은 결정적 — 러너가 재시도하지 않는다")
    # (1) 옛 KMM 흉내 — 종료 코드 0, run_id 줄은 있지만 [EndTimeTable] 표식이 없다 → 판 어긋남 → 한 번만
    old = "Start\nImport Option\nDROP_ATTITUDE 1\nKMM_v131 is generated as run_id\n"
    kmm, calls = fake_kmm("skew", old)
    rc, R = drop_campaign("c5_a135_skew", kmm)
    with t1.captured() as cap:
        ok = R.run_all()
    rec = next(iter(t1.runs_of(rc).values()), {})
    check("(1) 판 어긋남(표식 없음) → KMM 1 번만(예전 3 번 — 재시도 둘)·실패·로그 '결정적 실패'·'version skew' 알림 그대로",
          ok is False and n_calls(calls) == 1 and rec.get("status") == "failed" and "결정적 실패" in cap.text()
          and "KMM version skew" in cap.text("ERROR"),
          f"ok={ok} calls={n_calls(calls)} rec={rec} " + cap.text("ERROR")[-600:])
    check("  실패 기록 error 에 까닭(판 어긋남·읽지 않은 키 EndTimeTable)", "판 어긋남" in str(rec.get("error", ""))
          and "EndTimeTable" in str(rec.get("error", "")), str(rec))

    # (2) 표식은 있지만 KMM 이 Run 폴더를 만들지 않았다 — 판 어긋남이 아니다. 예전처럼 재시도(1 + 2 번)
    marked = "Start\n[EndTimeTable] /x/endtime.csv: 표 1줄에서 각도 1개를 모두 찾았다\nKMM_new is generated as run_id\n"
    kmm, calls = fake_kmm("norun", marked)
    rc, R = drop_campaign("c5_a135_norun", kmm)
    with t1.captured() as cap:
        ok = R.run_all()
    rec = next(iter(t1.runs_of(rc).values()), {})
    check("(2) 표식 있음 + Run 폴더 없음 → 판 어긋남 아님 — 예전처럼 재시도(KMM 3 번)·실패 기록에 판 어긋남 없음",
          ok is False and n_calls(calls) == 3 and "판 어긋남" not in str(rec.get("error", ""))
          and "KMM version skew" not in cap.text(), f"ok={ok} calls={n_calls(calls)} rec={rec}")

    # (3) 표가 없는 스텝 설정 — 표식 검사 자체가 없다(예전 그대로). Run 폴더가 없어 재시도(3 번)
    kmm, calls = fake_kmm("notable", old)
    rc, R = drop_campaign("c5_a135_notable", kmm, table=False)
    with t1.captured() as cap:
        ok = R.run_all()
    check("(3) EndTimeTable 줄 없는 스텝 설정 → 검사 없음, Run 폴더 없음으로 예전처럼 재시도(KMM 3 번)",
          ok is False and n_calls(calls) == 3 and "KMM version skew" not in cap.text(), f"ok={ok} calls={n_calls(calls)}")


TESTS = {"A135": test_a135}


def main():
    want = [a.upper() for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    for k in want:
        try:
            TESTS[k]()
        except Exception as e:   # 고치기 전 코드로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
    pk = t1.runner_env()["safe"] / "pkill.calls"
    check("가짜 pkill 은 한 번도 불리지 않았다(SLURM_JOB_ID 가 없어 러너 정리 경로가 돌지 않는다)", n_calls(pk) == 0,
          f"{n_calls(pk)}")
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
