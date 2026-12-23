# 설계 연구 PK-RL6(평가의 출처·비용 어림 — sacct 가 답하지 않아도 코어 시간 예산이 준다)를 가짜 Slurm 으로 판정하는 배선 시험
"""
실행: TMPDIR=/data/koopark/…/tmp venv312/bin/python tests/test_design_study_pkrl6.py [COST FAIL …]   (인자를 주면 그 항목만, /tmp 금지)

  배선만 본 시험이다 — 실제 sbatch·sacct·LS-DYNA 는 부르지 않는다. 가짜 Slurm·예제 덱·틀은 test_design_study_pkrl2 의 것을 쓰고 셋을 바꾼다.
  - sacct   SACCT_MODE = "" 정상(끝난 잡 7200 초, 도는 잡 1800 초) · half 첫 잡만 답함 · dead 회계를 못 읽음(끝 코드 1).
            SACCT_LAST = 이 번호까지의 잡만 답한다
  - sinfo   노드 CPU 수(%c) 8, SINFO_MODE = dead 면 끝 코드 1
  - 잡      런 폴더에 provenance.json 을 남긴다 — FAKE_PROV = full 한 시간 돌고 끝 · open 끝 시각 없음(끊긴 런) · none 기록 없음
  KCR 은 노드 독점(--exclusive)으로 내므로 배정 코어는 노드 전체(8)다. 틀의 ncpu 는 2, time_limit 은 30 분.

  [COST]   잰 값은 예전 그대로(core_h_from sacct·어림 칸 없음). sacct 가 죽으면 배정 코어 × 런 시각 → 앞 평가의 중앙값 → unknown.
           일부만 답하면 빠진 잡만 어림한다. 어림 몫은 repro.core_h_est, 요약은 core_h.est·unknown
  [BUDGET] sacct 가 죽은 연구도 코어 시간 예산에서 멎는다(run·tick)
  [FAIL]   시간 초과·일부만 낸 제출·거두다 난 예외도 낸 잡의 코어 시간과 런을 적는다. 덱 거절은 잡이 없어 0
  [PROV]   runs[].provenance_sha256 = <ref>/provenance.json 의 sha256, 기록이 없으면 null. 씨앗은 연구 정의에
  [UNIT]   잡 하나가 여러 DOE 를 돌면(--sequential) 한 번만 센다 · Slurm 시간 글
  [SAFE]   가짜 pkill·fusermount·findmnt·scancel·ssh 가 불리지 않았고 SLURM_JOB_ID 가 없다
"""
import json
import math
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_design_study_pkrl2 as P  # noqa: E402
from test_design_study_pkrl2 import FAILS, NUMBERS, PY, SC, check, eval_lines, new_dir, sha_file  # noqa: E402

READY = {}
SWITCH = ("SACCT_MODE", "SACCT_LAST", "SINFO_MODE", "FAKE_PROV", "SBATCH_FAIL_DOE")

FAKE_SACCT = r'''#!{py}
# 가짜 sacct — SACCT_MODE 로 답을 바꾼다(정상 | half | dead)
import os, sys
B = os.path.dirname(os.path.abspath(__file__))
a, mode = sys.argv[1:], os.environ.get("SACCT_MODE", "")
if mode == "dead":
    print("Slurm accounting storage is disabled", file=sys.stderr)
    sys.exit(1)
ids = a[a.index("-j") + 1].split(",") if "-j" in a else []
last = int(os.environ.get("SACCT_LAST", "0"))


def state(j):
    d = os.path.join(B, "jobs", j + ".done")
    if os.path.exists(d):
        return open(d).read().strip()
    return "RUNNING" if os.path.exists(os.path.join(B, "jobs", j + ".json")) else ""


if "JobID,CPUTimeRAW" in a:
    for j in ids[:1] if mode == "half" else [x for x in ids if not last or int(x) <= last]:
        print(f"{{j}}|{{1800 if state(j) == 'RUNNING' else 7200}}")
else:
    for j in ids:
        print(state(j))
'''

FAKE_SINFO = r'''#!/bin/bash
# 가짜 sinfo — 노드 CPU 수(%c)와 파티션 최대 시간(%l)
if [[ "$*" == *"%c"* ]]; then [ "$SINFO_MODE" = dead ] && exit 1; echo "fake00 4"; echo "fake01 8"; fi
if [[ "$*" == *"%l"* ]]; then echo "7-00:00:00"; fi
exit 0
'''

# 가짜 잡이 런 폴더에 남기는 provenance.json(칸 이름은 Runner/RunProvenance.py)
WRITE_PROV = r'''    if os.environ.get("FAKE_PROV", "full") != "none":
        from datetime import datetime, timedelta
        now = datetime.now()
        json.dump({{"schema": "kcr.provenance/1", "doe": doe, "step": step, "slurm_job_id": jid, "node": "fake01",
                   "started_at": (now - timedelta(hours=1)).isoformat(),
                   "ended_at": now.isoformat() if os.environ.get("FAKE_PROV", "full") == "full" else None}},
                  open(os.path.join(out_dir, folder, "provenance.json"), "w"))
'''


def setup():
    if READY:
        return READY
    e = P.setup()
    fb = Path(e["fb"])
    (fb / "sacct").write_text(FAKE_SACCT.format(py=PY), encoding="utf-8")
    (fb / "sinfo").write_text(FAKE_SINFO, encoding="utf-8")
    mark = '    runs[alias] = {{"status"'
    assert P.FAKE_JOB.count(mark) == 1
    (fb / "fake_job.py").write_text(P.FAKE_JOB.replace(mark, WRITE_PROV + mark).format(py=PY), encoding="utf-8")
    mark = 'if os.environ.get("FAKE_SBATCH_FAIL"):'
    assert P.FAKE_SBATCH.count(mark) == 1
    cond = mark[:-1] + ' or script.endswith("_%03d.sh" % int(os.environ.get("SBATCH_FAIL_DOE", "0"))):'
    (fb / "sbatch").write_text(P.FAKE_SBATCH.replace(mark, cond).format(py=PY), encoding="utf-8")
    READY.update(e)
    return READY


class env:
    """시험 스위치(환경 변수) — 나갈 때 되돌린다."""

    def __init__(self, **kw):
        self.kw = kw

    def __enter__(self):
        self.old = {k: os.environ.get(k) for k in self.kw}
        os.environ.update(self.kw)

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def spec(core_h=None, budget=2, batch=1, **kw):
    s = P.kcr_spec(budget=budget, batch=batch, **kw)
    if core_h is not None:
        s["study"]["budget"]["core_h"] = core_h
    return s


def study(tag, **kw):
    d = new_dir(f"rl6_{tag}_")
    setup()
    SC().study_create(d, spec(**kw))
    return d


def last(d):
    ev = eval_lines(d)[-1]["evaluation"]
    return ev, ev["repro"].get("core_h_from"), ev["cost"]["core_h"], ev["repro"].get("core_h_est")


def core_h(d):
    return SC().study_status(d).get("core_h") or {}


def near(a, b):
    return a is not None and math.isclose(a, b, rel_tol=1e-3)


# ── [COST] ──────────────────────────────────────────────────────────────────
def test_cost():
    print("[COST]")
    d = study("sacct", budget=1)
    SC().study_run(d)
    ev, src, h, est = last(d)
    check("sacct 가 답하면 잰 값 그대로 — 4.0·core_h_from sacct·core_h_est 칸 없음", src == "sacct" and h == 4.0
          and "core_h_est" not in ev["repro"], (src, h, ev["repro"]))
    check("잰 연구의 요약 core_h 는 예전 칸뿐(est·unknown 없음)", set(SC().study_status(d)["core_h"]) == {"used", "budget", "left"},
          SC().study_status(d)["core_h"])

    d = study("wall", budget=1)
    with env(SACCT_MODE="dead"):
        SC().study_run(d)
    ev, src, h, est = last(d)
    check("sacct 가 죽으면 배정 코어(독점 — 노드 8) × 런 시각(1 h) × 잡 2 = 16", src == "est:wall" and near(h, 16.0) and est == h, (src, h, est))
    check("평가 자체는 done·KPI 있음(비용을 못 재도 결과는 그대로)", ev["status"] == "done" and ev["kpis"]["max_vm_part4"]["value"], ev)
    c = core_h(d)
    check("요약 core_h 가 어림 몫을 따로 보인다(used 16·est 16)", near(c.get("used"), 16.0) and near(c.get("est"), 16.0) and "unknown" not in c, c)

    d = study("wall_nosinfo", budget=1)
    with env(SACCT_MODE="dead", SINFO_MODE="dead"):
        SC().study_run(d)
    _, src, h, _ = last(d)
    check("노드 코어 수도 못 읽으면 --ntasks(2) × 1 h × 잡 2 = 4", src == "est:wall" and near(h, 4.0), (src, h))

    tpl = json.loads(json.dumps(setup()["tpl"]))
    tpl["environment"]["exclusive"] = False
    d = study("wall_shared", budget=1, scenario=tpl)
    with env(SACCT_MODE="dead"):
        SC().study_run(d)
    _, src, h, _ = last(d)
    check("독점이 아닌 잡은 --ntasks(2) × 1 h × 잡 2 = 4", src == "est:wall" and near(h, 4.0), (src, h))

    d = study("wall_open", budget=1)
    with env(SACCT_MODE="dead", FAKE_PROV="open"):
        SC().study_run(d)
    _, src, h, _ = last(d)
    check("끝 시각이 없는 런은 지금까지로 보되 --time(30 분)을 넘기지 않는다 — 8 × 0.5 × 2 = 8", src == "est:wall" and near(h, 8.0), (src, h))

    d = study("half", budget=1)
    with env(SACCT_MODE="half"):
        SC().study_run(d)
    _, src, h, est = last(d)
    check("sacct 가 잡 하나만 답하면 빠진 잡만 어림한다 — 2 + 8 = 10, 어림 몫 8",
          src == "sacct(1/2 잡)+est:wall(1/2 잡)" and near(h, 10.0) and near(est, 8.0), (src, h, est))

    d = study("half_none", budget=1)
    with env(SACCT_MODE="half", FAKE_PROV="none"):
        SC().study_run(d)
    _, src, h, est = last(d)
    c = core_h(d)
    check("빠진 잡을 어림할 재료도 없으면 예전 낱말 sacct(1/2 잡)·2.0 이고 요약이 모름 1 을 보인다",
          src == "sacct(1/2 잡)" and h == 2.0 and est is None and c.get("unknown") == 1, (src, h, est, c))

    d = study("unknown", budget=1)
    with env(SACCT_MODE="dead", FAKE_PROV="none"):
        SC().study_run(d)
    ev, src, h, est = last(d)
    c = core_h(d)
    check("잰 값도 시각도 앞 평가도 없으면 unknown·0 이고 요약이 모름 1 을 보인다(말없이 0 이 아니다)",
          src == "unknown" and h == 0.0 and est is None and c.get("unknown") == 1, (src, h, est, c))
    d = study("median", budget=2)
    with env(SACCT_LAST=str(int(open(os.path.join(setup()["fb"], "counter")).read()) + 2), FAKE_PROV="none"):    # 첫 평가의 잡 둘까지만 답한다
        SC().study_run(d)
    got = [(x["evaluation"]["repro"]["core_h_from"], x["evaluation"]["cost"]["core_h"], x["evaluation"]["repro"].get("core_h_est"))
           for x in eval_lines(d)]
    check("런 시각도 없으면 앞 평가의 잡 하나 몫 중앙값(2.0) × 잡 2 = 4.0", got == [("sacct", 4.0, None), ("est:median", 4.0, 4.0)], got)
    c = core_h(d)
    check("요약 — used 8·est 4·모름 없음", c.get("used") == 8.0 and c.get("est") == 4.0 and "unknown" not in c, c)
    s = json.dumps(SC().study_status(d), ensure_ascii=False, separators=(",", ":"))
    check(f"status summary {len(s)} 자 ≤ 1,500", len(s) <= 1500, s)
    from Runner import StudyKcr as K

    def past(src, h, status="done", jobs=2):
        return {"status": status, "cost": {"core_h": h}, "repro": {"core_h_from": src, "kcr": {"jobs": ["1"] * jobs}}}
    got = K._median_job_seconds([past("sacct", 4.0), past("est:wall", 8.0), past("sacct(1/2 잡)+est:wall(1/2 잡)", 12.0), past("unknown", 0.0),
                                 past("est:median", 90.0), past("sacct(1/2 잡)", 1.0), past("sacct", 0.1, "failed"), past(None, 5.0)])
    check("중앙값의 재료는 잡을 다 센 성공 평가뿐 — (2, 4, 6)의 가운데 4 코어 시간(모름·중앙값 어림·일부만 잼·실패는 뺀다)", got == 4 * 3600, got)


# ── [BUDGET] ────────────────────────────────────────────────────────────────
def test_budget():
    print("[BUDGET]")
    d = study("budget_run", core_h=20, budget=5)
    with env(SACCT_MODE="dead"):
        out = SC().study_run(d)
    c = core_h(d)
    check("sacct 가 죽은 연구도 코어 시간 예산 20 에서 멎는다 — 평가 2(16 + 16) · 평가 예산 5 는 남음",
          out["stopped"] == "budget" and len(eval_lines(d)) == 2 and c.get("left") == 0, (out, c))
    d = study("budget_tick", core_h=20, budget=5)
    lens, r = [], {}
    with env(SACCT_MODE="dead"):
        for _ in range(60):
            r = SC().study_tick(d)
            lens.append(len(json.dumps(r, ensure_ascii=False, separators=(",", ":"))))
            if r["state"] != "running":
                break
            P.time.sleep(0.3)
    check("tick 도 같다 — done·core_h_left 0·평가 2", r.get("state") == "done" and r.get("core_h_left") == 0 and len(eval_lines(d)) == 2, r)
    check(f"tick 답 {max(lens)} 자 ≤ 300", max(lens) <= 300, lens)
    NUMBERS["tick_chars_max"] = max(lens)


# ── [FAIL] ──────────────────────────────────────────────────────────────────
def test_fail():
    print("[FAIL]")
    d = study("timeout", budget=1, timeout_h=0.0003)
    with env(FAKE_JOB_DELAY="15"):
        SC().study_run(d)
    ev, src, h, _ = last(d)
    check("시간 초과한 평가도 그때까지 쓴 코어 시간을 센다 — 도는 잡 2 × 0.5 = 1.0", ev["status"] == "failed" and "시간 초과" in ev["why"]
          and src == "sacct" and h == 1.0, (ev["why"], src, h))
    check("시간 초과한 평가의 런 둘(잡 번호·상태 running)", [r["state"] for r in ev["runs"]] == ["running"] * 2 and all(r["job"] for r in ev["runs"]),
          ev["runs"])

    d = study("partial", budget=1)
    with env(SBATCH_FAIL_DOE="2", FAKE_JOB_DELAY="5"):
        SC().study_run(d)
    ev, src, h, _ = last(d)
    check("일부만 낸 제출 — 낸 잡 하나의 코어 시간 0.5", ev["status"] == "failed" and "일부만" in ev["why"] and src == "sacct" and h == 0.5,
          (ev["why"], src, h))

    from Runner import StudyKcr as K
    d = study("exc", budget=1)
    real = K.harvest

    def boom(*a, **kw):
        raise ValueError("시험 예외")
    K.harvest = boom
    try:
        SC().study_run(d)
    finally:
        K.harvest = real
    ev, src, h, _ = last(d)
    check("거두다 난 예외 — 실패로 남고 쓴 코어 시간 4.0·런 둘", ev["status"] == "failed" and "시험 예외" in ev["why"] and src == "sacct" and h == 4.0
          and len(ev["runs"]) == 2, (ev["why"], src, h, ev["runs"]))

    d = study("refused", budget=1, basis=setup()["narrow"])
    SC().study_tell(d, [{"candidate": {"values": {"rib_t": 1.9, "can_t": 0.5}}}], source="human")
    with env(SACCT_MODE="dead"):
        SC().study_run(d)
    ev, src, h, _ = last(d)
    check("덱이 거절된 평가는 낸 잡이 없어 0 이고 core_h_from 이 없다(모름이 아니다)", ev["status"] == "failed" and h == 0.0 and src is None
          and ev["runs"] == [], ev)


# ── [PROV] ──────────────────────────────────────────────────────────────────
def test_prov():
    print("[PROV]")
    d = study("prov", budget=1, seed=11)
    SC().study_run(d)
    runs = last(d)[0]["runs"]
    want = [sha_file(os.path.join(r["ref"], "provenance.json")) for r in runs]
    check("runs[].provenance_sha256 = <ref>/provenance.json 의 sha256(런 둘, 서로 다름)",
          [r.get("provenance_sha256") for r in runs] == want and len(set(want)) == 2, (runs, want))
    d2 = study("prov_none", budget=1)
    with env(FAKE_PROV="none"):
        SC().study_run(d2)
    runs = last(d2)[0]["runs"]
    check("기록이 없는 런은 provenance_sha256 null(칸은 있다)", len(runs) == 2 and all("provenance_sha256" in r and r["provenance_sha256"] is None
                                                                       for r in runs), runs)
    check("씨앗은 연구 정의 settings.seed 에 남는다", json.load(open(os.path.join(d, "study.json"), encoding="utf-8"))["settings"]["seed"] == 11)


# ── [UNIT] ──────────────────────────────────────────────────────────────────
def test_unit():
    print("[UNIT]")
    setup()
    from Runner import StudyKcr as K
    for text, want in (("00:30:00", 1800), ("2-01:00:00", 176400), ("1-12", 129600), ("90", 5400), ("10:30", 630), ("UNLIMITED", None)):
        got = K._slurm_seconds(text)
        check(f"Slurm 시간 글 {text} → {want}", got == want, got)
    d = new_dir("rl6_lane_")
    camp = K.Campaign(d, {"id": "0" * 12, "values": {}, "source": "human"})
    os.makedirs(camp.dir)
    script = os.path.join(camp.dir, "run_seq_000.sh")
    Path(script).write_text("#!/bin/bash\n#SBATCH --ntasks=4\n#SBATCH --cpus-per-task=1\n#SBATCH --time=10:00:00\necho hi\n", encoding="utf-8")
    json.dump({"jobs": {str(k): {"job_id": "9001", "script_path": script} for k in (1, 2)}}, open(os.path.join(camp.dir, "jobs.json"), "w"))
    t0, folders = datetime(2026, 1, 1), {}
    for doe in (1, 2):
        run = tempfile.mkdtemp(dir=camp.dir)
        json.dump({"started_at": (t0 + timedelta(hours=doe - 1)).isoformat(), "ended_at": (t0 + timedelta(hours=doe)).isoformat()},
                  open(os.path.join(run, "provenance.json"), "w"))
        folders[doe] = [run]
    with env(SACCT_MODE="dead"):
        got = K.core_cost(camp, folders, [])
    check("한 잡이 DOE 둘을 잇달아 돌면(--sequential) 한 번만 — 코어 4 × 2 h = 8", got == (8.0, 8.0, "est:wall"), got)


def test_safe():
    print("[SAFE]")
    called = {n: os.path.exists(os.path.join(setup()["fb"], f"{n}.calls")) for n in P.TRAPS}
    check(f"가짜 {'·'.join(P.TRAPS)} 가 한 번도 불리지 않았다", not any(called.values()), called)
    check("SLURM_JOB_ID 가 없다", "SLURM_JOB_ID" not in os.environ)


def main():
    if os.path.realpath(tempfile.gettempdir()).startswith("/tmp"):
        sys.exit("TMPDIR 을 /data/koopark 아래로 줄 것(/tmp 금지)")
    for k in SWITCH:
        os.environ.pop(k, None)
    want = [a.upper() for a in sys.argv[1:]]
    for name, fn in (("COST", test_cost), ("BUDGET", test_budget), ("FAIL", test_fail), ("PROV", test_prov), ("UNIT", test_unit), ("SAFE", test_safe)):
        if want and name not in want:
            continue
        try:
            fn()
        except Exception as x:  # noqa: BLE001 — 항목 하나가 죽어도 나머지를 본다
            import traceback
            traceback.print_exc()
            check(f"{name} 가 예외로 끊겼다: {type(x).__name__}: {x}", False)
    print("수:", json.dumps(NUMBERS, ensure_ascii=False))
    print("\n실패 %d" % len(FAILS))
    for f in FAILS:
        print("  - " + f)
    print("ALL PASS" if not FAILS else "FAILED")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
