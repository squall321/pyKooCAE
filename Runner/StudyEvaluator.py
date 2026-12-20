# 설계 연구 평가기 접점 — 후보를 계약 §7 평가 꼴로 바꾸는 자리, 닫힌 식 가짜 평가기, DynaForge deck_variants → KCR 평가기, study run 바퀴 (PK-RL1·PK-RL2)
"""평가기는 등록 이름(EVALUATORS)으로 고른다 — 연구 정의의 evaluator.kind.
  fake            닫힌 식 KPI(Branin·Rosenbrock·sphere·linear) — 시험·시연. 일부러 실패(fail.when·rate·ids)·예외(fail.raise)를 낼 수 있다.
  dynaforge_kcr   (PK-RL2) DynaForge deck_variants 로 덱을 짓고(기준 덱 한 번 읽고 후보 N 개 — StudyDeckVariants) 후보마다 KCR 캠페인으로
                  prepare·submit·기다림·거두기 → StudyKpi KPI(StudyKcr). 평가 제출은 KCR 이 맡는다(계약 §10 평가 주인).
  kmm_recipe_kcr  (PK-RL4 자리) KMM 레시피 매개변수(deck_param)로 덱을 짓고 KCR 반쪽(StudyKcr)은 그대로 쓴다.
접점: evaluate(후보) → 평가(§7). batch 는 한 번에 받는 후보 수(덱 짓기 op 가 후보 N 개를 한 번에 지을 때) — evaluate_many 를 덮어쓴다.
inflight(상태)가 있는 평가기는 시작했지만 원장에 없는 후보를 돌려주고, run 은 새로 묻기 전에 그것부터 잇는다(끊고 다시 띄우기).
평가 하나가 실패하면 status failed·why 한 줄로 원장에 남고 연구는 멈추지 않는다. 평가기 자체가 없거나 준비 전이면(no_evaluator·
not_ready), 또는 평가기가 정의·환경 탓 오류(StudyError — 예 deck_build)를 내면 run 은 원장에 아무것도 쓰지 않고 멈춘다.
"""
import hashlib
import json
import math
import os
import shutil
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
    """평가기 접점. kind = 등록 이름, ready = 지금 쓸 수 있나, batch = 한 번에 받는 후보 수, study_dir = 연구 폴더(make_evaluator 가 넣는다)."""
    kind = None
    ready = True
    batch = 1
    plan = ""
    study_dir = None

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


def _bad_kcr(why):
    raise StudyError("bad_spec", "dynaforge_kcr: " + why, "KooChainRun --help study")


def _abs_file(p, what):
    if not isinstance(p, str) or not os.path.isabs(p):
        _bad_kcr(f"{what} 는 절대 경로(계산·로그인 노드가 같이 보는 NFS)여야 한다: {p!r}")
    if not os.path.isfile(p):
        _bad_kcr(f"{what} 가 없다: {p}")


def _pos_num(c, key, default):
    v = c.get(key, default)
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
        _bad_kcr(f"{key} 는 0 보다 큰 수")
    return float(v)


class DynaForgeKcrEvaluator(Evaluator):
    """{"kind": "dynaforge_kcr", "deck": 기준 덱, "bases": [기저 머리 hwax-morph-basis], "scenario": KCR 시나리오 틀(파일|객체),
        "batch": 1, "submit_args": [], "kooremapper": 바이너리|[명령], "flatten_includes": bool, "poll_s": 60, "timeout_h": 72}
    경로는 모두 절대 경로. 변수는 morph_basis·deck_param(owner 없음|dynaforge)만. 후보 묶음 → deck_variants 한 번 → 후보마다 KCR 캠페인
    (<연구>/evals/<후보 id>) → prepare·submit → 기다림 → 거두기 → KPI. 값 지문 ≠ 후보 id 면 그 후보는 실패다(공용 셈이 갈렸다).
    평가에 repro(덱 지문·sha256·일괄 열쇠·기준 덱·바이너리·KCR 캠페인·잡·코어 시간 출처)를 싣는다(PK-RL6 칸)."""
    kind = "dynaforge_kcr"
    KEYS = ("kind", "deck", "bases", "scenario", "batch", "submit_args", "kooremapper", "flatten_includes", "poll_s", "timeout_h")
    REPRO_DECK = ("builder", "fingerprint", "candidate_id", "fingerprint_is_id", "batch_key", "sha256", "bytes", "state",
                  "base_sha256", "binary_sha256", "report")

    def __init__(self, config, definition):
        super().__init__(config, definition)
        from Runner import StudyKcr as K
        from Runner.StudyDeckVariants import DECK_KINDS
        from Runner.StudyKpi import parse_kpi_name
        c = self.config
        extra = sorted(set(c) - set(self.KEYS))
        if extra:
            _bad_kcr("모르는 칸: " + ", ".join(extra) + f" (아는 칸: {', '.join(self.KEYS)})")
        _abs_file(c.get("deck"), "deck(기준 덱)")
        bases = c.get("bases", [])
        if not isinstance(bases, list):
            _bad_kcr("bases 는 기저 머리(hwax-morph-basis) 경로 목록")
        heads = {}
        for b in bases:
            _abs_file(b, "bases[]")
            try:
                with open(b, encoding="utf-8") as f:
                    heads[json.load(f).get("variable")] = b
            except (OSError, ValueError, AttributeError) as e:
                _bad_kcr(f"기저 머리를 읽지 못했다: {b} — {type(e).__name__}")
        variables = definition["study"]["variables"]
        for v in variables:
            if v.get("kind") not in DECK_KINDS:
                _bad_kcr(f"변수 {v['name']}: kind {v.get('kind')} — deck_variants 는 morph_basis·deck_param 만(cad_op 는 허브 사슬 HB-RL4)")
            if v.get("owner") not in (None, "dynaforge"):
                _bad_kcr(f"변수 {v['name']}: owner {v['owner']!r} — owner 가 없거나 dynaforge 인 변수만(KMM 레시피 변수는 PK-RL4)")
        miss = [v["name"] for v in variables if v["kind"] == "morph_basis" and v["name"] not in heads]
        if miss:
            _bad_kcr("기저 머리(bases — 머리의 variable)가 없는 morph_basis 변수: " + ", ".join(miss))
        sc = c.get("scenario")
        if isinstance(sc, str):
            _abs_file(sc, "scenario(KCR 시나리오 틀)")
        elif not isinstance(sc, dict):
            _bad_kcr("scenario 는 KCR 시나리오 틀 파일(절대 경로)이나 객체")
        try:
            self.template = K.load_template(sc)
        except (OSError, ValueError) as e:
            _bad_kcr(f"시나리오 틀을 읽지 못했다: {type(e).__name__}: {e}")
        names = [o["kpi"] for o in definition["study"]["objectives"]]
        names += [x["kpi"] for x in definition["study"]["constraints"] if x["kpi"] not in names]
        unknown = [n for n in names if parse_kpi_name(n) is None]
        if unknown:
            _bad_kcr(f"KPI {', '.join(unknown)} 는 StudyKpi 가 뽑는 이름이 아니다 — <축>[_part<N>] 또는 energy_ratio")
        self.kpi_names = names
        probs = K.template_problems(self.template, [parse_kpi_name(n)[0] for n in names])
        if probs:
            _bad_kcr(probs[0])
        self.kcr = K.kcr_cmd(self.template)
        if not self.kcr or not shutil.which(self.kcr[0]):
            _bad_kcr(f"KooChainRun 명령을 이 호스트에서 부를 수 없다({' '.join(self.kcr or [])}) — 시나리오 틀 environment.koochainrun_path 나 "
                     "KCR_BIN 으로 준다(run 이 prepare·submit 을 이 명령으로 부른다)")
        b = c.get("batch", 1)
        if not isinstance(b, int) or isinstance(b, bool) or b < 1:
            _bad_kcr("batch 는 1 이상 정수")
        self.batch = b
        self.poll_s = _pos_num(c, "poll_s", 60)
        self.timeout_h = _pos_num(c, "timeout_h", 72)
        self.submit_args = c.get("submit_args", [])
        if not isinstance(self.submit_args, list) or not all(isinstance(x, str) for x in self.submit_args):
            _bad_kcr("submit_args 는 글 목록(KooChainRun submit 에 더할 인자)")
        kr = c.get("kooremapper")
        if kr is not None and not (isinstance(kr, str) and kr) and not (isinstance(kr, list) and kr
                                                                        and all(isinstance(x, str) for x in kr)):
            _bad_kcr("kooremapper 는 바이너리 경로나 명령 목록(예 apptainer exec … KooRemapper)")
        if "flatten_includes" in c and not isinstance(c["flatten_includes"], bool):
            _bad_kcr("flatten_includes 는 true|false")
        self.bases = bases

    def _binary(self):
        kr = self.config.get("kooremapper")
        if kr:
            return kr
        from Runner.PathResolver import find_kooremapper
        return find_kooremapper()

    def inflight(self, state):
        """시작했지만 원장에 평가가 없는 후보 — run 이 새로 묻기 전에 먼저 잇는다."""
        from Runner.StudyKcr import inflight
        return inflight(self.study_dir, set(state.by_id)) if self.study_dir else []

    def _repro(self, cp, core_h_from=None):
        d = cp.state.get("deck") or {}
        out = {"deck": {k: d[k] for k in self.REPRO_DECK if k in d}, "kcr": cp.state.get("kcr")}
        if core_h_from:
            out["core_h_from"] = core_h_from
        return out

    def _result(self, cp):
        ev = cp.state.get("evaluation")
        if isinstance(ev, dict):
            return ev
        return {"candidate": cp.cid, "deck": (cp.state.get("deck") or {}).get("path"), "runs": [], "kpis": {}, "status": "failed",
                "why": one_line(cp.state.get("why") or "까닭을 적지 않았다"), "cost": {"core_h": 0.0}, "repro": self._repro(cp)}

    def _build(self, camps):
        from Runner.StudyDeckVariants import DeckBuildError, build_decks
        try:
            built = build_decks(os.path.join(self.study_dir, "decks"), self.config["deck"], self.definition["study"]["variables"],
                                [cp.state["candidate"] for cp in camps], bases=self.bases, binary=self._binary(),
                                flatten_includes=self.config.get("flatten_includes"))
        except DeckBuildError as e:
            raise StudyError("deck_build", one_line(str(e)), "KooChainRun study status {dir}")
        for cp in camps:
            d = built["decks"][cp.cid]
            info = {"builder": "deck_variants", "fingerprint": d["fingerprint"], "candidate_id": cp.cid,
                    "fingerprint_is_id": d["fingerprint"] == cp.cid, "batch_key": built["batch_key"], "path": d["path"],
                    "sha256": d["sha256"], "bytes": d["bytes"], "state": d["state"], "base_sha256": built["base_sha256"],
                    "binary_sha256": built["binary_sha256"], "report": built["report"]}
            if d["state"] not in ("built", "existing"):
                cp.save(phase="failed", deck=info, why=f"덱 짓기 거절(deck_variants {d['state']}): {d['why']}")
            elif not info["fingerprint_is_id"]:
                cp.save(phase="failed", deck=info,
                        why=f"값 지문 {d['fingerprint']} ≠ 후보 id {cp.cid} — 정규화가 갈렸다(계약 §7 공용 셈, 덱을 쓰지 않는다)")
            else:
                cp.save(phase="deck", deck=info)

    def evaluate_many(self, candidates):
        from Runner import StudyKcr as K
        if not self.study_dir:
            raise StudyError("internal", "연구 폴더 없이 dynaforge_kcr 를 부를 수 없다(make_evaluator 에 study_dir)")
        camps = [K.Campaign(self.study_dir, c) for c in candidates]
        need = [cp for cp in camps if cp.phase in ("new", "deck", "prepared") and not cp.jobs()
                and not os.path.isfile((cp.state.get("deck") or {}).get("path") or "")]
        if need:
            self._build(need)
        for cp in camps:
            if cp.phase in ("deck", "prepared"):
                ok, why = K.prepare_submit(cp, self.template, self.kcr, self.submit_args)
                if not ok:
                    cp.save(phase="failed", why=why)
        waiting = [cp for cp in camps if cp.phase == "submitted"]
        if waiting:
            got = K.wait_all(waiting, self.poll_s, self.timeout_h * 3600.0)
            objectives = self.definition["study"]["objectives"]
            for cp in waiting:
                st = got.get(cp.cid)
                if st is None:
                    cp.save(phase="failed", why=f"기다림 시간 초과({self.timeout_h:g} h) — 잡은 그대로 돈다: KooChainRun stop {cp.dir}")
                    continue
                body = K.harvest(cp, st, objectives, self.kpi_names, self.criteria)
                ev = {"candidate": cp.cid, "deck": (cp.state.get("deck") or {}).get("path"), "runs": body["runs"],
                      "kpis": body["kpis"], "status": body["status"], "why": body["why"], "cost": body["cost"],
                      "repro": self._repro(cp, body["core_h_from"])}
                cp.save(phase="harvested" if body["status"] == "done" else "failed", evaluation=ev, why=body["why"])
        return [self._result(cp) for cp in camps]


class KmmRecipeKcrEvaluator(Evaluator):
    kind = "kmm_recipe_kcr"
    ready = False
    plan = "KMM 레시피 매개변수(PK-RL4 deck_param)로 덱 짓기 → KCR 반쪽(StudyKcr)은 dynaforge_kcr 와 같다 → StudyKpi KPI (PK-RL4)"


EVALUATORS = {c.kind: c for c in (FakeEvaluator, DynaForgeKcrEvaluator, KmmRecipeKcrEvaluator)}


def make_evaluator(definition, study_dir=None):
    ev = definition.get("evaluator")
    if not ev:
        raise StudyError("no_evaluator", "이 연구에는 평가기가 없다 — 바깥에서 평가해 tell 로 넣는다", "KooChainRun study ask {dir} --n 4")
    cls = EVALUATORS.get(ev.get("kind"))
    if cls is None:
        raise StudyError("bad_spec", f"평가기 {ev.get('kind')!r} 는 등록되지 않았다 — {', '.join(sorted(EVALUATORS))}")
    if not cls.ready:
        raise StudyError("not_ready", f"평가기 {cls.kind} 는 아직 없다 — {cls.plan}", "KooChainRun study ask {dir} --n 4")
    obj = cls(ev, definition)
    obj.study_dir = study_dir
    return obj


def run_study(ledger, iterations=None):
    """study run 바퀴 — 묻고(propose) · 평가하고 · 원장에 적기를 예산·횟수까지. 끊겨도 원장에서 다시 지어 같은 차례로 잇는다.
    평가기가 in-flight 후보(시작했지만 원장에 없음)를 알면 새로 묻기 전에 그것부터 평가한다 — 낸 잡을 버리거나 다시 내지 않는다."""
    from Runner.StudyOptimizer import propose
    defn = ledger.definition()
    ev = make_evaluator(defn, ledger.dir)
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
            pending = ev.inflight(st)[:min(k, st.evals_left())] if hasattr(ev, "inflight") else []
            cands, why = (pending, None) if pending else propose(st, k)
            if not cands:
                stopped = "no_candidates"
                break
            try:
                outs = ev.evaluate_many(cands)
            except NotImplementedError as e:
                raise StudyError("not_ready", f"평가기 {ev.kind} 가 아직 평가를 못 한다 — {e}", "KooChainRun study ask {dir} --n 4")
            except StudyError:
                raise                       # 정의·환경 탓(예 deck_build) — 묶음을 실패로 적지 않고 멈춘다(예산을 쓰레기 평가로 태우지 않게)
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
