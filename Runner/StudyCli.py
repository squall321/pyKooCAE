# KooChainRun study 하위 명령 — 설계 연구(묻고 답하기) create|ask|tell|deck|run|tick|status|result, 입출력 JSON 한 줄 (PK-RL1·PK-RL2 tick·다 지은 덱)
"""계약 v0.2 §10(연구)·§11(응답 크기). MCP 이름·꼴은 이 CLI 그대로(study_create …) — SmartTwinMCP(PK-RL5)가 싣는다.
  바꾸는 명령(MUTATING)  create · tell · deck · run · tick   → MCP destructiveHint
  읽기 명령(READ_ONLY)   ask · status · result → MCP readOnlyHint (ask 는 원장을 바꾸지 않는다 — 같은 원장이면 같은 후보)
출력은 표준 출력에 JSON 한 줄. 오류는 {"error": 짧은 낱말, "why": 한 줄, "next": 다음 명령} 과 끝 코드 1.
status --view summary 는 1,500자 안(넘으면 줄이고 truncated true), result 는 한 쪽 20줄 + next_cursor·total.
tick 은 걸음 하나(잡을 기다리지 않는다)이고 답은 300자 안 한 줄 — next 는 낱말(tick·result·status), busy 도 끝 코드 0.
"""
import json
import math
import os
import sys

MUTATING = ("create", "tell", "deck", "run", "tick")
READ_ONLY = ("ask", "status", "result")
SUMMARY_MAX = 1500
PAGE = 20


def _r6(x):
    if isinstance(x, float) and math.isfinite(x):
        return float("%.6g" % x)
    return x


def _r6v(d):
    return {k: _r6(v) for k, v in (d or {}).items()}


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _ledger(study_dir):
    from Runner.StudyLedger import StudyLedger
    led = StudyLedger(study_dir)
    led.definition()           # 없으면 no_study
    return led


# ── 여섯 동작 ───────────────────────────────────────────────────────────────
def study_create(study_dir, spec):
    from Runner.StudyEvaluator import EVALUATORS, make_evaluator
    from Runner.StudyLedger import StudyError, StudyLedger, validate_spec
    defn = validate_spec(spec, set(EVALUATORS))
    if defn.get("evaluator"):
        try:
            make_evaluator(defn, study_dir)   # 평가기 설정 틀림은 만들 때 거절(준비 전 자리는 만들 수 있다 — ask·tell 로 쓴다)
        except StudyError as e:
            if e.code != "not_ready":
                raise
    led, created, defn = StudyLedger.create(study_dir, spec, set(EVALUATORS))
    st = defn["study"]
    ready = bool(defn.get("evaluator")) and EVALUATORS[defn["evaluator"]["kind"]].ready
    return {"ok": True, "created": created, "dir": led.dir,
            "study": {"id": st["id"], "optimizer": st["optimizer"], "sampler": st["sampler"], "n_init": defn["settings"]["n_init"],
                      "seed": defn["settings"]["seed"], "budget": st["budget"],
                      "evaluator": (defn.get("evaluator") or {}).get("kind")},
            "next": (f"KooChainRun study run {led.dir}" if ready else f"KooChainRun study ask {led.dir} --n 4")}


def study_ask(study_dir, n=1):
    from Runner.StudyKcr import inflight
    from Runner.StudyLedger import StudyError
    from Runner.StudyOptimizer import propose
    if not isinstance(n, int) or n < 1 or n > 1000:
        raise StudyError("bad_input", "n 은 1~1000", "KooChainRun study ask {dir} --n 4")
    led = _ledger(study_dir)
    st = led.state()
    cands, why = propose(st, n, [cp.state["candidate"] for cp in inflight(led.dir, set(st.by_id))])     # 도는 후보는 빼고(tick 과 같게)
    return {"candidates": cands, "queued": len(st.queued), "left": st.evals_left(), "why": why,
            "next": (f"KooChainRun study tell {led.dir} --input <평가.json>" if cands else f"KooChainRun study status {led.dir}")}


def _resolve_items(st, items, default_source):
    """tell 입력 줄 → (원장 줄, 건너뛴 줄). 후보는 values 가 있어야 하고(id 문자열만이면 줄 선 후보에서 찾는다), id 는 값의 지문과 같아야."""
    from Runner.StudyLedger import QUEUE_SOURCES, SOURCES, StudyError, make_candidate, normalize_evaluation
    out, skipped = [], []
    known = {c["id"]: c for c in st.queued}
    known.update({cid: r["candidate"] for cid, r in st.by_id.items()})
    for it in items:
        if not isinstance(it, dict):
            skipped.append({"id": None, "why": "줄은 객체여야 한다"})
            continue
        cand, ev = it.get("candidate"), it.get("evaluation")
        if ev is None and any(k in it for k in ("kpis", "status")):
            ev = {k: v for k, v in it.items() if k != "candidate"}
        if isinstance(cand, str):
            if cand not in known:
                skipped.append({"id": cand, "why": "값을 모르는 후보 id — candidate 에 values 를 함께 보낸다(ask 가 준 꼴 그대로)"})
                continue
            cand = dict(known[cand])
        if not isinstance(cand, dict) or not isinstance(cand.get("values"), dict):
            skipped.append({"id": None, "why": "candidate 는 {values, source} (계약 §7 후보 꼴)"})
            continue
        source = cand.get("source") or default_source or ("llm" if ev is None else "human")
        if source not in SOURCES:
            skipped.append({"id": cand.get("id"), "why": f"source {source!r} 는 {', '.join(SOURCES)} 가운데 하나"})
            continue
        try:
            c = make_candidate(st.variables, cand["values"], source)
        except StudyError as e:
            skipped.append({"id": cand.get("id"), "why": e.why})
            continue
        if cand.get("id") is not None and cand["id"] != c["id"]:
            skipped.append({"id": cand["id"], "why": f"id 가 값의 지문과 다르다(값의 지문 {c['id']})"})
            continue
        if ev is None:
            if source not in QUEUE_SOURCES:
                skipped.append({"id": c["id"], "why": "평가 없는 후보(줄 세우기)는 source llm·human 만"})
                continue
            out.append({"kind": "queued", "via": "tell", "candidate": c})
            continue
        try:
            out.append({"kind": "eval", "via": "tell", "candidate": c,
                        "evaluation": normalize_evaluation(st.definition, c["id"], ev)})
        except StudyError as e:
            skipped.append({"id": c["id"], "why": e.why})
    return out, skipped


def study_tell(study_dir, items, source=None):
    from Runner.StudyLedger import QUEUE_SOURCES, StudyError
    if source is not None and source not in QUEUE_SOURCES:
        raise StudyError("bad_input", "--source 는 llm|human", "KooChainRun study tell {dir} --input <평가.json> --source llm")
    if isinstance(items, dict) and "evaluations" in items:
        items = items["evaluations"]
    elif isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        raise StudyError("bad_input", "입력은 평가 목록이거나 {\"evaluations\": [...]}", "KooChainRun --help study")
    led = _ledger(study_dir)
    st = led.state()
    rows, skipped = _resolve_items(st, items, source)
    r = led.tell(rows) if rows else {"accepted": [], "skipped": []}
    st2 = led.state()
    return {"accepted": r["accepted"], "skipped": skipped + r["skipped"], "queued": len(st2.queued), "left": st2.evals_left(),
            "next": (f"KooChainRun study run {led.dir}" if st2.queued else f"KooChainRun study status {led.dir}")}


def study_deck(study_dir, items):
    """밖에서 다 지은 덱을 먹인다(평가기 ready_deck_kcr) — 틀린 줄만 거절한다. 내는 것은 다음 tick·run 이다."""
    from Runner.StudyLedger import StudyError
    from Runner.StudyReadyDeck import LINE, feed
    if isinstance(items, dict):
        items = items["decks"] if "decks" in items else [items]
    if not isinstance(items, list):
        raise StudyError("bad_input", f'입력은 목록이거나 {{"decks": [...]}} — {LINE}', "KooChainRun --help study")
    led = _ledger(study_dir)
    kind = (led.definition().get("evaluator") or {}).get("kind")
    if kind != "ready_deck_kcr":
        raise StudyError("bad_input", f"study deck 은 평가기 ready_deck_kcr 인 연구만 받는다(이 연구는 {kind or '평가기 없음'})",
                         "KooChainRun study status {dir}")
    r = feed(led, items)
    return dict(r, next=f"KooChainRun study {'tick' if r['accepted'] else 'status'} {led.dir}")


def study_run(study_dir, iterations=None):
    from Runner.StudyEvaluator import run_study
    from Runner.StudyLedger import StudyError
    if iterations is not None and (not isinstance(iterations, int) or iterations < 1):
        raise StudyError("bad_input", "iterations 는 1 이상 정수", "KooChainRun study run {dir} --iterations 10")
    led = _ledger(study_dir)
    r = run_study(led, iterations)
    st = led.state()
    b = st.best()
    out = {"ok": True, "evaluated": r["evaluated"], "failed": r["failed"], "stopped": r["stopped"]}
    if r["why"]:
        out["why"] = r["why"]
    out["evals"] = {"used": st.evals_used, "budget": st.study["budget"]["evals"], "left": st.evals_left()}
    if b:
        out["best"] = {"id": b["id"], "kpis": _r6v(b["kpis"])}
    elif len(st.objectives) > 1:
        out["pareto_n"] = len(st.pareto())
    out["next"] = f"KooChainRun study status {led.dir}"
    return out


def _job_ranges(ids, limit=60):
    """잡 번호 목록 → "7001-7004,7010" (이어진 번호는 a-b). limit 자를 넘으면 앞에서 자르고 "…+N"(남은 잡 수)."""
    nums = sorted({str(j) for j in ids}, key=lambda x: (not x.isdigit(), len(x), x))
    parts, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j].isdigit() and nums[j + 1].isdigit() and int(nums[j + 1]) == int(nums[j]) + 1:
            j += 1
        parts.append((nums[i] if i == j else f"{nums[i]}-{nums[j]}", j - i + 1))
        i = j + 1
    text, shown = "", 0
    for k, (part, cnt) in enumerate(parts):
        nxt = part if not text else text + "," + part
        rest = sum(c for _, c in parts[k + 1:])
        if len(nxt) + (len(f",…+{rest}") if rest else 0) > limit:
            return (text or "") + f"{',' if text else ''}…+{len(nums) - shown}"
        text, shown = nxt, shown + cnt
    return text


def _num(x):
    return int(x) if isinstance(x, (int, float)) and float(x).is_integer() else _r6(x)


def study_tick(study_dir, n=None):
    """걸음 하나 — in-flight 를 한 번 보고, 끝난 묶음을 원장에, 예산·동시 한도 안에서 다음 묶음을 낸다(잡을 기다리지 않는다).
    답(§11 잡 시작 — 잡 id · wait_s · 한 줄, 300자 안) {"ok", "state": running|done|stopped|busy, "jobs"(이번에 낸 잡), "harvested",
    "failed", "submitted", "inflight", "waiting"?(그중 밖의 덱을 기다리는 후보 수 — 어느 후보인지는 status 의 waiting), "left", "core_h_left"?,
    "wait_s", "why"?, "next": tick|result|status}. 도는 잡이 없고 모두 덱을 기다리면 next 는 status 다."""
    from Runner.StudyEvaluator import tick_study
    from Runner.StudyLedger import StudyError
    if n is not None and (not isinstance(n, int) or n < 1 or n > 1000):
        raise StudyError("bad_input", "n 은 1~1000(이번 tick 에 새로 낼 후보 수 위끝)", "KooChainRun study tick {dir} --n 2")
    led = _ledger(study_dir)
    try:
        r = tick_study(led, n)
    except StudyError as e:
        if e.next_cmd and "study run" in e.next_cmd:      # tick 을 부르는 쪽이 동기 운전자를 띄우지 않게
            e.next_cmd = e.next_cmd.replace("study run", "study tick")
        raise
    if r["busy"]:
        return {"ok": True, "state": "busy", "why": "다른 tick·run 이 이 연구를 돌리는 중이다", "wait_s": _num(r["wait_s"]),
                "next": "tick"}
    st = r["state"]
    if r["inflight"]:
        word = "running"
    elif st.exhausted():
        word = "done"
    elif r["stopped"] in ("no_candidates", "no_progress"):
        word = "stopped"
    else:
        word = "running"            # 기다리는 평가기(fake) — 다음 tick 이 다음 묶음을 평가한다
    out = {"ok": True, "state": word}
    if r["jobs"]:
        out["jobs"] = _job_ranges(r["jobs"])
    out.update(harvested=r["told"], failed=r["failed"], submitted=r["started"], inflight=r["inflight"])
    if r["waiting"]:
        out["waiting"] = r["waiting"]
    out["left"] = st.evals_left()
    if st.study["budget"].get("core_h") is not None:
        out["core_h_left"] = _r6(st.core_h_left())
    out["wait_s"] = _num(r["wait_s"]) if r["inflight"] else 0
    if word == "stopped" and r["why"]:
        from Runner.StudyLedger import one_line
        out["why"] = one_line(r["why"], 100)
    out["next"] = {"running": "tick", "done": "result", "stopped": "status"}[word]
    if r["waiting"] and r["waiting"] == r["inflight"]:
        out["next"] = "status"
    return out


def _state_word(st):
    if st.run_active:
        return "running"
    return "done" if st.exhausted() else "idle"


def _compact_point(p, keep_values=None):
    vals = p["values"]
    names = list(vals)
    out = {"id": p["id"], "seq": p["seq"], "source": p["source"]}
    if keep_values is None or keep_values >= len(names):
        out["values"] = _r6v(vals)
    else:
        out["values"] = _r6v({n: vals[n] for n in names[:keep_values]})
        out["values_more"] = len(names) - keep_values
    out["kpis"] = _r6v(p["kpis"])
    out["feasible"] = p["feasible"]
    if p.get("deck_sha256"):
        out["deck_sha256"] = p["deck_sha256"]
    return out


def study_status(study_dir, view="summary"):
    from Runner.StudyLedger import StudyError
    if view not in ("summary", "full"):
        raise StudyError("bad_input", "view 는 summary|full", "KooChainRun study status {dir} --view summary")
    led = _ledger(study_dir)
    st = led.state()
    sd = st.study
    single = len(st.objectives) == 1
    word = _state_word(st)
    evals = {"used": st.evals_used, "done": len(st.done), "failed": len(st.failed), "queued": len(st.queued),
             "budget": sd["budget"]["evals"], "left": st.evals_left()}
    out = {"study": sd["id"], "state": word, "optimizer": sd["optimizer"], "sampler": sd["sampler"],
           "objectives": [f"{o['goal']} {o['kpi']}" for o in st.objectives],
           "constraints": [f"{c['kpi']}{c['op']}{_r6(c['value'])}" for c in st.constraints], "evals": evals}
    if sd["budget"].get("core_h") is not None or st.core_h_used or st.core_h_unknown:
        out["core_h"] = {"used": _r6(st.core_h_used), "budget": sd["budget"].get("core_h"), "left": _r6(st.core_h_left())}
        if st.core_h_est:
            out["core_h"]["est"] = _r6(st.core_h_est)          # used 가운데 어림 몫
        if st.core_h_unknown:
            out["core_h"]["unknown"] = st.core_h_unknown       # 쓴 시간을 다 세지 못한 평가 수(used·left 에 빠져 있다)
    best = st.best() if single else None
    front = st.pareto() if not single else []
    out["best"] = _compact_point(best) if best else None
    out["pareto"] = ({"n": len(front), "top": [{"id": p["id"], "kpis": _r6v({o["kpi"]: p["kpis"].get(o["kpi"]) for o in
                                                                             st.objectives})} for p in front[:5]]}
                     if not single else None)
    if (single and best is None) or (not single and not front):
        lv = st.least_violation()
        out["why"] = ("제약을 지킨 평가가 아직 없다" + (f" — 가장 덜 어긴 후보 {lv['id']}" if lv else "")) if st.usable() \
            else "쓸 수 있는 평가(성공·목적 값)가 아직 없다"
    out["converge"] = st.converge()
    from Runner.StudyKcr import inflight
    from Runner.StudyReadyDeck import live, waiting
    fly = live(inflight(led.dir, set(st.by_id)), st)
    if fly:
        out["inflight"] = len(fly)       # 시작했지만 원장에 없는 후보(덱·잡을 낸 KCR 평가 — PK-RL2). run 이 먼저 잇는다
    wait = [dict(cp.state["candidate"], **({"why": cp.state["why"]} if cp.state.get("why") else {})) for cp in waiting(fly)]
    if wait:
        out["waiting"] = {"n": len(wait), "candidates": wait}      # 덱을 지어 study deck 으로 먹일 후보(ready_deck_kcr) — why 는 되돌린 까닭
    if st.evals:
        last = max(st.evals, key=lambda r: r["seq"])
        out["last"] = {"id": last["candidate"]["id"], "status": last["evaluation"]["status"], "why": last["evaluation"]["why"]}
    if st.corrupt:
        out["corrupt_lines"] = st.corrupt
    ready = bool(st.definition.get("evaluator"))
    out["next"] = (f"KooChainRun study result {led.dir} --sort best" if word == "done" else
                   f"KooChainRun study status {led.dir}" if word == "running" else
                   f"KooChainRun study deck {led.dir} --input <덱.json>" if wait else
                   f"KooChainRun study run {led.dir}" if ready else f"KooChainRun study ask {led.dir} --n 4")
    if view == "full":
        out["settings"] = st.settings
        out["evaluator"] = st.definition.get("evaluator")
        out["variables"] = st.variables
        out["dir"] = led.dir
        if not single:
            out["pareto"] = {"n": len(front), "top": [_compact_point(p) for p in front[:PAGE]], "truncated": len(front) > PAGE}
        return out
    return _fit_summary(out)


def _fit_summary(out):
    """요약을 1,500자 안으로 — 넘으면 파레토 줄 수·마지막 평가·최선 값 칸·긴 글을 차례로 줄이고 truncated true(계약 C8)."""
    out["truncated"] = False
    if len(_dump(out)) <= SUMMARY_MAX:
        return out
    out["truncated"] = True
    steps = []
    for k in (8, 4, 2, 1, 0):
        if k < (out.get("waiting") or {"n": 0})["n"]:           # 다 보려면 view full
            steps.append(lambda o, k=k: o["waiting"].__setitem__("candidates", o["waiting"]["candidates"][:k]))
    if out.get("pareto"):
        for k in (3, 1, 0):
            steps.append(lambda o, k=k: o["pareto"].__setitem__("top", o["pareto"]["top"][:k]))
    steps.append(lambda o: o.pop("last", None))
    if out.get("best"):
        n = len(out["best"]["values"])
        for k in (8, 4, 2, 0):
            if k < n:
                steps.append(lambda o, k=k: o.__setitem__("best", _shrink_values(o["best"], k)))
    steps.append(lambda o: o.__setitem__("constraints", o["constraints"][:3] + ([f"+{len(o['constraints']) - 3}"]
                                                                              if len(o["constraints"]) > 3 else [])))
    steps.append(lambda o: o.__setitem__("objectives", o["objectives"][:3] + ([f"+{len(o['objectives']) - 3}"]
                                                                            if len(o["objectives"]) > 3 else [])))
    for f in steps:
        f(out)
        if len(_dump(out)) <= SUMMARY_MAX:
            return out
    for k in ("why", "next"):
        if isinstance(out.get(k), str) and len(out[k]) > 120:
            out[k] = out[k][:119] + "…"
    while len(_dump(out)) > SUMMARY_MAX and out.get("best") and out["best"].get("kpis"):
        kk = list(out["best"]["kpis"])
        out["best"]["kpis"] = {k: out["best"]["kpis"][k] for k in kk[:-1]}
    return out


def _shrink_values(b, k):
    vals = b["values"]
    names = list(vals)
    more = b.get("values_more", 0) + (len(names) - k)
    nb = dict(b, values={n: vals[n] for n in names[:k]})
    nb["values_more"] = more
    return nb


def study_result(study_dir, cursor=None, sort="seq", status="all"):
    from Runner.StudyLedger import StudyError, deck_sha256
    if sort not in ("seq", "best"):
        raise StudyError("bad_input", "sort 는 seq|best", "KooChainRun study result {dir} --sort best")
    if status not in ("all", "done", "failed"):
        raise StudyError("bad_input", "status 는 all|done|failed", "KooChainRun study result {dir}")
    try:
        off = int(cursor) if cursor not in (None, "") else 0
        if off < 0:
            raise ValueError
    except (TypeError, ValueError):
        raise StudyError("bad_input", f"cursor {cursor!r} 는 앞 쪽이 준 next_cursor", "KooChainRun study result {dir}")
    led = _ledger(study_dir)
    st = led.state()
    rows = [r for r in sorted(st.evals, key=lambda x: x["seq"]) if status == "all" or r["evaluation"]["status"] == status]
    if sort == "best":
        use = [st.objective_values(x) for x in st.usable()]
        span = [(min(u[i] for u in use), max(u[i] for u in use)) for i in range(len(st.objectives))] if use else []
        rows.sort(key=lambda r: _best_key(st, r, span))
    page = rows[off:off + PAGE]
    names = [o["kpi"] for o in st.objectives] + [c["kpi"] for c in st.constraints if c["kpi"] not in
                                                  {o["kpi"] for o in st.objectives}]
    out_rows = []
    for r in page:
        ev = r["evaluation"]
        out_rows.append({"seq": r["seq"], "id": r["candidate"]["id"], "source": r["candidate"]["source"], "status": ev["status"],
                         "values": _r6v(r["candidate"]["values"]), "kpis": {n: _r6(st.kpi_value(r, n)) for n in names},
                         "feasible": st.feasibility(r)[0], "why": ev["why"]})
        sha = deck_sha256(ev)
        if sha:
            out_rows[-1]["deck_sha256"] = sha
    nxt = off + PAGE
    return {"rows": out_rows, "next_cursor": str(nxt) if nxt < len(rows) else None, "total": len(rows), "sort": sort}


def _best_key(st, r, span):
    """최선부터 — 성공·제약 지킴·목적(다목적은 목적마다 본 범위 span 으로 [0,1] 에 놓은 합) 차례, 실패는 끝(seq 차례)."""
    if r["evaluation"]["status"] != "done":
        return (3, 0.0, r["seq"])
    f = st.objective_values(r)
    if f is None:
        return (2, 0.0, r["seq"])
    if len(f) == 1:
        s = f[0]
    else:
        s = sum((x - lo) / (hi - lo) if hi > lo else 0.0 for x, (lo, hi) in zip(f, span))
    return (0 if st.feasibility(r)[0] is True else 1, s, r["seq"])


# ── CLI ─────────────────────────────────────────────────────────────────────
def add_study_arguments(parser):
    sub = parser.add_subparsers(dest="study_cmd", metavar="{create,ask,tell,deck,run,tick,status,result}")
    p = sub.add_parser("create", help="연구 폴더를 만든다 — 정의 JSON(계약 §10 study + seed·n_init·settings·evaluator) (바꾸는 명령)")
    p.add_argument("study_dir", help="연구 폴더(캠페인 아래 NFS — 계산·로그인 노드가 같이 읽는다)")
    p.add_argument("--spec", required=True, help="정의 JSON 파일 또는 - (표준 입력)")
    p = sub.add_parser("ask", help="다음 후보 n 개(계약 §7 후보 꼴) — 줄 선 후보 먼저. 원장을 바꾸지 않는다 (읽기 명령)")
    p.add_argument("study_dir")
    p.add_argument("--n", type=int, default=1, help="후보 수 (기본 1, 남은 예산까지)")
    p = sub.add_parser("tell", help="평가(계약 §7 평가 꼴)나 평가 없는 후보(source llm·human — 줄 세우기)를 원장에 (바꾸는 명령)")
    p.add_argument("study_dir")
    p.add_argument("--input", required=True, help='JSON 파일 또는 - — [{candidate, evaluation}…] 또는 {"evaluations": […]}')
    p.add_argument("--source", choices=["llm", "human"], default=None, help="source 가 없는 후보의 출처")
    p = sub.add_parser("deck", help="밖에서 다 지은 후보 덱을 먹인다(평가기 ready_deck_kcr) — 틀린 줄만 거절, 내는 것은 다음 tick (바꾸는 명령)")
    p.add_argument("study_dir")
    p.add_argument("--input", required=True, help='JSON 파일 또는 - — [{candidate: 후보 id, deck: 절대 경로, sha256} | '
                                                  '{candidate, status: "failed", why} …] 또는 {"decks": […]}')
    p = sub.add_parser("run", help="평가기로 묻고·평가하고·적기를 예산이나 횟수까지 — 끊겨도 원장에서 잇는다 (바꾸는 명령)")
    p.add_argument("study_dir")
    p.add_argument("--iterations", type=int, default=None, help="평가 수 (없으면 예산 끝까지)")
    p = sub.add_parser("tick", help="걸음 하나 — 잡 상태를 한 번 보고, 끝난 묶음을 원장에, 다음 묶음을 낸다. 잡을 기다리지 않는다 · "
                                    "답은 300자 한 줄 · 다른 tick·run 이 돌면 busy (바꾸는 명령)")
    p.add_argument("study_dir")
    p.add_argument("--n", type=int, default=None, help="이번에 새로 낼 후보 수 위끝 (없으면 동시 한도 settings.max_inflight 까지)")
    p = sub.add_parser("status", help="연구 상태 — summary(1,500자 안: 지금 최선·파레토 앞·수렴·남은 예산) | full (읽기 명령)")
    p.add_argument("study_dir")
    p.add_argument("--view", choices=["summary", "full"], default="summary")
    p = sub.add_parser("result", help="평가 표 — 한 쪽 20줄 + next_cursor·total (읽기 명령)")
    p.add_argument("study_dir")
    p.add_argument("--cursor", default=None, help="앞 쪽이 준 next_cursor")
    p.add_argument("--sort", choices=["seq", "best"], default="seq")
    p.add_argument("--status", choices=["all", "done", "failed"], default="all")


def _read_json(arg):
    from Runner.StudyLedger import StudyError
    try:
        text = sys.stdin.read() if arg == "-" else open(arg, encoding="utf-8").read()
    except OSError as e:
        raise StudyError("bad_input", f"입력을 읽지 못했다: {e.strerror or e}: {arg}", "KooChainRun --help study")
    try:
        return json.loads(text)
    except ValueError as e:
        raise StudyError("bad_input", f"JSON 이 아니다: {str(e)[:120]}", "KooChainRun --help study")


def cmd_study(args):
    """KooChainRun study … — 끝 코드 0 성공 · 1 오류(JSON error 한 줄)."""
    from Runner.StudyLedger import StudyError
    d = os.path.abspath(args.study_dir) if getattr(args, "study_dir", None) else ""
    try:
        c = args.study_cmd
        if c == "create":
            out = study_create(d, _read_json(args.spec))
        elif c == "ask":
            out = study_ask(d, args.n)
        elif c == "tell":
            out = study_tell(d, _read_json(args.input), args.source)
        elif c == "deck":
            out = study_deck(d, _read_json(args.input))
        elif c == "run":
            out = study_run(d, args.iterations)
        elif c == "tick":
            out = study_tick(d, args.n)
        elif c == "status":
            out = study_status(d, args.view)
        elif c == "result":
            out = study_result(d, args.cursor, args.sort, args.status)
        else:
            raise StudyError("usage", "하위 명령이 없다 — create|ask|tell|deck|run|tick|status|result", "KooChainRun --help study")
    except StudyError as e:
        print(_dump({"error": e.code, "why": e.why, "next": (e.next_cmd or "KooChainRun --help study").replace("{dir}", d)}))
        return 1
    except Exception as e:  # noqa: BLE001 — 뜻밖의 예외도 JSON 한 줄로(자세한 것은 표준 오류)
        import traceback
        traceback.print_exc()
        print(_dump({"error": "internal", "why": f"{type(e).__name__}: {e}"[:200], "next": f"KooChainRun study status {d}"}))
        return 1
    print(_dump(out))
    return 0
