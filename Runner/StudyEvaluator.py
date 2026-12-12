# 설계 연구 평가기 접점 — 후보를 계약 §7 평가 꼴로 바꾸는 자리, 닫힌 식 가짜 평가기, PK-RL2 실제 사슬 자리(이름만), study run 바퀴 (PK-RL1)
"""평가기는 등록 이름(EVALUATORS)으로 고른다 — 연구 정의의 evaluator.kind.
  fake            닫힌 식 KPI(Branin·Rosenbrock·sphere·linear) — 시험·시연. 일부러 실패(fail.when·rate·ids)·예외(fail.raise)를 낼 수 있다.
  dynaforge_kcr   (PK-RL2 자리) DynaForge op 로 덱을 짓고(DF-RL4 기저 적용·DF-RL5 덱 변수를 C++ op 하나로 — 기준 덱 한 번 읽고 후보 N 개)
                  KCR 시나리오로 해석 → StudyKpi 로 KPI·핫스폿. 평가 제출은 KCR 이 맡는다(계약 v0.2 §10 평가 주인).
  kmm_recipe_kcr  (PK-RL2 자리) KMM 레시피 매개변수(PK-RL4 deck_param)로 덱을 짓고 KCR 시나리오 → StudyKpi.
접점: evaluate(후보) → 평가(§7). batch 는 한 번에 받는 후보 수(덱 짓기 op 가 후보 N 개를 한 번에 지을 때) — evaluate_many 를 덮어쓴다.
평가 하나가 실패하면 status failed·why 한 줄로 원장에 남고 연구는 멈추지 않는다. 평가기 자체가 없거나 준비 전이면(no_evaluator·
not_ready) run 은 원장에 아무것도 쓰지 않고 멈춘다.
"""
import hashlib
import math
import time

from Runner.StudyLedger import StudyError, normalize_evaluation, one_line
from Runner.StudyKpi import KPI_RE, judge


# ── 닫힌 식 ─────────────────────────────────────────────────────────────────
def branin(x1, x2):
    b, c, t = 5.1 / (4.0 * math.pi ** 2), 5.0 / math.pi, 1.0 / (8.0 * math.pi)
    return (x2 - b * x1 * x1 + c * x1 - 6.0) ** 2 + 10.0 * (1.0 - t) * math.cos(x1) + 10.0


def rosenbrock(*x):
    return sum(100.0 * (x[i + 1] - x[i] ** 2) ** 2 + (1.0 - x[i]) ** 2 for i in range(len(x) - 1))


FUNCS = {"branin": branin, "rosenbrock": rosenbrock}


class Evaluator:
    """평가기 접점. kind = 등록 이름, ready = 지금 쓸 수 있나, batch = 한 번에 받는 후보 수."""
    kind = None
    ready = True
    batch = 1
    plan = ""

    def __init__(self, config, definition):
        self.config = config or {}
        self.definition = definition
        self.criteria = {c["kpi"]: {"op": c["op"], "value": c["value"]} for c in definition["study"]["constraints"]}

    def evaluate(self, candidate):
        raise NotImplementedError(self.plan or "평가기가 evaluate 를 짓지 않았다")

    def evaluate_many(self, candidates):
        """후보 여럿 — 하나가 예외를 내도 그것만 실패로(까닭 '평가기 예외: …')."""
        out = []
        for c in candidates:
            try:
                out.append(self.evaluate(c))
            except NotImplementedError:
                raise
            except Exception as e:  # noqa: BLE001 — 평가 하나의 예외는 그 평가의 실패다
                out.append(failed_evaluation(c["id"], f"평가기 예외: {type(e).__name__}: {e}"))
        return out


def failed_evaluation(cid, why, core_h=0.0):
    return {"candidate": cid, "deck": None, "runs": [], "kpis": {}, "status": "failed", "why": one_line(why),
            "cost": {"core_h": core_h}}


class FakeEvaluator(Evaluator):
    """{"kind": "fake", "kpis": {이름: {"func": branin|rosenbrock|sphere|linear, "unit", "vars"|"center"|"coef"·"const"}},
        "fail": {"when": [{var, op, value}], "rate": 0~1, "ids": [..], "raise": false}, "core_h": 0, "delay_s": 0, "batch": 1}
    branin·rosenbrock 은 vars(없으면 정의 차례 변수)를 차례로 넣고, sphere 는 Σ (x − center)², linear 는 const + Σ coef·x.
    고르기 변수는 choices 안 차례 번호로 센다. 실패 rate 는 후보 id 의 지문으로 정해(같은 후보는 늘 같다)."""
    kind = "fake"

    def __init__(self, config, definition):
        super().__init__(config, definition)
        kp = self.config.get("kpis")
        if not isinstance(kp, dict) or not kp:
            raise StudyError("bad_spec", "fake 평가기의 kpis 가 비었다")
        for name, spec in kp.items():
            if not KPI_RE.match(str(name)) or not isinstance(spec, dict) or spec.get("func") not in ("branin", "rosenbrock",
                                                                                                   "sphere", "linear"):
                raise StudyError("bad_spec", f"fake KPI {name!r} — func 는 branin|rosenbrock|sphere|linear")
        self.kpis = kp
        self.fail = self.config.get("fail") or {}
        self.core_h = float(self.config.get("core_h", 0.0))
        self.delay_s = float(self.config.get("delay_s", 0.0))
        self.batch = max(1, int(self.config.get("batch", 1)))
        self.vars = definition["study"]["variables"]

    def _num(self, values, name):
        v = next(x for x in self.vars if x["name"] == name)
        x = values[name]
        return float(v["choices"].index(x)) if "choices" in v else float(x)

    def _value(self, spec, values):
        f = spec["func"]
        if f in FUNCS:
            names = spec.get("vars") or [v["name"] for v in self.vars]
            xs = [self._num(values, n) for n in names]
            return FUNCS[f](*(xs[:2] if f == "branin" else xs))
        if f == "sphere":
            w = spec.get("weights") or {}
            return sum(float(w.get(n, 1.0)) * (self._num(values, n) - float(c)) ** 2 for n, c in spec["center"].items())
        return float(spec.get("const", 0.0)) + sum(float(a) * self._num(values, n) for n, a in spec["coef"].items())

    def _fails(self, c):
        f = self.fail
        if c["id"] in (f.get("ids") or []):
            return "가짜 평가기: 일부러 낸 실패(ids)"
        for w in f.get("when") or []:
            x = self._num(c["values"], w["var"])
            if judge(x, {"op": w["op"], "value": w["value"]}) == "pass":
                return f"가짜 평가기: 일부러 낸 실패({w['var']} {w['op']} {w['value']})"
        rate = float(f.get("rate", 0.0))
        if rate > 0 and int(hashlib.sha256(("fail:" + c["id"]).encode()).hexdigest()[:8], 16) / 2 ** 32 < rate:
            return f"가짜 평가기: 일부러 낸 실패(rate {rate})"
        return None

    def evaluate(self, candidate):
        if self.delay_s:
            time.sleep(self.delay_s)
        why = self._fails(candidate)
        if why and self.fail.get("raise"):
            raise RuntimeError(why)
        if why:
            return failed_evaluation(candidate["id"], why, self.core_h)
        kpis = {}
        for name, spec in self.kpis.items():
            v = self._value(spec, candidate["values"])
            crit = self.criteria.get(name)
            kpis[name] = {"value": v, "unit": spec.get("unit", "-"), "criterion": crit, "verdict": judge(v, crit)}
        return {"candidate": candidate["id"], "deck": None, "runs": [{"ref": f"fake:{candidate['id']}", "state": "done"}],
                "kpis": kpis, "status": "done", "why": None, "cost": {"core_h": self.core_h}}


class DynaForgeKcrEvaluator(Evaluator):
    kind = "dynaforge_kcr"
    ready = False
    plan = ("DynaForge op 로 덱 짓기(DF-RL4 기저 적용·DF-RL5 덱 변수 — 기준 덱 한 번 읽고 후보 N 개) → KCR 시나리오 해석 → "
            "StudyKpi KPI·핫스폿 (PK-RL2 — op 입출력 꼴 초안을 받은 뒤)")


class KmmRecipeKcrEvaluator(Evaluator):
    kind = "kmm_recipe_kcr"
    ready = False
    plan = "KMM 레시피 매개변수(PK-RL4 deck_param)로 덱 짓기 → KCR 시나리오 해석 → StudyKpi KPI (PK-RL2)"


EVALUATORS = {c.kind: c for c in (FakeEvaluator, DynaForgeKcrEvaluator, KmmRecipeKcrEvaluator)}


def make_evaluator(definition):
    ev = definition.get("evaluator")
    if not ev:
        raise StudyError("no_evaluator", "이 연구에는 평가기가 없다 — 바깥에서 평가해 tell 로 넣는다", "KooChainRun study ask {dir} --n 4")
    cls = EVALUATORS.get(ev.get("kind"))
    if cls is None:
        raise StudyError("bad_spec", f"평가기 {ev.get('kind')!r} 는 등록되지 않았다 — {', '.join(sorted(EVALUATORS))}")
    if not cls.ready:
        raise StudyError("not_ready", f"평가기 {cls.kind} 는 아직 없다 — {cls.plan}", "KooChainRun study ask {dir} --n 4")
    return cls(ev, definition)


def run_study(ledger, iterations=None):
    """study run 바퀴 — 묻고(propose) · 평가하고 · 원장에 적기를 예산·횟수까지. 끊겨도 원장에서 다시 지어 같은 차례로 잇는다."""
    from Runner.StudyOptimizer import propose
    defn = ledger.definition()
    ev = make_evaluator(defn)
    evaluated = failed = 0
    stopped, why = None, None
    with ledger.run_lock():
        while True:
            st = ledger.state(probe_run=False)
            if st.exhausted():
                stopped = "budget"
                break
            if iterations is not None and evaluated >= iterations:
                stopped = "iterations"
                break
            k = ev.batch if iterations is None else min(ev.batch, iterations - evaluated)
            cands, why = propose(st, k)
            if not cands:
                stopped = "no_candidates"
                break
            try:
                outs = ev.evaluate_many(cands)
            except NotImplementedError as e:
                raise StudyError("not_ready", f"평가기 {ev.kind} 가 아직 평가를 못 한다 — {e}", "KooChainRun study ask {dir} --n 4")
            except Exception as e:  # noqa: BLE001 — 묶음 전체가 터지면 묶음 후보 전부 실패로
                outs = [failed_evaluation(c["id"], f"평가기 예외: {type(e).__name__}: {e}") for c in cands]
            items = []
            for c, o in zip(cands, list(outs) + [None] * (len(cands) - len(outs))):
                if o is None:
                    o = failed_evaluation(c["id"], "평가기가 이 후보의 평가를 돌려주지 않았다")
                try:
                    norm = normalize_evaluation(defn, c["id"], o)
                except StudyError as e:
                    norm = normalize_evaluation(defn, c["id"], failed_evaluation(c["id"], f"평가기 출력이 계약 꼴이 아니다: {e.why}"))
                items.append({"kind": "eval", "via": "run", "candidate": c, "evaluation": norm})
            r = ledger.tell(items)
            if not r["accepted"]:
                stopped, why = "no_progress", (r["skipped"][0]["why"] if r["skipped"] else "원장이 받지 않았다")
                break
            got = {a["id"] for a in r["accepted"]}
            evaluated += len(got)
            failed += sum(1 for it in items if it["evaluation"]["status"] == "failed" and it["candidate"]["id"] in got)
    return {"evaluated": evaluated, "failed": failed, "stopped": stopped, "why": why}
