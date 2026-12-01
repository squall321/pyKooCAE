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
  [A133] part_doe 의 apply_step(기본 1)이 낙하·충격이 아닌 스텝(THERM·VIBRATION·REMAP)이나 스텝 수 밖을 가리키면 러너가 이동을
         어느 스텝 설정에도 넣지 않는데(낙하·충격 스텝 설정만 넣고, 뒤 스텝은 앞 형상을 이어받는다) prepare 알림이 없었다 →
         prepare·validate-scenario 가 ⚠️ 한 줄(넣을 수 있는 스텝 번호). 멈추지 않는다 — 종료 코드·runner_config 그대로(GOLDEN)

      --print-golden : GOLDEN 값을 뽑는다(바꾸기 전 나무 C5_ROOT=/data/koopark/Test_pre_deferred_20261128/c5_base_39eadfc 에서만
      뜻이 있다)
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
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 바꾸기 전 나무(c5_base_39eadfc = A135 커밋, Designer·제출 코드는 60aff3f 와 같다)에서 --print-golden 으로 뽑은 sha256
    "a133_therm_drop_rc": "6a6493ecdd6627e9d0f11a0892199a16264ab22c484bcb6432dd2464d6776f97",
}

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


def golden(key, text, label, tmp=None):
    """GOLDEN — 바꾸기 전 나무에서 뽑은 sha256 과 같은가(tmp 를 주면 그 경로를 <TMP> 로 바꿔 잰다)."""
    h = t1.sha(text.replace(tmp, "<TMP>") if tmp else text)
    if PRINT_GOLDEN:
        print(f'    "{key}": "{h}",')
        return
    check(f"[GOLDEN] {label}", GOLDEN.get(key) == h, f"{key}: {h} != {GOLDEN.get(key)}")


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


# ── [A133] part_doe.apply_step 이 낙하·충격이 아닌 스텝 → prepare·validate-scenario ⚠️ ─────────────────
CASES = {"sampling": {"method": "explicit"},
         "cases": [{"name": "MA", "moves": [{"pid": 2, "dx": 1.5}]}, {"name": "MB", "moves": [{"pid": 2, "dx": -2.5}]}]}
A133_MARK = "part_doe.apply_step"


def part_doe_user(tmp, seq, apply_step=None, angles=None):
    """열 조건 하나 + part_doe(이동 둘) 시나리오. apply_step 이 None 이면 키를 쓰지 않는다(기본 1)."""
    user = t1.therm_user(tmp, ["HOT"], seq=seq, angles=angles)
    pd = dict(CASES)
    if apply_step is not None:
        pd["apply_step"] = apply_step
    user["scenarios"][0]["part_doe"] = pd
    return user


def warn_lines(out):
    return [ln for ln in out.splitlines() if A133_MARK in ln and "⚠️" in ln]


def test_a133():
    print("[A133] part_doe.apply_step 이 낙하·충격이 아닌 스텝(THERM 등)·스텝 밖이면 prepare·validate-scenario 가 ⚠️ 한 줄 — "
          "runner_config·종료 코드는 그대로")
    # (1) THERM → DROP, apply_step 기본 1(= THERM 스텝) — 이동이 어느 스텝 설정에도 들어가지 않는다
    tmp = new_tmp("c5_a133_therm1_")
    rc, out, text = t1.designer_prepare(tmp, part_doe_user(tmp, ("THERM", "DROP")))
    w = warn_lines(out)
    check("(1) THERM→DROP + part_doe(apply_step 기본 1 = THERM) → ⚠️ 한 줄(스텝 1 THERM·이동이 안 들어감·낙하 스텝 2 로 줄 것)",
          len(w) == 1 and "apply_step 1" in w[0] and "THERM" in w[0] and "들어가지 않는다" in w[0] and "(2)" in w[0],
          out[-900:])
    moves = rc["scenario"].get("doe_part_moves", {})
    check("  runner_config 는 예전 그대로 — 이동 표는 스텝 1 키(러너 THERM 스텝 설정은 이동을 넣지 않는다)",
          bool(moves) and all(list(v) == ["1"] for v in moves.values()), str(moves)[:300])
    golden("a133_therm_drop_rc", text, "THERM→DROP + part_doe(apply_step 1) — runner_config 바이트 그대로(알림만 더했다)", tmp)
    files = t1.runner_step_configs(rc, structural=False)
    check("  러너 스텝 설정 어디에도 PART_TRANSLATE 가 없다(알림이 맞다는 확인 — 동작은 그대로)",
          files and not any("PART_TRANSLATE" in t for t in files.values()), str(list(files))[:200])

    # (2) validate-scenario·prepare 명령 — 같은 ⚠️, 종료 코드 0
    tmp = new_tmp("c5_a133_cli_")
    sc = Path(tmp, "scenario.json")
    sc.write_text(json.dumps(part_doe_user(tmp, ("THERM", "DROP")), ensure_ascii=False, indent=1), encoding="utf-8")
    code, out = t1.cli(["validate-scenario", str(sc)], cwd=tmp)
    check("(2) validate-scenario → 종료 코드 0 + ⚠️ 한 줄 + 통과 줄", code == 0 and len(warn_lines(out)) == 1 and "✅" in out,
          f"code={code} {out[-700:]}")
    code, out = t1.cli(["prepare", str(sc)], cwd=tmp)
    check("  prepare → 종료 코드 0 + ⚠️ 한 줄 + runner_config", code == 0 and len(warn_lines(out)) == 1
          and Path(tmp, "runner_config.json").exists(), f"code={code} {out[-700:]}")

    # (3) 알리지 않는 경우 — apply_step 이 낙하 스텝(2), DROP 만(기본 1), IMPACT 스텝
    for label, seq, k in (("THERM→DROP + apply_step 2(DROP)", ("THERM", "DROP"), 2), ("DROP 만 + 기본 1", ("DROP",), None),
                          ("DROP→DROP + apply_step 2", ("DROP", "DROP"), 2)):
        tmp = new_tmp("c5_a133_ok_")
        _rc, out, _t = t1.designer_prepare(tmp, part_doe_user(tmp, seq, k, angles=1 if seq[0] == "DROP" else None))
        check(f"(3) {label} → 알림 없음", not warn_lines(out), out[-500:])
        if seq == ("THERM", "DROP"):
            files = t1.runner_step_configs(_rc, structural=False)
            got = sorted(n for n, t in files.items() if "PART_TRANSLATE" in t)
            check("  그때 러너 스텝 설정 — 이동이 낙하 스텝(S002)에만 들어간다(위 (1) 의 '없음' 판정이 헛돌지 않는다는 대조)",
                  got == ["DOE001_S002", "DOE002_S002"], str(got))

    # (4) 그 밖에 알리는 경우 — 스텝 수 밖, DROP→THERM 의 THERM 스텝, THERM 만(낙하·충격 스텝 없음)
    tmp = new_tmp("c5_a133_out_")
    _rc, out, _t = t1.designer_prepare(tmp, part_doe_user(tmp, ("THERM", "DROP"), 3))
    w = warn_lines(out)
    check("(4) apply_step 3 > 스텝 수 2 → ⚠️ 한 줄(스텝 수 밖·낙하 스텝 2 로)", len(w) == 1 and "스텝 수(2) 밖" in w[0] and "(2)" in w[0],
          out[-600:])
    tmp = new_tmp("c5_a133_dt_")
    _rc, out, _t = t1.designer_prepare(tmp, part_doe_user(tmp, ("DROP", "THERM"), 2, angles=1))
    w = warn_lines(out)
    check("  DROP→THERM + apply_step 2(THERM) → ⚠️ 한 줄(낙하 스텝 1 로)", len(w) == 1 and "THERM" in w[0] and "(1)" in w[0],
          out[-600:])
    tmp = new_tmp("c5_a133_tonly_")
    _rc, out, _t = t1.designer_prepare(tmp, part_doe_user(tmp, ("THERM",)))
    w = warn_lines(out)
    check("  THERM 만 + part_doe → ⚠️ 한 줄(낙하·충격 스텝이 없어 이동을 쓸 수 없다)", len(w) == 1 and "낙하·충격 스텝이 없" in w[0],
          out[-600:])


TESTS = {"A135": test_a135, "A133": test_a133}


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
    if PRINT_GOLDEN:
        return
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
