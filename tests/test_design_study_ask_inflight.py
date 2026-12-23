# 설계 연구 ask 가 tick·run 으로 도는 중인 후보를 다시 내지 않는지 작은 합성 원장으로 판정하는 회귀 시험 (S3 결정 34)
"""
실행: TMPDIR=/data/koopark/Test_design_study_20261220/tmp venv312/bin/python tests/test_design_study_ask_inflight.py [LHS BO …]
      (인자를 주면 그 항목만)

  잡·덱·평가기를 부르지 않는다. 원장은 study tell 로 적고, 도는 후보는 tick 이 남기는 것과 같은 자리(<연구>/evals/<id>/eval_state.json)를
  StudyKcr.Campaign 으로 적어 흉내 낸다.

  [LHS] [BO] [CMAES]  ask 가 낸 후보가 도는 중이 되면 다음 ask 는 그 후보를 내지 않는다 — tick 이 다음에 낼 후보(propose 에 in-flight 를 준 것)와 같다
  [PHASE]  deck·prepared·submitted·harvested·failed 모두 원장에 들기 전까지 다시 내지 않는다
  [QUEUE]  줄 선 후보(llm)가 도는 중이면 건너뛰고 다음 줄 선 후보부터 낸다
  [BUDGET] 도는 후보도 예산에서 센다 — 남은 예산이 모두 도는 후보 몫이면 빈 목록과 그 까닭(「예산을 다 썼다」가 아니다)
  [TOLD]   원장에 든 뒤 남은 캠페인 폴더는 도는 것으로 세지 않는다
  [SAME]   도는 후보가 없으면 답이 전과 같고, ask 는 연구 폴더를 바꾸지 않는다(두 번 물어도 같은 후보)
  [CLI]    KooChainRun study ask 답도 같다
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from Runner import StudyCli, StudyKcr  # noqa: E402
from Runner.StudyEvaluator import branin  # noqa: E402
from Runner.StudyLedger import StudyLedger  # noqa: E402
from Runner.StudyOptimizer import propose  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:600]))


def new_study(optimizer="none", budget=12, n_init=None):
    """평가기 없는 작은 연구(변수 둘·목적 하나) — ask·tell 만 쓴다."""
    s = {"study": {"objectives": [{"kpi": "f", "goal": "min"}],
                   "variables": [{"name": "x1", "bounds": [-5.0, 10.0]}, {"name": "x2", "bounds": [0.0, 15.0]}],
                   "budget": {"evals": budget}, "sampler": "lhs", "optimizer": optimizer}, "seed": 3}
    if n_init:
        s["n_init"] = n_init
    d = os.path.realpath(tempfile.mkdtemp(prefix="ask_inflight_"))
    StudyLedger.create(d, s)
    return d


def ask(d, n):
    return StudyCli.study_ask(d, n)


def ids(cands):
    return [c["id"] for c in cands]


def tell(d, cands):
    items = [{"candidate": c, "evaluation": {"kpis": {"f": {"value": branin(c["values"]["x1"], c["values"]["x2"]), "unit": "-"}},
                                             "status": "done"}} for c in cands]
    r = StudyCli.study_tell(d, items)
    assert len(r["accepted"]) == len(cands), r


def fly(d, cands, phase="submitted"):
    """tick 이 낸 것처럼 캠페인 폴더에 상태를 적는다(잡은 없다)."""
    for c in cands:
        StudyKcr.Campaign(d, c).save(phase=phase)


def next_of_tick(d, n):
    """걸음(StudyEvaluator.advance)이 다음 묶음을 고르는 꼴 그대로."""
    st = StudyLedger(d).state()
    busy = [cp.state["candidate"] for cp in StudyKcr.inflight(d, set(st.by_id))]
    return ids(propose(st, n, busy)[0])


def tree(d):
    return sorted((os.path.relpath(p, d), os.stat(p).st_size, os.stat(p).st_mtime_ns)
                  for r, _, fs in os.walk(d) for p in (os.path.join(r, f) for f in fs))


def _optimizer(word, d, told):
    if told:
        tell(d, ask(d, told)["candidates"])
    first = ask(d, 2)["candidates"]
    fly(d, first)
    second = ask(d, 2)["candidates"]
    check(f"{word}: 도는 후보 둘을 다음 ask 가 다시 내지 않는다", len(first) == 2 and not set(ids(first)) & set(ids(second)),
          f"{ids(first)} / {ids(second)}")
    check(f"{word}: ask 가 낸 후보 = tick 이 다음에 낼 후보", ids(second) == next_of_tick(d, 2), f"{ids(second)} / {next_of_tick(d, 2)}")
    return second


def t_lhs():
    check("lhs: 새 후보 둘이 나온다", len(_optimizer("lhs", new_study("none"), 0)) == 2)


def t_bo():
    second = _optimizer("bo", new_study("bo", n_init=4), 4)
    check("bo: 새 후보 둘이 나오고 출처가 bo 다", [c["source"] for c in second] == ["bo", "bo"], second)


def t_cmaes():
    second = _optimizer("cmaes", new_study("cmaes", n_init=4), 4)
    check("cmaes: 새 후보 둘이 나오고 출처가 cmaes 다", [c["source"] for c in second] == ["cmaes", "cmaes"], second)


def t_phase():
    for phase in ("deck", "prepared", "submitted", "harvested", "failed"):
        d = new_study()
        a = ask(d, 1)["candidates"]
        fly(d, a, phase)
        b = ask(d, 1)["candidates"]
        check(f"phase {phase}: 원장에 들기 전까지 다시 내지 않는다", len(b) == 1 and ids(a) != ids(b), f"{ids(a)} / {ids(b)}")


def t_queue():
    d = new_study()
    StudyCli.study_tell(d, [{"candidate": {"values": {"x1": 1.0, "x2": 2.0}}}, {"candidate": {"values": {"x1": 3.0, "x2": 4.0}}}],
                        source="llm")
    q = ask(d, 2)["candidates"]
    check("줄 선 후보 둘이 먼저 나온다", [c["source"] for c in q] == ["llm", "llm"], q)
    fly(d, q[:1])
    a = ask(d, 2)["candidates"]
    check("도는 줄 선 후보는 건너뛰고 남은 줄 선 후보부터", len(a) == 2 and a[0]["id"] == q[1]["id"] and q[0]["id"] not in ids(a),
          f"{ids(q)} / {ids(a)}")


def t_budget():
    d = new_study(budget=6)
    tell(d, ask(d, 2)["candidates"])
    fly(d, ask(d, 3)["candidates"])
    a = ask(d, 5)
    check("예산 6·평가 2·도는 것 3 이면 5 개를 물어도 1 개", len(a["candidates"]) == 1, a)
    fly(d, a["candidates"])
    b = ask(d, 5)
    check("남은 예산이 모두 도는 후보 몫이면 빈 목록", b["candidates"] == [], b)
    check("그 까닭은 도는 후보 수를 말한다(left 4 인데 「예산을 다 썼다」가 아니다)",
          b["left"] == 4 and "도는" in (b["why"] or "") and "4" in b["why"] and "다 썼다" not in b["why"], b)
    st = StudyLedger(d).state()
    tell(d, [cp.state["candidate"] for cp in StudyKcr.inflight(d, set(st.by_id))])
    c = ask(d, 1)
    check("예산을 실제로 다 쓰면 그대로 「예산을 다 썼다」", c["candidates"] == [] and c["left"] == 0 and c["why"] == "예산을 다 썼다", c)


def t_told():
    d = new_study(budget=6)
    a = ask(d, 2)["candidates"]
    fly(d, a)
    tell(d, a)
    b = ask(d, 6)["candidates"]
    check("원장에 든 후보의 폴더는 예산에서 두 번 세지 않는다(남은 4 개 모두 나온다)", len(b) == 4 and not set(ids(a)) & set(ids(b)), ids(b))


def t_same():
    for opt in ("none", "bo", "cmaes"):
        d = new_study(opt, n_init=4 if opt != "none" else None)
        tell(d, ask(d, 4)["candidates"])
        st = StudyLedger(d).state()
        want, why = propose(st, 3)
        before = tree(d)
        a, b = ask(d, 3), ask(d, 3)
        check(f"{opt}: 도는 후보가 없으면 전과 같은 답", a["candidates"] == want and a["why"] == why, f"{ids(a['candidates'])} / {ids(want)}")
        check(f"{opt}: 두 번 물어도 같고 연구 폴더가 그대로다", a == b and tree(d) == before)
        fly(d, a["candidates"][:1])
        before = tree(d)
        a, b = ask(d, 2), ask(d, 2)
        check(f"{opt}: 도는 후보가 있어도 두 번 물으면 같고 폴더가 그대로다", a == b and len(a["candidates"]) == 2 and tree(d) == before)


def t_cli():
    d = new_study()
    first = ask(d, 2)["candidates"]
    fly(d, first)
    p = subprocess.run([sys.executable, str(ROOT / "KooChainRun"), "study", "ask", d, "--n", "2"], capture_output=True, text=True,
                       timeout=120)
    try:
        j = json.loads(p.stdout)
    except ValueError:
        j = {}
    got = ids(j.get("candidates") or [])
    check("CLI: 끝 코드 0·후보 둘·도는 후보 없음", p.returncode == 0 and len(got) == 2 and not set(ids(first)) & set(got),
          f"rc {p.returncode} {p.stdout[:300]} {p.stderr[-300:]}")


TESTS = {"LHS": t_lhs, "BO": t_bo, "CMAES": t_cmaes, "PHASE": t_phase, "QUEUE": t_queue, "BUDGET": t_budget, "TOLD": t_told,
         "SAME": t_same, "CLI": t_cli}


def main():
    for name in (sys.argv[1:] or list(TESTS)):
        print(f"[{name}]")
        TESTS[name]()
    print(f"\nFAIL {len(FAILS)}" if FAILS else "\n모두 통과")
    for f in FAILS:
        print("  - " + f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
