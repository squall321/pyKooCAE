# 설계 연구 tick 꼴(KooChainRun study tick — 걸음 하나·잡을 기다리지 않음)을 PK-RL2 의 실제 deck_variants·가짜 Slurm 으로 판정하는 배선 시험
"""
실행: TMPDIR=/data/koopark/Test_design_study_20261220/tmp_s3 venv312/bin/python tests/test_design_study_tick.py [LOOP NOWAIT …]
      (인자를 주면 그 항목만. TMPDIR 이 /tmp 아래면 멈춘다)

  배선만 본 시험이다 — 실제 sbatch·LS-DYNA 는 부르지 않는다. 가짜 Slurm·가짜 잡·덱·시나리오 틀은 tests/test_design_study_pkrl2.py 의 것을 그대로 쓴다
  (deck_variants 는 호스트 KooRemapper a1da83c5 를 실제로 부른다. KCR prepare·submit 은 소스 KooChainRun. 가짜 pkill·scancel 은 불리면 기록).
  tick 은 하위 프로세스(KooChainRun study tick)로 불러 답 글·시간·끝 코드를 그대로 잰다.

  [LOOP]   tick 을 되풀이하면 연구가 끝까지 간다(가짜 잡이 tick 사이에 끝남) — 끝 답 done·next result, 거둔 수·낸 수 합 = 예산, 답의 잡 = jobs.json
  [SAME]   같은 정의·씨앗에서 run 과 tick 의 원장(seq·via·후보 id·값·출처·상태·why·KPI 값·런 수·core_h)이 같다 — dynaforge_kcr(bo)와 fake(bo) 둘
  [NOWAIT] 가짜 잡 20 초 — 첫 tick 이 잡을 낸 뒤 바로 끝나고(잡은 아직 돈다), 도는 동안 부른 tick 은 거두지도 내지도 않는다
  [DUP]    잡이 도는 동안 tick 을 여러 번 불러도 (캠페인, DOE) 마다 sbatch 한 번 — 끝까지 가도 sbatch = 후보 × DOE
  [BUSY]   run 잠금을 쥔 동안 tick 은 busy 한 줄·끝 코드 0·원장·sbatch 그대로. 동시에 띄운 tick 둘은 하나만 돌고 하나는 busy
  [FAIL]   deck_variants 거절·런 실패 후보는 failed·why, 정상 후보는 done — tick 으로 끝까지
  [SYS]    sbatch 가 잡을 하나도 못 내면 submit_failed(끝 코드 1·next 는 study tick)·원장 0 줄 — 고친 뒤 tick 이 멈춘 후보부터 잇는다.
           deck_variants 사전 검사 거절은 deck_build 로 멈추고, 다시 tick 해도 원장은 0 줄이다
  [WAVE]   settings.max_inflight 4·batch 2 — 묶음 둘이 같이 돌고(같은 후보 두 번 없음), 늦은 묶음보다 먼저 끝난 뒤 묶음이 먼저 원장에 든다.
           묶음 안 한 후보가 덱 거절로 바로 끝나도 짝이 끝날 때까지 원장에 적지 않는다.
           max_inflight 를 주지 않은 정의는 settings 에 칸이 없다(옛 study id 그대로), 틀린 값은 bad_spec
  아는 불량 넷(tick 이 잡을 기다림 · propose 가 in-flight 를 모름 · 묶음 대신 시작 차례 앞자리 · 끝난 후보를 바로 적기)을 넣으면 각각 FAIL 이 난다(12-20).
  [SIZE]   tick 답(오류 아닌 것)은 JSON 한 줄 ≤ 300 자 — 압축·들여쓰기 2 둘 다
  [SAFE]   가짜 pkill·fusermount·findmnt·scancel·ssh 가 불리지 않았고 SLURM_JOB_ID 가 없다
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_design_study_pkrl2 as P2  # noqa: E402 — 가짜 Slurm·잡·덱·틀을 그대로 쓴다

PY, KCR = P2.PY, P2.KCR
FAILS = []
NUMBERS = {}
ANSWERS = []          # (이름, 답 글) — 오류 아닌 tick 답
ERRORS = []           # (이름, 답 글) — 오류 답(글자 수만 적는다)

os.environ.pop("SLURM_JOB_ID", None)


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def tick(d, *args, env=None, label="tick"):
    """KooChainRun study tick — (끝 코드, 답 dict, 답 글, 걸린 초)."""
    t0 = time.time()
    p = subprocess.run([PY, KCR, "study", "tick", d, *args], capture_output=True, text=True, timeout=600, env=env)
    dt = time.time() - t0
    text = p.stdout.strip()
    try:
        j = json.loads(text) if text else {}
    except ValueError:
        j = {}
    (ERRORS if "error" in j or p.returncode else ANSWERS).append((label, text))
    if p.returncode and "error" not in j:
        print(p.stderr[-1500:])
    return p.returncode, j, text, dt


def tick_until(d, words=("done", "stopped"), gap=0.4, limit=80, env=None, label="tick"):
    """tick 을 끝 낱말이 나올 때까지 — 답 목록."""
    outs = []
    for _ in range(limit):
        code, j, text, dt = tick(d, env=env, label=label)
        outs.append((code, j, dt))
        if code or j.get("state") in words:
            break
        time.sleep(gap)
    return outs


def expand(jobs):
    out = set()
    for part in (jobs or "").split(","):
        if "-" in part:
            a, b = part.split("-")
            out |= {str(x) for x in range(int(a), int(b) + 1)}
        elif part:
            out.add(part)
    return out


def campaign_jobs(d):
    out = set()
    root = os.path.join(d, "evals")
    for cid in os.listdir(root) if os.path.isdir(root) else []:
        p = os.path.join(root, cid, "jobs.json")
        if os.path.isfile(p):
            out |= {str(v["job_id"]) for v in json.load(open(p))["jobs"].values() if v.get("job_id")}
    return out


def ledger_view(d):
    """원장 견주기 꼴 — 자리(폴더)에 매인 칸(at·deck·runs[].ref·repro)은 뺀다."""
    rows = []
    for x in P2.eval_lines(d):
        ev = x["evaluation"]
        rows.append({"seq": x["seq"], "via": x["via"], "candidate": x["candidate"], "status": ev["status"], "why": ev["why"],
                     "kpis": {k: v["value"] for k, v in ev["kpis"].items()}, "runs": len(ev["runs"]), "core_h": ev["cost"]["core_h"]})
    return rows


def jobs_done(ids):
    jd = os.path.join(P2.setup()["fb"], "jobs")
    return all(os.path.exists(os.path.join(jd, j + ".done")) for j in ids)


def wait_jobs(ids, limit=120):
    t0 = time.time()
    while time.time() - t0 < limit and not jobs_done(ids):
        time.sleep(0.3)
    return jobs_done(ids)


# ── [LOOP]·[SAME] ───────────────────────────────────────────────────────────
def test_loop():
    print("[LOOP]·[SAME]")
    s = P2.kcr_spec(budget=4, batch=2, sampler="lhs", optimizer="bo", n_init=2, seed=5)
    ref = P2.new_dir("tick_ref_run_")
    P2.SC().study_create(ref, s)
    P2.SC().study_run(ref)
    d = P2.new_dir("tick_loop_")
    P2.SC().study_create(d, s)
    t0 = time.time()
    outs = tick_until(d)
    NUMBERS["loop"] = {"ticks": len(outs), "seconds": round(time.time() - t0, 1), "max_tick_s": round(max(o[2] for o in outs), 2)}
    last = outs[-1][1]
    check(f"tick {len(outs)} 번으로 끝까지 — 끝 답 state done·next result·inflight 0·left 0", outs[-1][0] == 0 and last.get("state") == "done"
          and last.get("next") == "result" and last.get("inflight") == 0 and last.get("left") == 0, last)
    check("거둔 수 합 = 낸 수 합 = 예산 4", sum(o[1].get("harvested", 0) for o in outs) == 4
          and sum(o[1].get("submitted", 0) for o in outs) == 4, [o[1] for o in outs])
    seen = set()
    for o in outs:
        seen |= expand(o[1].get("jobs"))
    check(f"답이 알린 잡 {len(seen)} 개 = 캠페인 jobs.json 의 잡", seen == campaign_jobs(d) and len(seen) == 8, (seen, campaign_jobs(d)))
    sb = P2.sbatch_lines(d)
    check(f"sbatch {len(sb)} 번 = 후보 4 × DOE 2, 같은 스크립트 두 번 없음", len(sb) == 8 and len(set(sb)) == 8, sb)
    check("tick 사이 답은 running·next tick·wait_s = poll_s(0.2)", all(o[1].get("state") == "running" and o[1].get("next") == "tick"
                                                                  and o[1].get("wait_s") == 0.2 for o in outs[:-1]), [o[1] for o in outs])
    a, b = ledger_view(ref), ledger_view(d)
    check(f"[SAME] dynaforge_kcr(bo·씨앗 5) — run 과 tick 의 원장 {len(b)} 줄이 같다(차례·id·값·출처·상태·KPI·core_h)",
          a == b and len(a) == 4, json.dumps({"run": a, "tick": b}, ensure_ascii=False)[:900])
    st = json.load(open(os.path.join(d, "evals", b[0]["candidate"]["id"], "eval_state.json")))
    check("캠페인에 wave·submitted_ns 가 적힌다", st.get("wave") and st.get("submitted_ns") and st["phase"] == "harvested", st.keys())
    # 기다리는 평가기(fake) — tick 은 묶음 하나를 평가해 적는다
    fs = {"study": {"variables": [{"name": "x1", "bounds": [-5.0, 10.0]}, {"name": "x2", "bounds": [0.0, 15.0]}],
                    "objectives": [{"kpi": "f", "goal": "min"}], "budget": {"evals": 9}, "optimizer": "bo"},
          "seed": 4, "n_init": 4, "evaluator": {"kind": "fake", "kpis": {"f": {"func": "branin"}}, "batch": 2}}
    fr, ft = P2.new_dir("tick_fake_run_"), P2.new_dir("tick_fake_tick_")
    P2.SC().study_create(fr, fs)
    P2.SC().study_create(ft, fs)
    P2.SC().study_run(fr)
    n = 0
    while n < 20:
        n += 1
        j = P2.SC().study_tick(ft)
        if j["state"] != "running":
            break
    check(f"[SAME] fake(bo·묶음 2) — tick {n} 번 = 묶음 5 + 끝, 끝 답 done, run 과 원장이 같다",
          j["state"] == "done" and n == 5 and ledger_view(fr) == ledger_view(ft) and len(ledger_view(ft)) == 9, (n, j))
    NUMBERS["same"] = {"kcr_lines": len(b), "fake_lines": len(ledger_view(ft)), "fake_ticks": n}


# ── [NOWAIT]·[DUP]·[BUSY] ───────────────────────────────────────────────────
def test_nowait():
    print("[NOWAIT]·[DUP]·[BUSY]")
    d = P2.new_dir("tick_nowait_")
    P2.SC().study_create(d, P2.kcr_spec(budget=2, batch=2, seed=11))
    slow = dict(os.environ, FAKE_JOB_DELAY="20")
    code, j, text, t1 = tick(d, env=slow, label="nowait-1")
    ids = expand(j.get("jobs"))
    still = not jobs_done(ids)
    check(f"첫 tick {t1:.1f} 초에 끝난다(가짜 잡 20 초) — running·낸 후보 2·잡 4·inflight 2·거둔 0, 답이 돌아온 때 잡은 아직 돈다",
          code == 0 and t1 < 15 and j.get("state") == "running" and j.get("submitted") == 2 and len(ids) == 4
          and j.get("inflight") == 2 and j.get("harvested") == 0 and still, (t1, j, still))
    times = []
    for _ in range(3):
        code, j2, _, dt = tick(d, label="nowait-again")
        times.append(dt)
        if code or j2.get("harvested") or j2.get("submitted") or j2.get("inflight") != 2 or "jobs" in j2:
            break
    check(f"잡이 도는 동안 tick 셋 {', '.join(f'{x:.1f}' for x in times)} 초 — 거두지도 내지도 않는다(inflight 2·jobs 칸 없음)",
          len(times) == 3 and max(times) < 10 and j2.get("harvested") == 0 and j2.get("submitted") == 0 and j2.get("inflight") == 2
          and "jobs" not in j2 and not jobs_done(ids), j2)
    NUMBERS["nowait"] = {"first_tick_s": round(t1, 2), "running_tick_s": [round(x, 2) for x in times], "fake_job_s": 20}
    check(f"[DUP] 잡이 도는 동안 tick 넷 — sbatch {len(P2.sbatch_lines(d))} 번 그대로(후보 2 × DOE 2)", len(P2.sbatch_lines(d)) == 4)
    # [BUSY] 잠금을 쥔 동안
    led = P2.LG().StudyLedger(d)
    before = open(os.path.join(d, "evaluations.jsonl"), "rb").read()
    with led.run_lock():
        code, jb, text, dt = tick(d, label="busy-held")
    check(f"[BUSY] run 잠금을 쥔 동안 tick → busy 한 줄·끝 코드 0·next tick ({dt:.1f} 초)", code == 0 and jb.get("state") == "busy"
          and jb.get("next") == "tick" and len(text.splitlines()) == 1, text)
    check("[BUSY] busy tick 은 원장·sbatch 를 건드리지 않는다", open(os.path.join(d, "evaluations.jsonl"), "rb").read() == before
          and len(P2.sbatch_lines(d)) == 4)
    ok = wait_jobs(ids, limit=60)
    outs = tick_until(d, label="nowait-finish")
    check(f"[DUP] 잡이 끝난 뒤 tick {len(outs)} 번으로 끝 — 원장 2 줄 done·sbatch 4 그대로", ok and outs[-1][1].get("state") == "done"
          and len(P2.eval_lines(d)) == 2 and all(x["evaluation"]["status"] == "done" for x in P2.eval_lines(d))
          and len(P2.sbatch_lines(d)) == 4, (ok, [o[1] for o in outs]))
    # [BUSY] 동시에 띄운 tick 둘 — 덱 짓기를 2 초 늦춰 둘이 겹치게 한다
    slow_kr = ["/bin/sh", "-c", 'sleep 2; exec "$0" "$@"', P2.KR_BIN]
    dc = P2.new_dir("tick_concurrent_")
    P2.SC().study_create(dc, P2.kcr_spec(budget=2, batch=2, seed=12, kooremapper=slow_kr))
    ps = [subprocess.Popen([PY, KCR, "study", "tick", dc], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    res = [(p.wait(timeout=300), p.stdout.read().strip()) for p in ps]
    for c, t in res:
        ANSWERS.append(("concurrent", t))
    js = [json.loads(t) if t else {} for _, t in res]
    words = sorted(x.get("state") for x in js)
    check(f"[BUSY] 동시에 띄운 tick 둘 — 하나는 busy, 하나는 낸다(끝 코드 둘 다 0) {words}", [c for c, _ in res] == [0, 0]
          and words == ["busy", "running"] and sum(x.get("submitted", 0) for x in js) == 2, res)
    check(f"[BUSY] 동시 tick 뒤 sbatch {len(P2.sbatch_lines(dc))} 번 = 후보 2 × DOE 2(같은 후보 두 번 없음)",
          len(P2.sbatch_lines(dc)) == 4 and len(set(P2.sbatch_lines(dc))) == 4)


# ── [FAIL] ──────────────────────────────────────────────────────────────────
def test_fail():
    print("[FAIL]")
    d = P2.new_dir("tick_fail_")
    P2.SC().study_create(d, P2.kcr_spec(budget=3, batch=3, basis=P2.setup()["narrow"]))
    P2.SC().study_tell(d, [{"candidate": {"values": {"rib_t": 1.9, "can_t": 0.5}}},
                           {"candidate": {"values": {"rib_t": 1.2, "can_t": 0.78}}},
                           {"candidate": {"values": {"rib_t": 1.3, "can_t": 0.55}}}], source="human")
    outs = tick_until(d, label="fail")
    evs = {tuple(sorted(x["candidate"]["values"].items())): x["evaluation"] for x in P2.eval_lines(d)}
    a = evs.get((("can_t", 0.5), ("rib_t", 1.9)))
    b = evs.get((("can_t", 0.78), ("rib_t", 1.2)))
    c = evs.get((("can_t", 0.55), ("rib_t", 1.3)))
    last = outs[-1][1]
    check(f"tick {len(outs)} 번으로 끝 — done·거둔 3·실패 2", last.get("state") == "done"
          and sum(o[1].get("harvested", 0) for o in outs) == 3 and sum(o[1].get("failed", 0) for o in outs) == 2, [o[1] for o in outs])
    check("덱 거절은 failed·why(deck_variants refused — valid 밖)", a and a["status"] == "failed" and "deck_variants refused" in a["why"]
          and "valid" in a["why"], a)
    check("런 실패는 failed·why(런이 끝나지 못했다)", b and b["status"] == "failed" and "런이 끝나지 못했다" in b["why"], b)
    check("정상 후보는 done·KPI 닫힌 식", c and c["status"] == "done"
          and abs(c["kpis"]["max_vm_part4"]["value"] - P2.expect_vm(1.3, 0.55, 2)) < 1e-6, c)
    check(f"거절된 후보는 내지 않는다 — sbatch {len(P2.sbatch_lines(d))} 번 = 2 × DOE 2", len(P2.sbatch_lines(d)) == 4)


# ── [SYS] ───────────────────────────────────────────────────────────────────
def test_sys():
    print("[SYS]")
    d = P2.new_dir("tick_sys_")
    P2.SC().study_create(d, P2.kcr_spec(budget=2, batch=1, seed=13))
    code, j, text, _ = tick(d, env=dict(os.environ, FAKE_SBATCH_FAIL="1"), label="sys-submit")
    cids = os.listdir(os.path.join(d, "evals"))
    ph = [json.load(open(os.path.join(d, "evals", c, "eval_state.json")))["phase"] for c in cids]
    check("sbatch 가 잡을 하나도 못 내면 tick → error submit_failed·끝 코드 1·next study tick·원장 0 줄·후보 phase prepared",
          code == 1 and j.get("error") == "submit_failed" and "study tick" in j.get("next", "") and not P2.eval_lines(d)
          and ph == ["prepared"], (code, text, ph))
    NUMBERS["sys_error_chars"] = len(text)
    code, j, text, _ = tick(d, label="sys-resume")
    check("고친 뒤 tick 이 멈춘 후보부터 잇는다 — running·낸 1·잡 2(그 후보 캠페인)",
          code == 0 and j.get("state") == "running" and j.get("submitted") == 1 and expand(j.get("jobs")) == campaign_jobs(d)
          and len(expand(j.get("jobs"))) == 2, j)
    outs = tick_until(d, label="sys-finish")
    evs = P2.eval_lines(d)
    check("끝까지 — 원장 2 줄 done·첫 줄이 멈췄던 후보·sbatch 4", outs[-1][1].get("state") == "done" and len(evs) == 2
          and all(x["evaluation"]["status"] == "done" for x in evs) and evs[0]["candidate"]["id"] == cids[0]
          and len(P2.sbatch_lines(d)) == 4, ([o[1] for o in outs], [x["candidate"]["id"] for x in evs]))
    v = json.loads(json.dumps(P2.VARS))
    v[1]["param"] = "no_such_param"
    d2 = P2.new_dir("tick_sys_pre_")
    P2.SC().study_create(d2, P2.kcr_spec(variables=v))
    r1 = tick(d2, label="sys-deck1")
    r2 = tick(d2, label="sys-deck2")
    check("사전 검사 거절 → error deck_build·끝 코드 1, 다시 tick 해도 같은 낱말·원장 0 줄·sbatch 0",
          r1[0] == 1 and r1[1].get("error") == "deck_build" and r2[1].get("error") == "deck_build" and not P2.eval_lines(d2)
          and not P2.sbatch_lines(d2), (r1[2], r2[2]))


# ── [WAVE] ──────────────────────────────────────────────────────────────────
def test_wave():
    print("[WAVE]")
    s = P2.kcr_spec(budget=4, batch=2, sampler="lhs", optimizer="none", seed=14)
    bad = json.loads(json.dumps(s))
    for v in (0, True, "2"):
        bad["settings"] = {"max_inflight": v}
        try:
            P2.LG().validate_spec(bad)
            check(f"settings.max_inflight {v!r} → bad_spec", False)
        except P2.LG().StudyError as e:
            check(f"settings.max_inflight {v!r} → bad_spec", e.code == "bad_spec", e.code)
    check("max_inflight 를 주지 않은 정의는 settings 에 칸이 없다(옛 study id 그대로)", "max_inflight" not in P2.LG().validate_spec(s)["settings"])
    s["settings"] = {"max_inflight": 4}
    d = P2.new_dir("tick_wave_")
    P2.SC().study_create(d, s)
    check("max_inflight 4 가 study.json settings 에 적힌다", json.load(open(os.path.join(d, "study.json")))["settings"].get("max_inflight") == 4)
    c1, j1, _, _ = tick(d, "--n", "2", env=dict(os.environ, FAKE_JOB_DELAY="6"), label="wave-A")
    c2, j2, _, _ = tick(d, "--n", "2", env=dict(os.environ, FAKE_JOB_DELAY="0.3"), label="wave-B")
    order = sorted(os.listdir(os.path.join(d, "evals")),
                   key=lambda c: json.load(open(os.path.join(d, "evals", c, "eval_state.json")))["started_ns"])
    waves = [json.load(open(os.path.join(d, "evals", c, "eval_state.json")))["wave"] for c in order]
    check("묶음 A(가짜 잡 6 초)·묶음 B(0.3 초)를 잇달아 낸다 — 낸 2·2, inflight 2→4, 후보 넷이 모두 다르다, wave 둘",
          c1 == 0 and c2 == 0 and j1.get("submitted") == 2 and j2.get("submitted") == 2 and j1.get("inflight") == 2
          and j2.get("inflight") == 4 and len(order) == 4 and len(set(waves)) == 2 and waves[0] == waves[1] and waves[2] == waves[3],
          (j1, j2, waves))
    ok = wait_jobs(expand(j2.get("jobs")), limit=60)
    c3, j3, _, _ = tick(d, label="wave-mid")
    led = [x["candidate"]["id"] for x in P2.eval_lines(d)]
    check("묶음 B 가 끝나면 묶음 A 를 기다리지 않고 B 둘이 시작 차례로 원장에 든다(A 는 아직 inflight 2)",
          ok and c3 == 0 and j3.get("harvested") == 2 and j3.get("inflight") == 2 and led == order[2:], (j3, led, order))
    ok = wait_jobs(expand(j1.get("jobs")), limit=60)
    outs = tick_until(d, label="wave-finish")
    led = [x["candidate"]["id"] for x in P2.eval_lines(d)]
    check("끝 — 원장 B1·B2·A1·A2(묶음은 끝난 차례, 묶음 안은 시작 차례)·sbatch 8·같은 스크립트 두 번 없음",
          ok and outs[-1][1].get("state") == "done" and led == order[2:] + order[:2] and len(P2.sbatch_lines(d)) == 8
          and len(set(P2.sbatch_lines(d))) == 8, (led, order, [o[1] for o in outs]))
    # 묶음 안 한 후보가 바로 끝나도(덱 거절) 짝이 끝날 때까지 기다린다 — 끝난 후보를 바로 적으면 원장 차례가 잡 끝 차례를 따른다
    dh = P2.new_dir("tick_wave_hold_")
    P2.SC().study_create(dh, P2.kcr_spec(budget=2, batch=2, basis=P2.setup()["narrow"]))
    P2.SC().study_tell(dh, [{"candidate": {"values": {"rib_t": 1.9, "can_t": 0.5}}},
                            {"candidate": {"values": {"rib_t": 1.3, "can_t": 0.55}}}], source="human")
    c4, j4, _, _ = tick(dh, env=dict(os.environ, FAKE_JOB_DELAY="4"), label="wave-hold")
    check("묶음 안 한 후보가 덱 거절로 바로 끝나도 짝이 도는 동안은 원장에 적지 않는다 — 거둔 0·inflight 2·원장 0 줄",
          c4 == 0 and j4.get("harvested") == 0 and j4.get("inflight") == 2 and not P2.eval_lines(dh), j4)
    ok = wait_jobs(expand(j4.get("jobs")), limit=60)
    tick_until(dh, label="wave-hold-finish")
    led = [(x["candidate"]["values"]["rib_t"], x["evaluation"]["status"]) for x in P2.eval_lines(dh)]
    check("짝이 끝나면 둘이 시작 차례로 함께 든다 — [(1.9, failed), (1.3, done)]", ok and led == [(1.9, "failed"), (1.3, "done")], led)


# ── [SIZE]·[SAFE] ───────────────────────────────────────────────────────────
def test_size():
    print("[SIZE]")
    if not ANSWERS:
        test_loop()
    comp = [(lab, len(t)) for lab, t in ANSWERS]
    ind = [(lab, len(json.dumps(json.loads(t), ensure_ascii=False, indent=2))) for lab, t in ANSWERS if t]
    mc, mi = max(comp, key=lambda x: x[1]), max(ind, key=lambda x: x[1])
    NUMBERS["size"] = {"answers": len(ANSWERS), "max_compact": mc, "max_indent2": mi,
                       "errors": [(lab, len(t)) for lab, t in ERRORS]}
    check(f"tick 답 {len(ANSWERS)} 개가 모두 JSON 한 줄 — 가장 긴 압축 {mc[1]} 자({mc[0]}) · 들여쓰기 2 {mi[1]} 자({mi[0]}) ≤ 300",
          all(len(t.splitlines()) == 1 for _, t in ANSWERS) and mc[1] <= 300 and mi[1] <= 300, comp)
    sample = next((t for lab, t in ANSWERS if '"jobs"' in t), "")
    NUMBERS["sample"] = sample
    check("답에 덱 바이트·연구 폴더 경로가 없다", all("*KEYWORD" not in t and "/" not in t for _, t in ANSWERS),
          [t for _, t in ANSWERS if "/" in t][:2])


def test_safe():
    print("[SAFE]")
    fb = P2.setup()["fb"]
    called = {n: os.path.exists(os.path.join(fb, f"{n}.calls")) for n in P2.TRAPS}
    check(f"가짜 {'·'.join(P2.TRAPS)} 가 한 번도 불리지 않았다(러너 정리 경로를 돌리지 않음)", not any(called.values()), called)
    check("SLURM_JOB_ID 가 없다", "SLURM_JOB_ID" not in os.environ)


TESTS = {"LOOP": test_loop, "NOWAIT": test_nowait, "FAIL": test_fail, "SYS": test_sys, "WAVE": test_wave, "SIZE": test_size,
         "SAFE": test_safe}


def main():
    tmp = os.path.realpath(tempfile.gettempdir())
    if tmp == "/tmp" or tmp.startswith("/tmp/"):
        print("TMPDIR 이 /tmp 아래다 — TMPDIR=/data/koopark/Test_design_study_20261220/tmp_s3 로 돌릴 것")
        sys.exit(2)
    if not (os.path.isfile(P2.KR_BIN) and os.access(P2.KR_BIN, os.X_OK)):
        print(f"KooRemapper 바이너리가 없다: {P2.KR_BIN} (KR_BIN 으로 준다)")
        sys.exit(2)
    P2.setup()
    print(f"임시 폴더 {tmp} · KooRemapper {P2.KR_BIN} ({P2.sha_file(P2.KR_BIN)[:8]})")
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
