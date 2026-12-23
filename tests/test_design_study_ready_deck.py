# 설계 연구 평가기 ready_deck_kcr(밖에서 다 지은 덱을 study deck 으로 먹인다)과 덱을 기다리는 상태를 가짜 Slurm 으로 끝까지 판정하는 배선 시험
"""
실행: TMPDIR=/data/koopark/Test_v146/w1/tmp venv312/bin/python tests/test_design_study_ready_deck.py [LOOP LINE …]
      (인자를 주면 그 항목만. TMPDIR 이 /tmp 아래면 멈춘다)
      KCR_BIN=<컴파일본> : 소스 KooChainRun 대신 그 실행 파일을 부른다(소스 안을 고쳐 부르는 [RACE]·[KILL] 의 판정 하나씩과 [SAME] 은 건너뛴다)

  배선만 본 시험이다 — 실제 sbatch·LS-DYNA 는 부르지 않는다. 가짜 Slurm·가짜 잡·시나리오 틀은 tests/test_design_study_pkrl2.py 의 것을 그대로 쓴다.
  허브 노릇은 이 시험이 한다. study status 의 waiting 만 보고(후보 id·값) 예제 덱의 절점 하나와 셸 두께를 그 값으로 고쳐 쓴 뒤 study deck 으로 먹인다.
  가짜 잡은 KCR 이 넘긴 덱에서 두 값을 다시 읽어 닫힌 식 KPI 를 쓴다 — KPI 가 후보 값과 맞으면 그 후보의 덱으로 돌았다는 뜻이다.

  [SPEC]   변수 종류(cad_op·deck_param·morph_basis)와 owner 를 따지지 않고 만든다. 틀 없음·모르는 칸(deck·batch)·모르는 KPI 는 bad_spec.
           study deck 은 다른 평가기 연구에서 bad_input, tick 은 후보를 내고 덱을 기다린다(sbatch 0)
  [LOOP]   tick → status(waiting) → 덱 → study deck → tick … 을 예산까지. KPI = 후보 값의 닫힌 식, 원장 repro.deck = 먹인 덱, sbatch = 후보 × DOE
  [EQUAL]  같은 정의·씨앗의 dynaforge_kcr(실제 deck_variants)가 지은 덱을 그대로 먹이면 후보 차례·KPI·core_h·평가 칸이 같다
  [LINE]   줄마다 거절 — sha256 다름·파일 없음·모르는 후보·상대 경로·인클루드·sha256 꼴·꼴이 아닌 줄·이미 다른 덱. 함께 보낸 맞는 줄은 받는다.
           같은 덱을 다시 먹이면 받은 것으로 답하고(again) 표를 바꾸지 않는다. 평가된 후보는 받지 않는다
  [FAILED] 못 지은 후보는 실패 평가 한 줄이고 예산 한 칸을 쓴다(잡 0). 평가 칸은 deck_variants 거절과 같다
  [CHANGED] 먹인 뒤 바뀌거나 없어진 덱은 내지 않는다(원장 0 줄·sbatch 0) — 다시 기다리는 상태로 가고 까닭이 status 에 보이며, 새 덱을 먹이면 나간다.
           sbatch 가 막혀 멈춘 후보(prepared)의 덱이 바뀌어도 같다
  [RACE]   한 후보에 서로 다른 덱 여섯을 겹쳐 먹이면 하나만 든다(살펴보기와 쓰기 사이를 3 초 벌려도). tick 이 도는 동안 먹여도 기다리지 않고 들며 다음 tick 이 낸다. tick 과 deck 을 뒤섞어
           되풀이해도 (캠페인, DOE) 마다 sbatch 한 번이다
  [KILL]   tick 을 prepare 도중 SIGKILL — 다음 tick 이 그 덱으로 잇고 sbatch 는 한 번씩. study deck 이 둘째 줄을 쓰다 죽어도 같은 입력을 다시 보내면 다 든다
  [RUN]    study run 은 덱을 기다리는 후보만 남으면 바로 멈춘다(stopped wait_deck). 덱이 온 후보의 잡은 끝까지 기다려 적는다
  [BUDGET] 코어 시간 예산이 끝나면 덱을 기다리던 후보는 내지 않고 연구가 done 이 된다. 그 뒤에 먹인 덱은 거절한다
  [SIZE]   변수 여덟·기다리는 후보 30 — tick 답 ≤ 300 자, status summary ≤ 1,500 자(n 은 30 그대로), full 은 후보 30 과 값을 모두(값의 지문 = id)
  [SAME]   평가기 없음·fake·dynaforge_kcr·kmm_recipe_kcr 연구 — 고치기 전 나무(RD_BASE_REV, 기본 984d6931 을 git archive 로 푼 것)와 명령마다의
           답·끝 코드와 연구 폴더의 파일이 바이트까지 같다(시각·나무 경로만 가린다. KMM 이 걸린 초를 찍는 로그와 가짜 잡이 쓴 output 은 뺀다)
  [SAFE]   가짜 pkill·fusermount·findmnt·scancel·ssh 가 불리지 않았고 SLURM_JOB_ID 가 없다
"""
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

KCR_BIN = os.environ.get("KCR_BIN")          # P2.setup 이 지우므로 먼저 읽는다
BASE_REV = os.environ.get("RD_BASE_REV", "984d6931")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_design_study_pkrl2 as P2  # noqa: E402 — 가짜 Slurm·잡·덱·틀을 그대로 쓴다

PY, ROOT = P2.PY, P2.ROOT
FAILS, NUMBERS, SKIPS, TICKS = [], {}, [], []
os.environ.pop("SLURM_JOB_ID", None)


def check(name, cond, detail=""):
    print("  %-110s %s" % (name[:110], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1200]))


def kcr_cmd():
    return [KCR_BIN] if KCR_BIN else [PY, P2.KCR]


def study(word, d, *args, data=None, env=None):
    """KooChainRun study <word> → (끝 코드, 답 dict). data 는 표준 입력으로(--input - / --spec -)."""
    p = subprocess.run([*kcr_cmd(), "study", word, d, *args], input=None if data is None else json.dumps(data, ensure_ascii=False),
                       capture_output=True, text=True, timeout=600, env=env)
    text = p.stdout.strip()
    try:
        j = json.loads(text)
    except ValueError:
        j = {"_raw": text + p.stderr[-1500:]}
    if word == "tick" and p.returncode == 0:
        TICKS.append(text)
    return p.returncode, j


CAD = [{"name": "rib_t", "owner": "step_forge", "kind": "cad_op", "target": "rib#1", "unit": "mm", "bounds": [0.8, 2.0], "baseline": 1.0},
       {"name": "can_t", "kind": "deck_param", "param": "shell_t", "target": "pid:4", "unit": "mm", "bounds": [0.3, 0.7], "baseline": 0.4}]


def spec(budget=3, seed=3, max_inflight=None, variables=None, core_h=None, optimizer="none", n_init=None, **ev):
    s = P2.kcr_spec(budget=budget, seed=seed, variables=variables or CAD, optimizer=optimizer, n_init=n_init)
    s["evaluator"] = {"kind": "ready_deck_kcr", "scenario": P2.setup()["scenario"], "poll_s": 0.2, "timeout_h": 0.05, **ev}
    if max_inflight:
        s["settings"] = {"max_inflight": max_inflight}
    if core_h:
        s["study"]["budget"]["core_h"] = core_h
    return s


def new_study(tag, **kw):
    d = P2.new_dir(f"rd_{tag}_")
    code, j = study("create", d, "--spec", "-", data=spec(**kw))
    assert code == 0 and j.get("created") is True, j
    return d


# ── 허브 노릇 ───────────────────────────────────────────────────────────────
def build_deck(values, tag="hub_", note="", include=None):
    """후보 값으로 덱 하나를 쓴다(예제 덱의 절점 2243 y 와 SECID 4 의 셸 두께) → 덱 경로."""
    lines = open(P2.setup()["deck"], encoding="utf-8").read().split("\n")
    kw = ""
    for i, s in enumerate(lines):
        kw = s if s.startswith("*") else kw
        if kw == "*NODE" and s.startswith("    2243 "):
            lines[i] = s[:25] + "%.9e" % (15.5 + values["rib_t"]) + s[40:]
        if kw == "*SECTION_SHELL_TITLE" and lines[i - 1].startswith("$#      t1"):
            lines[i] = ("%10g" % values["can_t"]) * 4
    if include:
        lines.insert(len(lines) - 2, include)
    p = os.path.join(P2.new_dir(tag), "후보.k")
    open(p, "w", encoding="utf-8").write("$ " + note + "\n" + "\n".join(lines))
    return p


def line(cid, path):
    return {"candidate": cid, "deck": path, "sha256": P2.sha_file(path)}


def waiting(d):
    return (study("status", d, "--view", "full")[1].get("waiting") or {}).get("candidates") or []


def feed_all(d, note=""):
    """기다리는 후보마다 덱을 지어 먹인다 → (먹인 줄, 답)."""
    lines = [line(c["id"], build_deck(c["values"], note=note)) for c in waiting(d)]
    return lines, study("deck", d, "--input", "-", data=lines)[1]


def state_of(d, cid):
    return json.load(open(os.path.join(d, "evals", cid, "eval_state.json")))


def expect(values):
    return P2.expect_vm(values["rib_t"], values["can_t"], 2)


def drive(d, limit=60):
    """tick 과 덱 먹이기를 끝까지 되풀이한다 → 답 목록."""
    outs = []
    for _ in range(limit):
        code, j = study("tick", d)
        outs.append(j)
        if code or j["state"] in ("done", "stopped"):
            break
        if j.get("waiting"):
            feed_all(d)
        else:
            time.sleep(0.3)
    return outs


# ── [SPEC] ──────────────────────────────────────────────────────────────────
def test_spec():
    print("[SPEC]")
    three = CAD + [{"name": "skin", "kind": "morph_basis", "bounds": [0, 1]}]
    d = new_study("spec", variables=three)
    code, j = study("tick", d)
    check("cad_op·deck_param·morph_basis 가 섞인 연구를 만들고, 첫 tick 은 후보를 내어 덱을 기다린다 — waiting 1·submitted 0·next status",
          code == 0 and j.get("state") == "running" and j.get("waiting") == 1 and j.get("inflight") == 1 and j.get("submitted") == 0
          and "jobs" not in j and j.get("next") == "status" and not P2.sbatch_lines(d), j)
    code, s = study("status", d)
    w = s.get("waiting") or {}
    check("status summary 가 기다리는 후보의 id·값·출처를 싣고 다음 명령은 study deck", w.get("n") == 1
          and set(w["candidates"][0]) == {"id", "values", "source"} and set(w["candidates"][0]["values"]) == {"rib_t", "can_t", "skin"}
          and "study deck" in s["next"], s)
    for label, change, want in (("시나리오 틀이 없음", {"scenario": None}, "scenario"), ("deck 칸(짓지 않는다)", {"deck": "/x.k"}, "모르는 칸: deck"),
                                ("batch 칸", {"batch": 2}, "모르는 칸: batch")):
        code, j = study("create", P2.new_dir("rd_bad_"), "--spec", "-", data=spec(**change))
        check(f"{label} → bad_spec", code == 1 and j.get("error") == "bad_spec" and want in j["why"], j)
    s = spec()
    s["study"]["objectives"] = [{"kpi": "stiffness", "goal": "max"}]
    code, j = study("create", P2.new_dir("rd_bad_"), "--spec", "-", data=s)
    check("StudyKpi 가 모르는 KPI → bad_spec", code == 1 and j.get("error") == "bad_spec", j)
    d2 = P2.new_dir("rd_other_")
    study("create", d2, "--spec", "-", data=P2.kcr_spec())
    code, j = study("deck", d2, "--input", "-", data=[])
    check("다른 평가기 연구에 study deck → bad_input·끝 코드 1", code == 1 and j.get("error") == "bad_input" and "dynaforge_kcr" in j["why"], j)
    code, j = study("deck", d, "--input", "-", data="글")
    check("목록이 아닌 입력 → bad_input", code == 1 and j.get("error") == "bad_input", j)
    code, j = study("ask", d, "--n", "1")
    check("덱을 기다리는 후보는 ask 가 다시 내지 않는다", code == 0 and j["candidates"] and j["candidates"][0]["id"] != w["candidates"][0]["id"], j)


# ── [LOOP] ──────────────────────────────────────────────────────────────────
def test_loop():
    print("[LOOP]")
    d = new_study("loop", budget=4, max_inflight=2, optimizer="bo", n_init=2)
    outs = drive(d)
    evs = P2.eval_lines(d)
    NUMBERS["loop"] = {"ticks": len(outs), "sample": outs[0], "states": [o.get("state") for o in outs]}
    check(f"tick {len(outs)} 번으로 예산 4 까지 — done·원장 4 줄 done·id 겹침 없음", outs[-1].get("state") == "done" and len(evs) == 4
          and len({x["candidate"]["id"] for x in evs}) == 4 and all(x["evaluation"]["status"] == "done" for x in evs), (outs, evs))
    check("거둔 수 합 = 낸 수 합 = 4, 끝난 답에는 waiting 칸이 없다", sum(o["harvested"] for o in outs) == 4
          and sum(o["submitted"] for o in outs) == 4 and "waiting" not in outs[-1], outs)
    sb = P2.sbatch_lines(d)
    check(f"sbatch {len(sb)} 번 = 후보 4 × DOE 2, 같은 스크립트 두 번 없음", len(sb) == 8 and len(set(sb)) == 8, sb)
    for x in evs:
        v, ev = x["candidate"]["values"], x["evaluation"]
        fed = json.load(open(os.path.join(d, "evals", x["candidate"]["id"], "deck_in.json")))
        rd = ev["repro"]["deck"]
        ok = (math.isclose(ev["kpis"]["max_vm_part4"]["value"], expect(v), rel_tol=1e-6) and ev["deck"] == fed["deck"]
              and rd == {"builder": "ready_deck", "candidate_id": x["candidate"]["id"], "sha256": P2.sha_file(fed["deck"]),
                         "bytes": os.path.getsize(fed["deck"]), "state": "built"}
              and ev["cost"]["core_h"] == 4.0 and len(ev["runs"]) == 2)
        check(f"KPI = 그 후보 값의 닫힌 식·deck = 먹인 경로·repro.deck sha256 = 파일 — {x['candidate']['id']}", ok, (v, ev))
    code, r = study("result", d)
    check("study result 의 줄에 deck_sha256", code == 0 and all(row.get("deck_sha256") for row in r["rows"]) and len(r["rows"]) == 4, r)


# ── [EQUAL] ─────────────────────────────────────────────────────────────────
def test_equal():
    print("[EQUAL]")
    s = P2.kcr_spec(budget=3, batch=1, optimizer="bo", n_init=2, seed=5)
    a = P2.new_dir("rd_eq_dyna_")
    study("create", a, "--spec", "-", data=s)
    study("run", a)
    decks = {x["candidate"]["id"]: x["evaluation"]["deck"] for x in P2.eval_lines(a)}
    s["evaluator"] = spec()["evaluator"]
    b = P2.new_dir("rd_eq_ready_")
    study("create", b, "--spec", "-", data=s)
    for _ in range(40):
        code, j = study("tick", b)
        if code or j["state"] != "running":
            break
        w = [c["id"] for c in waiting(b)]
        if w:
            study("deck", b, "--input", "-", data=[line(c, decks[c]) for c in w if c in decks])
        else:
            time.sleep(0.3)

    def view(d):
        return [{"seq": x["seq"], "candidate": x["candidate"], "keys": sorted(x["evaluation"]), "status": x["evaluation"]["status"],
                 "deck": x["evaluation"]["deck"], "kpis": {k: (v["value"], v["verdict"]) for k, v in x["evaluation"]["kpis"].items()},
                 "runs": [(r["state"], r["doe"]) for r in x["evaluation"]["runs"]], "core_h": x["evaluation"]["cost"]["core_h"],
                 "repro": sorted(x["evaluation"]["repro"])} for x in P2.eval_lines(d)]
    va, vb = view(a), view(b)
    check("dynaforge_kcr 가 지은 덱을 먹인 ready_deck_kcr — 후보 차례(bo)·덱·KPI·런·core_h·평가 칸이 같다", len(va) == 3 and va == vb, (va, vb))


# ── [LINE] ──────────────────────────────────────────────────────────────────
def test_line():
    print("[LINE]")
    d = new_study("line", budget=6, max_inflight=5, optimizer="none")
    study("tick", d)
    w = waiting(d)
    good = [build_deck(c["values"], note=str(i)) for i, c in enumerate(w)]
    inc = build_deck(w[2]["values"], include="*include\nsub/part.k")
    ids = [c["id"] for c in w]
    rows = [line(ids[0], good[0]),
            dict(line(ids[1], good[1]), sha256="0" * 64),
            {"candidate": ids[2], "deck": good[2] + ".none", "sha256": "0" * 64},
            line(ids[2], inc),
            line("0123456789ab", good[2]),
            dict(line(ids[3], good[3]), deck=os.path.relpath(good[3])),
            {"candidate": ids[3], "deck": good[3], "sha256": "abc"},
            {"candidate": ids[3], "deck": good[3]},
            dict(line(ids[3], good[3]), status="done"),
            "글", {"deck": good[3]},
            dict(line(ids[4], good[4]), sha256=P2.sha_file(good[4]).upper())]
    code, j = study("deck", d, "--input", "-", data=rows)
    want = [(ids[1], "sha256 이 다르다"), (ids[2], "덱 파일이 없다"), (ids[2], "인클루드"), ("0123456789ab", "모르는 후보"), (ids[3], "절대 경로"),
            (ids[3], "16 진 64 자"), (ids[3], "줄은"), (ids[3], "줄은"), (None, "줄은"), (None, "줄은")]
    got = [(x["id"], x["why"]) for x in j.get("skipped", [])]
    NUMBERS["deck_answer"] = j
    check("맞는 줄 둘만 받고(sha256 은 대문자도 된다) 틀린 열 줄은 그 줄만 까닭과 함께 거절 — 끝 코드 0", code == 0
          and j["accepted"] == [{"id": ids[0], "kind": "deck"}, {"id": ids[4], "kind": "deck"}] and j["waiting"] == 3
          and len(got) == len(want) and all(a == c and b in e for (a, b), (c, e) in zip(want, got)), got)
    check("거절된 후보에는 아무것도 남지 않는다 — 덱 표는 둘", [i for i in ids if os.path.exists(os.path.join(d, "evals", i, "deck_in.json"))]
          == [ids[0], ids[4]])
    p0 = os.path.join(d, "evals", ids[0], "deck_in.json")
    before = open(p0, "rb").read()
    code, j = study("deck", d, "--input", "-", data={"decks": [line(ids[0], good[0]), line(ids[0], good[1]),
                                                                {"candidate": ids[0], "status": "failed", "why": "늦은 실패"}]})
    check("같은 덱을 다시 먹이면 받은 것(again)·다른 덱과 실패는 「이미 다른 덱」 거절·표는 바이트까지 그대로",
          j["accepted"] == [{"id": ids[0], "kind": "deck", "again": True}] and len(j["skipped"]) == 2
          and all("이미 다른 덱" in x["why"] for x in j["skipped"]) and open(p0, "rb").read() == before, j)
    code, j = study("deck", d, "--input", "-", data=[dict(line(ids[0], good[0]), sha265="x", note=1),
                                                    {"candidate": ids[3], "deck": good[3], "sha_256": "0" * 64}])
    check("모르는 칸은 그 줄의 답에 ignored 로 — 받고 안 받고는 그대로", j["accepted"] == [{"id": ids[0], "kind": "deck", "again": True,
          "ignored": ["note", "sha265"]}] and [x.get("ignored") for x in j["skipped"]] == [["sha_256"]], j)
    code, t = study("tick", d)
    check("tick 은 덱이 온 둘만 낸다 — submitted 2·waiting 3·next tick", t.get("submitted") == 2 and t.get("waiting") == 3
          and t.get("inflight") == 5 and t.get("next") == "tick" and len(P2.sbatch_lines(d)) == 4, t)
    code, j = study("deck", d, "--input", "-", data=[line(ids[0], good[0]), line(ids[0], good[1])])
    check("낸 뒤에도 같은 덱은 again, 다른 덱은 거절", [x.get("again") for x in j["accepted"]] == [True] and len(j["skipped"]) == 1, j)
    for _ in range(40):
        if len(P2.eval_lines(d)) == 2:
            break
        time.sleep(0.3)
        study("tick", d)
    code, j = study("deck", d, "--input", "-", data=[line(ids[0], good[0])])
    check("평가가 끝난 후보의 덱은 받지 않는다(이미 평가됨)", not j["accepted"] and "이미 평가됨" in j["skipped"][0]["why"]
          and "study status" in j["next"], j)


# ── [FAILED] ────────────────────────────────────────────────────────────────
def test_failed():
    print("[FAILED]")
    d = new_study("failed", budget=2, max_inflight=2)
    study("tick", d)
    a, b = waiting(d)
    code, j = study("deck", d, "--input", "-", data=[{"candidate": a["id"], "status": "failed", "why": "그 값으로\n형상이 서지 않음"},
                                                      line(b["id"], build_deck(b["values"]))])
    check("못 지은 후보와 덱을 한 번에 먹인다 — accepted kind failed·deck", [x["kind"] for x in j["accepted"]] == ["failed", "deck"], j)
    code, j = study("deck", d, "--input", "-", data=[{"candidate": a["id"], "status": "failed", "why": "다시"}, line(a["id"], build_deck(a["values"]))])
    check("같은 실패를 다시 보내면 again, 실패로 받은 후보에 덱을 보내면 거절", j["accepted"] == [{"id": a["id"], "kind": "failed", "again": True}]
          and "이미 못 지은" in j["skipped"][0]["why"], j)
    code, t = study("tick", d)
    evs = P2.eval_lines(d)
    ev = evs[0]["evaluation"] if evs else {}
    check("다음 tick 이 바로 실패 평가 한 줄로 적는다 — harvested 1·failed 1·left 1", t.get("harvested") == 1 and t.get("failed") == 1
          and t.get("left") == 1 and len(evs) == 1 and evs[0]["candidate"]["id"] == a["id"], (t, evs))
    check("why 한 줄(덱 짓기 실패(밖): …)·deck null·runs 빔·core_h 0·via run", ev.get("status") == "failed"
          and ev.get("why") == "덱 짓기 실패(밖): 그 값으로 형상이 서지 않음" and ev.get("deck") is None and ev.get("runs") == []
          and ev["cost"]["core_h"] == 0 and evs[0]["via"] == "run" and ev["repro"]["deck"]["state"] == "failed", ev)
    outs = drive(d)
    code, s = study("status", d)
    check("나머지 후보까지 — done, 평가 2(실패 1)·left 0·sbatch 2", outs[-1]["state"] == "done" and s["evals"]["used"] == 2
          and s["evals"]["failed"] == 1 and s["evals"]["left"] == 0 and len(P2.sbatch_lines(d)) == 2, (outs, s))
    d2 = P2.new_dir("rd_refused_")                      # deck_variants 거절과 같은 꼴인가
    study("create", d2, "--spec", "-", data=P2.kcr_spec(budget=1, batch=1, basis=P2.setup()["narrow"]))
    study("tell", d2, "--input", "-", "--source", "human", data=[{"candidate": {"values": {"rib_t": 1.9, "can_t": 0.5}}}])
    study("run", d2)
    ref = P2.eval_lines(d2)[0]["evaluation"]
    drop = ("candidate", "why", "repro")
    check("평가 칸이 deck_variants 거절과 같다", sorted(ref) == sorted(ev) and {k: v for k, v in ref.items() if k not in drop}
          == {k: v for k, v in ev.items() if k not in drop} and sorted(ref["repro"]) == sorted(ev["repro"]), (ref, ev))


# ── [CHANGED] ───────────────────────────────────────────────────────────────
def test_changed():
    print("[CHANGED]")
    for label, spoil in (("바뀐", lambda p: open(p, "a").write("$ 뒤에 더한 줄\n")), ("없어진", os.unlink)):
        d = new_study("changed", budget=1)
        study("tick", d)
        (row,), _ = feed_all(d)
        spoil(row["deck"])
        code, t = study("tick", d)
        w = waiting(d)
        check(f"먹인 뒤 {label} 덱은 내지 않는다 — submitted 0·waiting 1·sbatch 0·원장 0 줄·예산 그대로", code == 0 and t.get("submitted") == 0
              and t.get("waiting") == 1 and t.get("left") == 1 and not P2.sbatch_lines(d) and not P2.eval_lines(d), t)
        check(f"{label} 까닭이 status 의 waiting 에 보인다", len(w) == 1 and "바뀐 덱" in w[0].get("why", "")
              and ("sha256" if label == "바뀐" else "없다") in w[0]["why"], w)
        _, j = feed_all(d, note="다시 지음")
        t2 = study("tick", d)[1]
        check("새 덱을 먹이면 받고 다음 tick 이 낸다", [x["kind"] for x in j["accepted"]] == ["deck"] and "again" not in j["accepted"][0]
              and t2.get("submitted") == 1 and len(P2.sbatch_lines(d)) == 2, (j, t2))
    outs = drive(d)
    ev = P2.eval_lines(d)[0]
    check("다시 먹인 덱으로 끝난다 — done·KPI 닫힌 식·까닭 없음", outs[-1]["state"] == "done" and ev["evaluation"]["status"] == "done"
          and ev["evaluation"]["why"] is None and math.isclose(ev["evaluation"]["kpis"]["max_vm_part4"]["value"],
                                                                expect(ev["candidate"]["values"]), rel_tol=1e-6), ev)
    d = new_study("changed_prep", budget=1)
    study("tick", d)
    (row,), _ = feed_all(d)
    code, j = study("tick", d, env=dict(os.environ, FAKE_SBATCH_FAIL="1"))
    check("sbatch 가 막히면 submit_failed·phase prepared·원장 0 줄(다른 KCR 평가기와 같다)", code == 1 and j.get("error") == "submit_failed"
          and "study tick" in j["next"] and state_of(d, row["candidate"])["phase"] == "prepared" and not P2.eval_lines(d), j)
    open(row["deck"], "a").write("$ 뒤에 더한 줄\n")
    code, t = study("tick", d)
    check("멈춘 사이 덱이 바뀌면 잇지 않고 다시 기다린다 — sbatch 0", code == 0 and t.get("waiting") == 1 and t.get("submitted") == 0
          and not P2.sbatch_lines(d), t)


# ── [RACE] ──────────────────────────────────────────────────────────────────
def slow_scenario(sec):
    """KooChainRun prepare·submit 을 sec 초 늦춘 시나리오 틀(객체)."""
    sh = os.path.join(P2.new_dir("rd_slow_"), "kcr.sh")
    open(sh, "w").write(f'#!/bin/bash\nsleep "${{RD_SLOW:-{sec}}}"\nexec {" ".join(kcr_cmd())} "$@"\n')
    os.chmod(sh, 0o755)
    tpl = json.loads(json.dumps(P2.setup()["tpl"]))
    tpl["environment"]["koochainrun_path"] = sh
    return tpl


def popen(word, d, *args, data=None, **kw):
    p = subprocess.Popen([*kcr_cmd(), "study", word, d, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)
    p.stdin.write("" if data is None else json.dumps(data))
    p.stdin.close()
    return p


def once_each(d):
    sb = P2.sbatch_lines(d)
    return len(sb) == len(set(sb))


PATCHED = """
import json, os, signal, sys, time
sys.path.insert(0, {root!r})
from Runner import StudyCli, StudyReadyDeck
real, n = StudyReadyDeck._atomic_json, [0]
def patched(path, obj):
    n[0] += 1
    {how}
    real(path, obj)
StudyReadyDeck._atomic_json = patched
print(json.dumps(StudyCli.study_deck({d!r}, json.load(sys.stdin))))
"""


def patched_deck(d, how, data):
    """study deck 을 표를 쓰기 직전에 how 를 하게 고쳐 띄운다(소스로만)."""
    p = subprocess.Popen([PY, "-c", PATCHED.format(root=str(ROOT), d=d, how=how)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True)
    p.stdin.write(json.dumps(data))
    p.stdin.close()
    return p


def test_race():
    print("[RACE]")
    d = new_study("race_feed", budget=1)
    study("tick", d)
    c = waiting(d)[0]
    rows = [line(c["id"], build_deck(c["values"], note=f"판 {i}")) for i in range(6)]
    ps = [popen("deck", d, "--input", "-", data=[r]) for r in rows]
    outs = [(p.wait(300), json.loads(p.stdout.read())) for p in ps]
    win = [i for i, (_, j) in enumerate(outs) if j["accepted"]]
    fed = json.load(open(os.path.join(d, "evals", c["id"], "deck_in.json")))
    check("한 후보에 서로 다른 덱 여섯을 겹쳐 먹이면 하나만 받고 다섯은 「이미 다른 덱」, 남은 표는 받은 그 덱", len(win) == 1
          and all(code == 0 for code, _ in outs) and fed["sha256"] == rows[win[0]]["sha256"] and fed["deck"] == rows[win[0]]["deck"]
          and sum("이미 다른 덱" in x["why"] for _, j in outs for x in j["skipped"]) == 5, outs)
    if KCR_BIN:
        SKIPS.append("[RACE] 살펴본 뒤 쓰기까지의 틈을 벌린 판정 — 소스 안을 고쳐 부르므로 컴파일본에서는 건너뜀")
    else:
        d = new_study("race_gap", budget=1)
        study("tick", d)
        c = waiting(d)[0]
        rows = [line(c["id"], build_deck(c["values"], note=f"판 {i}")) for i in range(2)]
        ps = [patched_deck(d, "time.sleep(3)", [r]) for r in rows]
        outs = [(p.wait(300), json.loads(p.stdout.read())) for p in ps]
        check("살펴본 뒤 쓰기 전에 3 초를 쉬게 해 틈을 벌려도 하나만 받는다(원장 잠금 안에서 살펴보고 쓴다)",
              sorted(len(j["accepted"]) for _, j in outs) == [0, 1], outs)

    d = new_study("race_tick", budget=2, max_inflight=2, scenario=slow_scenario(3))
    study("tick", d)
    a, b = waiting(d)
    study("deck", d, "--input", "-", data=[line(a["id"], build_deck(a["values"]))])
    p = popen("tick", d)
    t0 = time.time()
    while time.time() - t0 < 60 and state_of(d, a["id"])["phase"] == "wait_deck":
        time.sleep(0.05)
    t0 = time.time()
    code, j = study("deck", d, "--input", "-", data=[line(b["id"], build_deck(b["values"]))])
    dt = time.time() - t0
    alive = p.poll() is None
    code2, jb = study("tick", d)
    p.wait(300)
    t = json.loads(p.stdout.read())
    check(f"tick 이 첫 덱을 내는 동안(prepare 3 초) 둘째 덱을 먹인다 — {dt:.1f} 초에 받음, 겹친 tick 은 busy", alive and code == 0
          and len(j["accepted"]) == 1 and jb.get("state") == "busy" and dt < 3 and t.get("submitted") == 1 and t.get("inflight") == 2, (j, jb, t))
    t = study("tick", d)[1]
    check("다음 tick 이 둘째 덱을 낸다 — 두 후보 sbatch 2 씩, 겹침 없음", t.get("submitted") == 1 and len(P2.sbatch_lines(d)) == 4 and once_each(d), t)

    d = new_study("race_mix", budget=6, max_inflight=3)
    stop, bad = threading.Event(), []

    def loop(fn):
        while not stop.is_set():
            code, j = fn()
            if code:
                bad.append(j)
                stop.set()
            if j.get("state") == "done":
                stop.set()

    def hub():
        lines = [line(c["id"], build_deck(c["values"])) for c in waiting(d)]
        time.sleep(0.05)
        return study("deck", d, "--input", "-", data=lines * 2)
    ts = [threading.Thread(target=loop, args=(f,)) for f in (lambda: study("tick", d), lambda: study("tick", d), hub, hub)]
    timer = threading.Timer(240, stop.set)
    timer.start()
    for x in ts:
        x.start()
    for x in ts:
        x.join()
    timer.cancel()
    evs = P2.eval_lines(d)
    ok = all(math.isclose(x["evaluation"]["kpis"]["max_vm_part4"]["value"], expect(x["candidate"]["values"]), rel_tol=1e-6)
             for x in evs if x["evaluation"]["status"] == "done")
    check(f"tick 둘·허브 둘을 뒤섞어 끝까지 — 평가 6 done·id 겹침 없음·KPI 맞음·sbatch {len(P2.sbatch_lines(d))} = 12", not bad and len(evs) == 6
          and len({x["candidate"]["id"] for x in evs}) == 6 and all(x["evaluation"]["status"] == "done" for x in evs) and ok
          and len(P2.sbatch_lines(d)) == 12 and once_each(d), (bad, [(x["candidate"]["id"], x["evaluation"]["why"]) for x in evs]))


# ── [KILL] ──────────────────────────────────────────────────────────────────
def test_kill():
    print("[KILL]")
    d = new_study("kill_tick", budget=1, scenario=slow_scenario(3))
    study("tick", d)
    (row,), _ = feed_all(d)
    p = popen("tick", d, start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < 60 and state_of(d, row["candidate"])["phase"] == "wait_deck":
        time.sleep(0.05)
    time.sleep(0.5)
    os.killpg(p.pid, signal.SIGKILL)
    p.wait()
    ph = state_of(d, row["candidate"])["phase"]
    code, t = study("tick", d, env=dict(os.environ, RD_SLOW="0"))
    check(f"prepare 도중 죽은 tick(phase {ph}) — 다음 tick 이 먹인 덱으로 잇는다(submitted 1·sbatch 2)", ph == "deck" and code == 0
          and t.get("submitted") == 1 and len(P2.sbatch_lines(d)) == 2, (ph, t))
    outs = drive(d)
    check("끝까지 — done·원장 1 줄·sbatch 는 한 번씩", outs[-1]["state"] == "done" and len(P2.eval_lines(d)) == 1 and once_each(d)
          and len(P2.sbatch_lines(d)) == 2, outs)
    if KCR_BIN:
        SKIPS.append("[KILL] study deck 이 쓰다 죽음 — 소스 안을 고쳐 부르는 판정이라 컴파일본에서는 건너뜀")
        return
    d = new_study("kill_deck", budget=3, max_inflight=3)
    study("tick", d)
    rows = [line(c["id"], build_deck(c["values"])) for c in waiting(d)]
    r = patched_deck(d, "if n[0] == 2: os.kill(os.getpid(), signal.SIGKILL)", rows)
    r.wait(300)
    left = [c["id"] for c in waiting(d)]
    code, j = study("deck", d, "--input", "-", data=rows)
    check("study deck 이 둘째 줄을 쓰다 죽으면(SIGKILL) 첫 줄만 들고, 같은 입력을 다시 보내면 셋이 다 든다(첫 줄은 again)",
          r.returncode == -signal.SIGKILL and left == [x["candidate"] for x in rows[1:]] and code == 0
          and [x.get("again") for x in j["accepted"]] == [True, None, None] and not j["skipped"] and j["waiting"] == 0, (r.returncode, r.stderr.read()[-500:], left, j))


# ── [RUN]·[BUDGET] ──────────────────────────────────────────────────────────
def test_run():
    print("[RUN]")
    d = new_study("run", budget=3, max_inflight=2, poll_s=30)          # 기다리면 30 초가 걸린다
    t0 = time.time()
    code, j = study("run", d)
    dt = time.time() - t0
    check(f"덱이 하나도 없으면 run 은 바로 멈춘다({dt:.1f} 초) — stopped wait_deck·evaluated 0·끝 코드 0", code == 0 and dt < 20
          and j.get("stopped") == "wait_deck" and j.get("evaluated") == 0 and "덱을 기다린다" in j.get("why", "") and "study status" in j["next"], j)
    d = new_study("run2", budget=3, max_inflight=2)
    study("run", d)
    a = waiting(d)[0]
    study("deck", d, "--input", "-", data=[line(a["id"], build_deck(a["values"]))])
    code, j = study("run", d)
    check("덱이 온 후보의 잡은 끝까지 기다려 적고, 기다리는 후보만 남으면 멈춘다 — evaluated 1·stopped wait_deck", code == 0
          and j.get("evaluated") == 1 and j.get("stopped") == "wait_deck" and len(P2.eval_lines(d)) == 1 and len(waiting(d)) == 2, j)
    n = 0
    while n < 5 and j.get("stopped") == "wait_deck":
        n += 1
        feed_all(d)
        code, j = study("run", d)
    check(f"먹이고 다시 부르기 {n} 번으로 예산까지 — stopped budget·원장 3 줄·sbatch 6", j.get("stopped") == "budget"
          and len(P2.eval_lines(d)) == 3 and len(P2.sbatch_lines(d)) == 6, j)
    print("[BUDGET]")
    d = new_study("budget", budget=5, max_inflight=2, core_h=3)         # 평가 하나가 4 코어 시간
    study("tick", d)
    a, b = waiting(d)
    study("deck", d, "--input", "-", data=[line(a["id"], build_deck(a["values"]))])
    for _ in range(40):
        code, t = study("tick", d)
        if t.get("state") != "running":
            break
        time.sleep(0.3)
    code, s = study("status", d)
    check("코어 시간이 끝나면 덱을 기다리던 후보를 내지 않고 done — inflight 0·waiting 칸 없음", t.get("state") == "done" and t.get("inflight") == 0
          and "waiting" not in t and s["state"] == "done" and "waiting" not in s and "inflight" not in s and len(P2.eval_lines(d)) == 1, (t, s))
    code, j = study("deck", d, "--input", "-", data=[line(b["id"], build_deck(b["values"]))])
    check("예산이 끝난 뒤의 덱은 거절(까닭 예산)", not j["accepted"] and "예산이 끝났다" in j["skipped"][0]["why"], j)


# ── [SIZE] ──────────────────────────────────────────────────────────────────
def test_size():
    print("[SIZE]")
    from Runner.StudyLedger import candidate_id
    many = [{"name": f"variable_number_{i}", "kind": "cad_op", "bounds": [0.0, 1000.0]} for i in range(7)]
    many.append({"name": "pick", "choices": [1234567.5, 7654321.25, "긴 이름의 재질"]})
    d = new_study("size", budget=200, max_inflight=30, variables=many, core_h=123456.7)
    code, t = study("tick", d)
    code, s = study("status", d)
    code, f = study("status", d, "--view", "full")
    text = json.dumps(s, ensure_ascii=False, separators=(",", ":"))
    lens = [(len(x), len(json.dumps(json.loads(x), ensure_ascii=False, indent=2))) for x in TICKS]
    NUMBERS["size"] = {"ticks": len(lens), "tick_max": max(a for a, _ in lens), "tick_max_indent2": max(b for _, b in lens), "summary": len(text)}
    check(f"tick 답 {len(lens)} 개 — 가장 긴 압축 {max(a for a, _ in lens)} 자·들여쓰기 2 {max(b for _, b in lens)} 자 ≤ 300", max(b for _, b in lens) <= 300)
    check(f"기다리는 후보 30·변수 여덟 — summary {len(text)} 자 ≤ 1,500·truncated·n 은 30", len(text) <= 1500 and s["truncated"] is True
          and s["waiting"]["n"] == 30 and 0 < len(s["waiting"]["candidates"]) < 30, s)
    c = f["waiting"]["candidates"]
    check("full 은 후보 30 을 모두 싣고, 실린 값의 지문이 후보 id 와 같다(값을 줄이거나 반올림하지 않는다)", len(c) == 30
          and all(candidate_id(x["values"]) == x["id"] for x in c), c[:2])


# ── [SAME] ──────────────────────────────────────────────────────────────────
MASKS = ((r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(\.\d+)?Z?", "<시각>"), (r"\b1[789]\d{17}\b", "<ns>"), (r"\b20\d{6}_\d{6}\b", "<시각>"),
         (r'("(?:submitted_at|created|mtime|elapsed)": )[\d.]+', r"\1<초>"),
         (r'\s*"noresult_ns": \{[^}]*\},', ""))          # 가짜 잡이 막 끝난 순간에 봤을 때만 생기는 칸(시각을 탄다)


def same_steps(tree, d, s, tells, counter):
    """그 나무의 CLI 로 연구 하나를 끝까지 — 명령마다의 (끝 코드, 표준 출력)과 연구 폴더 파일(바이트)."""
    fb = Path(P2.setup()["fb"])
    shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(fb / "jobs", ignore_errors=True)
    (fb / "counter").write_text(str(counter))
    log = []

    def call(*args, data=None):
        p = subprocess.run([PY, str(Path(tree) / "KooChainRun"), "study", args[0], d, *args[1:]], capture_output=True, text=True, timeout=600,
                           input=None if data is None else json.dumps(data), env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        log.append(f"$ {' '.join(args)}\n{p.returncode}\n{p.stdout}")
        return json.loads(p.stdout)
    call("create", "--spec", "-", data=s)
    call("ask", "--n", "2")
    if tells:
        for v in tells:
            call("tell", "--input", "-", data=v)
    else:
        call("tick")
        end = time.time() + 60
        while time.time() < end and any(not (fb / "jobs" / (x.stem + ".done")).exists() for x in (fb / "jobs").glob("*.json")):
            time.sleep(0.2)
        call("status")
        call("ask", "--n", "1")
        call("run")
    for a in (("status",), ("status", "--view", "full"), ("result", "--sort", "best"), ("ask", "--n", "2"), ("tick",)):
        call(*a)
    files = {str(p.relative_to(d)): p.read_bytes() for p in sorted(Path(d).rglob("*")) if p.is_file() and not p.is_symlink()
             and not (p.suffix == ".log" and "recipe" in p.parts)            # KMM 이 제 단계마다 걸린 초를 찍는 로그
             and "output" not in p.relative_to(d).parts}                      # 가짜 잡이 쓴 것(두 잡이 겹치면 색인 차례가 바뀐다)

    def mask(b):
        t = b.decode("utf-8", "surrogateescape").replace(str(tree), "<나무>").replace(str(ROOT), "<나무>")
        for pat, to in MASKS:
            t = re.sub(pat, to, t)
        return t
    return mask("\n".join(log).encode()), {k: mask(v) for k, v in files.items()}


def test_same():
    print("[SAME]")
    if KCR_BIN:
        SKIPS.append("[SAME] 소스 나무 둘을 견주는 판정이라 컴파일본에서는 건너뜀")
        return
    base = P2.new_dir("rd_base_")
    a = subprocess.run(["git", "-C", str(ROOT), "archive", BASE_REV, "Runner", "KooChainRun"], capture_output=True)
    if a.returncode or subprocess.run(["tar", "-x", "-C", base], input=a.stdout).returncode:
        SKIPS.append(f"[SAME] 고치기 전 나무({BASE_REV})를 git 에서 꺼내지 못해 건너뜀")
        return
    check("고치기 전 나무에는 이 평가기가 없다(견줄 나무가 맞다)", not os.path.exists(os.path.join(base, "Runner", "StudyReadyDeck.py")))
    box = [{"name": "x1", "bounds": [-5.0, 10.0]}, {"name": "x2", "bounds": [0.0, 15.0]}]
    st = {"variables": box, "objectives": [{"kpi": "f", "goal": "min"}], "budget": {"evals": 9, "core_h": 50}, "optimizer": "bo"}
    fake = {"study": st, "seed": 4, "n_init": 4, "evaluator": {"kind": "fake", "kpis": {"f": {"func": "branin"}}, "batch": 2, "core_h": 1.5,
                                                               "fail": {"rate": 0.3}}}
    none = {"study": dict(st, budget={"evals": 4}), "seed": 4}
    tells = [[{"candidate": {"values": {"x1": 1.0, "x2": 2.0}, "source": "human"}, "evaluation": {"kpis": {"f": {"value": 3.5}}}}],
             [{"candidate": {"values": {"x1": 2.5, "x2": 2.0}}}, {"candidate": "모름", "status": "failed"}]]
    cases = [("평가기 없음", none, tells), ("fake", fake, None),
             ("dynaforge_kcr", P2.kcr_spec(budget=3, batch=2, optimizer="bo", n_init=2, seed=5), None)]
    try:
        import test_design_study_pkrl4 as P4
        cases.append(("kmm_recipe_kcr", P4.spec(budget=2, batch=2), None))
    except Exception as e:  # noqa: BLE001 — 레시피 등록소 모듈이 없는 곳
        SKIPS.append(f"[SAME] kmm_recipe_kcr — {type(e).__name__}: {e}")
    for i, (label, s, told) in enumerate(cases):
        d = os.path.join(P2.new_dir("rd_same_"), "study")
        old = same_steps(base, d, s, told, 20000 + 1000 * i)
        new = same_steps(ROOT, d, s, told, 20000 + 1000 * i)
        diff = [k for k in sorted(set(old[1]) | set(new[1])) if old[1].get(k) != new[1].get(k)]
        where = ""
        if diff:
            x, y = (old[1].get(diff[0]) or "").split("\n"), (new[1].get(diff[0]) or "").split("\n")
            where = next(((p, q) for p, q in zip(x, y) if p != q), "줄 수")
        n_eval = len([x for x in new[1]["evaluations.jsonl"].splitlines() if '"kind":"eval"' in x])
        check(f"{label} — 명령 {new[0].count('$ ')} 개의 답·끝 코드와 파일 {len(new[1])} 개가 고치기 전과 같다(평가 {n_eval} 줄)",
              old[0] == new[0] and not diff and n_eval >= 1, (diff[:6], where, old[0][-600:], new[0][-600:]))


def test_safe():
    print("[SAFE]")
    fb = P2.setup()["fb"]
    called = {n: os.path.exists(os.path.join(fb, f"{n}.calls")) for n in P2.TRAPS}
    check(f"가짜 {'·'.join(P2.TRAPS)} 가 한 번도 불리지 않았다(러너 정리 경로를 돌리지 않음)", not any(called.values()), called)
    check("SLURM_JOB_ID 가 없다", "SLURM_JOB_ID" not in os.environ)


TESTS = {"SPEC": test_spec, "LOOP": test_loop, "EQUAL": test_equal, "LINE": test_line, "FAILED": test_failed, "CHANGED": test_changed,
         "RACE": test_race, "KILL": test_kill, "RUN": test_run, "SIZE": test_size, "SAME": test_same, "SAFE": test_safe}


def main():
    tmp = os.path.realpath(tempfile.gettempdir())
    if tmp == "/tmp" or tmp.startswith("/tmp/"):
        print("TMPDIR 이 /tmp 아래다 — TMPDIR=/data/koopark/Test_v146/w1/tmp 로 돌릴 것")
        sys.exit(2)
    if not (os.path.isfile(P2.KR_BIN) and os.access(P2.KR_BIN, os.X_OK)):
        print(f"KooRemapper 바이너리가 없다: {P2.KR_BIN} (KR_BIN 으로 준다)")
        sys.exit(2)
    P2.setup()
    print(f"임시 폴더 {tmp} · KooChainRun {' '.join(kcr_cmd())} · KooRemapper {P2.KR_BIN}")
    for k in [a.upper() for a in sys.argv[1:]] or list(TESTS):
        t0 = time.time()
        try:
            TESTS[k]()
        except Exception as e:   # 구현 전 판으로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
        print(f"    ({k} {time.time() - t0:.1f} s)")
    print("\n실측 수치 " + json.dumps(NUMBERS, ensure_ascii=False))
    for s in SKIPS:
        print("건너뜀 " + s)
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
