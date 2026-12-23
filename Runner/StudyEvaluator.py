# 설계 연구 평가기 접점 — 후보를 계약 §7 평가 꼴로 바꾸는 자리, 닫힌 식 가짜 평가기, DynaForge·KMM 레시피 → KCR 평가기, study run 바퀴 (PK-RL1·2·4)
"""평가기는 등록 이름(EVALUATORS)으로 고른다 — 연구 정의의 evaluator.kind.
  fake            닫힌 식 KPI(Branin·Rosenbrock·sphere·linear) — 시험·시연. 일부러 실패(fail.when·rate·ids)·예외(fail.raise)를 낼 수 있다.
  dynaforge_kcr   (PK-RL2) DynaForge deck_variants 로 덱을 짓고(기준 덱 한 번 읽고 후보 N 개 — StudyDeckVariants) 후보마다 KCR 캠페인으로
                  prepare·submit·기다림·거두기 → StudyKpi KPI(StudyKcr). 평가 제출은 KCR 이 맡는다(계약 §10 평가 주인).
  kmm_recipe_kcr  (PK-RL4) KMM 레시피 매개변수(deck_param, owner pykoocae)로 후보마다 덱을 짓고 읽어 확인한 뒤(StudyKmmRecipe) KCR 반쪽은 위와 같다.
                  dynaforge 변수가 섞이면 deck_variants 가 먼저 짓고 그 덱을 KMM 에 넣는다.
  ready_deck_kcr  덱을 짓지 않는다 — 후보를 내면 덱을 기다리는 상태로 두고, 밖에서 study deck 으로 먹인 덱만 KCR 반쪽으로 잇는다(StudyReadyDeck).
                  변수 종류(cad_op·deck_param·morph_basis)를 따지지 않는다.
접점: evaluate(후보) → 평가(§7). batch 는 한 번에 받는 후보 수(덱 짓기 op 가 후보 N 개를 한 번에 지을 때) — evaluate_many 를 덮어쓴다.
기다리지 않는 평가기(asynchronous — dynaforge_kcr)는 evaluate_many 대신 start(묶음을 낸다)·collect(캠페인을 한 번 보고 끝났으면 거둔다)·
inflight(상태 — 시작했지만 원장에 없는 캠페인, 시작 차례)·result(캠페인 → 평가)를 둔다.
걸음(advance) 하나 — (a) in-flight 를 한 번 보고 (b) 다 끝난 묶음을 원장에 적고 (c) 예산·동시 한도(settings.max_inflight, 기본 batch) 안에서
다음 묶음을 묻고 낸다. tick 은 걸음 하나(잠금을 기다리지 않는다 — 못 잡으면 busy), run 은 걸음을 되풀이한다(in-flight 가 있고 바뀐 것이 없으면
poll_s 쉼). 그래서 같은 정의·씨앗이면 둘의 원장이 같다(기본 동시 한도에서).
평가 하나가 실패하면 status failed·why 한 줄로 원장에 남고 연구는 멈추지 않는다. 평가기 자체가 없거나 준비 전이면(no_evaluator·
not_ready), 또는 평가기가 정의·환경 탓 오류(StudyError — 예 deck_build)를 내면 run·tick 은 원장에 아무것도 쓰지 않고 멈춘다.
"""
import hashlib
import json
import math
import os
import shutil
import time

from Runner.StudyLedger import StudyError, normalize_evaluation, one_line
from Runner.StudyKpi import KPI_RE, judge
from Runner.StudyReadyDeck import WAIT, deck_problem, live, read_feed, send_back, waiting


# ── 닫힌 식 ─────────────────────────────────────────────────────────────────
def branin(x1, x2):
    b, c, t = 5.1 / (4.0 * math.pi ** 2), 5.0 / math.pi, 1.0 / (8.0 * math.pi)
    return (x2 - b * x1 * x1 + c * x1 - 6.0) ** 2 + 10.0 * (1.0 - t) * math.cos(x1) + 10.0


def rosenbrock(*x):
    return sum(100.0 * (x[i + 1] - x[i] ** 2) ** 2 + (1.0 - x[i]) ** 2 for i in range(len(x) - 1))


FUNCS = {"branin": branin, "rosenbrock": rosenbrock}


class Evaluator:
    """평가기 접점. kind = 등록 이름, ready = 지금 쓸 수 있나, batch = 한 번에 받는 후보 수, study_dir = 연구 폴더(make_evaluator 가 넣는다),
    asynchronous = 기다리지 않는 평가기(start·collect·inflight·result), poll_s = 다시 볼 간격(초 — tick 답의 wait_s),
    past = 원장의 앞 평가들(걸음마다 advance 가 넣는다 — 비용 어림의 재료)."""
    kind = None
    ready = True
    batch = 1
    plan = ""
    study_dir = None
    asynchronous = False
    poll_s = 0
    past = ()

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


def _is_command(x):
    """실행 파일 경로(글)나 명령 목록(글 목록) — 예 ["apptainer", "exec", "<SIF>", "KooRemapper"]."""
    return isinstance(x, str) and bool(x) or isinstance(x, list) and bool(x) and all(isinstance(s, str) for s in x)


class DynaForgeKcrEvaluator(Evaluator):
    """{"kind": "dynaforge_kcr", "deck": 기준 덱, "bases": [기저 머리 hwax-morph-basis], "scenario": KCR 시나리오 틀(파일|객체),
        "batch": 1, "submit_args": [], "kooremapper": 바이너리|[명령], "flatten_includes": bool, "poll_s": 60, "timeout_h": 72}
    경로는 모두 절대 경로. 변수는 morph_basis·deck_param(owner 없음|dynaforge)만. 후보 묶음 → deck_variants 한 번 → 후보마다 KCR 캠페인
    (<연구>/evals/<후보 id>) → prepare·submit → 기다림 → 거두기 → KPI. 값 지문 ≠ 후보 id 면 그 후보는 실패다(공용 셈이 갈렸다).
    평가에 repro(덱 지문·sha256·일괄 열쇠·기준 덱·바이너리·KCR 캠페인·잡·코어 시간 출처)를 싣는다(PK-RL6 칸)."""
    kind = "dynaforge_kcr"
    asynchronous = True
    KEYS = ("kind", "deck", "bases", "scenario", "batch", "submit_args", "kooremapper", "flatten_includes", "poll_s", "timeout_h")
    REPRO_DECK = ("builder", "fingerprint", "candidate_id", "fingerprint_is_id", "batch_key", "sha256", "bytes", "state",
                  "base_sha256", "binary_sha256", "report")

    def _bad(self, why):
        raise StudyError("bad_spec", f"{self.kind}: {why}", "KooChainRun --help study")

    def _abs_file(self, p, what):
        if not isinstance(p, str) or not os.path.isabs(p):
            self._bad(f"{what} 는 절대 경로(계산·로그인 노드가 같이 보는 NFS)여야 한다: {p!r}")
        if not os.path.isfile(p):
            self._bad(f"{what} 가 없다: {p}")

    def _pos_num(self, key, default):
        v = self.config.get(key, default)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
            self._bad(f"{key} 는 0 보다 큰 수")
        return float(v)

    def _check_variables(self, variables, heads):
        """변수마다 이 평가기가 덱에 넣을 수 있나(heads = 기저 머리 {변수 이름: 파일})."""
        from Runner.StudyDeckVariants import DECK_KINDS
        for v in variables:
            if v.get("kind") not in DECK_KINDS:
                self._bad(f"변수 {v['name']}: kind {v.get('kind')} — deck_variants 는 morph_basis·deck_param 만(cad_op 는 허브 사슬 HB-RL4)")
            if v.get("owner") not in (None, "dynaforge"):
                self._bad(f"변수 {v['name']}: owner {v['owner']!r} — owner 가 없거나 dynaforge 인 변수만(pykoocae 변수는 평가기 kmm_recipe_kcr)")
        miss = [v["name"] for v in variables if v["kind"] == "morph_basis" and v["name"] not in heads]
        if miss:
            self._bad("기저 머리(bases — 머리의 variable)가 없는 morph_basis 변수: " + ", ".join(miss))

    def _check_source(self, definition):
        """덱을 짓는 재료(기준 덱·기저)와 변수를 본다."""
        c = self.config
        self._abs_file(c.get("deck"), "deck(기준 덱)")
        bases = c.get("bases", [])
        if not isinstance(bases, list):
            self._bad("bases 는 기저 머리(hwax-morph-basis) 경로 목록")
        heads = {}
        for b in bases:
            self._abs_file(b, "bases[]")
            try:
                with open(b, encoding="utf-8") as f:
                    heads[json.load(f).get("variable")] = b
            except (OSError, ValueError, AttributeError) as e:
                self._bad(f"기저 머리를 읽지 못했다: {b} — {type(e).__name__}")
        self._check_variables(definition["study"]["variables"], heads)
        self.bases = bases

    def __init__(self, config, definition):
        super().__init__(config, definition)
        from Runner import StudyKcr as K
        from Runner.StudyKpi import parse_kpi_name
        c = self.config
        extra = sorted(set(c) - set(self.KEYS))
        if extra:
            self._bad("모르는 칸: " + ", ".join(extra) + f" (아는 칸: {', '.join(self.KEYS)})")
        self._check_source(definition)
        sc = c.get("scenario")
        if isinstance(sc, str):
            self._abs_file(sc, "scenario(KCR 시나리오 틀)")
        elif not isinstance(sc, dict):
            self._bad("scenario 는 KCR 시나리오 틀 파일(절대 경로)이나 객체")
        try:
            self.template = K.load_template(sc)
        except (OSError, ValueError) as e:
            self._bad(f"시나리오 틀을 읽지 못했다: {type(e).__name__}: {e}")
        names = [o["kpi"] for o in definition["study"]["objectives"]]
        names += [x["kpi"] for x in definition["study"]["constraints"] if x["kpi"] not in names]
        unknown = [n for n in names if parse_kpi_name(n) is None]
        if unknown:
            self._bad(f"KPI {', '.join(unknown)} 는 StudyKpi 가 뽑는 이름이 아니다 — <축>[_part<N>] 또는 energy_ratio")
        self.kpi_names = names
        probs = K.template_problems(self.template, [parse_kpi_name(n)[0] for n in names])
        if probs:
            self._bad(probs[0])
        self.kcr = K.kcr_cmd(self.template)
        if not self.kcr or not shutil.which(self.kcr[0]):
            self._bad(f"KooChainRun 명령을 이 호스트에서 부를 수 없다({' '.join(self.kcr or [])}) — 시나리오 틀 environment.koochainrun_path 나 "
                     "KCR_BIN 으로 준다(run 이 prepare·submit 을 이 명령으로 부른다)")
        b = c.get("batch", 1)
        if not isinstance(b, int) or isinstance(b, bool) or b < 1:
            self._bad("batch 는 1 이상 정수")
        self.batch = b
        self.poll_s = self._pos_num("poll_s", 60)
        self.timeout_h = self._pos_num("timeout_h", 72)
        self.submit_args = c.get("submit_args", [])
        if not isinstance(self.submit_args, list) or not all(isinstance(x, str) for x in self.submit_args):
            self._bad("submit_args 는 글 목록(KooChainRun submit 에 더할 인자)")
        if c.get("kooremapper") is not None and not _is_command(c["kooremapper"]):
            self._bad("kooremapper 는 바이너리 경로나 명령 목록(예 apptainer exec … KooRemapper)")
        if "flatten_includes" in c and not isinstance(c["flatten_includes"], bool):
            self._bad("flatten_includes 는 true|false")

    def _host_tool(self, key, find):
        """평가기 칸에 안 준 도구를 이 호스트에서 부를 경로나 명령 목록. 틀의 environment.<key> 는 계산 노드의 전처리 SIF 안 경로일 수 있다 —
        호스트에 그 파일이 없으면 그 SIF(environment.apptainer_sif)로 감싼다(러너의 전처리 단계와 같은 --bind·--env)."""
        env = self.template.get("environment") or {}
        path = find(env.get(key))
        sif = env.get("apptainer_sif")
        if os.path.exists(path) or not sif or not os.path.isfile(sif) or not shutil.which("apptainer"):
            return path
        from Runner.CumulativeScenarioRunner import ApptainerWrapper
        return ["apptainer", "exec", *ApptainerWrapper(self.template).exec_options(), sif, env.get(key) or path]

    def _binary(self):
        from Runner.PathResolver import find_kooremapper
        return self.config.get("kooremapper") or self._host_tool("kooremapper_path", find_kooremapper)

    def inflight(self, state):
        """시작했지만 원장에 평가가 없는 캠페인(시작 차례) — 걸음이 먼저 보고 잇는다."""
        from Runner.StudyKcr import inflight
        return inflight(self.study_dir, set(state.by_id)) if self.study_dir else []

    def _repro(self, cp, spent=None):
        d = cp.state.get("deck") or {}
        out = {"deck": {k: d[k] for k in self.REPRO_DECK if k in d}, "kcr": cp.state.get("kcr")}
        if spent:
            out["core_h_from"] = spent["core_h_from"]
            if spent["core_h_est"]:             # 잰 값과 어림을 가른다 — 어림이 섞인 평가에만 있는 칸
                out["core_h_est"] = spent["core_h_est"]
        return out

    def result(self, cp):
        ev = cp.state.get("evaluation")
        if isinstance(ev, dict):
            return ev
        from Runner.StudyKcr import spent
        s = spent(cp, self.past) if cp.jobs() else None         # 낸 잡이 있는 실패(시간 초과 등) — 쓴 만큼 예산에서 뺀다
        return {"candidate": cp.cid, "deck": (cp.state.get("deck") or {}).get("path"), "runs": s["runs"] if s else [], "kpis": {},
                "status": "failed", "why": one_line(cp.state.get("why") or "까닭을 적지 않았다"),
                "cost": s["cost"] if s else {"core_h": 0.0}, "repro": self._repro(cp, s)}

    def _decks(self, cands):
        """후보들의 덱을 짓는다 → {후보 id: (덱 칸(repro.deck + path), 거절 까닭|None)}. 정의·환경 탓은 DeckBuildError."""
        from Runner.StudyDeckVariants import build_decks
        built = build_decks(os.path.join(self.study_dir, "decks"), self.config["deck"], self.definition["study"]["variables"], cands,
                            bases=self.bases, binary=self._binary(), flatten_includes=self.config.get("flatten_includes"))
        out = {}
        for c in cands:
            d = built["decks"][c["id"]]
            out[c["id"]] = ({"builder": "deck_variants", "fingerprint": d["fingerprint"], "candidate_id": c["id"],
                             "fingerprint_is_id": d["fingerprint"] == c["id"], "batch_key": built["batch_key"], "path": d["path"],
                             "sha256": d["sha256"], "bytes": d["bytes"], "state": d["state"], "base_sha256": built["base_sha256"],
                             "binary_sha256": built["binary_sha256"], "report": built["report"]}, d["why"])
        return out

    def _build(self, camps):
        from Runner.StudyDeckVariants import DeckBuildError
        try:
            decks = self._decks([cp.state["candidate"] for cp in camps])
        except DeckBuildError as e:
            raise StudyError("deck_build", one_line(str(e)), "KooChainRun study status {dir}")
        for cp in camps:
            info, why = decks[cp.cid]
            if info["state"] not in ("built", "existing"):
                cp.save(phase="failed", deck=info, why=f"덱 짓기 거절({info['builder']} {info['state']}): {why}")
            elif not info["fingerprint_is_id"]:
                cp.save(phase="failed", deck=info,
                        why=f"값 지문 {info['fingerprint']} ≠ 후보 id {cp.cid} — 정규화가 갈렸다(계약 §7 공용 셈, 덱을 쓰지 않는다)")
            else:
                cp.save(phase="deck", deck=info)

    def start(self, candidates, wave=None):
        """후보 묶음을 낸다 — 덱 짓기 → prepare·submit(기다리지 않는다). 멈췄던 in-flight(phase deck·prepared)도 여기서 잇는다(wave 는 그대로).
        체계 오류(deck_build·kcr_unavailable·submit_failed)는 StudyError 로 올린다 — 원장은 그대로다. → 캠페인 목록."""
        from Runner import StudyKcr as K
        if not self.study_dir:
            raise StudyError("internal", f"연구 폴더 없이 {self.kind} 를 부를 수 없다(make_evaluator 에 study_dir)")
        camps = [K.Campaign(self.study_dir, c) for c in candidates]
        if wave is not None:
            for cp in camps:
                cp.state.setdefault("wave", wave)
        need = [cp for cp in camps if cp.phase in ("new", "deck", "prepared") and not cp.jobs()
                and not os.path.isfile((cp.state.get("deck") or {}).get("path") or "")]
        if need:
            self._build(need)
        for cp in camps:
            if cp.phase in ("deck", "prepared"):
                ok, why = K.prepare_submit(cp, self.template, self.kcr, self.submit_args)
                if not ok:
                    cp.save(phase="failed", why=why)
        return camps

    def collect(self, cp):
        """submitted 캠페인을 한 번 본다 — 끝났으면 거두어 phase harvested|failed 와 평가를 적는다(기다리지 않는다)."""
        from Runner import StudyKcr as K
        done, st = K.look(cp, self.poll_s, self.timeout_h * 3600.0)
        if not done:
            return
        if st is None:
            cp.save(phase="failed", why=f"기다림 시간 초과({self.timeout_h:g} h) — 잡은 그대로 돈다: KooChainRun stop {cp.dir}")
            return
        body = K.harvest(cp, st, self.definition["study"]["objectives"], self.kpi_names, self.criteria, self.past)
        ev = {"candidate": cp.cid, "deck": (cp.state.get("deck") or {}).get("path"), "runs": body["runs"],
              "kpis": body["kpis"], "status": body["status"], "why": body["why"], "cost": body["cost"],
              "repro": self._repro(cp, body)}
        cp.save(phase="harvested" if body["status"] == "done" else "failed", evaluation=ev, why=body["why"])


class KmmRecipeKcrEvaluator(DynaForgeKcrEvaluator):
    """{"kind": "kmm_recipe_kcr", "recipe": 레시피 이름, "version": 판(정수 — 꼭 준다), "params": {고정 매개변수: 값}, "recipes_dir": 등록소 폴더,
        "koomeshmodifier": 실행 파일|[명령], "deck"·"scenario"·"batch"·"submit_args"·"poll_s"·"timeout_h" 는 dynaforge_kcr 와 같다,
        "bases"·"kooremapper"·"flatten_includes" 는 dynaforge 변수가 섞인 연구에만}
    owner pykoocae 인 deck_param 변수마다 레시피 매개변수 하나(변수의 param, 없으면 변수 이름). 나머지(owner 없음|dynaforge)는 deck_variants 가
    먼저 짓고(그 변수만의 후보 id 로) 그 덱을 KMM 에 넣는다 — 기준 덱 → deck_variants → KMM 레시피 → KCR."""
    kind = "kmm_recipe_kcr"
    OWN_KEYS = ("recipe", "version", "params", "recipes_dir", "koomeshmodifier")
    KEYS = DynaForgeKcrEvaluator.KEYS + OWN_KEYS
    REPRO_DECK = DynaForgeKcrEvaluator.REPRO_DECK + ("recipe", "dynaforge")

    def _check_variables(self, variables, heads):
        from Runner import StudyKmmRecipe as R
        c = self.config
        mine = [v for v in variables if v.get("owner") == "pykoocae"]
        self.others = [v for v in variables if v.get("owner") != "pykoocae"]
        if not mine:
            self._bad("owner pykoocae 인 변수(레시피 매개변수)가 없다 — dynaforge 변수만이면 평가기 dynaforge_kcr")
        for v in mine:
            if v["kind"] != "deck_param":
                self._bad(f"변수 {v['name']}: owner pykoocae 는 deck_param 만(kind {v['kind']})")
        super()._check_variables(self.others, heads)
        idle = [] if self.others else [k for k in ("bases", "kooremapper", "flatten_includes") if c.get(k)]
        if idle:
            self._bad(f"{', '.join(idle)} 는 dynaforge 변수가 섞인 연구에만 쓴다")
        if c.get("params") is not None and not isinstance(c["params"], dict):
            self._bad("params 는 {고정할 레시피 매개변수: 값}")
        rd = c.get("recipes_dir")
        if rd is not None and not (isinstance(rd, str) and os.path.isabs(rd) and os.path.isdir(rd)):
            self._bad(f"recipes_dir 는 있는 폴더의 절대 경로(MCP 레시피 등록소): {rd!r}")
        if c.get("koomeshmodifier") is not None and not _is_command(c["koomeshmodifier"]):
            self._bad("koomeshmodifier 는 실행 파일 경로나 명령 목록(예 apptainer exec … KooMeshModifier)")
        self.recipes_dir = R.recipes_root(rd)
        try:
            self.recipe = R.Plan(R.load_recipe(self.recipes_dir, c.get("recipe"), c.get("version")), mine, c.get("params"))
        except R.RecipeError as e:
            self._bad(str(e))
        why = R.mix_problem(self.recipe, self.others)
        if why:
            self._bad(why)

    def _kmm(self):
        from Runner.PathResolver import find_koomeshmodifier
        return self.config.get("koomeshmodifier") or self._host_tool("koomeshmodifier_path", find_koomeshmodifier)

    def _decks(self, cands):
        """레시피로 덱을 짓는다. 이 연구가 아직 덱을 하나도 못 지었고 이번 묶음도 모두 막혔으면 기준값(baseline·가운데)으로 한 번 더 지어 본다 —
        그것도 안 되면 후보 탓이 아니라 설정 탓이라 연구를 멈춘다(DeckBuildError)."""
        from Runner.StudyDeckVariants import DeckBuildError
        from Runner.StudyKmmRecipe import base_values
        from Runner.StudyLedger import make_candidate
        out, builder = self._kmm_decks(cands)
        if builder and not builder.built_any():
            b = make_candidate(self.definition["study"]["variables"], base_values(self.definition["study"]["variables"]), "human")
            info, why = (out if b["id"] in out else self._kmm_decks([b])[0])[b["id"]]
            if info["state"] not in ("built", "existing"):
                raise DeckBuildError(f"기준값으로도 덱을 짓지 못한다(설정 탓) — {why}")
        return out

    def _kmm_decks(self, cands):
        """→ ({후보 id: (덱 칸, 까닭)}, KMM 까지 간 후보가 있으면 RecipeBuilder)."""
        from Runner.StudyDeckVariants import build_decks
        from Runner.StudyKmmRecipe import RecipeBuilder
        from Runner.StudyLedger import candidate_id
        work, deck, plan = os.path.join(self.study_dir, "decks"), self.config["deck"], self.recipe
        first, part = None, {}
        if self.others:
            for c in cands:
                vals = {v["name"]: c["values"][v["name"]] for v in self.others}
                part[c["id"]] = {"id": candidate_id(vals), "values": vals, "source": c["source"]}
            first = build_decks(work, deck, self.others, list({p["id"]: p for p in part.values()}.values()), bases=self.bases,
                                binary=self._binary(), flatten_includes=self.config.get("flatten_includes"))
        builder, reached, out = RecipeBuilder(work, plan, deck, self._kmm(), self.recipes_dir, self.others,
                                              first["batch_key"] if first else ""), False, {}
        for c in cands:
            info = {"builder": "deck_variants+kmm_recipe" if first else "kmm_recipe", "candidate_id": c["id"]}
            source = deck
            if first:
                d = first["decks"][part[c["id"]]["id"]]
                info["dynaforge"] = {"fingerprint": d["fingerprint"], "batch_key": first["batch_key"], "sha256": d["sha256"],
                                     "binary_sha256": first["binary_sha256"], "report": first["report"]}
                why = None if d["state"] in ("built", "existing") else f"앞 단계 deck_variants {d['state']}: {d['why']}"
                if not why and d["fingerprint"] != part[c["id"]]["id"]:
                    why = f"앞 단계 deck_variants 의 값 지문 {d['fingerprint']} ≠ 그 변수만의 id {part[c['id']]['id']}(정규화가 갈렸다)"
                if why:
                    out[c["id"]] = (dict(info, state="refused", fingerprint=None, fingerprint_is_id=False, path=None), why)
                    continue
                source = d["path"]
            reached = True
            d = builder.build(c, source)
            out[c["id"]] = (dict(info, fingerprint=d["fingerprint"], fingerprint_is_id=d["fingerprint"] == c["id"],
                                 batch_key=builder.key, path=d["path"], sha256=d["sha256"], bytes=d["bytes"], state=d["state"],
                                 base_sha256=builder.base_sha256, binary_sha256=builder.binary_sha256, report=d["report"],
                                 recipe={"name": plan.doc["name"], "version": plan.doc["version"], "sha256": plan.doc["sha256"],
                                         "rc": d["rc"]}), d["why"])
        return out, builder if reached else None


class ReadyDeckKcrEvaluator(DynaForgeKcrEvaluator):
    """{"kind": "ready_deck_kcr", "scenario": KCR 시나리오 틀(파일|객체), "submit_args": [], "poll_s": 60, "timeout_h": 72}
    덱을 짓지 않는다. 새 후보는 phase wait_deck 으로 두고, study deck 이 먹인 덱이 온 후보만 prepare·submit 한다. 밖에서 못 지은 후보(failed)는
    덱 거절처럼 실패 평가다. batch 칸은 없다 — 덱이 따로 오므로 후보마다 따로 원장에 든다(동시 한도는 settings.max_inflight)."""
    kind = "ready_deck_kcr"
    KEYS = ("kind", "scenario", "submit_args", "poll_s", "timeout_h")

    def _check_source(self, definition):
        """지을 재료가 없다 — 변수도 따지지 않는다(어떤 값이 덱에 어떻게 실리는지는 덱을 지은 쪽이 안다)."""

    def inflight(self, state):
        return live(super().inflight(state), state)

    def receive(self, cp):
        """덱을 기다리는 후보를 한 번 본다 — 먹인 것이 있으면 phase deck|failed 로 옮긴다(내는 것은 start)."""
        got = read_feed(cp)
        if got is None:
            return
        info = {"builder": "ready_deck", "candidate_id": cp.cid, "state": "built"}
        if got.get("status") == "failed":
            cp.save(phase="failed", deck=dict(info, state="failed"), why=f"덱 짓기 실패(밖): {got['why']}")
        else:
            cp.save(phase="deck", deck=dict(info, path=got["deck"], sha256=got["sha256"], bytes=got["bytes"]), why=None)

    def start(self, candidates, wave=None):
        """새 후보는 덱을 기다리게 두고, 덱이 온 후보는 낸다. 먹인 뒤 바뀌었거나 없어진 덱은 내지 않고 되돌린다(다시 덱을 기다린다)."""
        from Runner import StudyKcr as K
        camps = [K.Campaign(self.study_dir, c) for c in candidates]
        for cp in camps:
            if cp.phase == "new":
                cp.save(phase=WAIT, wave=wave)
                continue
            if not cp.jobs():
                _size, why = deck_problem(cp.state["deck"]["path"], cp.state["deck"]["sha256"])
                if why:
                    send_back(cp, f"먹인 뒤 바뀐 덱이라 내지 않았다 — {why}")
                    continue
            ok, why = K.prepare_submit(cp, self.template, self.kcr, self.submit_args)
            if not ok:
                cp.save(phase="failed", why=why)
        return camps


EVALUATORS = {c.kind: c for c in (FakeEvaluator, DynaForgeKcrEvaluator, KmmRecipeKcrEvaluator, ReadyDeckKcrEvaluator)}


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


FINISHED = ("harvested", "failed")


def _tell(ledger, defn, pairs, r):
    """[(후보, 평가기 출력|None)] → 원장(via run). r 의 told·failed 를 더하고, 하나도 받지 않았으면 r 에 no_progress 를 적고 True."""
    items = []
    for c, o in pairs:
        if o is None:
            o = failed_evaluation(c["id"], "평가기가 이 후보의 평가를 돌려주지 않았다")
        try:
            norm = normalize_evaluation(defn, c["id"], o)
        except StudyError as e:
            norm = normalize_evaluation(defn, c["id"], failed_evaluation(c["id"], f"평가기 출력이 계약 꼴이 아니다: {e.why}"))
        items.append({"kind": "eval", "via": "run", "candidate": c, "evaluation": norm})
    res = ledger.tell(items)
    if not res["accepted"]:
        r["stopped"], r["why"] = "no_progress", (res["skipped"][0]["why"] if res["skipped"] else "원장이 받지 않았다")
        return True
    got = {a["id"] for a in res["accepted"]}
    r["told"] += len(got)
    r["failed"] += sum(1 for it in items if it["evaluation"]["status"] == "failed" and it["candidate"]["id"] in got)
    return False


def _wave(cp):
    return cp.state.get("wave") or cp.cid


def _tell_waves(ledger, defn, ev, fly, r):
    """다 끝난 묶음(wave)의 후보를 시작 차례로 원장에 — 묶음 안 하나라도 끝나지 않았으면 그 묶음은 다음 걸음에. no_progress 면 True."""
    open_waves = {_wave(cp) for cp in fly if cp.phase not in FINISHED}
    ready = [cp for cp in fly if _wave(cp) not in open_waves]
    return bool(ready) and _tell(ledger, defn, [(cp.state["candidate"], ev.result(cp)) for cp in ready], r)


def _count_started(camps, r):
    r["started"] += sum(cp.phase != WAIT for cp in camps)      # 덱을 기다리는 후보는 아직 낸 것이 아니다
    for cp in camps:
        r["jobs"] += sorted(set(cp.jobs().values()), key=lambda x: (len(x), x))


def _advance_sync(ledger, ev, defn, st, room, r):
    """기다리는 평가기(fake 등) — 묻고 · 평가하고 · 적기 한 번(옛 run 바퀴 한 바퀴 그대로)."""
    from Runner.StudyOptimizer import propose
    k = ev.batch if room is None else min(ev.batch, room)
    cands, why = propose(st, k)
    if not cands:
        r["stopped"], r["why"] = "no_candidates", why
        return
    try:
        outs = ev.evaluate_many(cands)
    except NotImplementedError as e:
        raise StudyError("not_ready", f"평가기 {ev.kind} 가 아직 평가를 못 한다 — {e}", "KooChainRun study ask {dir} --n 4")
    except StudyError:
        raise                       # 정의·환경 탓(예 deck_build) — 묶음을 실패로 적지 않고 멈춘다(예산을 쓰레기 평가로 태우지 않게)
    except Exception as e:  # noqa: BLE001 — 묶음 전체가 터지면 묶음 후보 전부 실패로
        outs = [failed_evaluation(c["id"], f"평가기 예외: {type(e).__name__}: {e}") for c in cands]
    r["started"] += len(cands)
    _tell(ledger, defn, list(zip(cands, list(outs) + [None] * (len(cands) - len(outs)))), r)


def advance(ledger, ev, defn, n=None, total=None):
    """걸음 하나 — 기다리지 않는다(run 잠금을 쥔 쪽이 부른다). n = 이번에 새로 낼 후보 수 위끝(tick --n),
    total = 이번 run 에서 더 적을 평가 수(run --iterations 의 남은 수 — in-flight 도 센다).
    → {"told", "failed", "started", "jobs"(이번에 낸 잡), "inflight"(걸음 뒤), "waiting"(그중 덱을 기다리는 후보), "stopped"(budget·iterations·
    no_candidates·no_progress|None), "why"}.
    stopped 가 None 이면 더 할 일이 있다(in-flight 를 기다리거나 다음 묶음)."""
    from Runner.StudyOptimizer import propose
    r = {"told": 0, "failed": 0, "started": 0, "jobs": [], "inflight": 0, "waiting": 0, "stopped": None, "why": None}
    st = ledger.state(probe_run=False)
    if not ev.asynchronous:
        if st.exhausted():
            r["stopped"] = "budget"
        elif total is not None and total <= 0:
            r["stopped"] = "iterations"
        else:
            _advance_sync(ledger, ev, defn, st, total, r)
        return r
    ev.past = [x["evaluation"] for x in st.evals]
    # (a) in-flight 를 한 번 본다 — 끝났으면 거둔다(거두기 예외는 그 후보의 실패)
    fly = ev.inflight(st)
    for cp in fly:
        if cp.phase == "submitted":
            try:
                ev.collect(cp)
            except StudyError:
                raise
            except Exception as e:  # noqa: BLE001 — 끝난 캠페인 하나를 못 읽는 일이 연구 전체를 멈추지 않게
                cp.save(phase="failed", why=f"평가기 예외: {type(e).__name__}: {e}")
        elif cp.phase == WAIT:
            ev.receive(cp)
    # (b) 다 끝난 묶음을 원장에
    if _tell_waves(ledger, defn, ev, fly, r):
        return r
    st = ledger.state(probe_run=False)
    # 멈췄던 in-flight(덱만 짓고 · prepare 뒤 체계 오류로 멈춤)부터 잇는다 — 이번에 낸 것으로 센다
    stuck = [cp.state["candidate"] for cp in fly if cp.cid not in st.by_id and cp.phase in ("deck", "prepared")]
    if stuck:
        _count_started(ev.start(stuck), r)
    fly = ev.inflight(st)
    # (c) 예산·동시 한도 안에서 다음 묶음 — 빈 자리가 한 묶음 이상일 때만(묶음을 쪼개지 않는다)
    max_fly = defn["settings"].get("max_inflight") or ev.batch
    chunk = min(ev.batch, max_fly)
    room = st.evals_left() - len(fly)
    if n is not None:
        room = min(room, n)
    if total is not None:
        room = min(room, total - r["told"] - len(fly))   # 이 걸음에서 방금 적은 수도 뺀다
    if st.exhausted():
        r["stopped"] = None if fly else "budget"
    elif room <= 0:
        r["stopped"] = "iterations" if (total is not None and not fly) else None
    elif max_fly - len(fly) >= min(chunk, room):
        cands, why = propose(st, min(max_fly - len(fly), room), [cp.state["candidate"] for cp in fly])
        if not cands:
            r["why"] = why
            r["stopped"] = None if fly else "no_candidates"
        for i in range(0, len(cands), chunk):
            _count_started(ev.start(cands[i:i + chunk], wave=time.time_ns()), r)
        if cands:                   # 바로 끝난 묶음(모두 덱 거절 등)은 지금 적는다
            if _tell_waves(ledger, defn, ev, ev.inflight(st), r):
                return r
            st = ledger.state(probe_run=False)
    fly = ev.inflight(st)
    r["inflight"], r["waiting"] = len(fly), len(waiting(fly))
    return r


def run_study(ledger, iterations=None, sleep=time.sleep):
    """study run — 걸음(advance)을 예산·횟수까지 되풀이한다(동기 운전자). in-flight 가 있고 이번 걸음에 바뀐 것이 없으면 poll_s 쉬고 다시 본다.
    남은 in-flight 가 모두 덱을 기다리면(ready_deck_kcr) 멈춘다(stopped wait_deck) — 잡은 기다려도 밖에서 덱을 짓는 일은 기다리지 않는다.
    끊겨도 원장·캠페인 폴더에서 다시 지어 같은 차례로 잇는다 — 낸 잡을 버리거나 다시 내지 않는다."""
    defn = ledger.definition()
    ev = make_evaluator(defn, ledger.dir)
    evaluated = failed = 0
    stopped, why = None, None
    with ledger.run_lock():
        while True:
            r = advance(ledger, ev, defn, total=None if iterations is None else iterations - evaluated)
            evaluated += r["told"]
            failed += r["failed"]
            if r["stopped"]:
                stopped, why = r["stopped"], r["why"]
                break
            if r["inflight"] and not r["told"] and not r["started"]:
                if r["waiting"] == r["inflight"]:
                    stopped, why = WAIT, f"후보 {r['waiting']} 개가 덱을 기다린다 — study deck 으로 먹인 뒤 다시 부른다"
                    break
                sleep(ev.poll_s)
    return {"evaluated": evaluated, "failed": failed, "stopped": stopped, "why": why}


def tick_study(ledger, n=None):
    """study tick — run 잠금을 기다리지 않고 잡아 걸음 하나(잡을 기다리지 않는다). 다른 tick·run 이 쥐었으면 {"busy": True, "wait_s"}.
    체계 오류는 StudyError 그대로(원장은 그대로 — 다음 tick 이 멈춘 후보부터 잇는다). 성공이면 걸음 결과 + state(걸음 뒤 원장 상태)."""
    defn = ledger.definition()
    ev = make_evaluator(defn, ledger.dir)
    try:
        with ledger.run_lock(wait_s=0):
            r = advance(ledger, ev, defn, n=n)
            st = ledger.state(probe_run=False)
    except StudyError as e:
        if e.code != "busy":
            raise
        return {"busy": True, "wait_s": ev.poll_s}
    return dict(r, busy=False, wait_s=ev.poll_s, state=st)
